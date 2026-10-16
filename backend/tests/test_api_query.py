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

    def table_router(table_name):
        mock_tbl = MagicMock()
        if table_name == "projetos":
            mock_tbl.select.return_value.eq.return_value.execute.return_value.data = [
                {"id": project_id, "criado_por": "user-1", "responsavel_id": "user-1"}
            ]
        elif table_name == "perfis":
            mock_tbl.select.return_value.eq.return_value.execute.return_value.data = [
                {"papel": "consultor", "ativo": True}
            ]
        elif table_name == "projeto_membros":
            mock_tbl.select.return_value.eq.return_value.eq.return_value.execute.return_value.data = [
                {"id": "membro-1", "projeto_id": project_id, "usuario_id": "00000000-0000-0000-0000-000000000001"}
            ]
        elif table_name == "documentos":
            mock_tbl.select.return_value.eq.return_value.execute.return_value.data = [
                {"id": "doc-1", "nome": "manual_caldeira.md", "status": "pronto"}
            ]
        return mock_tbl

    mock_supabase.table.side_effect = table_router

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


def test_query_project_passes_user_client_to_hybrid_search(mock_supabase):
    project_id = "11111111-1111-1111-1111-111111111111"
    token = "mock-test-token-00000000-0000-0000-0000-000000000001"

    def table_router(table_name):
        mock_tbl = MagicMock()
        if table_name == "projetos":
            mock_tbl.select.return_value.eq.return_value.execute.return_value.data = [
                {"id": project_id, "criado_por": "user-1", "responsavel_id": "user-1"}
            ]
        elif table_name == "projeto_membros":
            mock_tbl.select.return_value.eq.return_value.eq.return_value.execute.return_value.data = [
                {"id": "membro-1", "projeto_id": project_id, "usuario_id": "00000000-0000-0000-0000-000000000001"}
            ]
        elif table_name == "documentos":
            mock_tbl.select.return_value.eq.return_value.execute.return_value.data = [
                {"id": "doc-1", "nome": "manual.md", "status": "pronto"}
            ]
        return mock_tbl

    mock_supabase.table.side_effect = table_router

    mock_user_client = MagicMock()
    with patch("backend.app.routes.query.get_supabase_client", return_value=mock_user_client) as mock_get_client, \
         patch("backend.app.routes.query.hybrid_search_service.hybrid_search", new_callable=AsyncMock) as mock_hybrid:
        mock_hybrid.return_value = []

        response = client.post(
            f"/projects/{project_id}/query",
            json={"query": "Pergunta de teste sobre o projeto", "mode": "mix"},
            headers={"Authorization": f"Bearer {token}"}
        )

        mock_get_client.assert_called_with(access_token=token)
        mock_hybrid.assert_called_once()
        assert mock_hybrid.call_args.kwargs.get("supabase_client") == mock_user_client

