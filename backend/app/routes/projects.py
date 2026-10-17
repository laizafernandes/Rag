from fastapi import APIRouter, Depends, HTTPException, status
from typing import Dict, Any
from uuid import UUID
from datetime import datetime
from backend.app.auth import get_current_user
from backend.app.database import get_supabase_admin
from backend.app.schemas.project import ProjectCreate, ProjectResponse, ProjectListResponse

router = APIRouter(prefix="/projects", tags=["Projetos"])

def _format_project_response(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "nome": row.get("nome") or row.get("titulo") or row.get("codinome") or "Projeto Estratégico",
        "descricao": row.get("descricao") or row.get("escopo") or row.get("hipotese"),
        "criado_por": row.get("criado_por"),
        "criado_em": row.get("criado_em") or datetime.utcnow(),
    }

@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    project_in: ProjectCreate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Cria um novo projeto para o usuário autenticado associando o criador como líder."""
    supabase = get_supabase_admin()
    user_id = current_user["id"]

    data = {
        "nome": project_in.nome,
        "titulo": project_in.nome,
        "codinome": project_in.nome,
        "descricao": project_in.descricao,
        "escopo": project_in.descricao,
        "cliente": "Cliente sob NDA",
        "setor": "Geral",
        "tipo": "Crescimento",
        "natureza": "Diagnóstico Estratégico",
        "status": "andamento",
        "criado_por": user_id
    }

    res = supabase.table("projetos").insert(data).execute()
    if not res.data:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Falha ao criar o projeto"
        )
    created_proj = res.data[0]
    # O vínculo do criador como líder em projeto_membros é realizado atomicamente pelo trigger de banco
    return _format_project_response(created_proj)

@router.get("", response_model=ProjectListResponse)
async def list_projects(
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Lista todos os projetos pertencentes ao usuário autenticado."""
    supabase = get_supabase_admin()
    user_id = current_user["id"]

    res = supabase.table("projetos").select("*").eq("criado_por", user_id).order("criado_em", desc=True).execute()
    projetos = res.data or []
    formatted = [_format_project_response(p) for p in projetos]
    return ProjectListResponse(projetos=formatted, total=len(formatted))

from backend.app.auth import get_current_user, verify_project_membership

@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: UUID,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Retorna detalhes de um projeto específico.
    Blindado contra IDOR/BOLA: valida formalmente associação à equipe ou cargo executivo.
    """
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    proj = verify_project_membership(supabase, str(project_id), user_id)

    res = supabase.table("projetos").select("*").eq("id", str(project_id)).execute()
    if not res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Projeto não encontrado ou você não tem acesso"
        )
    return _format_project_response(res.data[0])

@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: UUID,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Deleta um projeto e todos os seus recursos registrando na trilha de auditoria."""
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    verify_project_membership(supabase, str(project_id), user_id)

    # Verificar se é o criador ou sócio/admin
    perfil = supabase.table("perfis").select("papel").eq("id", user_id).execute()
    is_admin = perfil.data and perfil.data[0].get("papel") in ["admin", "socio"]

    query = supabase.table("projetos").delete().eq("id", str(project_id))
    if not is_admin:
        query = query.eq("criado_por", user_id)
    res = query.execute()

    if not res.data:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas o criador do projeto ou sócios da firma podem excluir o projeto."
        )

    # Trilha de Auditoria
    try:
        supabase.table("auditoria").insert({
            "usuario_id": user_id,
            "acao": "exclusao_projeto",
            "alvo": f"projeto_{str(project_id)}",
            "detalhes": {"projeto_id": str(project_id)}
        }).execute()
    except Exception:
        pass

    return None
