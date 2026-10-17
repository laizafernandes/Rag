"""
Serviço de Busca Híbrida e Reciprocal Rank Fusion (RRF) para a Plataforma Katalisis.
Combina recuperação textual (PostgreSQL FTS) e vetorial (pgvector cosine),
aplicando RRF (k=60) e camada opcional de Reranking.
Garante isolamento estrito por projeto e resiliência em caso de falha de embeddings.
"""

import logging
import math
import re
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

from backend.app.services.reranker import RerankerService

logger = logging.getLogger(__name__)


class SearchCandidate(BaseModel):
    id: str
    documento_id: str
    projeto_id: str
    documento_nome: str = "Documento"
    local: str
    conteudo: str
    chunk_index: int = 0
    tipo_conteudo: str = "slide"
    documento_versao: str = "1.0"
    metadados: Dict[str, Any] = Field(default_factory=dict)
    fts_rank: Optional[int] = None
    fts_score: Optional[float] = None
    vector_rank: Optional[int] = None
    similarity: Optional[float] = None
    rrf_score: float = 0.0
    rerank_score: Optional[float] = None


class HybridSearchService:
    def __init__(
        self,
        supabase_client=None,
        k: int = 60,
        enable_reranker: bool = False,
        mock_chunks_store: Optional[Dict[str, List[Dict[str, Any]]]] = None
    ):
        self.supabase = supabase_client
        self.k = k
        self.reranker = RerankerService(enabled=enable_reranker)
        # Store em memória para ambiente de testes e execução hermética
        self._mock_store: Dict[str, List[Dict[str, Any]]] = mock_chunks_store or {}

    def index_mock_chunks(self, project_id: str, chunks: List[Dict[str, Any]]):
        """Indexa chunks no store em memória para testes ou execução offline."""
        if project_id not in self._mock_store:
            self._mock_store[project_id] = []
        # Idempotência: substitui chunks existentes com o mesmo documento_id
        doc_ids = {c.get("documento_id") for c in chunks if c.get("documento_id")}
        self._mock_store[project_id] = [
            c for c in self._mock_store[project_id] if c.get("documento_id") not in doc_ids
        ]
        for c in chunks:
            if "zona" not in c:
                c["zona"] = "projeto"
            if "projeto_id" not in c:
                c["projeto_id"] = project_id
        self._mock_store[project_id].extend(chunks)

    set_mock_chunks = index_mock_chunks

    def publish_mock_chunks_to_acervo(self, acervo_id: str, documento_ids: List[str]):
        """Atualiza a zona de chunks mockados de documentos aprovados para 'acervo'."""
        for proj_id, chunks in self._mock_store.items():
            for c in chunks:
                if c.get("documento_id") in documento_ids:
                    c["zona"] = "acervo"
                    c["acervo_id"] = acervo_id

    def retract_mock_chunks_from_acervo(self, acervo_id: str):
        """Reverte a zona de chunks de um acervo despublicado de volta para 'projeto'."""
        for proj_id, chunks in self._mock_store.items():
            for c in chunks:
                if c.get("acervo_id") == acervo_id or c.get("zona") == "acervo":
                    c["zona"] = "projeto"
                    c["acervo_id"] = None

    def remove_mock_chunks_by_document(self, documento_id: str):
        """Remove todos os chunks vinculados a um documento excluído."""
        for proj_id in list(self._mock_store.keys()):
            self._mock_store[proj_id] = [
                c for c in self._mock_store[proj_id] if c.get("documento_id") != documento_id
            ]

    def _cosine_similarity(self, vec_a: List[float], vec_b: List[float]) -> float:
        """Calcula similaridade de cosseno entre dois vetores."""
        if not vec_a or not vec_b or len(vec_a) != len(vec_b):
            return 0.0
        dot = sum(a * b for a, b in zip(vec_a, vec_b))
        norm_a = math.sqrt(sum(a * a for a in vec_a))
        norm_b = math.sqrt(sum(b * b for b in vec_b))
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        return dot / (norm_a * norm_b)

    async def search_textual(
        self,
        project_id: str,
        query: str,
        limit: int = 20,
        supabase_client: Optional[Any] = None
    ) -> List[SearchCandidate]:
        """
        Executa busca textual via FTS (Postgres RPC ou simulação hermética).
        Preserva siglas técnicas, valores numéricos e números de resolução.
        """
        client = supabase_client if supabase_client is not None else self.supabase
        # 1. Tentativa via Supabase RPC se cliente real estiver disponível
        if client is not None and hasattr(client, "rpc"):
            try:
                res = client.rpc(
                    "match_trechos_fts",
                    {"p_projeto_id": project_id, "p_query": query, "p_limit": limit}
                ).execute()
                if res.data:
                    candidates = []
                    for row in res.data:
                        candidates.append(SearchCandidate(
                            id=str(row["id"]),
                            documento_id=str(row["documento_id"]),
                            projeto_id=str(row["projeto_id"]),
                            documento_nome=row.get("metadados", {}).get("doc_name", "Documento"),
                            local=row.get("local", "Trecho"),
                            conteudo=row.get("conteudo", ""),
                            chunk_index=row.get("chunk_index", 0),
                            tipo_conteudo=row.get("tipo_conteudo", "slide"),
                            documento_versao=row.get("documento_versao", "1.0"),
                            metadados=row.get("metadados", {}),
                            fts_rank=row.get("rank"),
                            fts_score=row.get("fts_score")
                        ))
                    return candidates
            except Exception as e:
                logger.warning(f"Falha na chamada RPC match_trechos_fts ({e}). Recorrendo ao motor local.")

        # 2. Execução hermética / mock local
        store_chunks = self._mock_store.get(project_id, [])
        if not store_chunks:
            return []

        query_lower = query.lower()
        query_tokens = [w for w in re.findall(r'[a-zA-Z0-9áéíóúâêîôûãõçÁÉÍÓÚÂÊÎÔÛÃÕÇºª/%-]+', query_lower) if len(w) >= 3]

        scored: List[tuple[float, Dict[str, Any]]] = []
        for c in store_chunks:
            content_lower = c.get("conteudo", "").lower()
            score = 0.0

            # Frase exata ou sequência de termos
            if query_lower in content_lower:
                score += 3.0

            for token in query_tokens:
                if token in content_lower:
                    score += 1.0
                    # Boost para siglas (WACC, REIDI, ANP) ou números
                    if any(char.isdigit() for char in token) or len(token) <= 4:
                        score += 0.8

            if score > 0:
                scored.append((score, c))

        # Ordenação determinística decrescente por score com desempate por ID
        scored.sort(key=lambda x: (x[0], x[1].get("id", "")), reverse=True)
        results = []
        for rank, (score, c) in enumerate(scored[:limit], start=1):
            results.append(SearchCandidate(
                id=c.get("id", f"mock-{rank}"),
                documento_id=c.get("documento_id", "doc-default"),
                projeto_id=project_id,
                documento_nome=c.get("metadados", {}).get("doc_name", c.get("documento_nome", "Documento")),
                local=c.get("local", "Slide"),
                conteudo=c.get("conteudo", ""),
                chunk_index=c.get("chunk_index", 0),
                tipo_conteudo=c.get("tipo_conteudo", "slide"),
                documento_versao=c.get("documento_versao", "1.0"),
                metadados=c.get("metadados", {}),
                fts_rank=rank,
                fts_score=score
            ))
        return results

    async def search_vector(
        self,
        project_id: str,
        query_embedding: Optional[List[float]],
        limit: int = 20,
        supabase_client: Optional[Any] = None
    ) -> List[SearchCandidate]:
        """
        Executa busca vetorial via pgvector cosine distance.
        Requer vetor de dimensão 1536 compatível.
        """
        if not query_embedding or len(query_embedding) != 1536:
            return []

        client = supabase_client if supabase_client is not None else self.supabase
        # 1. Tentativa via Supabase RPC se cliente real estiver disponível
        if client is not None and hasattr(client, "rpc"):
            try:
                res = client.rpc(
                    "match_trechos_vector",
                    {"p_projeto_id": project_id, "p_query_embedding": query_embedding, "p_limit": limit}
                ).execute()
                if res.data:
                    candidates = []
                    for row in res.data:
                        candidates.append(SearchCandidate(
                            id=str(row["id"]),
                            documento_id=str(row["documento_id"]),
                            projeto_id=str(row["projeto_id"]),
                            documento_nome=row.get("metadados", {}).get("doc_name", "Documento"),
                            local=row.get("local", "Trecho"),
                            conteudo=row.get("conteudo", ""),
                            chunk_index=row.get("chunk_index", 0),
                            tipo_conteudo=row.get("tipo_conteudo", "slide"),
                            documento_versao=row.get("documento_versao", "1.0"),
                            metadados=row.get("metadados", {}),
                            vector_rank=row.get("rank"),
                            similarity=row.get("similarity")
                        ))
                    return candidates
            except Exception as e:
                logger.warning(f"Falha na chamada RPC match_trechos_vector ({e}). Recorrendo ao motor local.")

        # 2. Execução hermética / mock local
        store_chunks = self._mock_store.get(project_id, [])
        scored: List[tuple[float, Dict[str, Any]]] = []

        for c in store_chunks:
            c_emb = c.get("embedding")
            if c_emb and len(c_emb) == 1536:
                sim = self._cosine_similarity(query_embedding, c_emb)
                if sim > 0.1:
                    scored.append((sim, c))

        # Ordenação determinística decrescente por similaridade com desempate por ID
        scored.sort(key=lambda x: (x[0], x[1].get("id", "")), reverse=True)
        results = []
        for rank, (sim, c) in enumerate(scored[:limit], start=1):
            results.append(SearchCandidate(
                id=c.get("id", f"mock-vec-{rank}"),
                documento_id=c.get("documento_id", "doc-default"),
                projeto_id=project_id,
                documento_nome=c.get("metadados", {}).get("doc_name", c.get("documento_nome", "Documento")),
                local=c.get("local", "Slide"),
                conteudo=c.get("conteudo", ""),
                chunk_index=c.get("chunk_index", 0),
                tipo_conteudo=c.get("tipo_conteudo", "slide"),
                documento_versao=c.get("documento_versao", "1.0"),
                metadados=c.get("metadados", {}),
                vector_rank=rank,
                similarity=sim
            ))
        return results

    def fuse_rrf(
        self,
        fts_candidates: List[SearchCandidate],
        vector_candidates: List[SearchCandidate],
        k: Optional[int] = None,
        limit: int = 8
    ) -> List[SearchCandidate]:
        """
        Combina os rankings de FTS e Vetor via Reciprocal Rank Fusion:
        score(d) = sum(1 / (k + rank(d)))
        Deduplica pelo chunk ID preservando a proveniência e metadados.
        """
        k_const = k or self.k
        fused_map: Dict[str, SearchCandidate] = {}

        # 1. Contribuição do ranking textual
        for cand in fts_candidates:
            c_id = cand.id
            cand_copy = cand.model_copy()
            cand_copy.rrf_score = 1.0 / (k_const + (cand.fts_rank or 999))
            fused_map[c_id] = cand_copy

        # 2. Contribuição do ranking vetorial
        for cand in vector_candidates:
            c_id = cand.id
            if c_id in fused_map:
                fused_map[c_id].vector_rank = cand.vector_rank
                fused_map[c_id].similarity = cand.similarity
                fused_map[c_id].rrf_score += 1.0 / (k_const + (cand.vector_rank or 999))
            else:
                cand_copy = cand.model_copy()
                cand_copy.rrf_score = 1.0 / (k_const + (cand.vector_rank or 999))
                fused_map[c_id] = cand_copy

        # 3. Ordenação determinística com desempate por ID
        fused_list = list(fused_map.values())
        fused_list.sort(key=lambda x: (x.rrf_score, x.id), reverse=True)

        return fused_list[:limit]

    async def _get_query_embedding(self, query: str) -> Optional[List[float]]:
        """Gera embedding para a query de busca caso OpenAI esteja configurada."""
        try:
            from backend.app.config import settings
            key = settings.OPENAI_API_KEY
            if not key or key.startswith("placeholder") or not key.startswith("sk-"):
                return None
            import httpx
            headers = {"Authorization": f"Bearer {key}"}
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(
                    "https://api.openai.com/v1/embeddings",
                    headers=headers,
                    json={"model": settings.EMBEDDING_MODEL, "input": query[:8000]}
                )
                if resp.status_code == 200:
                    data = resp.json().get("data", [])
                    if data:
                        return data[0]["embedding"]
        except Exception as e:
            logger.warning(f"Não foi possível obter embedding para a busca: {e}")
        return None

    async def hybrid_search(
        self,
        project_id: str,
        query: str,
        query_embedding: Optional[List[float]] = None,
        k: Optional[int] = None,
        limit: int = 8,
        enable_reranker: Optional[bool] = None,
        supabase_client: Optional[Any] = None
    ) -> List[SearchCandidate]:
        """
        Executa a busca híbrida completa:
        FTS (top 20) + Vetorial (top 20) -> RRF (k=60) -> Reranking (top 8).
        """
        # Obter embedding da query automaticamente se não fornecido
        if query_embedding is None:
            query_embedding = await self._get_query_embedding(query)

        # Executa buscas independentes com limite de 20 candidatos cada
        fts_candidates = await self.search_textual(project_id, query, limit=20, supabase_client=supabase_client)
        vector_candidates = await self.search_vector(project_id, query_embedding, limit=20, supabase_client=supabase_client)

        # Se ambas as buscas falharem ou retornarem vazio
        if not fts_candidates and not vector_candidates:
            return []

        # Fusão via RRF
        rrf_results = self.fuse_rrf(fts_candidates, vector_candidates, k=k, limit=20)

        # Camada opcional de Reranker
        use_reranker = enable_reranker if enable_reranker is not None else self.reranker.enabled
        if use_reranker and rrf_results:
            dict_candidates = [c.model_dump() for c in rrf_results]
            reranked_dicts = self.reranker.rerank(query, dict_candidates, top_n=limit, enabled=True)
            return [SearchCandidate(**d) for d in reranked_dicts]

        return rrf_results[:limit]

    async def search_acervo_textual(
        self,
        query: str,
        setor: Optional[str] = None,
        limit: int = 20,
        supabase_client: Optional[Any] = None
    ) -> List[SearchCandidate]:
        """
        Executa busca textual via FTS sobre documentos formalmente publicados no acervo corporativo (zona = 'acervo').
        Documentos de projetos em andamento ou despublicados são estritamente excluídos.
        """
        client = supabase_client if supabase_client is not None else self.supabase
        if client is not None and hasattr(client, "rpc"):
            try:
                res = client.rpc(
                    "match_acervo_trechos_fts",
                    {"p_query": query, "p_setor": setor, "p_limit": limit}
                ).execute()
                if res.data:
                    candidates = []
                    for row in res.data:
                        candidates.append(SearchCandidate(
                            id=str(row["id"]),
                            documento_id=str(row["documento_id"]),
                            projeto_id=str(row["projeto_id"]),
                            documento_nome=row.get("metadados", {}).get("doc_name", "Documento do Acervo"),
                            local=row.get("local", "Trecho"),
                            conteudo=row.get("conteudo", ""),
                            chunk_index=row.get("chunk_index", 0),
                            tipo_conteudo=row.get("tipo_conteudo", "slide"),
                            documento_versao=row.get("documento_versao", "1.0"),
                            metadados=row.get("metadados", {}),
                            fts_rank=row.get("rank"),
                            fts_score=row.get("fts_score")
                        ))
                    return candidates
            except Exception as e:
                logger.warning(f"Falha RPC match_acervo_trechos_fts ({e}). Recorrendo ao motor local.")

        # Busca sobre store em memória (apenas chunks com zona == 'acervo')
        all_acervo_chunks: List[Dict[str, Any]] = []
        for proj_chunks in self._mock_store.values():
            for c in proj_chunks:
                if c.get("zona") == "acervo":
                    all_acervo_chunks.append(c)

        if not all_acervo_chunks:
            return []

        query_lower = query.lower()
        query_tokens = [w for w in re.findall(r'[a-zA-Z0-9áéíóúâêîôûãõçÁÉÍÓÚÂÊÎÔÛÃÕÇºª/%-]+', query_lower) if len(w) >= 3]

        scored: List[tuple[float, Dict[str, Any]]] = []
        for c in all_acervo_chunks:
            content_lower = c.get("conteudo", "").lower()
            score = 0.0
            if query_lower in content_lower:
                score += 3.0
            for token in query_tokens:
                if token in content_lower:
                    score += 1.0
            if score > 0:
                scored.append((score, c))

        scored.sort(key=lambda x: (x[0], x[1].get("id", "")), reverse=True)
        results = []
        for rank, (score, c) in enumerate(scored[:limit], start=1):
            results.append(SearchCandidate(
                id=c.get("id", f"acervo-mock-{rank}"),
                documento_id=c.get("documento_id", "doc-acervo"),
                projeto_id=c.get("projeto_id", "proj-acervo"),
                documento_nome=c.get("metadados", {}).get("doc_name", c.get("documento_nome", "Documento Acervo")),
                local=c.get("local", "Slide"),
                conteudo=c.get("conteudo", ""),
                chunk_index=c.get("chunk_index", 0),
                tipo_conteudo=c.get("tipo_conteudo", "slide"),
                documento_versao=c.get("documento_versao", "1.0"),
                metadados=c.get("metadados", {}),
                fts_rank=rank,
                fts_score=score
            ))
        return results

    async def search_acervo_vector(
        self,
        query_embedding: Optional[List[float]],
        setor: Optional[str] = None,
        limit: int = 20,
        supabase_client: Optional[Any] = None
    ) -> List[SearchCandidate]:
        """Executa busca vetorial no Acervo Corporativo (zona = 'acervo')."""
        if not query_embedding or len(query_embedding) != 1536:
            return []

        client = supabase_client if supabase_client is not None else self.supabase
        if client is not None and hasattr(client, "rpc"):
            try:
                res = client.rpc(
                    "match_acervo_trechos_vector",
                    {"p_query_embedding": query_embedding, "p_setor": setor, "p_limit": limit}
                ).execute()
                if res.data:
                    candidates = []
                    for row in res.data:
                        candidates.append(SearchCandidate(
                            id=str(row["id"]),
                            documento_id=str(row["documento_id"]),
                            projeto_id=str(row["projeto_id"]),
                            documento_nome=row.get("metadados", {}).get("doc_name", "Documento do Acervo"),
                            local=row.get("local", "Trecho"),
                            conteudo=row.get("conteudo", ""),
                            chunk_index=row.get("chunk_index", 0),
                            tipo_conteudo=row.get("tipo_conteudo", "slide"),
                            documento_versao=row.get("documento_versao", "1.0"),
                            metadados=row.get("metadados", {}),
                            vector_rank=row.get("rank"),
                            similarity=row.get("similarity")
                        ))
                    return candidates
            except Exception as e:
                logger.warning(f"Falha RPC match_acervo_trechos_vector ({e}). Recorrendo ao motor local.")

        all_acervo_chunks = [
            c for proj_chunks in self._mock_store.values() for c in proj_chunks if c.get("zona") == "acervo"
        ]
        scored: List[tuple[float, Dict[str, Any]]] = []
        for c in all_acervo_chunks:
            c_emb = c.get("embedding")
            if c_emb and len(c_emb) == 1536:
                sim = self._cosine_similarity(query_embedding, c_emb)
                if sim > 0.1:
                    scored.append((sim, c))

        scored.sort(key=lambda x: (x[0], x[1].get("id", "")), reverse=True)
        results = []
        for rank, (sim, c) in enumerate(scored[:limit], start=1):
            results.append(SearchCandidate(
                id=c.get("id", f"acervo-vec-{rank}"),
                documento_id=c.get("documento_id", "doc-acervo"),
                projeto_id=c.get("projeto_id", "proj-acervo"),
                documento_nome=c.get("metadados", {}).get("doc_name", c.get("documento_nome", "Documento Acervo")),
                local=c.get("local", "Slide"),
                conteudo=c.get("conteudo", ""),
                chunk_index=c.get("chunk_index", 0),
                tipo_conteudo=c.get("tipo_conteudo", "slide"),
                documento_versao=c.get("documento_versao", "1.0"),
                metadados=c.get("metadados", {}),
                vector_rank=rank,
                similarity=sim
            ))
        return results

    async def search_acervo_hybrid(
        self,
        query: str,
        query_embedding: Optional[List[float]] = None,
        setor: Optional[str] = None,
        k: Optional[int] = None,
        limit: int = 8,
        enable_reranker: Optional[bool] = None,
        supabase_client: Optional[Any] = None
    ) -> List[SearchCandidate]:
        """
        Executa a busca híbrida corporativa (RAG Corporativo da Firma):
        FTS (top 20) + Vetorial (top 20) sobre zona = 'acervo' -> RRF (k=60) -> Reranking (top 8).
        """
        if query_embedding is None:
            query_embedding = await self._get_query_embedding(query)

        fts_cands = await self.search_acervo_textual(query, setor=setor, limit=20, supabase_client=supabase_client)
        vec_cands = await self.search_acervo_vector(query_embedding, setor=setor, limit=20, supabase_client=supabase_client)

        if not fts_cands and not vec_cands:
            return []

        rrf_results = self.fuse_rrf(fts_cands, vec_cands, k=k, limit=20)
        use_reranker = enable_reranker if enable_reranker is not None else self.reranker.enabled
        if use_reranker and rrf_results:
            dict_candidates = [c.model_dump() for c in rrf_results]
            reranked_dicts = self.reranker.rerank(query, dict_candidates, top_n=limit, enabled=True)
            return [SearchCandidate(**d) for d in reranked_dicts]

        return rrf_results[:limit]


# Instância padrão singleton do serviço de busca híbrida
hybrid_search_service = HybridSearchService()

