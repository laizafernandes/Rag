import os
import json
import logging
from uuid import UUID
from datetime import datetime
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse

from backend.app.auth import get_current_user
from backend.app.database import get_supabase_admin
from backend.app.config import settings
from backend.app.schemas.deck import (
    PresentationType,
    DeckReviewStatus,
    DeckTemplateInfo,
    DeckGenerationRequest,
    DeckGenerationResponse,
    DeckStatusUpdateRequest,
    DeckVersionHistoryItem,
    PresentationDeck,
    SlideData,
)
from backend.app.services.orchestrator import PresentationOrchestrator
from backend.app.services.deck_renderer import PPTXDeckRenderer, TEMPLATE_FILENAMES
from backend.app.services.deck_repository import DeckRepository, DeckPersistenceError

logger = logging.getLogger("DecksRoute")

router = APIRouter(tags=["Apresentações Executivas"])

# Instâncias dos serviços
orchestrator = PresentationOrchestrator()
renderer = PPTXDeckRenderer()


def check_project_access(supabase, project_id: str, user_id: str):
    """
    Verifica se o usuário tem permissão para acessar o projeto:
    - Sócio ou Administrador da firma
    - Criador do projeto (owner)
    - Membro formal do projeto (projeto_membros)
    """
    # 1. Checar perfil executivo (admin ou sócio)
    perfil = supabase.table("perfis").select("papel").eq("id", user_id).execute()
    if perfil.data and perfil.data[0].get("papel") in ["admin", "socio"]:
        return

    # 2. Checar se é o criador do projeto
    proj = supabase.table("projetos").select("id, criado_por").eq("id", project_id).execute()
    if proj.data and proj.data[0].get("criado_por") == user_id:
        return

    # 3. Checar se é membro do projeto
    membro_query = supabase.table("projeto_membros").select("papel, funcao").eq("projeto_id", project_id)
    if hasattr(membro_query, "eq"):
        membro_query = membro_query.eq("usuario_id", user_id)
    membro = membro_query.execute()
    if membro.data:
        return

    # 4. Caso nenhuma condição seja satisfeita, bloqueia acesso
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Acesso não autorizado: você não possui permissão neste projeto."
    )


@router.get("/templates/decks", response_model=List[DeckTemplateInfo])
async def list_available_templates():
    """
    Lista os 4 modelos oficiais de apresentação executiva prioritários para a Katalisis,
    indicando se o arquivo de template .pptx oficial está presente ou em modo de contingência.
    """
    templates = [
        DeckTemplateInfo(
            type=PresentationType.PROPOSTA_COMERCIAL,
            name="Proposta Comercial",
            description="Apresentação para novos clientes com diagnóstico, escopo de trabalho, metodologia e cronograma.",
            available=renderer.has_official_template(PresentationType.PROPOSTA_COMERCIAL),
            template_filename=TEMPLATE_FILENAMES[PresentationType.PROPOSTA_COMERCIAL],
            expected_sections=["Capa", "Contexto & Desafio", "Escopo Proposto", "Metodologia", "Equipe & Próximos Passos"]
        ),
        DeckTemplateInfo(
            type=PresentationType.KICKOFF,
            name="Apresentação de Kickoff",
            description="Alinhamento inicial do projeto com governança, árvore de problemas, rituais e plano da Semana 1.",
            available=renderer.has_official_template(PresentationType.KICKOFF),
            template_filename=TEMPLATE_FILENAMES[PresentationType.KICKOFF],
            expected_sections=["Capa", "Objetivos & Metas", "Árvore de Hipóteses", "Governança Semanal", "Plano da Semana 1"]
        ),
        DeckTemplateInfo(
            type=PresentationType.FOLLOWUP_SEMANAL,
            name="Follow-up Semanal (Status Report)",
            description="Acompanhamento semanal de progresso, entregas da semana, evidências apuradas e riscos.",
            available=renderer.has_official_template(PresentationType.FOLLOWUP_SEMANAL),
            template_filename=TEMPLATE_FILENAMES[PresentationType.FOLLOWUP_SEMANAL],
            expected_sections=["Capa", "Progresso & Entregas", "Evidências Auditadas", "Riscos & Bloqueios", "Metas da Próxima Semana"]
        ),
        DeckTemplateInfo(
            type=PresentationType.ENTREGA_FINAL,
            name="Entrega Final (Relatório Executivo)",
            description="Apresentação final para o conselho/diretoria com conclusões executivas, hipóteses validadas e roadmap.",
            available=renderer.has_official_template(PresentationType.ENTREGA_FINAL),
            template_filename=TEMPLATE_FILENAMES[PresentationType.ENTREGA_FINAL],
            expected_sections=["Capa", "Conclusões Executivas", "Hipóteses Validadas", "Recomendações Estratégicas", "Roadmap de Transição"]
        ),
    ]
    return templates


