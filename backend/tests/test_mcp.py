import pytest
import hashlib
from unittest.mock import patch, MagicMock
from backend.app.mcp_server import (
    listar_projetos,
    buscar,
    listar_documentos,
    listar_entidades,
    ver_entidade
)

def test_mcp_listar_projetos():
    with patch("backend.app.mcp_server.get_supabase_admin") as mock:
        mock_client = MagicMock()
        mock.return_value = mock_client
        mock_client.table().select().order().limit().execute.return_value.data = [
            {"id": "proj-1", "nome": "Auditoria Industrial", "descricao": "Auditoria de ativos"}
        ]

        result = listar_projetos()
        assert "Auditoria Industrial" in result
        assert "proj-1" in result

def test_mcp_listar_documentos_success():
    with patch("backend.app.mcp_server.get_supabase_admin") as mock:
        mock_client = MagicMock()
        mock.return_value = mock_client
        mock_client.table().select().eq().execute.return_value.data = [
            {"id": "doc-1", "nome": "manual_caldeira.md", "tipo": "md", "tamanho": 1024, "status": "pronto", "criado_em": "2026-10-09"}
        ]

        result = listar_documentos(project_id="proj-1")
        assert "manual_caldeira.md" in result
        assert "pronto" in result.lower()

def test_mcp_buscar_com_fontes():
    result = buscar(
        project_id="proj-1",
        pergunta="Quem opera a Caldeira B4?"
    )
    assert "RESPOSTA (Projeto proj-1)" in result
    assert "FONTES UTILIZADAS:" in result

def test_mcp_listar_entidades():
    result = listar_entidades(project_id="proj-1", tipo="Pessoa")
    assert "Carlos Souza" in result
    assert "Pessoa" in result

def test_mcp_ver_entidade():
    result = ver_entidade(project_id="proj-1", nome_entidade="Carlos Souza")
    assert "DETALHES DA ENTIDADE: Carlos Souza" in result
    assert "Pessoa" in result
    assert "OPERA" in result or "caldeira_b4" in result

def test_mcp_rejeita_chave_revogada():
    with patch("backend.app.mcp_server.get_supabase_admin") as mock:
        mock_client = MagicMock()
        mock.return_value = mock_client
        # Simula chave encontrada no banco mas com revogada_em preenchido
        mock_client.table().select().eq().eq().execute.return_value.data = [
            {"id": "key-uuid", "revogada_em": "2026-10-09T10:00:00Z"}
        ]

        result = buscar(
            project_id="proj-1",
            pergunta="Teste com chave revogada",
            api_key="onto_live_chave_revogada_123"
        )
        assert "Acesso negado" in result or "revogada" in result
