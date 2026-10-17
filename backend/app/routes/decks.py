import os
import io
import json
import hashlib
import logging
from uuid import UUID
from datetime import datetime
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse, Response
from pptx import Presentation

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


def _deck_to_response(deck: PresentationDeck, project_id: str) -> DeckGenerationResponse:
    """Converte PresentationDeck para DeckGenerationResponse com todos os metadados de governança e cloud storage."""
    return DeckGenerationResponse(
        deck_id=deck.deck_id,
        project_id=project_id,
        presentation_type=deck.presentation_type,
        status="concluido",
        total_slides=len(deck.slides),
        download_url=f"/projetos/{project_id}/decks/{deck.deck_id}/download",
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
        caminho_storage=deck.caminho_storage,
        tamanho_bytes=deck.tamanho_bytes,
        hash_sha256=deck.hash_sha256,
    )


def check_project_access(supabase, project_id: str, user_id: str):
    """
    Verifica se o usuário tem permissão para acessar o projeto:
    - Usuário com perfil ativo no sistema (ativo = true)
    - Sócio ou Administrador da firma
    - Criador do projeto (owner)
    - Membro formal do projeto (projeto_membros)
    """
    # 0. Checar se o usuário possui perfil ativo
    perfil = supabase.table("perfis").select("papel, ativo").eq("id", user_id).execute()
    if not perfil.data or perfil.data[0].get("ativo") is False:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso não autorizado: usuário inativo ou sem perfil cadastrado."
        )
    papel = perfil.data[0].get("papel")

    # 1. Checar perfil executivo (admin ou sócio)
    if papel in ["admin", "socio"]:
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

    # 8. Ler bytes e validar integridade do PPTX com python-pptx antes de salvar
    try:
        with open(file_path, "rb") as f:
            pptx_bytes = f.read()

        # Validação estrita: arquivo precisa abrir e conter slides
        prs = Presentation(io.BytesIO(pptx_bytes))
        if len(prs.slides) == 0:
            raise ValueError("O arquivo PPTX gerado está vazio (0 slides).")

        tamanho_bytes = len(pptx_bytes)
        hash_sha256 = hashlib.sha256(pptx_bytes).hexdigest()
    except Exception as integrity_err:
        logger.error(f"Falha de integridade no PPTX gerado '{deck.deck_id}': {integrity_err}")
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception:
                pass
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Falha na validação de integridade do arquivo PPTX: {str(integrity_err)}"
        )

    # 9. Upload determinístico para o bucket privado Supabase Storage
    storage_path = f"{str_pid}/{deck.deck_id}.pptx"
    bucket_name = settings.DECKS_STORAGE_BUCKET_NAME
    try:
        supabase.storage.from_(bucket_name).upload(
            path=storage_path,
            file=pptx_bytes,
            file_options={
                "content-type": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                "upsert": "true"
            }
        )
    except Exception as upload_err:
        logger.error(f"Falha no upload para o Storage '{bucket_name}' do deck '{deck.deck_id}': {upload_err}")
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception:
                pass
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Falha ao persistir apresentação no Supabase Storage: {str(upload_err)}"
        )

    # 10. Validação explícita de persistência do objeto no Storage antes de concluir
    try:
        files = supabase.storage.from_(bucket_name).list(path=str_pid)
        file_names = [f.get("name") for f in files] if files else []
        if f"{deck.deck_id}.pptx" not in file_names:
            raise Exception("Objeto não encontrado na listagem do Storage após confirmação de upload.")
    except Exception as verify_err:
        logger.error(f"Falha ao verificar persistência no Storage '{storage_path}': {verify_err}")
        try:
            supabase.storage.from_(bucket_name).remove([storage_path])
        except Exception:
            pass
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception:
                pass
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Falha ao validar persistência do objeto no Storage: {str(verify_err)}"
        )

    # 11. Atualizar atributos de storage e integridade no modelo
    deck.caminho_storage = storage_path
    deck.tamanho_bytes = tamanho_bytes
    deck.hash_sha256 = hash_sha256

    # 12. Persistir no banco de dados de forma durável (com rollback automático do storage em falha)
    try:
        DeckRepository.save_deck(
            supabase=supabase,
            deck=deck,
            file_path=file_path,
            storage_path=storage_path,
            tamanho_bytes=tamanho_bytes,
            hash_sha256=hash_sha256
        )
    except DeckPersistenceError as e:
        logger.error(f"Erro na persistência do deck '{deck.deck_id}': {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Falha ao persistir metadados da apresentação no banco: {str(e)}"
        )

    # 13. Registrar trilha de auditoria para criação de apresentação executiva
    try:
        supabase.table("auditoria").insert({
            "usuario_id": user_id,
            "acao": "geracao_apresentacao",
            "alvo": f"deck_{deck.deck_id}",
            "detalhes": {
                "projeto_id": str_pid,
                "deck_id": deck.deck_id,
                "tipo": request.presentation_type.value,
                "versao": next_version,
                "base_deck_id": request.base_deck_id
            }
        }).execute()
    except Exception:
        pass

    return _deck_to_response(deck, str_pid)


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

    return _deck_to_response(deck, str_pid)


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

    # Trilha de auditoria da governança de decks
    try:
        supabase.table("auditoria").insert({
            "usuario_id": user_id,
            "acao": "revisao_apresentacao",
            "alvo": f"deck_{deck_id}",
            "detalhes": {
                "projeto_id": str_pid,
                "deck_id": deck_id,
                "novo_status": dados.status.value if hasattr(dados.status, "value") else str(dados.status),
                "parecer": dados.notes
            }
        }).execute()
    except Exception:
        pass

    return _deck_to_response(deck, str_pid)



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
    Prioriza o download a partir do Supabase Storage privado com validação estrita de integridade
    (SHA-256 e python-pptx). Oferece fallback transparente para decks legados gravados em disco local.
    Protege contra Path Traversal e vazamento de apresentações entre projetos.
    """
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    str_pid = str(project_id)

    # 1. Validação estrita de autorização no projeto
    check_project_access(supabase, str_pid, user_id)

    # 2. Localizar registro do deck no banco
    deck_raw = DeckRepository.get_deck_raw(supabase, deck_id, str_pid)
    if not deck_raw:
        # Checar se existe em outro projeto para evitar vazamento ou responder com 403 seguro
        other_check = supabase.table(DeckRepository.TABLE_NAME).select("projeto_id").eq("id", deck_id).execute()
        if other_check.data and str(other_check.data[0]["projeto_id"]) != str_pid:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Acesso não autorizado: apresentação pertence a outro projeto."
            )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Apresentação não encontrada no banco de dados para este projeto."
        )

    download_filename = deck_raw.get("nome_arquivo_download") or f"Katalisis_Apresentacao_{deck_id[:8]}.pptx"
    storage_path = deck_raw.get("caminho_storage")
    file_bytes: Optional[bytes] = None

    # 3. Tentar obter do Supabase Storage privado
    if storage_path:
        bucket_name = settings.DECKS_STORAGE_BUCKET_NAME
        try:
            download_res = supabase.storage.from_(bucket_name).download(storage_path)
            if isinstance(download_res, bytes):
                file_bytes = download_res
            elif hasattr(download_res, "read"):
                file_bytes = download_res.read()
            elif isinstance(download_res, (bytearray, memoryview)):
                file_bytes = bytes(download_res)
        except Exception as st_down_err:
            logger.warning(f"Falha ao baixar '{storage_path}' do bucket '{bucket_name}': {st_down_err}")
            file_bytes = None

    # 4. Fallback para disco local (para compatibilidade com apresentações legadas)
    if not file_bytes:
        file_path = deck_raw.get("caminho_arquivo")
        if not file_path:
            file_path = os.path.join(settings.DECKS_OUTPUT_DIR, str_pid, f"{deck_id}.pptx")

        real_target = os.path.realpath(file_path)
        expected_base = os.path.realpath(os.path.join(settings.DECKS_OUTPUT_DIR, str_pid))

        if not real_target.startswith(expected_base):
            logger.warning(f"Tentativa de Path Traversal bloqueada: {real_target} fora de {expected_base}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Caminho de arquivo inválido ou tentativa de travessia não autorizada."
            )

        if os.path.exists(real_target):
            try:
                with open(real_target, "rb") as f:
                    file_bytes = f.read()
            except Exception as read_err:
                logger.error(f"Erro ao ler arquivo local '{real_target}': {read_err}")
                file_bytes = None

    # 5. Se o arquivo não foi encontrado nem no Storage nem no disco local
    if not file_bytes:
        logger.error(f"Arquivo físico de apresentação ausente no Storage e no disco local: {deck_id}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Arquivo da apresentação não encontrado no servidor de armazenamento."
        )

    # 6. Validação de integridade do PPTX (python-pptx e checksum SHA-256)
    try:
        prs = Presentation(io.BytesIO(file_bytes))
        if len(prs.slides) == 0:
            raise ValueError("O arquivo baixado não contém slides válidos.")
    except Exception as pptx_err:
        logger.error(f"Arquivo corrompido detectado ao preparar download do deck '{deck_id}': {pptx_err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Arquivo da apresentação corrompido no armazenamento: {str(pptx_err)}"
        )

    calculated_hash = hashlib.sha256(file_bytes).hexdigest()
    expected_hash = deck_raw.get("hash_sha256")
    if expected_hash and calculated_hash != expected_hash:
        logger.error(f"Incompatibilidade de hash SHA-256 no deck '{deck_id}': esperado={expected_hash}, obtido={calculated_hash}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Falha na verificação de integridade: o hash SHA-256 do arquivo difere do registrado."
        )

    return Response(
        content=file_bytes,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        headers={
            "Content-Disposition": f'attachment; filename="{download_filename}"',
            "Content-Length": str(len(file_bytes)),
            "X-Deck-SHA256": calculated_hash,
        }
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
    return [_deck_to_response(deck, str_pid) for deck in decks]


@router.delete("/projetos/{project_id}/decks/{deck_id}")
async def delete_deck(
    project_id: UUID,
    deck_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Exclui de forma atômica e segura a apresentação do banco e do Supabase Storage.
    Garante isolamento hermético entre projetos.
    """
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    str_pid = str(project_id)
    check_project_access(supabase, str_pid, user_id)

    # Verificar existência, projeto e status de aprovação
    target_check = supabase.table(DeckRepository.TABLE_NAME).select("projeto_id, status_revisao, versao, titulo_projeto").eq("id", deck_id).execute()
    if not target_check.data:
        raise HTTPException(status_code=404, detail="Apresentação não encontrada para exclusão neste projeto.")

    target_deck = target_check.data[0]
    if str(target_deck["projeto_id"]) != str_pid:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso não autorizado: apresentação pertence a outro projeto."
        )

    # Regra de Governança: Apresentações aprovadas são bloqueadas contra exclusão por consultores comuns
    if target_deck.get("status_revisao") == "aprovado":
        perfil = supabase.table("perfis").select("papel").eq("id", user_id).execute()
        if not (perfil.data and perfil.data[0].get("papel") in ["admin", "socio"]):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Apresentações com status 'aprovado' possuem bloqueio de governança e só podem ser excluídas por sócios ou administradores."
            )

    deleted = DeckRepository.delete_deck(supabase, deck_id, str_pid)
    if not deleted:
        raise HTTPException(status_code=404, detail="Apresentação não encontrada para exclusão neste projeto.")

    # Trilha de auditoria
    try:
        supabase.table("auditoria").insert({
            "usuario_id": user_id,
            "acao": "exclusao_apresentacao",
            "alvo": f"deck_{deck_id}",
            "detalhes": {
                "projeto_id": str_pid,
                "deck_id": deck_id,
                "status_revisao": target_deck.get("status_revisao"),
                "versao": target_deck.get("versao"),
                "titulo": target_deck.get("titulo_projeto")
            }
        }).execute()
    except Exception:
        pass

    return {
        "message": "Apresentação e objeto no Storage excluídos com sucesso.",
        "deck_id": deck_id,
        "project_id": str_pid
    }


