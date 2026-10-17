import os
import io
import hashlib
from typing import Any, Dict, List, Optional
import pytest
from unittest.mock import MagicMock, patch
from pptx import Presentation
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.auth import get_current_user
from backend.tests.test_jev_decks import MockDatabase, MockStorageClient

client = TestClient(app)


@pytest.fixture
def mock_env():
    """Configura ambiente para validação dos contratos consumidos pelo frontend."""
    user_authorized = "00000000-0000-0000-0000-000000000001"
    user_unauthorized = "99999999-9999-9999-9999-999999999999"
    proj_id = "11111111-1111-1111-1111-111111111111"
    proj_other = "22222222-2222-2222-2222-222222222222"

    db = MockDatabase()

    # Perfis
    db.tables["perfis"].append({"id": user_authorized, "papel": "consultor", "ativo": True})
    db.tables["perfis"].append({"id": user_unauthorized, "papel": "consultor", "ativo": True})

    # Projetos
    db.tables["projetos"].append({
        "id": proj_id,
        "codinome": "Projeto Katalisis Alpha",
        "titulo": "Alpha",
        "cliente": "Cliente Alpha",
        "setor": "Financeiro",
        "natureza": "Eficiência",
        "criado_por": user_authorized,
    })
    db.tables["projetos"].append({
        "id": proj_other,
        "codinome": "Projeto Outro",
        "titulo": "Outro",
        "cliente": "Cliente Outro",
        "setor": "Varejo",
        "natureza": "Crescimento",
        "criado_por": "33333333-3333-3333-3333-333333333333",
    })

    # Membros
    db.tables["projeto_membros"].append({
        "projeto_id": proj_id,
        "usuario_id": user_authorized,
        "papel": "membro",
        "funcao": "Consultor"
    })

    return {
        "db": db,
        "user_auth": user_authorized,
        "user_unauth": user_unauthorized,
        "proj_id": proj_id,
        "proj_other": proj_other,
    }


def test_contract_1_authorized_user_list_decks(mock_env):
    """Contrato 1: Usuário autorizado lista os decks do projeto com metadados completos."""
    db = mock_env["db"]
    pid = mock_env["proj_id"]
    uid = mock_env["user_auth"]

    app.dependency_overrides[get_current_user] = lambda: {"id": uid, "papel": "consultor"}
    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        # 1. Gerar deck
        gen_res = client.post(f"/projetos/{pid}/decks/gerar", json={"presentation_type": "proposta_comercial"})
        assert gen_res.status_code == 200

        # 2. Listar decks pelo contrato do frontend
        list_res = client.get(f"/projetos/{pid}/decks")
        assert list_res.status_code == 200
        items = list_res.json()
        assert len(items) == 1
        item = items[0]
        assert "deck_id" in item
        assert item["presentation_type"] == "proposta_comercial"
        assert item["version_number"] == 1
        assert "caminho_storage" in item
        assert "hash_sha256" in item
        assert "tamanho_bytes" in item
        assert "slides_preview" in item


def test_contract_2_unauthorized_user_cannot_list_decks(mock_env):
    """Contrato 2: Usuário não autorizado tem a listagem bloqueada com 403 Forbidden."""
    db = mock_env["db"]
    pid = mock_env["proj_id"]
    uid = mock_env["user_unauth"]

    app.dependency_overrides[get_current_user] = lambda: {"id": uid, "papel": "consultor"}
    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        list_res = client.get(f"/projetos/{pid}/decks")
        assert list_res.status_code == 403
        assert "Acesso não autorizado" in list_res.json()["detail"]


def test_contract_3_generate_deck_returns_valid_ui_payload(mock_env):
    """Contrato 3: Geração de deck retorna payload estruturado com Action Titles e prévia de slides."""
    db = mock_env["db"]
    pid = mock_env["proj_id"]
    uid = mock_env["user_auth"]

    app.dependency_overrides[get_current_user] = lambda: {"id": uid, "papel": "consultor"}
    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        res = client.post(
            f"/projetos/{pid}/decks/gerar",
            json={
                "presentation_type": "kickoff",
                "custom_instructions": "Foco em governança",
                "target_audience": "Diretoria Executiva"
            }
        )
        assert res.status_code == 200
        data = res.json()
        assert data["presentation_type"] == "kickoff"
        assert data["status"] == "concluido"
        assert len(data["slides_preview"]) > 0
        first_slide = data["slides_preview"][0]
        assert "action_title" in first_slide
        assert "evidence" in first_slide


def test_contract_4_download_deck_valid_binary_stream(mock_env):
    """Contrato 4: Download retorna stream binário com headers de anexo e hash de integridade."""
    db = mock_env["db"]
    pid = mock_env["proj_id"]
    uid = mock_env["user_auth"]

    app.dependency_overrides[get_current_user] = lambda: {"id": uid, "papel": "consultor"}
    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        gen_res = client.post(f"/projetos/{pid}/decks/gerar", json={"presentation_type": "followup_semanal"})
        deck_id = gen_res.json()["deck_id"]
        expected_hash = gen_res.json()["hash_sha256"]

        dl_res = client.get(f"/projetos/{pid}/decks/{deck_id}/download")
        assert dl_res.status_code == 200
        assert dl_res.headers["content-type"] == "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        assert "attachment; filename=" in dl_res.headers["content-disposition"]
        assert dl_res.headers["x-deck-sha256"] == expected_hash

        # Validar abertura com python-pptx
        prs = Presentation(io.BytesIO(dl_res.content))
        assert len(prs.slides) > 0


