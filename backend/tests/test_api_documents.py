import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from fastapi.testclient import TestClient
import io
from backend.app.main import app

client = TestClient(app)

@pytest.fixture
def mock_supabase():
    with patch("backend.app.routes.documents.get_supabase_admin") as mock:
        mock_client = MagicMock()
        mock.return_value = mock_client
        yield mock_client

def test_upload_document_success(mock_supabase):
    project_id = "11111111-1111-1111-1111-111111111111"

    # Mock validação de propriedade do projeto
    mock_supabase.table().select().eq().eq().execute.return_value.data = [{"id": project_id}]

    # Mock upload storage
    mock_supabase.storage.from_().upload.return_value = {"Key": f"{project_id}/test.pdf"}

    # Mock insert tabela documentos
    mock_doc = [{
        "id": "22222222-2222-2222-2222-222222222222",
        "projeto_id": project_id,
        "nome": "relatorio.pdf",
        "caminho_storage": f"{project_id}/relatorio.pdf",
        "tipo": "pdf",
        "tamanho": 128,
        "status": "na_fila",
        "erro": None,
        "metadados": {},
        "criado_em": "2026-10-09T10:00:00Z",
        "atualizado_em": "2026-10-09T10:00:00Z"
    }]
    mock_supabase.table().insert().execute.return_value.data = mock_doc

    file_bytes = io.BytesIO(b"%PDF-1.4 Mocked PDF content for testing")
    response = client.post(
        f"/projects/{project_id}/documents/upload",
        files={"file": ("relatorio.pdf", file_bytes, "application/pdf")},
        headers={"Authorization": "Bearer mock-test-token-00000000-0000-0000-0000-000000000001"}
    )

    assert response.status_code == 201
    assert response.json()["nome"] == "relatorio.pdf"
    assert response.json()["status"] == "na_fila"

def test_upload_invalid_extension(mock_supabase):
    project_id = "11111111-1111-1111-1111-111111111111"
    mock_supabase.table().select().eq().eq().execute.return_value.data = [{"id": project_id}]

    file_bytes = io.BytesIO(b"binary exe")
    response = client.post(
        f"/projects/{project_id}/documents/upload",
        files={"file": ("programa.exe", file_bytes, "application/octet-stream")},
        headers={"Authorization": "Bearer mock-test-token-00000000-0000-0000-0000-000000000001"}
    )
    assert response.status_code == 400
    assert "não suportada" in response.json()["detail"]

def test_retry_document_success(mock_supabase):
    project_id = "11111111-1111-1111-1111-111111111111"
    document_id = "22222222-2222-2222-2222-222222222222"

    mock_supabase.table().select().eq().eq().execute.return_value.data = [{"id": project_id}]
    
    mock_updated_doc = [{
        "id": document_id,
        "projeto_id": project_id,
        "nome": "relatorio.pdf",
        "caminho_storage": f"{project_id}/relatorio.pdf",
        "tipo": "pdf",
        "tamanho": 128,
        "status": "na_fila",
        "erro": None,
        "criado_em": "2026-10-09T10:00:00Z",
        "atualizado_em": "2026-10-09T12:00:00Z"
    }]
    mock_supabase.table().update().eq().eq().execute.return_value.data = mock_updated_doc

    response = client.post(
        f"/projects/{project_id}/documents/{document_id}/retry",
        headers={"Authorization": "Bearer mock-test-token-00000000-0000-0000-0000-000000000001"}
    )
    assert response.status_code == 200
    assert response.json()["status"] == "na_fila"
    assert response.json()["erro"] is None

def test_delete_document_success(mock_supabase):
    project_id = "11111111-1111-1111-1111-111111111111"
    document_id = "22222222-2222-2222-2222-222222222222"

    # Mock consulta de ownership do projeto e busca de documento pertencente ao projeto
    mock_supabase.table().select().eq().eq().execute.return_value.data = [{"id": project_id, "caminho_storage": f"{project_id}/relatorio.pdf"}]

    with patch("backend.app.routes.documents.rag_engine.delete_document", new_callable=AsyncMock) as mock_rag_del:
        response = client.delete(
            f"/projects/{project_id}/documents/{document_id}",
            headers={"Authorization": "Bearer mock-test-token-00000000-0000-0000-0000-000000000001"}
        )
        assert response.status_code == 204
        mock_rag_del.assert_called_once_with(project_id, document_id)
