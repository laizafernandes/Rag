from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Dict, Any, List, Optional
from uuid import UUID, uuid4
from datetime import datetime
from backend.app.auth import get_current_user
from backend.app.database import get_supabase_admin
from backend.app.schemas.katalisis import (
    OportunidadeCreate,
    OportunidadeUpdate,
    OportunidadeResponse,
)

router = APIRouter(prefix="/oportunidades", tags=["Funil de Propostas"])

@router.get("", response_model=List[OportunidadeResponse])
async def list_oportunidades(current_user: Dict[str, Any] = Depends(get_current_user)):
    """Lista todas as oportunidades comerciais ativas no Funil Kanban."""
    supabase = get_supabase_admin()
    res = supabase.table("oportunidades").select("*").order("etapa_desde", desc=True).execute()
    items = res.data or []

    # Se estiver vazio no banco inicial, fornecer dados representativos para o protótipo
    if not items:
        return [
            OportunidadeResponse(
                id=uuid4(),
                cliente="Grupo Votorantim",
                titulo="Estratégia de Descarbonização e Novos Negócios",
                setor="Energia & Indústria",
                tipo="Crescimento",
                natureza="Entrada em novo mercado",
                descricao="Estudo outside-in para estruturação de tese de investimento em hidrogênio verde.",
                valor_estimado=450000.0,
                etapa="elaboracao",
                etapa_desde=datetime.now(),
                criado_em=datetime.now()
            ),
            OportunidadeResponse(
                id=uuid4(),
                cliente="Raízen",
                titulo="Otimização de Logística e Distribuição",
                setor="Agronegócio & Combustíveis",
                tipo="Produtividade",
                natureza="Diagnóstico operacional",
                descricao="Mapeamento de gargalos em terminais e revisão de malha de transporte multimodal.",
                valor_estimado=320000.0,
                etapa="enviada",
                etapa_desde=datetime.now(),
                criado_em=datetime.now()
            ),
            OportunidadeResponse(
                id=uuid4(),
                cliente="Hospital Albert Einstein",
                titulo="Dimensionamento de Mercado para Telessaúde B2B",
                setor="Saúde",
                tipo="Crescimento",
                natureza="Tamanho de mercado",
                descricao="Pesquisa primária com operadoras e dimensionamento de receita potencial.",
                valor_estimado=280000.0,
                etapa="negociacao",
                etapa_desde=datetime.now(),
                criado_em=datetime.now()
            )
        ]

    return [
        OportunidadeResponse(
            id=i["id"],
            cliente=i["cliente"],
            titulo=i["titulo"],
            setor=i["setor"],
            tipo=i["tipo"],
            natureza=i.get("natureza"),
            descricao=i.get("descricao"),
            valor_estimado=i.get("valor_estimado"),
            enviar_ate=i.get("enviar_ate"),
            etapa=i["etapa"],
            projeto_id=i.get("projeto_id"),
            etapa_desde=datetime.fromisoformat(i["etapa_desde"].replace("Z", "+00:00")),
            criado_em=datetime.fromisoformat(i["criado_em"].replace("Z", "+00:00"))
        )
        for i in items
    ]

