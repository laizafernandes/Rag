import pytest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)

@pytest.fixture
def mock_supabase():
    with patch("backend.app.routes.api_keys.get_supabase_admin") as mock, \
         patch("backend.app.routes.api_keys.verify_api_key_management_permission", return_value={"id": "11111111-1111-1111-1111-111111111111"}):
        mock_client = MagicMock()
        mock.return_value = mock_client
        yield mock_client

def test_create_api_key(mock_supabase):
    project_id = "11111111-1111-1111-1111-111111111111"

    # Mock validação propriedade
    mock_supabase.table().select().eq().eq().execute.return_value.data = [{"id": project_id}]

    # Mock insert chave
    mock_saved = [{
        "id": "33333333-3333-3333-3333-333333333333",
        "projeto_id": project_id,
        "nome": "Chave Claude Desktop",
        "hash_da_chave": "abc123hash",
        "prefixo": "onto_live_...9999",
        "criada_em": "2026-10-09T12:00:00Z",
        "revogada_em": None
    }]
    mock_supabase.table().insert().execute.return_value.data = mock_saved

    payload = {"nome": "Chave Claude Desktop"}
    response = client.post(
        f"/projects/{project_id}/api-keys",
        json=payload,
        headers={"Authorization": "Bearer mock-test-token-00000000-0000-0000-0000-000000000001"}
    )

    assert response.status_code == 201
    data = response.json()
    assert data["nome"] == "Chave Claude Desktop"
    assert "onto_live_" in data["chave_secreta"]
    assert data["revogada_em"] is None

def test_list_api_keys(mock_supabase):
    project_id = "11111111-1111-1111-1111-111111111111"

    mock_supabase.table().select().eq().eq().execute.return_value.data = [{"id": project_id}]
    mock_supabase.table().select().eq().order().execute.return_value.data = [
        {
            "id": "33333333-3333-3333-3333-333333333333",
            "projeto_id": project_id,
            "nome": "Chave Claude",
            "prefixo": "onto_live_...1234",
            "criada_em": "2026-10-09T12:00:00Z",
            "revogada_em": None
        }
    ]

    response = client.get(
        f"/projects/{project_id}/api-keys",
        headers={"Authorization": "Bearer mock-test-token-00000000-0000-0000-0000-000000000001"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["chaves"][0]["nome"] == "Chave Claude"

def test_revoke_api_key(mock_supabase):
    project_id = "11111111-1111-1111-1111-111111111111"
    key_id = "22222222-2222-2222-2222-222222222222"

    mock_supabase.table().select().eq().eq().execute.return_value.data = [{"id": project_id}]
    mock_supabase.table().update().eq().eq().execute.return_value.data = [{"id": key_id, "revogada_em": "2026-10-09T12:00:00Z"}]

    response = client.delete(
        f"/projects/{project_id}/api-keys/{key_id}",
        headers={"Authorization": "Bearer mock-test-token-00000000-0000-0000-0000-000000000001"}
    )
    assert response.status_code == 204