@router.post("/projetos/{project_id}/decks/gerar", response_model=DeckGenerationResponse)
async def generate_deck(
    project_id: UUID,
    request: DeckGenerationRequest,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Orquestra e gera uma apresentação executiva completa em PowerPoint (.pptx).
    Recupera dados do projeto, consulta o acervo RAG, executa decisões estruturadas no JEV,
    permite evolução incremental a partir de versão anterior (base_deck_id) e compila o PPTX editável,
    salvando os metadados de forma durável no banco de dados.
    """
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    str_pid = str(project_id)

    # 1. Validação de autorização no projeto
    check_project_access(supabase, str_pid, user_id)

    # 2. Obter dados cadastrais do projeto
    proj_res = supabase.table("projetos").select("*").eq("id", str_pid).execute()
    if not proj_res.data:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.")
    project_data = proj_res.data[0]

    # 3. Obter documentos prontos do projeto
    docs_res = supabase.table("documentos").select("*").eq("projeto_id", str_pid).execute()
    documents = docs_res.data or []

    # 4. Localizar deck base da semana anterior, se especificado
    base_deck: Optional[PresentationDeck] = None
    if request.base_deck_id:
        base_deck = DeckRepository.get_deck(supabase, request.base_deck_id, str_pid)
        if not base_deck:
            # Checar se existe em outro projeto para retornar erro específico de isolamento
            other_check = supabase.table(DeckRepository.TABLE_NAME).select("projeto_id").eq("id", request.base_deck_id).execute()
            if other_check.data and str(other_check.data[0]["projeto_id"]) != str_pid:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Violação de isolamento: apresentação anterior informada pertence a outro projeto."
                )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Apresentação anterior especificada (base_deck_id) não foi encontrada neste projeto."
            )

    # 5. Calcular de forma segura o número da versão (evitando sobrescrita simultânea)
    try:
        next_version = DeckRepository.get_next_version(
            supabase,
            str_pid,
            request.presentation_type,
            request.base_deck_id
        )
    except DeckPersistenceError as dpe:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(dpe))

    # 6. Orquestrar conteúdo (RAG + JEV + LLM) com versionamento semanal
    deck: PresentationDeck = await orchestrator.generate_presentation(
        project_id=str_pid,
        project_data=project_data,
        request=request,
        project_documents=documents,
        base_deck=base_deck,
        created_by=user_id,
        version_number=next_version,
    )

    # 7. Renderizar PPTX editável
    try:
        file_path = renderer.render_deck(deck)
    except Exception as render_err:
        logger.error(f"Falha na renderização PPTX do deck '{deck.deck_id}': {render_err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Falha ao gerar o arquivo PowerPoint (.pptx): {str(render_err)}"
        )

    # 8. Persistir no banco de dados de forma durável (com rollback automático do arquivo se falhar)
    try:
        DeckRepository.save_deck(supabase, deck, file_path)
    except DeckPersistenceError as e:
        logger.error(f"Erro na persistência do deck '{deck.deck_id}': {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Falha ao persistir metadados da apresentação no banco: {str(e)}"
        )

    download_url = f"/projetos/{str_pid}/decks/{deck.deck_id}/download"

    return DeckGenerationResponse(
        deck_id=deck.deck_id,
        project_id=str_pid,
        presentation_type=deck.presentation_type,
        status="concluido",
        total_slides=len(deck.slides),
        download_url=download_url,
        is_official_template=deck.is_official_template,
        template_filename=deck.template_used,
        warnings=deck.warnings,
        slides_preview=deck.slides,
        version_number=deck.version_number,
        week_number=deck.week_number,
        previous_deck_id=deck.previous_deck_id,
        review_status=deck.review_status,
        change_summary=deck.change_summary,
        financial_model_summary=deck.financial_model_summary,
        narrative_plan_summary=deck.narrative_plan_summary,
    )


@router.get("/projetos/{project_id}/decks/{deck_id}", response_model=DeckGenerationResponse)
async def get_deck_detail(
    project_id: UUID,
    deck_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Retorna detalhes e prévia de slides de um deck gerado a partir do banco de dados."""
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    str_pid = str(project_id)
    check_project_access(supabase, str_pid, user_id)

    deck = DeckRepository.get_deck(supabase, deck_id, str_pid)
    if not deck:
        raise HTTPException(status_code=404, detail="Apresentação não encontrada neste projeto.")

    return DeckGenerationResponse(
        deck_id=deck.deck_id,
        project_id=str_pid,
        presentation_type=deck.presentation_type,
        status="concluido",
        total_slides=len(deck.slides),
        download_url=f"/projetos/{str_pid}/decks/{deck.deck_id}/download",
        is_official_template=deck.is_official_template,
        template_filename=deck.template_used,
        warnings=deck.warnings,
        slides_preview=deck.slides,
        version_number=deck.version_number,
        week_number=deck.week_number,
        previous_deck_id=deck.previous_deck_id,
        review_status=deck.review_status,
        change_summary=deck.change_summary,
        financial_model_summary=deck.financial_model_summary,
        narrative_plan_summary=deck.narrative_plan_summary,
    )


@router.patch("/projetos/{project_id}/decks/{deck_id}/status", response_model=DeckGenerationResponse)
async def update_deck_review_status(
    project_id: UUID,
    deck_id: str,
    dados: DeckStatusUpdateRequest,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Fluxo de governança e revisão humana persistido no banco:
    Atualiza o estado da apresentação ('rascunho' -> 'em_revisao' -> 'aprovado' -> 'arquivado')
    com registro auditável de autor e parecer técnico.
    """
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    str_pid = str(project_id)
    check_project_access(supabase, str_pid, user_id)

    deck = DeckRepository.update_review_status(
        supabase=supabase,
        deck_id=deck_id,
        project_id=str_pid,
        status=dados.status,
        notes=dados.notes,
        reviewed_by=user_id,
    )
    if not deck:
        raise HTTPException(status_code=404, detail="Apresentação não encontrada neste projeto.")

    return DeckGenerationResponse(
        deck_id=deck.deck_id,
        project_id=str_pid,
        presentation_type=deck.presentation_type,
        status="concluido",
        total_slides=len(deck.slides),
        download_url=f"/projetos/{str_pid}/decks/{deck.deck_id}/download",
        is_official_template=deck.is_official_template,
        template_filename=deck.template_used,
        warnings=deck.warnings,
        slides_preview=deck.slides,
        version_number=deck.version_number,
        week_number=deck.week_number,
        previous_deck_id=deck.previous_deck_id,
        review_status=deck.review_status,
        change_summary=deck.change_summary,
        financial_model_summary=deck.financial_model_summary,
        narrative_plan_summary=deck.narrative_plan_summary,
    )


@router.get("/projetos/{project_id}/decks/{deck_id}/historico", response_model=List[DeckVersionHistoryItem])
async def get_deck_version_history(
    project_id: UUID,
    deck_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Retorna a árvore cronológica de linhagem de versões (v1 -> v2 -> v3)
    a partir do banco de dados, imutável entre reinicializações do servidor.
    """
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    str_pid = str(project_id)
    check_project_access(supabase, str_pid, user_id)

    history = DeckRepository.get_version_history(supabase, deck_id, str_pid)
    if not history:
        raise HTTPException(status_code=404, detail="Apresentação não encontrada neste projeto.")

    return history


@router.get("/projetos/{project_id}/decks/{deck_id}/download")
async def download_deck(
    project_id: UUID,
    deck_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Download seguro do arquivo PowerPoint (.pptx) gerado.
    Valida permissões no banco, garante integridade do arquivo em disco e protege contra Path Traversal.
    """
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    str_pid = str(project_id)

    # 1. Validação de autorização no projeto
    check_project_access(supabase, str_pid, user_id)

    # 2. Localizar registro do deck no banco
    deck_raw = DeckRepository.get_deck_raw(supabase, deck_id, str_pid)
    if not deck_raw:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Registro da apresentação não encontrado no banco de dados para este projeto."
        )

    file_path = deck_raw.get("caminho_arquivo")
    download_filename = deck_raw.get("nome_arquivo_download") or f"Katalisis_Apresentacao_{deck_id[:8]}.pptx"

    if not file_path:
        file_path = os.path.join(settings.DECKS_OUTPUT_DIR, str_pid, f"{deck_id}.pptx")

    # 3. Proteção contra Path Traversal: garantir que o arquivo reside no diretório do projeto
    real_target = os.path.realpath(file_path)
    expected_base = os.path.realpath(os.path.join(settings.DECKS_OUTPUT_DIR, str_pid))

    if not real_target.startswith(expected_base):
        logger.warning(f"Tentativa de Path Traversal bloqueada: {real_target} fora de {expected_base}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Caminho de arquivo inválido ou tentativa de travessia não autorizada."
        )

    # 4. Tratamento observável e controlado de arquivo ausente
    if not os.path.exists(real_target):
        logger.error(f"Arquivo físico de apresentação ausente no disco: {real_target}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Arquivo da apresentação não encontrado no servidor de armazenamento."
        )

    return FileResponse(
        path=real_target,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        filename=download_filename
    )


@router.get("/projetos/{project_id}/decks", response_model=List[DeckGenerationResponse])
async def list_project_decks(
    project_id: UUID,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Lista todas as apresentações salvas no banco para o projeto especificado."""
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    str_pid = str(project_id)
    check_project_access(supabase, str_pid, user_id)

    decks = DeckRepository.list_project_decks(supabase, str_pid)
    results: List[DeckGenerationResponse] = []
    for deck in decks:
        results.append(DeckGenerationResponse(
            deck_id=deck.deck_id,
            project_id=str_pid,
            presentation_type=deck.presentation_type,
            status="concluido",
            total_slides=len(deck.slides),
            download_url=f"/projetos/{str_pid}/decks/{deck.deck_id}/download",
            is_official_template=deck.is_official_template,
            template_filename=deck.template_used,
            warnings=deck.warnings,
            slides_preview=deck.slides,
            version_number=deck.version_number,
            week_number=deck.week_number,
            previous_deck_id=deck.previous_deck_id,
            review_status=deck.review_status,
            change_summary=deck.change_summary,
            financial_model_summary=deck.financial_model_summary,
            narrative_plan_summary=deck.narrative_plan_summary,
        ))
    return results
