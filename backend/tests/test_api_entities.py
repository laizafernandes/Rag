import pytest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)

@pytest.fixture
def mock_supabase():
    with patch("backend.app.routes.entities.get_supabase_admin") as mock:
        mock_client = MagicMock()
        mock.return_value = mock_client
        yield mock_client

def test_list_entities(mock_supabase):
    project_id = "11111111-1111-1111-1111-111111111111"
    mock_supabase.table().select().eq().eq().execute.return_value.data = [{"id": project_id}]

    response = client.get(
        f"/projects/{project_id}/entities",
        headers={"Authorization": "Bearer mock-test-token-00000000-0000-0000-0000-000000000001"}
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data) > 0
    tipos = {e["tipo"] for e in data}
    assert "Pessoa" in tipos
    assert "Equipamento" in tipos

def test_list_entities_filter_by_type(mock_supabase):
    project_id = "11111111-1111-1111-1111-111111111111"
    mock_supabase.table().select().eq().eq().execute.return_value.data = [{"id": project_id}]

    response = client.get(
        f"/projects/{project_id}/entities?tipo=Norma",
        headers={"Authorization": "Bearer mock-test-token-00000000-0000-0000-0000-000000000001"}
    )
    assert response.status_code == 200
    data = response.json()
    for e in data:
        assert e["tipo"] == "Norma"

def test_get_entity_detail(mock_supabase):
    project_id = "11111111-1111-1111-1111-111111111111"
    mock_supabase.table().select().eq().eq().execute.return_value.data = [{"id": project_id}]

    response = client.get(
        f"/projects/{project_id}/entities/Carlos Souza",
        headers={"Authorization": "Bearer mock-test-token-00000000-0000-0000-0000-000000000001"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["nome"] == "Carlos Souza"
    assert data["tipo"] == "Pessoa"
    assert len(data["relacoes"]) > 0

def test_get_graph_visualization(mock_supabase):
    project_id = "11111111-1111-1111-1111-111111111111"
    mock_supabase.table().select().eq().eq().execute.return_value.data = [{"id": project_id}]

    response = client.get(
        f"/projects/{project_id}/entities/graph/visualization",
        headers={"Authorization": "Bearer mock-test-token-00000000-0000-0000-0000-000000000001"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "nodes" in data
    assert "edges" in data
    assert len(data["nodes"]) >= 10
    assert len(data["edges"]) >= 5
