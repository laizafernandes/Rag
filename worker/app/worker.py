"""
Worker autônomo de ingestão e processamento de documentos.
Consome da fila Supabase, extrai chunks estruturados contextualizados,
persiste na tabela 'trechos' com idempotência e indexa no LightRAG.
"""
import time
import tempfile
import os
import logging
import asyncio
from typing import List, Optional
from supabase import create_client, Client
from worker.app.config import worker_settings
from worker.app.doc_parser import DoclingParser
from worker.app.chunker import StructuredChunker, DocumentChunk
from worker.app.rag_engine import LightRAGEngine

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("IngestionWorker")

class IngestionWorker:
    def __init__(self, supabase_client: Optional[Client] = None):
        if supabase_client is not None:
            self.supabase = supabase_client
        else:
            try:
                self.supabase: Client = create_client(
                    worker_settings.SUPABASE_URL,
                    worker_settings.SUPABASE_SERVICE_ROLE_KEY
                )
            except Exception as e:
                logger.warning(f"Não foi possível conectar ao Supabase ({e}). Usando mock/cliente nulo.")
                self.supabase = None
        self.parser = DoclingParser()
        self.chunker = StructuredChunker()
        self.rag_engine = LightRAGEngine()
        self.running = False

    async def persist_chunks(self, project_id: str, doc_id: str, chunks: List[DocumentChunk]):
        """
        Persiste chunks na tabela 'trechos' de forma idempotente.
        Remove chunks prévios do documento antes de inserir a nova versão.
        """
        if not chunks:
            return

        # 1. Idempotência: Excluir chunks antigos deste documento para evitar duplicações
        try:
            self.supabase.table("trechos").delete().eq("documento_id", doc_id).execute()
        except Exception as e:
            logger.warning(f"Aviso ao limpar chunks antigos do documento {doc_id}: {e}")

        # 2. Gerar embeddings em lote caso OpenAI esteja configurada
        embeddings: List[Optional[List[float]]] = [None] * len(chunks)
        api_key = getattr(worker_settings, "OPENAI_API_KEY", None)
        if api_key and not api_key.startswith("placeholder") and api_key.startswith("sk-"):
            try:
                import httpx
                texts = [c.conteudo[:8000] if c.conteudo and c.conteudo.strip() else "trecho" for c in chunks]
                headers = {"Authorization": f"Bearer {api_key}"}
                async with httpx.AsyncClient(timeout=30.0) as client:
                    for i in range(0, len(texts), 50):
                        batch = texts[i:i + 50]
                        resp = await client.post(
                            "https://api.openai.com/v1/embeddings",
                            headers=headers,
                            json={"model": worker_settings.EMBEDDING_MODEL, "input": batch}
                        )
                        if resp.status_code == 200:
                            data = resp.json().get("data", [])
                            for item in data:
                                idx = item["index"]
                                embeddings[i + idx] = item["embedding"]
                        else:
                            logger.warning(f"Aviso ao gerar embeddings via OpenAI ({resp.status_code}): {resp.text[:120]}")
            except Exception as e:
                logger.warning(f"Falha ao gerar embeddings: {e}")

        # 3. Preparar registros para inserção em lote
        rows = []
        for idx, c in enumerate(chunks):
            row_dict = {
                "zona": "projeto",
                "projeto_id": project_id,
                "documento_id": doc_id,
                "local": c.local,
                "conteudo": c.conteudo,
                "chunk_index": c.chunk_index,
                "tipo_conteudo": c.tipo_conteudo,
                "documento_versao": c.documento_versao,
                "metadados": c.metadados
            }
            if idx < len(embeddings) and embeddings[idx] is not None:
                row_dict["embedding"] = embeddings[idx]
            rows.append(row_dict)

        # Inserção em lotes de 50
        batch_size = 50
        for i in range(0, len(rows), batch_size):
            batch = rows[i:i + batch_size]
            res = self.supabase.table("trechos").insert(batch).execute()
            if hasattr(res, "data") and res.data is None and hasattr(res, "error") and res.error:
                raise RuntimeError(f"Falha ao persistir lote de trechos no banco: {res.error}")

        logger.info(f"Persistidos {len(rows)} chunks na tabela 'trechos' para o documento {doc_id}.")

    async def process_document(self, doc: dict):
        doc_id = doc["id"]
        project_id = doc["projeto_id"]
        doc_name = doc["nome"]
        storage_path = doc["caminho_storage"]

        logger.info(f"==> Iniciando processamento do documento: '{doc_name}' (ID: {doc_id}, Projeto: {project_id})")

        # 1. Atualizar status para 'processando'
        self.supabase.table("documentos").update({
            "status": "processando",
            "erro": None
        }).eq("id", doc_id).execute()

        temp_file_path = None
        try:
            # 2. Baixar arquivo do Supabase Storage
            logger.info(f"Baixando arquivo do storage: '{storage_path}'")
            file_bytes = self.supabase.storage.from_(worker_settings.STORAGE_BUCKET_NAME).download(storage_path)

            ext = os.path.splitext(doc_name)[1]
            with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
                tmp.write(file_bytes)
                temp_file_path = tmp.name

            # 3. Extrair conteúdo completo para o grafo
            markdown_content = self.parser.parse_document(temp_file_path)
            if not markdown_content or len(markdown_content.strip()) == 0:
                raise ValueError("Nenhum texto pôde ser extraído do documento.")

            # 4. Extrair chunks estruturados e contextualizados
            chunks = self.chunker.chunk_document(
                file_path=temp_file_path,
                doc_id=doc_id,
                project_id=project_id,
                doc_name=doc_name
            )

            if not chunks:
                raise ValueError("Nenhum chunk estruturado pôde ser gerado para o documento.")

            # 5. Persistir chunks na tabela 'trechos' (garante idempotência e sincronização de busca)
            await self.persist_chunks(project_id, doc_id, chunks)

            # 6. Indexar no LightRAG (sem poluição de prompt ontológico no texto)
            await self.rag_engine.index_document(project_id, markdown_content, doc_id=doc_id, doc_name=doc_name)

            # 7. Atualizar status para 'pronto'
            self.supabase.table("documentos").update({
                "status": "pronto",
                "erro": None,
                "metadados": {
                    "extracted_chars": len(markdown_content),
                    "total_chunks": len(chunks),
                    "parser": "docling_structured_chunker"
                }
            }).eq("id", doc_id).execute()

            logger.info(f"==> Documento '{doc_name}' processado, particionado em {len(chunks)} chunks e indexado com SUCESSO!")

        except Exception as e:
            logger.error(f"Erro ao processar documento '{doc_name}': {str(e)}", exc_info=True)
            # Incrementa tentativas e marca como erro
            tentativas_atuais = doc.get("tentativas", 0) or 0
            self.supabase.table("documentos").update({
                "status": "erro",
                "erro": str(e),
                "tentativas": tentativas_atuais + 1
            }).eq("id", doc_id).execute()

        finally:
            if temp_file_path and os.path.exists(temp_file_path):
                try:
                    os.remove(temp_file_path)
                except Exception:
                    pass

    async def run_once(self):
        """Busca itens na fila e processa."""
        try:
            res = self.supabase.table("documentos").select("*").eq("status", "na_fila").order("criado_em").limit(worker_settings.WORKER_BATCH_SIZE).execute()
            docs = res.data or []
            if docs:
                logger.info(f"Encontrados {len(docs)} documento(s) na fila para processamento.")
                for doc in docs:
                    await self.process_document(doc)
            return len(docs)
        except Exception as e:
            logger.warning(f"Aviso durante leitura da fila: {e}")
            return 0

    async def start(self):
        self.running = True
        logger.info(f"Worker de Ingestão iniciado. Polling a cada {worker_settings.WORKER_POLL_INTERVAL_SECONDS} segundos...")
        while self.running:
            await self.run_once()
            await asyncio.sleep(worker_settings.WORKER_POLL_INTERVAL_SECONDS)

    def stop(self):
        self.running = False
        logger.info("Worker de Ingestão encerrado.")

if __name__ == "__main__":
    worker = IngestionWorker()
    try:
        asyncio.run(worker.start())
    except KeyboardInterrupt:
        worker.stop()
