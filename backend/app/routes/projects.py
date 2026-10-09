from fastapi import APIRouter, Depends, HTTPException, status
from typing import Dict, Any
from uuid import UUID
from backend.app.auth import get_current_user
from backend.app.database import get_supabase_admin
from backend.app.schemas.project import ProjectCreate, ProjectResponse, ProjectListResponse

router = APIRouter(prefix="/projects", tags=["Projetos"])

@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    project_in: ProjectCreate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Cria um novo projeto para o usuário autenticado."""
    supabase = get_supabase_admin()
    user_id = current_user["id"]

    data = {
        "nome": project_in.nome,
        "descricao": project_in.descricao,
        "criado_por": user_id
    }

    res = supabase.table("projetos").insert(data).execute()
    if not res.data:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Falha ao criar o projeto"
        )
    return res.data[0]

@router.get("", response_model=ProjectListResponse)
async def list_projects(
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Lista todos os projetos pertencentes ao usuário autenticado."""
    supabase = get_supabase_admin()
    user_id = current_user["id"]

    res = supabase.table("projetos").select("*").eq("criado_por", user_id).order("criado_em", desc=True).execute()
    projetos = res.data or []
    return ProjectListResponse(projetos=projetos, total=len(projetos))

@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: UUID,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Retorna detalhes de um projeto específico."""
    supabase = get_supabase_admin()
    user_id = current_user["id"]

    res = supabase.table("projetos").select("*").eq("id", str(project_id)).eq("criado_por", user_id).execute()
    if not res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Projeto não encontrado ou você não tem acesso"
        )
    return res.data[0]

@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: UUID,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Deleta um projeto e todos os seus recursos."""
    supabase = get_supabase_admin()
    user_id = current_user["id"]

    res = supabase.table("projetos").delete().eq("id", str(project_id)).eq("criado_por", user_id).execute()
    if not res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Projeto não encontrado para exclusão"
        )
    return None
