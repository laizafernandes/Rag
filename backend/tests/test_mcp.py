import pytest
from unittest.mock import patch, MagicMock
from backend.app.mcp_server import (
    listar_projetos,
    buscar,
    listar_documentos,
    listar_entidades,
    ver_entidade
)

@pytest.fixture
def mock_valid_key():
    with patch("backend.app.mcp_server._validar_api_key") as mock_val:
        mock_val.return_value = (True, "OK", {"id": "key-1", "projeto_id": "proj-1"})
        yield "onto_live_valid_test_key"

def test_mcp_listar_projetos(mock_valid_key):
    with patch("backend.app.mcp_server.get_supabase_admin") as mock:
        mock_client = MagicMock()
        mock.return_value = mock_client
        mock_client.table().select().eq().execute.return_value.data = [
            {"id": "proj-1", "nome": "Projeto Alpha", "codinome": "Projeto Alpha", "descricao": "Biometano"}
        ]

        result = listar_projetos(api_key=mock_valid_key)
        assert "Projeto Alpha" in result
        assert "proj-1" in result

def test_mcp_listar_documentos_success(mock_valid_key):
    with patch("backend.app.mcp_server.get_supabase_admin") as mock:
        mock_client = MagicMock()
        mock.return_value = mock_client
        mock_client.table().select().eq().execute.return_value.data = [
            {"id": "doc-1", "nome": "deck_estrategia.pptx", "tipo": "pptx", "tamanho": 1024, "status": "pronto", "criado_em": "2026-10-10"}
        ]

        result = listar_documentos(project_id="proj-1", api_key=mock_valid_key)
        assert "deck_estrategia.pptx" in result
        assert "pronto" in result.lower()

@pytest.mark.asyncio
async def test_mcp_buscar_com_fontes(mock_valid_key):
    result = await buscar(
        project_id="proj-1",
        pergunta="Qual a recomendação de mercado?",
        api_key=mock_valid_key
    )
    assert "RESPOSTA (Projeto proj-1)" in result
    assert "FONTES UTILIZADAS:" in result

def test_mcp_listar_entidades(mock_valid_key):
    result = listar_entidades(project_id="proj-1", api_key=mock_valid_key, tipo="Pessoa")
    assert "Carlos Souza" in result or "Entidades do Grafo" in result

def test_mcp_ver_entidade(mock_valid_key):
    result = ver_entidade(project_id="proj-1", nome_entidade="Carlos Souza", api_key=mock_valid_key)
    assert "DETALHES DA ENTIDADE" in result or "Carlos Souza" in result

@pytest.mark.asyncio
async def test_mcp_rejeita_chave_revogada():
    with patch("backend.app.mcp_server.get_supabase_admin") as mock:
        mock_client = MagicMock()
        mock.return_value = mock_client
        mock_client.table().select().eq().execute.return_value.data = [
            {"id": "key-uuid", "projeto_id": "proj-1", "revogada_em": "2026-10-10T10:00:00Z"}
        ]

        result = await buscar(
            project_id="proj-1",
            pergunta="Tentativa com chave revogada",
            api_key="onto_live_chave_revogada_123"
        )
        assert "Acesso negado" in result or "revogada" in result

def test_mcp_rejeita_chamada_sem_chave():
    result = listar_projetos(api_key="")
    assert "Acesso negado" in result or "obrigatória" in result


def test_mcp_rejeita_chave_expirada():
    """Valida que chave expirada (expira_em no passado) é rejeitada."""
    with patch("backend.app.mcp_server.get_supabase_admin") as mock:
        mock_client = MagicMock()
        mock.return_value = mock_client
        mock_client.table().select().eq().execute.return_value.data = [
            {
                "id": "key-expired",
                "projeto_id": "proj-1",
                "criado_por": "user-1",
                "expira_em": "2020-01-01T00:00:00Z",
                "revogada_em": None
            }
        ]
        result = listar_projetos(api_key="onto_live_expired_key_12345")
        assert "Acesso negado: API Key expirada." in result


def test_mcp_rejeita_chave_quando_criador_perdeu_privilegios():
    """Valida checagem dinâmica: criador comum que não é mais líder do projeto é rejeitado."""
    with patch("backend.app.mcp_server.get_supabase_admin") as mock:
        mock_client = MagicMock()
        mock.return_value = mock_client

        def mock_table(table_name):
            builder = MagicMock()
            if table_name == "api_keys":
                builder.select().eq().execute.return_value.data = [
                    {
                        "id": "key-dynamic",
                        "projeto_id": "proj-1",
                        "criado_por": "user-ex-leader",
                        "expira_em": "2099-01-01T00:00:00Z",
                        "revogada_em": None
                    }
                ]
            elif table_name == "perfis":
                # Criador é consultor ativo (não é socio nem admin)
                builder.select().eq().execute.return_value.data = [{"papel": "consultor", "ativo": True}]
            elif table_name == "projeto_membros":
                # Não é líder nem sócio no projeto (ex: foi removido ou é membro comum)
                builder.select().eq().eq().execute.return_value.data = []
            return builder

        mock_client.table.side_effect = mock_table
        result = listar_projetos(api_key="onto_live_ex_leader_key_12345")
        assert "não possui mais privilégios no projeto" in result


def test_mcp_rejeita_chave_quando_criador_nulo():
    """Valida que chave órfã ou com criado_por NULL (usuário deletado) é rejeitada."""
    with patch("backend.app.mcp_server.get_supabase_admin") as mock:
        mock_client = MagicMock()
        mock.return_value = mock_client
        mock_client.table().select().eq().execute.return_value.data = [
            {
                "id": "key-orphaned",
                "projeto_id": "proj-1",
                "criado_por": None,
                "expira_em": "2099-01-01T00:00:00Z",
                "revogada_em": None
            }
        ]
        result = listar_projetos(api_key="onto_live_orphaned_key_12345")
        assert "Usuário criador da chave não encontrado ou inativo" in result


def test_mcp_rejeita_chave_quando_criador_inativo():
    """Valida que chave de criador cujo perfil está inativo (ativo=False) é rejeitada."""
    with patch("backend.app.mcp_server.get_supabase_admin") as mock:
        mock_client = MagicMock()
        mock.return_value = mock_client

        def mock_table(table_name):
            builder = MagicMock()
            if table_name == "api_keys":
                builder.select().eq().execute.return_value.data = [
                    {
                        "id": "key-inactive-user",
                        "projeto_id": "proj-1",
                        "criado_por": "user-inactive",
                        "expira_em": "2099-01-01T00:00:00Z",
                        "revogada_em": None
                    }
                ]
            elif table_name == "perfis":
                # Criador desativado da firma
                builder.select().eq().execute.return_value.data = [{"papel": "socio", "ativo": False}]
            return builder

        mock_client.table.side_effect = mock_table
        result = listar_projetos(api_key="onto_live_inactive_creator_key")
        assert "O usuário que gerou esta chave está inativo" in result


