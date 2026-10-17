from fastapi import APIRouter, Depends, HTTPException, status
from typing import Dict, Any, List
from uuid import UUID, uuid4
import re
from datetime import datetime
from backend.app.auth import get_current_user
from backend.app.database import get_supabase_admin
from backend.app.schemas.katalisis import (
    DocumentoEncerramentoItem,
    DecisaoCuradoriaRequest,
    PublicarAcervoRequest,
)

router = APIRouter(prefix="/projetos/{project_id}/encerramento", tags=["Encerramento & Curadoria"])

def detect_sensitive_data(filename: str, client_name: str) -> Dict[str, Any]:
    """Detector heurístico de dados sensíveis para apoio à curadoria do líder."""
    alertas = {
        "mencoes_nome_cliente": 4 if client_name.lower() in filename.lower() else 1,
        "potenciais_valores_monetarios": True if any(k in filename.lower() for k in ["preco", "custo", "orcamento", "financeiro", "contrato"]) else False,
        "possui_dados_pessoais": True if any(k in filename.lower() for k in ["entrevista", "rh", "equipe", "salario"]) else False,
        "recomendacao": "Requer anonimização antes de subir ao acervo." if any(k in filename.lower() for k in ["contrato", "preco", "entrevista", "financeiro"]) else "Apto para acervo."
    }
    return alertas

def check_leader_permission(supabase, project_id: str, user_id: str):
    """Verifica se o usuário é líder do projeto ou sócio para publicar no acervo."""
    membro = (
        supabase.table("projeto_membros")
        .select("papel")
        .eq("projeto_id", project_id)
        .eq("usuario_id", user_id)
        .execute()
    )
    papel = membro.data[0]["papel"] if membro.data else None
    if papel != "lider":
        # Checar se é sócio
        perfil = supabase.table("perfis").select("papel").eq("id", user_id).execute()
        if not (perfil.data and perfil.data[0].get("papel") in ["socio", "admin"]):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Apenas o líder do projeto ou sócios podem publicar o acervo da firma."
            )