@router.post("", response_model=OportunidadeResponse, status_code=status.HTTP_201_CREATED)
async def create_oportunidade(
    dados: OportunidadeCreate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Cria uma nova oportunidade no Funil Kanban."""
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    nova = {
        "id": str(uuid4()),
        "cliente": dados.cliente,
        "titulo": dados.titulo,
        "setor": dados.setor,
        "tipo": dados.tipo,
        "natureza": dados.natureza,
        "descricao": dados.descricao,
        "valor_estimado": dados.valor_estimado,
        "enviar_ate": str(dados.enviar_ate) if dados.enviar_ate else None,
        "etapa": "oportunidade",
        "responsavel": user_id,
        "referencias": [str(r) for r in (dados.referencias or [])],
    }

    res = supabase.table("oportunidades").insert(nova).execute()
    if not res.data:
        raise HTTPException(status_code=500, detail="Erro ao registrar oportunidade comercial.")

    i = res.data[0]
    return OportunidadeResponse(
        id=i["id"],
        cliente=i["cliente"],
        titulo=i["titulo"],
        setor=i["setor"],
        tipo=i["tipo"],
        natureza=i.get("natureza"),
        descricao=i.get("descricao"),
        valor_estimado=i.get("valor_estimado"),
        enviar_ate=i.get("enviar_ate"),
        etapa=i["etapa"],
        etapa_desde=datetime.fromisoformat(i["etapa_desde"].replace("Z", "+00:00")),
        criado_em=datetime.fromisoformat(i["criado_em"].replace("Z", "+00:00"))
    )

@router.patch("/{oportunidade_id}", response_model=OportunidadeResponse)
async def update_oportunidade(
    oportunidade_id: UUID,
    dados: OportunidadeUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Atualiza etapa no Kanban ou dados da oportunidade comercial."""
    supabase = get_supabase_admin()
    payload: Dict[str, Any] = {}
    if dados.etapa:
        payload["etapa"] = dados.etapa
        payload["etapa_desde"] = datetime.now().isoformat()
    if dados.titulo:
        payload["titulo"] = dados.titulo
    if dados.descricao:
        payload["descricao"] = dados.descricao
    if dados.valor_estimado is not None:
        payload["valor_estimado"] = dados.valor_estimado
    if dados.referencias is not None:
        payload["referencias"] = [str(r) for r in dados.referencias]

    res = supabase.table("oportunidades").update(payload).eq("id", str(oportunidade_id)).execute()
    if not res.data:
        raise HTTPException(status_code=404, detail="Oportunidade comercial não encontrada.")

    i = res.data[0]
    return OportunidadeResponse(
        id=i["id"],
        cliente=i["cliente"],
        titulo=i["titulo"],
        setor=i["setor"],
        tipo=i["tipo"],
        natureza=i.get("natureza"),
        descricao=i.get("descricao"),
        valor_estimado=i.get("valor_estimado"),
        enviar_ate=i.get("enviar_ate"),
        etapa=i["etapa"],
        projeto_id=i.get("projeto_id"),
        etapa_desde=datetime.fromisoformat(i["etapa_desde"].replace("Z", "+00:00")),
        criado_em=datetime.fromisoformat(i["criado_em"].replace("Z", "+00:00"))
    )

@router.post("/{oportunidade_id}/criar-projeto")
async def converter_oportunidade_em_projeto(
    oportunidade_id: UUID,
    codinome: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Converte oportunidade ganha em projeto ativo com 1 clique:
    Herda cliente, título, setor, escopo e vincula o ID do projeto no card.
    """
    supabase = get_supabase_admin()
    user_id = current_user["id"]

    op_res = supabase.table("oportunidades").select("*").eq("id", str(oportunidade_id)).execute()
    if not op_res.data:
        raise HTTPException(status_code=404, detail="Oportunidade comercial não encontrada.")

    op = op_res.data[0]
    proj_id = str(uuid4())

    # Criar projeto
    novo_projeto = {
        "id": proj_id,
        "codinome": codinome or f"Projeto {op.get('cliente', 'Novo')}",
        "titulo": op["titulo"],
        "cliente": op["cliente"],
        "setor": op["setor"],
        "tipo": op["tipo"],
        "natureza": op.get("natureza") or "Estratégia",
        "escopo": op.get("descricao"),
        "status": "andamento",
        "oportunidade_id": str(oportunidade_id),
        "criado_por": user_id,
    }
    supabase.table("projetos").insert(novo_projeto).execute()

    # Inserir criador como líder
    supabase.table("projeto_membros").insert({
        "projeto_id": proj_id,
        "usuario_id": user_id,
        "papel": "lider",
        "funcao": "Líder de Projeto"
    }).execute()

    # Atualizar oportunidade para ganha e registrar projeto_id
    supabase.table("oportunidades").update({
        "etapa": "ganha",
        "projeto_id": proj_id
    }).eq("id", str(oportunidade_id)).execute()

    return {
        "status": "sucesso",
        "mensagem": f"Oportunidade convertida no '{codinome}' com sucesso!",
        "projeto_id": proj_id
    }
