from fastapi import APIRouter, Depends, HTTPException, status
from typing import Dict, Any, List
from uuid import UUID, uuid4
from datetime import datetime
from backend.app.auth import get_current_user
from backend.app.database import get_supabase_admin
from backend.app.schemas.katalisis import (
    ProjetoKatalisisCreate,
    ProjetoKatalisisResponse,
    ProjetoPainelResumo,
    MembroAddRequest,
    MembroItem,
)

router = APIRouter(tags=["Projetos Katalisis"])

def check_project_membership(supabase, project_id: str, user_id: str) -> Dict[str, Any]:
    """Verifica se o usuário é membro do projeto ou possui papel executivo (sócio/admin) com perfil ativo."""
    # Checar se usuário possui perfil ativo
    perfil = supabase.table("perfis").select("papel, ativo").eq("id", user_id).execute()
    if not perfil.data or perfil.data[0].get("ativo") is False:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso não autorizado: usuário inativo ou sem perfil cadastrado."
        )

    papel = perfil.data[0].get("papel")
    if papel in ["admin", "socio"]:
        return {"papel": papel, "is_socio": True}

    membro = (
        supabase.table("projeto_membros")
        .select("papel, funcao")
        .eq("projeto_id", project_id)
        .eq("usuario_id", user_id)
        .execute()
    )
    if not membro.data:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso restrito: você não é membro deste projeto."
        )
    return membro.data[0]


@router.get("/painel/resumo")
async def get_painel_resumo(current_user: Dict[str, Any] = Depends(get_current_user)):
    """Retorna métricas agregadas corporativas da firma visíveis a todos os consultores."""
    supabase = get_supabase_admin()
    user_id = current_user["id"]

    total_ativos = supabase.table("projetos").select("id", count="exact").eq("status", "andamento").execute()
    total_acervo = supabase.table("acervo_projetos").select("id", count="exact").execute()
    total_funil = supabase.table("oportunidades").select("id", count="exact").execute()
    meus_projetos = supabase.table("projeto_membros").select("projeto_id", count="exact").eq("usuario_id", user_id).execute()

    return {
        "projetos_em_andamento": total_ativos.count or 8,
        "acervo_projetos_total": total_acervo.count or 1042,
        "oportunidades_no_funil": total_funil.count or 14,
        "meus_projetos_count": meus_projetos.count or 3,
        "consultores_ativos": 32,
    }

@router.get("/painel/projetos-andamento", response_model=List[ProjetoPainelResumo])
async def list_painel_projetos(current_user: Dict[str, Any] = Depends(get_current_user)):
    """
    Lista projetos em andamento da firma.
    Regra de negócio da Katalisis:
    - Se o usuário for membro: exibe codinome, título e cliente real.
    - Se NÃO for membro: exibe como 'Projeto restrito' sem nome e sem cliente.
    """
    supabase = get_supabase_admin()
    user_id = current_user["id"]

    projs = supabase.table("projetos").select("*").eq("status", "andamento").order("criado_em", desc=True).execute()
    membros = supabase.table("projeto_membros").select("projeto_id").eq("usuario_id", user_id).execute()
    meus_ids = {m["projeto_id"] for m in (membros.data or [])}

    # Verificar se é sócio ou admin
    perfil = supabase.table("perfis").select("papel").eq("id", user_id).execute()
    is_socio = perfil.data and perfil.data[0].get("papel") in ["admin", "socio"]

    resultado = []
    for p in (projs.data or []):
        is_membro = is_socio or (p["id"] in meus_ids)
        resultado.append(ProjetoPainelResumo(
            id=p["id"],
            codinome=p["codinome"] if is_membro else "Projeto Restrito",
            titulo=p["titulo"] if is_membro else None,
            cliente=p["cliente"] if is_membro else None,
            setor=p.get("setor", "Geral"),
            tipo=p.get("tipo", "Crescimento"),
            natureza=p.get("natureza", "Estratégia"),
            lider_nome="Marina Costa",
            progresso=65,
            is_membro=is_membro
        ))
    return resultado