def test_contract_5_delete_deck_authorized(mock_env):
    """Contrato 5: Exclusão de deck por usuário autorizado remove do storage e banco."""
    db = mock_env["db"]
    pid = mock_env["proj_id"]
    uid = mock_env["user_auth"]

    app.dependency_overrides[get_current_user] = lambda: {"id": uid, "papel": "consultor"}
    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        gen_res = client.post(f"/projetos/{pid}/decks/gerar", json={"presentation_type": "entrega_final"})
        deck_id = gen_res.json()["deck_id"]

        del_res = client.delete(f"/projetos/{pid}/decks/{deck_id}")
        assert del_res.status_code == 200
        assert del_res.json()["deck_id"] == deck_id

        # Confirmar remoção da listagem
        list_res = client.get(f"/projetos/{pid}/decks")
        assert len(list_res.json()) == 0


def test_contract_6_delete_deck_blocked_unauthorized(mock_env):
    """Contrato 6: Bloquear exclusão por usuário sem permissão no projeto."""
    db = mock_env["db"]
    pid = mock_env["proj_id"]
    user_auth = mock_env["user_auth"]
    user_unauth = mock_env["user_unauth"]

    app.dependency_overrides[get_current_user] = lambda: {"id": user_auth, "papel": "consultor"}
    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        gen_res = client.post(f"/projetos/{pid}/decks/gerar", json={"presentation_type": "kickoff"})
        deck_id = gen_res.json()["deck_id"]

    # Tentar excluir como usuário não autorizado
    app.dependency_overrides[get_current_user] = lambda: {"id": user_unauth, "papel": "consultor"}
    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        del_res = client.delete(f"/projetos/{pid}/decks/{deck_id}")
        assert del_res.status_code == 403
        assert "Acesso não autorizado" in del_res.json()["detail"]


def test_contract_7_version_history_lineage(mock_env):
    """Contrato 7: Consulta de histórico de versões retorna árvore sequencial v1 -> v2."""
    db = mock_env["db"]
    pid = mock_env["proj_id"]
    uid = mock_env["user_auth"]

    app.dependency_overrides[get_current_user] = lambda: {"id": uid, "papel": "consultor"}
    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        v1 = client.post(f"/projetos/{pid}/decks/gerar", json={"presentation_type": "followup_semanal", "week_number": 1}).json()
        v2 = client.post(f"/projetos/{pid}/decks/gerar", json={"presentation_type": "followup_semanal", "base_deck_id": v1["deck_id"], "week_number": 2}).json()

        hist_res = client.get(f"/projetos/{pid}/decks/{v2['deck_id']}/historico")
        assert hist_res.status_code == 200
        history = hist_res.json()
        assert len(history) == 2
        assert history[0]["version_number"] == 1
        assert history[1]["version_number"] == 2
        assert history[0]["download_url"] == f"/projetos/{pid}/decks/{v1['deck_id']}/download"


def test_contract_8_http_errors_clean_detail(mock_env):
    """Contrato 8: Erros HTTP retornam mensagens limpas sem vazar caminhos locais de arquivo."""
    db = mock_env["db"]
    pid = mock_env["proj_id"]
    uid = mock_env["user_auth"]

    app.dependency_overrides[get_current_user] = lambda: {"id": uid, "papel": "consultor"}
    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        # Solicitar deck inexistente
        res = client.get(f"/projetos/{pid}/decks/00000000-0000-0000-0000-000000000000/download")
        assert res.status_code == 404
        detail = res.json()["detail"]
        assert "Apresentação não encontrada" in detail
        assert "/Users/" not in detail
        assert "storage/decks" not in detail


def test_contract_9_session_expiration_or_missing_auth(mock_env):
    """Contrato 9: Requisições sem token de autenticação são rejeitadas com 401 Unauthorized."""
    pid = mock_env["proj_id"]
    app.dependency_overrides.pop(get_current_user, None)

    # Chamar sem Authorization header
    res = client.get(f"/projetos/{pid}/decks")
    assert res.status_code == 401
    assert "Token de autenticação não fornecido" in res.json()["detail"]


def test_contract_10_cross_project_isolation(mock_env):
    """Contrato 10: Bloquear tentativa de acesso a deck pertencente a outro projeto."""
    db = mock_env["db"]
    pid_a = mock_env["proj_id"]
    pid_b = mock_env["proj_other"]
    uid = mock_env["user_auth"]

    app.dependency_overrides[get_current_user] = lambda: {"id": uid, "papel": "consultor"}
    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        # Gerar no projeto A
        gen_res = client.post(f"/projetos/{pid_a}/decks/gerar", json={"presentation_type": "proposta_comercial"})
        deck_id_a = gen_res.json()["deck_id"]

        # Tentar baixar usando a rota do projeto B
        dl_res = client.get(f"/projetos/{pid_b}/decks/{deck_id_a}/download")
        assert dl_res.status_code == 403
