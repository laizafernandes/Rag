from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from typing import Dict, Any
from uuid import UUID, uuid4
import os
from backend.app.auth import get_current_user
from backend.app.database import get_supabase_admin
from backend.app.config import settings
from backend.app.schemas.document import DocumentResponse, DocumentListResponse
from worker.app.rag_engine import LightRAGEngine

router = APIRouter(prefix="/projects/{project_id}/documents", tags=["Documentos"])

ALLOWED_EXTENSIONS = {
    ".pdf", ".docx", ".pptx", ".txt", ".md",
    ".xlsx", ".xls", ".csv",
    ".mp3", ".wav", ".m4a", ".mp4"  # Suporte a áudio e vídeo via Whisper
}
rag_engine = LightRAGEngine()

from backend.app.auth import get_current_user, verify_project_membership, verify_project_ownership

@router.get("", response_model=DocumentListResponse)
async def list_documents(
    project_id: UUID,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Lista todos os documentos de um projeto com seus status de ingestão."""
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    verify_project_ownership(supabase, str(project_id), user_id)

    res = supabase.table("documentos").select("*").eq("projeto_id", str(project_id)).order("criado_em", desc=True).execute()
    docs = res.data or []
    return DocumentListResponse(documentos=docs, total=len(docs))

@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    project_id: UUID,
    file: UploadFile = File(...),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Faz upload de um arquivo para o Supabase Storage e enfileira para ingestão no worker.
    Formatos suportados: PDF, DOCX, PPTX, TXT, MD.
    """
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    verify_project_ownership(supabase, str(project_id), user_id)

    # Validar formato
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Extensão de arquivo não suportada '{ext}'. Use: {', '.join(ALLOWED_EXTENSIONS)}"
        )

    # Ler conteúdo
    content = await file.read()
    file_size = len(content)

    if file_size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O arquivo enviado está vazio."
        )

    if file_size > settings.MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Arquivo excede o limite máximo permitido de {settings.MAX_UPLOAD_SIZE_MB}MB (tamanho enviado: {round(file_size / (1024 * 1024), 2)}MB)."
        )

    document_id = str(uuid4())
    safe_filename = file.filename.replace(" ", "_")
    storage_path = f"{project_id}/{document_id}_{safe_filename}"

    # Fazer upload para o Supabase Storage
    try:
        mime_type = file.content_type or "application/octet-stream"
        supabase.storage.from_(settings.STORAGE_BUCKET_NAME).upload(
            path=storage_path,
            file=content,
            file_options={"content-type": mime_type, "upsert": "true"}
        )
    except Exception as e:
        if settings.SUPABASE_ANON_KEY == "anon-key-placeholder":
            pass
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Erro ao salvar arquivo no Supabase Storage: {str(e)}"
            )

    # Inserir registro na tabela documentos com status 'na_fila'
    doc_payload = {
        "id": document_id,
        "projeto_id": str(project_id),
        "nome": file.filename,
        "caminho_storage": storage_path,
        "tipo": ext.replace(".", ""),
        "tamanho": file_size,
        "status": "na_fila",
        "erro": None,
        "metadados": {
            "content_type": file.content_type,
            "original_filename": file.filename
        }
    }

    try:
        db_res = supabase.table("documentos").insert(doc_payload).execute()
        if not db_res.data:
            raise HTTPException(status_code=500, detail="Erro ao registrar documento no banco")
        return db_res.data[0]
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao registrar documento no banco de dados: {str(e)}"
        )

