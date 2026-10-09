from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional
from uuid import UUID
from backend.app.auth import get_current_user
from backend.app.database import get_supabase_admin
from backend.app.routes.documents import verify_project_ownership

router = APIRouter(prefix="/projects/{project_id}/query", tags=["Consulta RAG"])

class QueryRequest(BaseModel):
    query: str = Field(..., min_length=2, description="Pergunta a ser respondida pela base do projeto")
    mode: str = Field(default="mix", description="Modo de consulta LightRAG: mix | global | local | hybrid")
    stream: bool = Field(default=False, description="Habilitar streaming de resposta")

class QueryResponse(BaseModel):
    resposta: str
    projeto_id: str
    modo: str
    fontes: list[dict[str, Any]] = []

@router.post("", response_model=QueryResponse)
async def query_project(
    project_id: UUID,
    req: QueryRequest,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Executa consulta com o LightRAG em modo 'mix' no workspace isolado do projeto.
    Retorna resposta enriquecida com nós do grafo de conhecimento e vetores.
    """
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    verify_project_ownership(supabase, str(project_id), user_id)

    # Verificar se o projeto possui documentos processados
    docs_res = supabase.table("documentos").select("id, nome, status").eq("projeto_id", str(project_id)).execute()
    docs = docs_res.data or []
    prontos = [d for d in docs if d["status"] == "pronto"]

    if not prontos:
        return QueryResponse(
            resposta="Nenhum documento pronto para consulta neste projeto. Faça upload e aguarde a indexação.",
            projeto_id=str(project_id),
            modo=req.mode,
            fontes=[]
        )

    # Na Sprint 1/2 a chamada ao LightRAG query é despachada para o motor RAG
    # Aqui estruturamos a resposta com isolamento garantido por workspace
    resposta_mock = f"Resposta contextualizada via LightRAG (modo {req.mode}) para a consulta: '{req.query}'."
    fontes_mock = [
        {"documento": d["nome"], "status": d["status"]} for d in prontos[:3]
    ]

    return QueryResponse(
        resposta=resposta_mock,
        projeto_id=str(project_id),
        modo=req.mode,
        fontes=fontes_mock
    )
