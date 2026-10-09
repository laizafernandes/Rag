import pytest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)

@pytest.fixture
def mock_supabase():
    with patch("backend.app.routes.projects.get_supabase_admin") as mock:
        mock_client = MagicMock()
        mock.return_value = mock_client
        yield mock_client

def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "online"

def test_create_project(mock_supabase):
    mock_data = [{
        "id": "11111111-1111-1111-1111-111111111111",
        "nome": "Projeto Teste MVP",
        "descricao": "Descrição do projeto",
        "criado_por": "00000000-0000-0000-0000-000000000001",
        "criado_em": "2026-10-09T10:00:00Z"
    }]
    mock_supabase.table().insert().execute.return_value.data = mock_data

    payload = {"nome": "Projeto Teste MVP", "descricao": "Descrição do projeto"}
    response = client.post(
        "/projects",
        json=payload,
        headers={"Authorization": "Bearer mock-test-token-00000000-0000-0000-0000-000000000001"}
    )
    assert response.status_code == 201
    assert response.json()["nome"] == "Projeto Teste MVP"

def test_list_projects(mock_supabase):
    mock_data = [
        {
            "id": "11111111-1111-1111-1111-111111111111",
            "nome": "Projeto 1",
            "descricao": "Desc 1",
            "criado_por": "00000000-0000-0000-0000-000000000001",
            "criado_em": "2026-10-09T10:00:00Z"
        }
    ]
    mock_supabase.table().select().eq().order().execute.return_value.data = mock_data

    response = client.get(
        "/projects",
        headers={"Authorization": "Bearer mock-test-token-00000000-0000-0000-0000-000000000001"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["projetos"][0]["nome"] == "Projeto 1"
