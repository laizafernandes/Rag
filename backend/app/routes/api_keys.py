import secrets
import hashlib
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from typing import Dict, Any
from uuid import UUID
from backend.app.auth import get_current_user, verify_project_membership
from backend.app.database import get_supabase_admin
from backend.app.schemas.api_key import ApiKeyCreate, ApiKeyResponse, ApiKeyCreatedResponse, ApiKeyListResponse

router = APIRouter(prefix="/projects/{project_id}/api-keys", tags=["Chaves de API (MCP)"])

def verify_api_key_management_permission(supabase, project_id: str, user_id: str):
    """
    Restringe a gestão de API keys (criar, listar, revogar) estritamente a:
      - Sócios e Administradores da firma (perfis.papel in ('socio', 'admin'));
      - Líder do projeto (projeto_membros.papel in ('lider', 'socio') ou projetos.responsavel_id = user_id).
    Membros comuns (consultores/analistas) não possuem permissão para gerar chaves de integração.
    Retorna 404 (sem vazar metadados) caso não atenda aos critérios.
    """
    proj = verify_project_membership(supabase, project_id, user_id)

    # 1. Checa se o usuário é sócio ou admin em perfis
    perfil = supabase.table("perfis").select("papel").eq("id", user_id).execute()
    if perfil.data and perfil.data[0].get("papel") in ("socio", "admin"):
        return proj

    # 2. Checa se é o responsável direto pelo projeto
    if proj.get("responsavel_id") == user_id:
        return proj

    # 3. Checa se possui papel de 'lider' ou 'socio' em projeto_membros
    membro = supabase.table("projeto_membros").select("papel").eq("projeto_id", project_id).eq("usuario_id", user_id).execute()
    if membro.data and membro.data[0].get("papel") in ("lider", "socio"):
        return proj

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Projeto não encontrado ou acesso não autorizado"
    )

@router.post("", response_model=ApiKeyCreatedResponse, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    project_id: UUID,
    body: ApiKeyCreate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Gera uma nova chave de API para o projeto (usada pelo servidor FastMCP / Claude Desktop).
    A chave secreta é retornada apenas uma única vez na criação.
    """
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    verify_api_key_management_permission(supabase, str(project_id), user_id)

    # Gerar token seguro com prefixo identificador
    raw_key = f"onto_live_{secrets.token_urlsafe(32)}"
    key_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
    masked_prefix = f"onto_live_...{raw_key[-4:]}"

    now = datetime.now(timezone.utc)
    expires = now + timedelta(days=90)
    payload = {
        "projeto_id": str(project_id),
        "nome": body.nome,
        "hash_da_chave": key_hash,
        "prefixo": masked_prefix,
        "criado_por": user_id,
        "criada_em": now.isoformat(),
        "expira_em": expires.isoformat(),
        "revogada_em": None
    }

    res = supabase.table("api_keys").insert(payload).execute()
    if not res.data:
        raise HTTPException(status_code=500, detail="Erro ao salvar chave de API no banco de dados")

    created = res.data[0]
    return ApiKeyCreatedResponse(
        id=created["id"],
        projeto_id=created["projeto_id"],
        nome=created["nome"],
        prefixo=created.get("prefixo", masked_prefix),
        criada_em=created["criada_em"],
        revogada_em=created.get("revogada_em"),
        chave_secreta=raw_key
    )

@router.get("", response_model=ApiKeyListResponse)
async def list_api_keys(
    project_id: UUID,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Lista todas as chaves de API vinculadas a este projeto."""
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    verify_api_key_management_permission(supabase, str(project_id), user_id)

    res = supabase.table("api_keys").select("*").eq("projeto_id", str(project_id)).order("criada_em", desc=True).execute()
    keys = res.data or []
    return ApiKeyListResponse(chaves=keys, total=len(keys))

@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_api_key(
    project_id: UUID,
    key_id: UUID,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Revoga uma chave de API, desabilitando o acesso imediato via MCP."""
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    verify_api_key_management_permission(supabase, str(project_id), user_id)

    # Revogar chave marcando timestamp
    now_iso = datetime.now(timezone.utc).isoformat()
    res = supabase.table("api_keys").update({"revogada_em": now_iso}).eq("id", str(key_id)).eq("projeto_id", str(project_id)).execute()

    if not res.data:
        raise HTTPException(status_code=404, detail="Chave de API não encontrada para revogação")

    return None