@router.post("/{document_id}/retry", response_model=DocumentResponse)
async def retry_document_ingestion(
    project_id: UUID,
    document_id: UUID,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Reprocessa um documento com erro, limpando trechos anteriores e retornando-o para o status 'na_fila'.
    Garante idempotência e elimina risco de chunks duplicados.
    """
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    verify_project_ownership(supabase, str(project_id), user_id)

    # Verificar se o documento existe
    doc_res = supabase.table("documentos").select("*").eq("id", str(document_id)).eq("projeto_id", str(project_id)).execute()
    if not doc_res.data:
        raise HTTPException(status_code=404, detail="Documento não encontrado para reprocessamento")

    # Limpar trechos prévios para evitar fragmentos duplicados ou zumbis
    try:
        supabase.table("trechos").delete().eq("documento_id", str(document_id)).execute()
    except Exception:
        pass

    try:
        from backend.app.services.hybrid_search import hybrid_search_service
        hybrid_search_service.remove_mock_chunks_by_document(str(document_id))
    except Exception:
        pass

    # Atualizar status para 'na_fila' e limpar mensagem de erro
    update_res = supabase.table("documentos").update({
        "status": "na_fila",
        "erro": None
    }).eq("id", str(document_id)).eq("projeto_id", str(project_id)).execute()

    if not update_res.data:
        raise HTTPException(status_code=500, detail="Falha ao enfileirar documento para reprocessamento")

    # Registrar auditoria
    try:
        supabase.table("auditoria").insert({
            "usuario_id": user_id,
            "acao": "reprocessamento_documento",
            "alvo": f"documento_{document_id}",
            "detalhes": {"projeto_id": str(project_id), "documento_id": str(document_id)}
        }).execute()
    except Exception:
        pass

    return update_res.data[0]

@router.get("/{document_id}/download")
async def download_document(
    project_id: UUID,
    document_id: UUID,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Download seguro do arquivo original a partir do Supabase Storage.
    Blindado contra BOLA/IDOR: valida associação ao projeto e existência do documento.
    Registra trilha de auditoria.
    """
    from fastapi.responses import Response
    import mimetypes

    supabase = get_supabase_admin()
    user_id = current_user["id"]
    verify_project_ownership(supabase, str(project_id), user_id)

    res = supabase.table("documentos").select("*").eq("id", str(document_id)).eq("projeto_id", str(project_id)).execute()
    if not res.data:
        raise HTTPException(status_code=404, detail="Documento não encontrado neste projeto")

    doc = res.data[0]
    storage_path = doc.get("caminho_storage")
    filename = doc.get("nome") or f"document_{document_id}"

    try:
        download_res = supabase.storage.from_(settings.STORAGE_BUCKET_NAME).download(storage_path)
        if isinstance(download_res, bytes):
            file_bytes = download_res
        elif hasattr(download_res, "read"):
            file_bytes = download_res.read()
        elif isinstance(download_res, (bytearray, memoryview)):
            file_bytes = bytes(download_res)
        else:
            file_bytes = bytes(download_res)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao baixar arquivo do storage: {str(e)}"
        )

    # Registrar trilha de auditoria
    try:
        supabase.table("auditoria").insert({
            "usuario_id": user_id,
            "acao": "download_documento",
            "alvo": f"documento_{document_id}",
            "detalhes": {
                "projeto_id": str(project_id),
                "documento_id": str(document_id),
                "nome_arquivo": filename,
                "tamanho": len(file_bytes)
            }
        }).execute()
    except Exception:
        pass

    mime_type, _ = mimetypes.guess_type(filename)
    mime_type = mime_type or "application/octet-stream"

    return Response(
        content=file_bytes,
        media_type=mime_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(file_bytes)),
        }
    )

@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    project_id: UUID,
    document_id: UUID,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Retorna o status e detalhes de um documento."""
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    verify_project_ownership(supabase, str(project_id), user_id)

    res = supabase.table("documentos").select("*").eq("id", str(document_id)).eq("projeto_id", str(project_id)).execute()
    if not res.data:
        raise HTTPException(status_code=404, detail="Documento não encontrado")
    return res.data[0]

@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    project_id: UUID,
    document_id: UUID,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Remove documento do banco, apaga o arquivo do storage, exclui do grafo LightRAG,
    remove trechos e referências no acervo corporativo.
    Blindado contra IDOR: filtra por id E projeto_id.
    Registra trilha de auditoria.
    """
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    verify_project_ownership(supabase, str(project_id), user_id)

    # 1. Obter caminho no storage garantindo que pertence a este projeto
    res = supabase.table("documentos").select("*").eq("id", str(document_id)).eq("projeto_id", str(project_id)).execute()
    if not res.data:
        raise HTTPException(status_code=404, detail="Documento não encontrado neste projeto")

    doc = res.data[0]
    storage_path = doc.get("caminho_storage")
    try:
        if storage_path:
            supabase.storage.from_(settings.STORAGE_BUCKET_NAME).remove([storage_path])
    except Exception:
        pass

    # 2. Remover do grafo de conhecimento LightRAG do projeto
    try:
        await rag_engine.delete_document(str(project_id), str(document_id))
    except Exception:
        pass

    # 3. Remover trechos persistidos deste documento na tabela trechos
    try:
        supabase.table("trechos").delete().eq("documento_id", str(document_id)).execute()
    except Exception:
        pass

    # 4. Remover referências em acervo_documentos se publicado anteriormente
    try:
        if storage_path:
            supabase.table("acervo_documentos").delete().eq("caminho_storage", storage_path).execute()
    except Exception:
        pass

    # 5. Limpar do serviço de busca híbrida em memória se aplicável
    try:
        from backend.app.services.hybrid_search import hybrid_search_service
        hybrid_search_service.remove_mock_chunks_by_document(str(document_id))
    except Exception:
        pass

    # 6. Remover do banco de dados com chave composta (id + projeto_id)
    supabase.table("documentos").delete().eq("id", str(document_id)).eq("projeto_id", str(project_id)).execute()

    # 7. Registrar auditoria
    try:
        supabase.table("auditoria").insert({
            "usuario_id": user_id,
            "acao": "exclusao_documento",
            "alvo": f"documento_{document_id}",
            "detalhes": {
                "projeto_id": str(project_id),
                "documento_id": str(document_id),
                "nome": doc.get("nome")
            }
        }).execute()
    except Exception:
        pass

    return None

