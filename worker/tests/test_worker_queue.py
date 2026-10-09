import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from worker.app.worker import IngestionWorker

@pytest.mark.asyncio
async def test_worker_process_document_success():
    with patch("worker.app.worker.create_client") as mock_supabase_factory:
        mock_supabase = MagicMock()
        mock_supabase_factory.return_value = mock_supabase

        # Simular download do storage
        mock_supabase.storage.from_().download.return_value = b"# Processo de Compras\nResponsavel: Ana Silva"

        worker = IngestionWorker()
        worker.supabase = mock_supabase

        doc = {
            "id": "doc-uuid-1234",
            "projeto_id": "proj-uuid-5678",
            "nome": "processo_compras.md",
            "caminho_storage": "proj-uuid-5678/doc-uuid-1234_processo_compras.md"
        }

        # Mock indexação no rag
        worker.rag_engine.index_document = AsyncMock()

        await worker.process_document(doc)

        # Verificar se atualizou status para processando e depois pronto
        update_calls = mock_supabase.table().update.call_args_list
        assert len(update_calls) >= 2
        first_call = update_calls[0][0][0]
        assert first_call["status"] == "processando"
        second_call = update_calls[1][0][0]
        assert second_call["status"] == "pronto"
        assert second_call["erro"] is None