@router.post("/projetos/{project_id}/decks/{deck_id}/migrar-storage", response_model=DeckGenerationResponse)
async def migrate_legacy_deck_to_storage(
    project_id: UUID,
    deck_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Migra um deck legado que possui apenas arquivo local para o bucket privado Supabase Storage,
    sem apagar o arquivo local existente e registrando hash_sha256 e tamanho_bytes.
    """
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    str_pid = str(project_id)
    check_project_access(supabase, str_pid, user_id)

    deck_raw = DeckRepository.get_deck_raw(supabase, deck_id, str_pid)
    if not deck_raw:
        raise HTTPException(status_code=404, detail="Apresentação não encontrada neste projeto.")

    if deck_raw.get("caminho_storage"):
        deck = DeckRepository.get_deck(supabase, deck_id, str_pid)
        return _deck_to_response(deck, str_pid)

    file_path = deck_raw.get("caminho_arquivo")
    if not file_path or not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Arquivo local legado não encontrado para migração.")

    with open(file_path, "rb") as f:
        pptx_bytes = f.read()

    # Validar integridade
    Presentation(io.BytesIO(pptx_bytes))
    tamanho_bytes = len(pptx_bytes)
    hash_sha256 = hashlib.sha256(pptx_bytes).hexdigest()
    storage_path = f"{str_pid}/{deck_id}.pptx"
    bucket_name = settings.DECKS_STORAGE_BUCKET_NAME

    supabase.storage.from_(bucket_name).upload(
        path=storage_path,
        file=pptx_bytes,
        file_options={
            "content-type": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            "upsert": "true"
        }
    )

    supabase.table(DeckRepository.TABLE_NAME).update({
        "caminho_storage": storage_path,
        "tamanho_bytes": tamanho_bytes,
        "hash_sha256": hash_sha256
    }).eq("id", deck_id).eq("projeto_id", str_pid).execute()

    updated_deck = DeckRepository.get_deck(supabase, deck_id, str_pid)
    return _deck_to_response(updated_deck, str_pid)