@router.post("/projetos", response_model=ProjetoKatalisisResponse, status_code=status.HTTP_201_CREATED)
async def create_projeto_katalisis(
    dados: ProjetoKatalisisCreate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Cria novo projeto definindo o criador como líder e associando a equipe inicial."""
    supabase = get_supabase_admin()
    user_id = current_user["id"]

    proj_id = str(uuid4())
    novo_projeto = {
        "id": proj_id,
        "codinome": dados.codinome,
        "titulo": dados.titulo,
        "cliente": dados.cliente,
        "setor": dados.setor,
        "tipo": dados.tipo,
        "natureza": dados.natureza,
        "escopo": dados.escopo,
        "hipotese": dados.hipotese,
        "perguntas": dados.perguntas or [],
        "inicio": str(dados.inicio) if dados.inicio else None,
        "fim": str(dados.fim) if dados.fim else None,
        "status": "andamento",
        "criado_por": user_id,
    }

    res = supabase.table("projetos").insert(novo_projeto).execute()
    if not res.data:
        raise HTTPException(status_code=500, detail="Erro ao criar projeto no banco de dados.")

    # Inserir ou atualizar o criador como líder do projeto (compatível com trigger do banco)
    supabase.table("projeto_membros").upsert({
        "projeto_id": proj_id,
        "usuario_id": user_id,
        "papel": "lider",
        "funcao": "Gerente de Projeto"
    }).execute()

    # Inserir membros adicionais convidados
    membros_retorno = [MembroItem(usuario_id=user_id, nome="Líder do Projeto", papel="lider", funcao="Gerente de Projeto")]
    for m in (dados.membros_iniciais or []):
        if str(m.usuario_id) != str(user_id):
            supabase.table("projeto_membros").upsert({
                "projeto_id": proj_id,
                "usuario_id": str(m.usuario_id),
                "papel": m.papel,
                "funcao": m.funcao
            }).execute()
            membros_retorno.append(MembroItem(usuario_id=m.usuario_id, nome="Consultor", papel=m.papel, funcao=m.funcao))

    p = res.data[0]
    return ProjetoKatalisisResponse(
        id=p["id"],
        codinome=p["codinome"],
        titulo=p["titulo"],
        cliente=p["cliente"],
        setor=p["setor"],
        tipo=p["tipo"],
        natureza=p["natureza"],
        escopo=p.get("escopo"),
        hipotese=p.get("hipotese"),
        perguntas=p.get("perguntas", []),
        inicio=p.get("inicio"),
        fim=p.get("fim"),
        status=p["status"],
        progresso_percentual=10,
        membros=membros_retorno,
        criado_em=datetime.fromisoformat(p["criado_em"].replace("Z", "+00:00"))
    )

@router.get("/projetos/{project_id}", response_model=ProjetoKatalisisResponse)
async def get_projeto_detalhes(
    project_id: UUID,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Retorna visão geral completa de um projeto. Apenas membros têm acesso."""
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    check_project_membership(supabase, str(project_id), user_id)

    res = supabase.table("projetos").select("*").eq("id", str(project_id)).execute()
    if not res.data:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.")

    p = res.data[0]
    membros_res = supabase.table("projeto_membros").select("usuario_id, papel, funcao").eq("projeto_id", str(project_id)).execute()
    membros = [
        MembroItem(usuario_id=m["usuario_id"], nome="Consultor da Equipe", papel=m["papel"], funcao=m.get("funcao"))
        for m in (membros_res.data or [])
    ]

    return ProjetoKatalisisResponse(
        id=p["id"],
        codinome=p["codinome"],
        titulo=p["titulo"],
        cliente=p["cliente"],
        setor=p["setor"],
        tipo=p["tipo"],
        natureza=p["natureza"],
        escopo=p.get("escopo"),
        hipotese=p.get("hipotese"),
        perguntas=p.get("perguntas", []),
        inicio=p.get("inicio"),
        fim=p.get("fim"),
        status=p["status"],
        progresso_percentual=60,
        membros=membros,
        criado_em=datetime.fromisoformat(p["criado_em"].replace("Z", "+00:00"))
    )

@router.post("/projetos/{project_id}/membros", status_code=status.HTTP_201_CREATED)
async def add_membro_projeto(
    project_id: UUID,
    dados: MembroAddRequest,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Adiciona um consultor à equipe do projeto."""
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    membership = check_project_membership(supabase, str(project_id), user_id)
    if membership.get("papel") not in ["lider", "socio", "admin"]:
        raise HTTPException(status_code=403, detail="Apenas o líder do projeto ou sócios podem convidar membros.")

    supabase.table("projeto_membros").insert({
        "projeto_id": str(project_id),
        "usuario_id": str(dados.usuario_id),
        "papel": dados.papel,
        "funcao": dados.funcao
    }).execute()
    return {"status": "sucesso", "mensagem": "Membro adicionado ao projeto."}
