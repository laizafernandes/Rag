"""
Worker autônomo de ingestão de documentos.
Consome da fila Supabase, processa com Docling e indexa no LightRAG.
"""
import time
import tempfile
import os
import logging
import asyncio
from supabase import create_client, Client
from worker.app.config import worker_settings
from worker.app.doc_parser import DoclingParser
from worker.app.rag_engine import LightRAGEngine

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("IngestionWorker")

class IngestionWorker:
    def __init__(self):
        self.supabase: Client = create_client(
            worker_settings.SUPABASE_URL,
            worker_settings.SUPABASE_SERVICE_ROLE_KEY
        )
        self.parser = DoclingParser()
        self.rag_engine = LightRAGEngine()
        self.running = False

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

            # 3. Extrair texto e estrutura com Docling
            logger.info(f"Extraindo conteúdo estruturado com Docling ({ext})...")
            markdown_content = self.parser.parse_document(temp_file_path)

            if not markdown_content or len(markdown_content.strip()) == 0:
                raise ValueError("Nenhum texto pôde ser extraído do documento.")

            logger.info(f"Conteúdo extraído com sucesso ({len(markdown_content)} caracteres). Indexando no LightRAG...")

            # 4. Indexar no LightRAG (modo isolado por workspace do projeto)
            await self.rag_engine.index_document(project_id, markdown_content, doc_id=doc_id, doc_name=doc_name)

            # 5. Atualizar status para 'pronto'
            self.supabase.table("documentos").update({
                "status": "pronto",
                "erro": None,
                "metadados": {
                    "extracted_chars": len(markdown_content),
                    "parser": "docling"
                }
            }).eq("id", doc_id).execute()

            logger.info(f"==> Documento '{doc_name}' processado e indexado com SUCESSO!")

        except Exception as e:
            logger.error(f"Erro ao processar documento '{doc_name}': {str(e)}", exc_info=True)
            self.supabase.table("documentos").update({
                "status": "erro",
                "erro": str(e)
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