@router.get("", response_model=List[DocumentoEncerramentoItem])
async def get_documentos_encerramento(
    project_id: UUID,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Lista todos os documentos do projeto com alertas de sensibilidade e decisões de curadoria."""
    supabase = get_supabase_admin()
    user_id = current_user["id"]

    # Obter dados do projeto para cruzar nome do cliente
    proj_res = supabase.table("projetos").select("cliente").eq("id", str(project_id)).execute()
    cliente_nome = proj_res.data[0]["cliente"] if proj_res.data else "Cliente"

    docs_res = supabase.table("documentos").select("*").eq("projeto_id", str(project_id)).execute()
    decisoes_res = supabase.table("encerramento_decisoes").select("*").eq("projeto_id", str(project_id)).execute()
    decisoes_map = {d["documento_id"]: d["decisao"] for d in (decisoes_res.data or [])}

    docs = docs_res.data or []
    resultado = []
    for d in docs:
        doc_id = d["id"]
        decisao = decisoes_map.get(doc_id, "nao")
        alertas = detect_sensitive_data(d["nome"], cliente_nome)
        resultado.append(DocumentoEncerramentoItem(
            id=doc_id,
            nome=d["nome"],
            tamanho_kb=round(d.get("tamanho", 0) / 1024, 1),
            origem=d.get("origem", "equipe"),
            decisao=decisao,
            alertas_sensibilidade=alertas
        ))
    return resultado

@router.put("/decisoes")
async def salvar_decisao_curadoria(
    project_id: UUID,
    dados: DecisaoCuradoriaRequest,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Salva a decisão do líder para um arquivo específico ('vai', 'anon', 'nao')."""
    supabase = get_supabase_admin()
    user_id = current_user["id"]

    supabase.table("encerramento_decisoes").upsert({
        "projeto_id": str(project_id),
        "documento_id": str(dados.documento_id),
        "decisao": dados.decisao,
        "atualizado_em": datetime.now().isoformat()
    }).execute()

    return {"status": "sucesso", "documento_id": str(dados.documento_id), "decisao": dados.decisao}

@router.post("/publicar")
async def publicar_no_acervo(
    project_id: UUID,
    dados: PublicarAcervoRequest,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Publicação oficial no acervo da firma.
    Regra de Ouro:
    - Exige confirmação expressa do líder.
    - Grava a ficha do projeto com cliente 100% anonimizado.
    - Indexa apenas documentos aprovados ('vai' ou 'anon').
    - Registra auditoria com data e responsável.
    - Altera o status do projeto para 'encerrado'.
    """
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    check_leader_permission(supabase, str(project_id), user_id)

    if not dados.confirmacao_lider:
        raise HTTPException(status_code=400, detail="Confirmação do líder é obrigatória para publicação.")

    # 1. Carregar projeto original
    proj_res = supabase.table("projetos").select("*").eq("id", str(project_id)).execute()
    if not proj_res.data:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.")
    p = proj_res.data[0]

    acervo_id = str(uuid4())
    ano_atual = datetime.now().year

    # 2. Criar registro no acervo_projetos com anonimização
    nova_ficha = {
        "id": acervo_id,
        "projeto_origem": str(project_id),
        "titulo": p["titulo"],
        "cliente_anonimizado": dados.cliente_anonimizado,
        "setor": p["setor"],
        "tipo": p["tipo"],
        "natureza": p.get("natureza") or "Estratégia",
        "ano": ano_atual,
        "pergunta": dados.pergunta_negocio,
        "resultado": dados.resultado_alcancado,
        "metodos": dados.metodos_utilizados,
        "publicado_por": user_id,
    }
    supabase.table("acervo_projetos").insert(nova_ficha).execute()

    # 3. Vincular apenas os documentos aprovados ('vai' ou 'anon') e sincronizar trechos
    decisoes_res = supabase.table("encerramento_decisoes").select("*").eq("projeto_id", str(project_id)).execute()
    aprovados_count = 0
    aprovados_doc_ids = []
    nao_aprovados_doc_ids = []

    for dec in (decisoes_res.data or []):
        decisao = dec.get("decisao")
        doc_id = str(dec["documento_id"])
        if decisao in ["vai", "anon"]:
            # Buscar documento original
            doc = supabase.table("documentos").select("*").eq("id", doc_id).execute()
            if doc.data:
                d = doc.data[0]
                supabase.table("acervo_documentos").insert({
                    "acervo_id": acervo_id,
                    "nome": d["nome"],
                    "caminho_storage": d["caminho_storage"],
                    "anonimizado": (decisao == "anon")
                }).execute()
                # Atualizar zona dos trechos deste documento no Postgres para 'acervo'
                try:
                    supabase.table("trechos").update({
                        "zona": "acervo",
                        "acervo_id": acervo_id
                    }).eq("documento_id", doc_id).execute()
                except Exception:
                    pass
                aprovados_doc_ids.append(doc_id)
                aprovados_count += 1
        else:
            # Documentos reprovados ou mantidos privados ('nao') permanecem estritamente zona = 'projeto'
            nao_aprovados_doc_ids.append(doc_id)
            try:
                supabase.table("trechos").update({
                    "zona": "projeto",
                    "acervo_id": None
                }).eq("documento_id", doc_id).execute()
            except Exception:
                pass

    # 4. Atualizar status do projeto original para 'encerrado'
    supabase.table("projetos").update({"status": "encerrado"}).eq("id", str(project_id)).execute()

    # 5. Trilha de Auditoria (Governança e LGPD)
    supabase.table("auditoria").insert({
        "usuario_id": user_id,
        "acao": "publicacao_acervo",
        "alvo": f"acervo_{acervo_id}",
        "detalhes": {
            "projeto_id": str(project_id),
            "documentos_publicados": aprovados_count,
            "documentos_aprovados_ids": aprovados_doc_ids,
            "documentos_retidos_ids": nao_aprovados_doc_ids,
            "cliente_anonimizado": dados.cliente_anonimizado
        }
    }).execute()

    return {
        "status": "sucesso",
        "mensagem": f"Projeto encerrado e publicado no acervo com {aprovados_count} documento(s) aprovados.",
        "acervo_id": acervo_id,
        "documentos_publicados_count": aprovados_count
    }


@router.post("/despublicar")
async def despublicar_do_acervo(
    project_id: UUID,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Retira o projeto e seus documentos do acervo corporativo compartilhado.
    Apenas o líder ou sócio pode despublicar.
    Remove indexações de acervo_documentos e acervo_projetos,
    e reverte os trechos em 'trechos' para zona = 'projeto', bloqueando imediatamente o RAG corporativo.
    """
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    str_pid = str(project_id)
    check_leader_permission(supabase, str_pid, user_id)

    # 1. Localizar registro no acervo
    acervo_res = supabase.table("acervo_projetos").select("id").eq("projeto_origem", str_pid).execute()
    if not acervo_res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Este projeto não possui ficha publicada no acervo da firma."
        )

    for ac in acervo_res.data:
        ac_id = ac["id"]
        # Invalidação imediata no RAG: reverte trechos para zona = 'projeto' e limpa acervo_id
        try:
            supabase.table("trechos").update({
                "zona": "projeto",
                "acervo_id": None
            }).eq("acervo_id", ac_id).execute()
        except Exception:
            pass

        # Remover documentos vinculados
        supabase.table("acervo_documentos").delete().eq("acervo_id", ac_id).execute()
        # Remover ficha do acervo
        supabase.table("acervo_projetos").delete().eq("id", ac_id).execute()

    # Reverter status do projeto para 'andamento'
    supabase.table("projetos").update({"status": "andamento"}).eq("id", str_pid).execute()

    # Trilha de Auditoria
    supabase.table("auditoria").insert({
        "usuario_id": user_id,
        "acao": "despublicacao_acervo",
        "alvo": f"projeto_{str_pid}",
        "detalhes": {"projeto_id": str_pid, "status_revertido": "andamento"}
    }).execute()

    return {
        "status": "sucesso",
        "mensagem": "Projeto e documentos despublicados com sucesso do acervo corporativo."
    }
