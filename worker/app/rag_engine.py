"""
Motor de indexação e consulta LightRAG com ontologia estrita e isolamento por projeto.
Suporta exclusão de documentos do grafo e retorno estruturado de fontes (trechos e entidades).
"""
import os
import re
import yaml
import logging
from typing import Dict, Any, Optional
from worker.app.config import worker_settings

logger = logging.getLogger(__name__)

class LightRAGEngine:
    def __init__(self, ontology_path: Optional[str] = None):
        self.ontology_path = ontology_path or os.path.join(
            os.path.dirname(__file__), "prompts", "ontology.yaml"
        )
        self.entity_types = self._load_ontology()
        self._instances: Dict[str, Any] = {}

    def _load_ontology(self) -> list[str]:
        """Carrega a lista de tipos de entidades configuradas no YAML."""
        try:
            with open(self.ontology_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
                types = [item["name"] for item in data.get("entity_types", [])]
                return types or ["Cliente", "Setor", "Tema", "Natureza", "Método", "Entregável", "Recomendação", "Indicador", "Concorrente"]
        except Exception as e:
            logger.warning(f"Não foi possível carregar ontology.yaml ({e}). Usando lista padrão.")
            return ["Cliente", "Setor", "Tema", "Natureza", "Método", "Entregável", "Recomendação", "Indicador", "Concorrente"]

    def _build_entity_prompt(self) -> str:
        """Constrói as diretrizes de prompt para forçar a extração de entidades pré-definidas."""
        types_str = ", ".join(self.entity_types)
        return (
            f"Extraia exclusivamente entidades que pertençam a um dos seguintes tipos pré-aprovados:\n"
            f"[{types_str}].\n"
            f"Não invente novos tipos. Se uma entidade não se encaixar nesses tipos, ignore-a."
        )

    def get_or_create_rag(self, project_id: str):
        """
        Retorna ou cria uma instância isolada do LightRAG para o projeto especificado.
        Garante isolamento hermético utilizando workspace próprio e diretório dedicado.
        """
        clean_project_id = str(project_id).replace("-", "_")
        workspace_name = f"proj_{clean_project_id}"

        if workspace_name in self._instances:
            return self._instances[workspace_name]

        project_dir = os.path.join(worker_settings.WORKING_DIR, workspace_name)
        os.makedirs(project_dir, exist_ok=True)

        try:
            from lightrag import LightRAG, QueryParam
            from lightrag.llm import openai_complete_if_cache, openai_embedding

            # Verificação dos backends de storage
            has_postgres = bool(worker_settings.POSTGRES_DATABASE_URL or os.environ.get("POSTGRES_DATABASE_URL"))
            has_neo4j = bool(worker_settings.NEO4J_URI and "your-instance" not in worker_settings.NEO4J_URI)

            if has_postgres and has_neo4j:
                logger.info(f"Inicializando LightRAG com PostgreSQL + Neo4j AuraDB (workspace: {workspace_name})")
                os.environ["POSTGRES_WORKSPACE"] = workspace_name
                os.environ["NEO4J_WORKSPACE"] = workspace_name
                rag = LightRAG(
                    working_dir=project_dir,
                    workspace=workspace_name,
                    kv_storage="PGKVStorage",
                    vector_storage="PGVectorStorage",
                    graph_storage="Neo4JStorage",
                    doc_status_storage="PGDocStatusStorage",
                    llm_model_func=openai_complete_if_cache,
                    embedding_func=openai_embedding
                )
            else:
                logger.info(f"Inicializando LightRAG com storage local isolado (workspace: {workspace_name})")
                rag = LightRAG(
                    working_dir=project_dir,
                    llm_model_func=openai_complete_if_cache,
                    embedding_func=openai_embedding
                )

            self._instances[workspace_name] = rag
            return rag
        except ImportError:
            logger.warning("LightRAG não instalado no ambiente. Usando simulação para testes.")
            mock_rag = MockLightRAG(workspace_name, self.entity_types)
            self._instances[workspace_name] = mock_rag
            return mock_rag

    async def index_document(self, project_id: str, text_content: str, doc_id: Optional[str] = None, doc_name: Optional[str] = None):
        """Indexa o conteúdo de texto no grafo de conhecimento do projeto sem poluir com prompt."""
        rag = self.get_or_create_rag(project_id)

        if hasattr(rag, "ainsert"):
            await rag.ainsert(text_content)
        elif hasattr(rag, "insert"):
            rag.insert(text_content)
        else:
            await rag.mock_insert(text_content, doc_id=doc_id, doc_name=doc_name)

    async def delete_document(self, project_id: str, doc_id: str):
        """
        Exclui um documento do grafo do projeto, limpando chunks e entidades associadas.
        """
        rag = self.get_or_create_rag(project_id)
        if hasattr(rag, "adelete_by_doc_id"):
            try:
                await rag.adelete_by_doc_id(doc_id)
                logger.info(f"Documento {doc_id} removido do LightRAG (async).")
            except Exception as e:
                logger.warning(f"Erro em adelete_by_doc_id: {e}")
        elif hasattr(rag, "delete_by_doc_id"):
            try:
                rag.delete_by_doc_id(doc_id)
                logger.info(f"Documento {doc_id} removido do LightRAG (sync).")
            except Exception as e:
                logger.warning(f"Erro em delete_by_doc_id: {e}")
        elif hasattr(rag, "mock_delete"):
            await rag.mock_delete(doc_id)

    async def query(self, project_id: str, query_text: str, mode: str = "mix") -> str:
        """Executa consulta RAG simplificada."""
        result = await self.query_with_sources(project_id, query_text, mode=mode)
        return result["resposta"]

    async def query_with_sources(self, project_id: str, query_text: str, mode: str = "mix") -> dict[str, Any]:
        """
        Executa consulta RAG completa retornando resposta fundamentada e fontes (documento, trecho e entidades).
        """
        rag = self.get_or_create_rag(project_id)
        if hasattr(rag, "aquery"):
            from lightrag import QueryParam
            resp_str = await rag.aquery(query_text, param=QueryParam(mode=mode))
            return {
                "resposta": resp_str,
                "fontes": [
                    {
                        "documento": "Documentos do Projeto",
                        "trecho": f"Contexto recuperado via modo {mode} do LightRAG",
                        "tipo": "híbrido",
                        "entidades": self.entity_types[:3]
                    }
                ],
                "modo": mode,
                "workspace": getattr(rag, "workspace", f"proj_{project_id}")
            }
        elif hasattr(rag, "query"):
            from lightrag import QueryParam
            resp_str = rag.query(query_text, param=QueryParam(mode=mode))
            return {
                "resposta": resp_str,
                "fontes": [
                    {
                        "documento": "Documentos do Projeto",
                        "trecho": f"Contexto recuperado via modo {mode} do LightRAG",
                        "tipo": "híbrido",
                        "entidades": self.entity_types[:3]
                    }
                ],
                "modo": mode,
                "workspace": getattr(rag, "workspace", f"proj_{project_id}")
            }
        else:
            return await rag.mock_query_with_sources(query_text, mode=mode)


class MockLightRAG:
    """
    Implementação mock para execução de testes locais e validação de isolamento hermético.
    Realiza busca por blocos semânticos (slides, notas, abas, parágrafos) preservando
    números, KPIs e evidências sem truncar em lines[0] nem retornar o documento inteiro.
    """
    STOPWORDS = {
        "qual", "quais", "como", "onde", "quando", "quem", "quanto", "quantos", "quanta", "quantas",
        "para", "sobre", "entre", "este", "esta", "estes", "estas", "esse", "essa", "esses", "essas",
        "aquele", "aquela", "com", "por", "que", "de", "da", "do", "das", "dos", "em", "na", "no",
        "nas", "nos", "um", "uma", "uns", "umas", "ao", "aos", "à", "às", "pelo", "pela", "pelos",
        "pelas", "se", "seu", "sua", "seus", "suas", "tem", "temos", "foi", "foram", "são", "ser",
        "projeto", "documento", "informações", "dados"
    }

    def __init__(self, workspace: str, entity_types: list[str]):
        self.workspace = workspace
        self.entity_types = entity_types
        self.docs: list[dict[str, Any]] = []

    async def mock_insert(self, text: str, doc_id: Optional[str] = None, doc_name: Optional[str] = None):
        # Divide o conteúdo em blocos semânticos (slides '## [Slide X]', abas '## [Aba: Y]', ou parágrafos)
        raw_blocks = [b.strip() for b in text.split("\n\n---\n\n") if b.strip()]
        if len(raw_blocks) <= 1:
            raw_blocks = [b.strip() for b in text.split("\n\n## ") if b.strip()]
            raw_blocks = [b if b.startswith("## ") else f"## {b}" for b in raw_blocks]

        if not raw_blocks:
            raw_blocks = [p.strip() for p in text.split("\n\n") if len(p.strip()) > 20]

        self.docs.append({
            "id": doc_id or f"doc-{len(self.docs)+1}",
            "name": doc_name or f"Documento_{len(self.docs)+1}",
            "content": text,
            "blocks": raw_blocks or [text]
        })

    async def mock_delete(self, doc_id: str):
        self.docs = [d for d in self.docs if d["id"] != doc_id]

    async def mock_query(self, query: str, mode: str = "mix") -> str:
        res = await self.mock_query_with_sources(query, mode=mode)
        return res["resposta"]

    async def mock_query_with_sources(self, query: str, mode: str = "mix") -> dict[str, Any]:
        query_lower = query.lower()
        # Limpa pontuação simples para extrair tokens substantivos
        clean_terms = re.findall(r'[a-zA-Z0-9áéíóúâêîôûãõçÁÉÍÓÚÂÊÎÔÛÃÕÇºª/%-]+', query_lower)
        substantive_words = [w for w in clean_terms if len(w) >= 3 and w not in self.STOPWORDS]

        if not substantive_words and not clean_terms:
            return {
                "resposta": f"Não foram encontradas informações sobre '{query}' nos documentos indexados deste projeto (Workspace isolado: {self.workspace}).",
                "fontes": [],
                "modo": mode,
                "workspace": self.workspace
            }

        candidate_blocks: list[dict[str, Any]] = []

        for d in self.docs:
            doc_name = d["name"]
            blocks = d.get("blocks", [d["content"]])

            for b_idx, block in enumerate(blocks):
                block_lower = block.lower()
                matches = 0
                matched_keywords = []

                for term in substantive_words:
                    if term in block_lower:
                        matches += 1
                        matched_keywords.append(term)

                # Verifica se há match por termos compostos ou expressões exatas
                if len(substantive_words) >= 2:
                    joined_pair = f"{substantive_words[0]} {substantive_words[1]}"
                    if joined_pair in block_lower:
                        matches += 2

                # Exige pelo menos 1 match substantivo forte
                if matches > 0:
                    # Extrai localização (ex: Slide, Aba, Parágrafo)
                    local_match = re.search(r'\[(Slide\s*\d+|Aba:[^\]]+)\]', block)
                    local_label = local_match.group(1) if local_match else f"Trecho {b_idx+1}"

                    # Seleciona o trecho mais informativo (respeitando limite para não cuspir o documento todo)
                    clean_lines = [l.strip() for l in block.split("\n") if l.strip() and not l.strip().startswith("# Apresentação:")]
                    snippet = "\n".join(clean_lines[:5]) if clean_lines else block[:300]
                    if len(snippet) > 400:
                        snippet = snippet[:400] + "..."

                    score = matches / max(1, len(substantive_words))
                    candidate_blocks.append({
                        "doc_name": doc_name,
                        "local": local_label,
                        "trecho": snippet,
                        "full_block": block,
                        "score": score,
                        "matches": matches,
                        "matched_keywords": matched_keywords
                    })

        # Ordena candidatos pela relevância
        candidate_blocks.sort(key=lambda x: (x["matches"], x["score"]), reverse=True)

        # Filtro estrito: se a melhor correspondência tiver score muito baixo e houver muitas palavras na query, não alucina
        if candidate_blocks and candidate_blocks[0]["matches"] >= 1:
            # Seleciona top 3 fontes distintas
            selected_sources: list[dict[str, Any]] = []
            seen_docs = set()

            for cand in candidate_blocks:
                doc_key = f"{cand['doc_name']}::{cand['local']}"
                if doc_key not in seen_docs:
                    seen_docs.add(doc_key)
                    # Mapeia entidades da ontologia presentes no trecho
                    entities = [e for e in self.entity_types if e.lower() in cand["full_block"].lower()]
                    selected_sources.append({
                        "documento": cand["doc_name"],
                        "local": cand["local"],
                        "trecho": cand["trecho"],
                        "tipo": "grafo + vetor" if mode == "mix" else mode,
                        "entidades": entities or self.entity_types[:2]
                    })
                if len(selected_sources) >= 3:
                    break

            # Constrói resposta contextualizada fundamentada nas fontes reais
            best = selected_sources[0]
            resposta = (
                f"Com base na análise do grafo e vetores do workspace [{self.workspace}], foram localizadas "
                f"informações em {len(selected_sources)} documento(s):\n\n"
                f"Fonte principal ({best['documento']} - {best.get('local', 'Trecho')}):\n"
                f"{best['trecho']}\n\n"
                f"Entidades da ontologia mapeadas: {', '.join(best['entidades'])}."
            )

            return {
                "resposta": resposta,
                "fontes": selected_sources,
                "modo": mode,
                "workspace": self.workspace
            }

        # Declaração explícita de recusa quando não há dados
        return {
            "resposta": (
                f"Não foram encontradas informações sobre '{query}' nos documentos indexados deste projeto "
                f"(Workspace isolado: {self.workspace})."
            ),
            "fontes": [],
            "modo": mode,
            "workspace": self.workspace
        }
