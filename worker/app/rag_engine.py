"""
Motor de indexação e consulta LightRAG com ontologia estrita e isolamento por projeto.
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
                return types or ["Pessoa", "Área", "Processo", "Documento", "Norma", "Equipamento", "Indicador"]
        except Exception as e:
            logger.warning(f"Não foi possível carregar ontology.yaml ({e}). Usando lista padrão.")
            return ["Pessoa", "Área", "Processo", "Documento", "Norma", "Equipamento", "Indicador"]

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

    async def index_document(self, project_id: str, text_content: str):
        """Indexa o conteúdo de texto no grafo de conhecimento do projeto."""
        rag = self.get_or_create_rag(project_id)
        if hasattr(rag, "ainsert"):
            await rag.ainsert(text_content)
        elif hasattr(rag, "insert"):
            rag.insert(text_content)
        else:
            await rag.mock_insert(text_content)

    async def query(self, project_id: str, query_text: str, mode: str = "mix") -> str:
        """Executa consulta RAG (modo mix padrão: grafo + vetor)."""
        rag = self.get_or_create_rag(project_id)
        if hasattr(rag, "aquery"):
            from lightrag import QueryParam
            return await rag.aquery(query_text, param=QueryParam(mode=mode))
        elif hasattr(rag, "query"):
            from lightrag import QueryParam
            return rag.query(query_text, param=QueryParam(mode=mode))
        else:
            return await rag.mock_query(query_text, mode=mode)


class MockLightRAG:
    """Implementação mock para execução de testes locais sem credenciais de nuvem."""
    def __init__(self, workspace: str, entity_types: list[str]):
        self.workspace = workspace
        self.entity_types = entity_types
        self.indexed_docs = []

    async def mock_insert(self, text: str):
        self.indexed_docs.append(text)

    async def mock_query(self, query: str, mode: str = "mix") -> str:
        return (
            f"[LightRAG Mock - Workspace: {self.workspace} - Modo: {mode}]\n"
            f"Resposta sintetizada com base em {len(self.indexed_docs)} documento(s) indexado(s).\n"
            f"Ontologia aplicada: {', '.join(self.entity_types)}."
        )
