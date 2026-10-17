from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Dict, Any
from backend.app.database import get_supabase_client

security = HTTPBearer(auto_error=False)

async def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(security)) -> Dict[str, Any]:
    """
    Valida o token JWT emitido pelo Supabase Auth.
    Retorna o payload do usuário autenticado. Sem backdoors ou atalhos em produção.
    """
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de autenticação não fornecido",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    try:
        supabase = get_supabase_client()
        user_response = supabase.auth.get_user(token)
        if not user_response or not user_response.user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token de autenticação inválido ou expirado",
                headers={"WWW-Authenticate": "Bearer"},
            )
        user = user_response.user
        return {
            "id": str(user.id),
            "email": user.email,
            "role": user.role,
            "user_metadata": user.user_metadata or {},
            "token": token
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Falha na validação de credenciais",
            headers={"WWW-Authenticate": "Bearer"},
        )


def verify_project_membership(supabase_client, project_id: str, user_id: str) -> Dict[str, Any]:
    """
    Valida existência do projeto e autorização estrita do usuário.
    Regra 100% alinhada à função is_member do RLS no Postgres:
      - O usuário deve possuir perfil ativo (public.perfis.ativo = true); E
      - (O usuário deve ser membro do projeto em public.projeto_membros; OU
         O usuário deve possuir papel 'socio' ou 'admin' em public.perfis).
    (Sem atalho para criado_por; o criador é inserido como líder pelo trigger).

    Retorna 404 tanto para projeto inexistente quanto para usuário sem autorização ou inativo,
    evitando enumeração e vazamento de metadados sobre quais projetos existem.
    """
    # 1. Verifica existência do projeto
    proj_res = supabase_client.table("projetos").select("id, criado_por, responsavel_id").eq("id", project_id).execute()
    if not proj_res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Projeto não encontrado ou acesso não autorizado"
        )
    proj = proj_res.data[0]

    # 2. Checa status do perfil (ativo = true é pré-requisito obrigatório)
    perfil_res = supabase_client.table("perfis").select("papel, ativo").eq("id", user_id).execute()
    if not perfil_res.data or perfil_res.data[0].get("ativo") is False:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Projeto não encontrado ou acesso não autorizado"
        )
    papel = perfil_res.data[0].get("papel")

    # 3. Ramo sócio / admin ativo
    if papel in ("socio", "admin"):
        return proj

    # 4. Ramo membro ativo da equipe em projeto_membros
    membro_res = supabase_client.table("projeto_membros").select("usuario_id, papel").eq("projeto_id", project_id).eq("usuario_id", user_id).execute()
    if membro_res.data:
        return proj

    # 5. Sem autorização: 404 idêntico
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Projeto não encontrado ou acesso não autorizado"
    )

verify_project_ownership = verify_project_membership


def require_admin_or_socio(current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    """
    Autorização estrita para endpoints administrativos (Auditoria, Alertas, Reconciliação).
    Permite apenas usuários ativos com papel 'socio' ou 'admin'.
    Bloqueia consultores e líderes comuns com 403 Forbidden.
    Bloqueia usuários inativos com 403 Forbidden.
    """
    from backend.app import database
    supabase = database.get_supabase_admin()
    user_id = current_user.get("id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciais de usuário ausentes ou inválidas."
        )
    perfil_res = supabase.table("perfis").select("id, nome, cargo, papel, ativo").eq("id", user_id).execute()
    if not perfil_res.data:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Perfil de usuário não encontrado ou acesso administrativo não autorizado."
        )
    perfil = perfil_res.data[0]
    if perfil.get("ativo") is False:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Conta de usuário inativa. Acesso administrativo bloqueado."
        )
    if perfil.get("papel") not in ("socio", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso restrito a administradores e sócios da firma."
        )
    current_user["papel"] = perfil.get("papel")
    current_user["perfil"] = perfil
    return current_user
