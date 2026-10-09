import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)

@pytest.fixture
def mock_supabase():
    with patch("backend.app.routes.query.get_supabase_admin") as mock:
        mock_client = MagicMock()
        mock.return_value = mock_client
        yield mock_client

def test_query_project_with_sources(mock_supabase):
    project_id = "11111111-1111-1111-1111-111111111111"

    # Mock validação de propriedade do projeto
    mock_supabase.table().select().eq().eq().execute.return_value.data = [{"id": project_id}]

    # Mock documentos existentes no projeto
    mock_supabase.table().select().eq().execute.return_value.data = [
        {"id": "doc-1", "nome": "manual_caldeira.md", "status": "pronto"}
    ]

    with patch("backend.app.routes.query.rag_engine.query_with_sources", new_callable=AsyncMock) as mock_rag:
        mock_rag.return_value = {
            "resposta": "A Caldeira B4 opera a 24 bar sob supervisão de Carlos Souza.",
            "fontes": [
                {
                    "documento": "manual_caldeira.md",
                    "trecho": "Pressão Máxima de Trabalho Permitida: 24 bar.",
                    "tipo": "grafo + vetor",
                    "entidades": ["Equipamento", "Pessoa", "Norma"]
                }
            ],
            "modo": "mix",
            "workspace": f"proj_{project_id}"
        }

        payload = {"query": "Qual é a pressão de trabalho da Caldeira B4?", "mode": "mix"}
        response = client.post(
            f"/projects/{project_id}/query",
            json=payload,
            headers={"Authorization": "Bearer mock-test-token-00000000-0000-0000-0000-000000000001"}
        )

        assert response.status_code == 200
        data = response.json()
        assert "Caldeira B4" in data["resposta"]
        assert len(data["fontes"]) == 1
        assert data["fontes"][0]["documento"] == "manual_caldeira.md"
        assert "24 bar" in data["fontes"][0]["trecho"]
        assert "Equipamento" in data["fontes"][0]["entidades"]
