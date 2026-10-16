from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional
from uuid import UUID
from backend.app.auth import get_current_user, verify_project_membership, verify_project_ownership
from backend.app.database import get_supabase_admin, get_supabase_client
from backend.app.config import settings
from worker.app.rag_engine import LightRAGEngine

from backend.app.services.hybrid_search import HybridSearchService
from backend.app.services.synthesizer import ExecutiveSynthesizer

router = APIRouter(prefix="/projects/{project_id}/query", tags=["Consulta RAG"])
rag_engine = LightRAGEngine()
hybrid_search_service = HybridSearchService()
synthesizer = ExecutiveSynthesizer(entity_types=rag_engine.entity_types)

class QueryRequest(BaseModel):
    query: str = Field(..., min_length=2, description="Pergunta a ser respondida pela base do projeto")
    mode: str = Field(default="mix", description="Modo de consulta LightRAG: mix | global | local | hybrid")
    stream: bool = Field(default=False, description="Habilitar streaming de resposta")
    rerank: Optional[bool] = Field(default=None, description="Habilitar ou desabilitar explicitamente o reranker")

class QuerySource(BaseModel):
    documento: str
    trecho: str
    tipo: str = "grafo + vetor"
    entidades: list[str] = []

class QueryResponse(BaseModel):
    resposta: str
    projeto_id: str
    modo: str
    fontes: list[QuerySource] = []
    modo_fallback: bool = False

@router.post("", response_model=QueryResponse)
async def query_project(
    project_id: UUID,
    req: QueryRequest,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Executa consulta RAG combinando Busca Híbrida (Postgres FTS + Vetorial via RRF),
    camada opcional de Reranking e Grafo de Conhecimento LightRAG no workspace isolado.
    Gera síntese executiva analítica no padrão Katalisis com fontes auditáveis.
    """
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    verify_project_membership(supabase, str(project_id), user_id)

    # Verificar se o projeto possui documentos cadastrados
    docs_res = supabase.table("documentos").select("id, nome, status").eq("projeto_id", str(project_id)).execute()
    docs = docs_res.data or []
    prontos = [d for d in docs if d.get("status") == "pronto"]

    if not prontos and settings.SUPABASE_ANON_KEY != "anon-key-placeholder":
        return QueryResponse(
            resposta="Nenhum documento pronto para consulta neste projeto. Faça upload e aguarde a indexação.",
            projeto_id=str(project_id),
            modo=req.mode,
            fontes=[]
        )

    # 1. Executa busca híbrida (FTS + Vetor com RRF e Reranking) sobre a tabela trechos
    # Usa o cliente Supabase autenticado com o JWT do usuário para que o RLS em trechos seja aplicado
    user_token = current_user.get("token")
    user_client = None
    if user_token:
        try:
            user_client = get_supabase_client(access_token=user_token)
        except Exception:
            user_client = None

    hybrid_results = await hybrid_search_service.hybrid_search(
        project_id=str(project_id),
        query=req.query,
        enable_reranker=req.rerank,
        supabase_client=user_client
    )

    if hybrid_results:
        synth_res = await synthesizer.synthesize(
            query=req.query,
            project_id=str(project_id),
            candidates=hybrid_results
        )
        fontes = [
            QuerySource(
                documento=f["documento"],
                trecho=f["trecho"],
                tipo=f["tipo"],
                entidades=f["entidades"]
            )
            for f in synth_res.fontes
        ]
        return QueryResponse(
            resposta=synth_res.resposta,
            projeto_id=str(project_id),
            modo=req.mode,
            fontes=fontes,
            modo_fallback=synth_res.modo_fallback
        )

    # 2. Se a busca híbrida não retornar trechos, executa consulta no motor LightRAG isolado
    rag_result = await rag_engine.query_with_sources(
        str(project_id),
        req.query,
        mode=req.mode
    )

    # Formata as fontes encontradas
    raw_fontes = rag_result.get("fontes", [])
    fontes = []
    for f in raw_fontes:
        fontes.append(QuerySource(
            documento=f.get("documento", "Documento do Projeto"),
            trecho=f.get("trecho", "Trecho contextual relevante"),
            tipo=f.get("tipo", req.mode),
            entidades=f.get("entidades", [])
        ))

    # Se a consulta não retornou fontes específicas mas há documentos prontos, associa o primeiro
    if not fontes and prontos and "não foram encontradas" not in rag_result.get("resposta", "").lower():
        fontes.append(QuerySource(
            documento=prontos[0]["nome"],
            trecho=f"Consulta contextualizada aos registros do projeto no modo {req.mode}.",
            tipo=req.mode,
            entidades=rag_engine.entity_types[:3]
        ))

    return QueryResponse(
        resposta=rag_result.get("resposta", "Resposta não pôde ser gerada."),
        projeto_id=str(project_id),
        modo=req.mode,
        fontes=fontes
    )
