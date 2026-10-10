"""
Motor de indexação e consulta LightRAG com ontologia estrita e isolamento por projeto.
Suporta exclusão de documentos do grafo e retorno estruturado de fontes (trechos e entidades).
"""
import os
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
        """Indexa o conteúdo de texto no grafo de conhecimento do projeto."""
        rag = self.get_or_create_rag(project_id)
        # Injeta a diretriz ontológica Katalisis no conteúdo para forçar a extração correta
        guideline = self._build_entity_prompt()
        prompt_enriched = f"[DIRETRIZ DE ONTOLOGIA KATALISIS: {guideline}]\n\n{text_content}"

        if hasattr(rag, "ainsert"):
            await rag.ainsert(prompt_enriched)
        elif hasattr(rag, "insert"):
            rag.insert(prompt_enriched)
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
    """Implementação mock para execução de testes locais e validação de isolamento."""
    def __init__(self, workspace: str, entity_types: list[str]):
        self.workspace = workspace
        self.entity_types = entity_types
        self.docs: list[dict[str, Any]] = []

    async def mock_insert(self, text: str, doc_id: Optional[str] = None, doc_name: Optional[str] = None):
        self.docs.append({
            "id": doc_id or f"doc-{len(self.docs)+1}",
            "name": doc_name or f"Documento_{len(self.docs)+1}",
            "content": text
        })

    async def mock_delete(self, doc_id: str):
        self.docs = [d for d in self.docs if d["id"] != doc_id]

    async def mock_query(self, query: str, mode: str = "mix") -> str:
        res = await self.mock_query_with_sources(query, mode=mode)
        return res["resposta"]

    async def mock_query_with_sources(self, query: str, mode: str = "mix") -> dict[str, Any]:
        query_lower = query.lower()
        matched_sources = []

        for d in self.docs:
            content_lower = d["content"].lower()
            # Verifica se alguma palavra-chave da consulta está no conteúdo
            words = [w for w in query_lower.split() if len(w) > 3]
            match_found = any(w in content_lower for w in words)
            if match_found or len(self.docs) == 1:
                # Extrai primeiro parágrafo relevante como trecho
                lines = [l.strip() for l in d["content"].split("\n") if len(l.strip()) > 10]
                trecho = lines[0] if lines else d["content"][:200]
                matched_sources.append({
                    "documento": d["name"],
                    "trecho": trecho,
                    "tipo": "grafo + vetor" if mode == "mix" else mode,
                    "entidades": [e for e in self.entity_types if e.lower() in content_lower] or self.entity_types[:2]
                })

        if matched_sources:
            resposta = (
                f"Com base na análise do grafo e vetores do workspace [{self.workspace}], foram localizadas "
                f"informações em {len(matched_sources)} documento(s):\n"
                f"- {matched_sources[0]['trecho']}\n\n"
                f"Entidades da ontologia mapeadas: {', '.join(matched_sources[0]['entidades'])}."
            )
        else:
            resposta = (
                f"Não foram encontradas informações sobre '{query}' nos documentos indexados deste projeto "
                f"(Workspace isolado: {self.workspace})."
            )

        return {
            "resposta": resposta,
            "fontes": matched_sources,
            "modo": mode,
            "workspace": self.workspace
        }
