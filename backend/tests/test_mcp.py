import pytest
from unittest.mock import patch, MagicMock
from backend.app.mcp_server import listar_documentos_projeto, consultar_projeto

def test_mcp_listar_documentos_empty():
    with patch("backend.app.mcp_server.get_supabase_admin") as mock:
        mock_client = MagicMock()
        mock.return_value = mock_client
        mock_client.table().select().eq().execute.return_value.data = []

        result = listar_documentos_projeto(project_id="11111111-1111-1111-1111-111111111111")
        assert "Nenhum documento encontrado" in result

def test_mcp_listar_documentos_success():
    with patch("backend.app.mcp_server.get_supabase_admin") as mock:
        mock_client = MagicMock()
        mock.return_value = mock_client
        mock_client.table().select().eq().execute.return_value.data = [
            {"id": "doc-1", "nome": "manual.pdf", "tipo": "pdf", "tamanho": 1024, "status": "pronto", "criado_em": "2026-10-09"}
        ]

        result = listar_documentos_projeto(project_id="11111111-1111-1111-1111-111111111111")
        assert "manual.pdf" in result
        assert "pronto" in result.lower()

def test_mcp_consultar_projeto():
    result = consultar_projeto(
        project_id="11111111-1111-1111-1111-111111111111",
        pergunta="Quem é o responsável pelo processo de compras?"
    )
    assert "Consulta realizada no projeto" in result
    assert "LightRAG (modo mix)" in result
