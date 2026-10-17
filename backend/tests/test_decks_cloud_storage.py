import os
import io
import hashlib
from typing import Any, Dict, List, Optional
from uuid import uuid4
import pytest
from unittest.mock import MagicMock, patch
from pptx import Presentation
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.auth import get_current_user
from backend.app.config import settings
from backend.app.schemas.deck import (
    PresentationType,
    DeckReviewStatus,
    PresentationDeck,
    SlideData,
    DeckGenerationRequest,
)
from backend.app.services.deck_repository import DeckRepository, DeckPersistenceError
from backend.tests.test_jev_decks import MockDatabase, MockStorageBucket, MockStorageClient

client = TestClient(app)


@pytest.fixture
def test_env():
    """Configura ambiente com banco e storage mockados, 2 projetos e usuários autorizados e não autorizados."""
    user_authorized = "00000000-0000-0000-0000-000000000001"
    user_unauthorized = "99999999-9999-9999-9999-999999999999"
    proj_a = "11111111-1111-1111-1111-111111111111"
    proj_b = "22222222-2222-2222-2222-222222222222"

    db = MockDatabase()

    # Perfis
    db.tables["perfis"].append({"id": user_authorized, "papel": "consultor", "ativo": True})
    db.tables["perfis"].append({"id": user_unauthorized, "papel": "consultor", "ativo": True})

    # Projetos
    db.tables["projetos"].append({
        "id": proj_a,
        "codinome": "Projeto Alpha",
        "titulo": "Alpha Consulting",
        "cliente": "Alpha Corp",
        "setor": "Finanças",
        "natureza": "Reestruturação",
        "criado_por": user_authorized
    })
    db.tables["projetos"].append({
        "id": proj_b,
        "codinome": "Projeto Beta",
        "titulo": "Beta Consulting",
        "cliente": "Beta Corp",
        "setor": "Varejo",
        "natureza": "Crescimento",
        "criado_por": "33333333-3333-3333-3333-333333333333"
    })

    # Membros
    db.tables["projeto_membros"].append({"projeto_id": proj_a, "usuario_id": user_authorized, "papel": "membro"})

    return {
        "db": db,
        "user_auth": user_authorized,
        "user_unauth": user_unauthorized,
        "proj_a": proj_a,
        "proj_b": proj_b,
    }


# ==============================================================================
# FASE 5: 12 CENÁRIOS DE TESTE OBRIGATÓRIOS
# ==============================================================================

def test_1_generate_pptx_stored_in_private_storage(test_env):
    """
    Cenário 1: Gerar um PPTX e confirmar que existe no Storage privado com caminho determinístico.
    """
    db = test_env["db"]
    pid = test_env["proj_a"]
    user_id = test_env["user_auth"]

    app.dependency_overrides[get_current_user] = lambda: {"id": user_id, "papel": "consultor"}
    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        res = client.post(f"/projetos/{pid}/decks/gerar", json={"presentation_type": "proposta_comercial"})
        assert res.status_code == 200
        data = res.json()
        deck_id = data["deck_id"]

        # Validar resposta da API
        assert data["caminho_storage"] == f"{pid}/{deck_id}.pptx"
        assert data["tamanho_bytes"] is not None and data["tamanho_bytes"] > 0
        assert data["hash_sha256"] is not None and len(data["hash_sha256"]) == 64

        # Validar persistência no Storage privado
        bucket = db.storage.from_("apresentacoes")
        assert f"{pid}/{deck_id}.pptx" in bucket.files

        # Validar persistência na tabela decks
        record = db.tables["decks"][0]
        assert record["id"] == deck_id
        assert record["caminho_storage"] == f"{pid}/{deck_id}.pptx"
        assert record["hash_sha256"] == data["hash_sha256"]
        assert record["tamanho_bytes"] == data["tamanho_bytes"]


def test_2_download_pptx_by_authorized_user(test_env):
    """
    Cenário 2: Baixar o PPTX por um usuário autorizado.
    """
    db = test_env["db"]
    pid = test_env["proj_a"]
    user_id = test_env["user_auth"]

    app.dependency_overrides[get_current_user] = lambda: {"id": user_id, "papel": "consultor"}
    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        gen_res = client.post(f"/projetos/{pid}/decks/gerar", json={"presentation_type": "kickoff"})
        deck_id = gen_res.json()["deck_id"]

        # Download pelo usuário autorizado
        dl_res = client.get(f"/projetos/{pid}/decks/{deck_id}/download")
        assert dl_res.status_code == 200
        assert dl_res.headers["content-type"] == "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        assert f"filename=" in dl_res.headers["content-disposition"]
        assert dl_res.headers["x-deck-sha256"] == gen_res.json()["hash_sha256"]
        assert len(dl_res.content) == gen_res.json()["tamanho_bytes"]


def test_3_download_pptx_blocked_for_unauthorized_user(test_env):
    """
    Cenário 3: Bloquear o download por um usuário não autorizado (403 Forbidden).
    """
    db = test_env["db"]
    pid = test_env["proj_a"]
    user_auth = test_env["user_auth"]
    user_unauth = test_env["user_unauth"]

    # Gerar como usuário autorizado
    app.dependency_overrides[get_current_user] = lambda: {"id": user_auth, "papel": "consultor"}
    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        gen_res = client.post(f"/projetos/{pid}/decks/gerar", json={"presentation_type": "kickoff"})
        deck_id = gen_res.json()["deck_id"]

    # Tentar baixar como usuário não autorizado
    app.dependency_overrides[get_current_user] = lambda: {"id": user_unauth, "papel": "consultor"}
    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        dl_res = client.get(f"/projetos/{pid}/decks/{deck_id}/download")
        assert dl_res.status_code == 403
        assert "Acesso não autorizado" in dl_res.json()["detail"]


def test_4_cross_project_access_blocked(test_env):
    """
    Cenário 4: Bloquear acesso cruzado entre projetos diferentes.
    """
    db = test_env["db"]
    pid_a = test_env["proj_a"]
    pid_b = test_env["proj_b"]
    user_auth = test_env["user_auth"]

    app.dependency_overrides[get_current_user] = lambda: {"id": user_auth, "papel": "consultor"}
    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        gen_res = client.post(f"/projetos/{pid_a}/decks/gerar", json={"presentation_type": "kickoff"})
        deck_id_a = gen_res.json()["deck_id"]

        # Usuário tenta baixar deck_id_a através da rota do projeto B
        dl_res_b = client.get(f"/projetos/{pid_b}/decks/{deck_id_a}/download")
        assert dl_res_b.status_code == 403


def test_5_recovery_after_backend_restart_without_local_file(test_env):
    """
    Cenário 5: Simular reinicialização do backend (disco efêmero zerado) e recuperar deck sem arquivo local.
    """
    db = test_env["db"]
    pid = test_env["proj_a"]
    user_id = test_env["user_auth"]

    app.dependency_overrides[get_current_user] = lambda: {"id": user_id, "papel": "consultor"}
    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        gen_res = client.post(f"/projetos/{pid}/decks/gerar", json={"presentation_type": "followup_semanal"})
        deck_id = gen_res.json()["deck_id"]

        # Simular limpeza total do disco local (reinicialização de container efêmero)
        local_path = db.tables["decks"][0]["caminho_arquivo"]
        if os.path.exists(local_path):
            os.remove(local_path)
            assert not os.path.exists(local_path)

        # O download deve ser recuperado com sucesso a partir do Supabase Storage
        dl_res = client.get(f"/projetos/{pid}/decks/{deck_id}/download")
        assert dl_res.status_code == 200
        assert len(dl_res.content) > 0


def test_6_pptx_integrity_python_pptx_validity(test_env):
    """
    Cenário 6: Garantir integridade do PPTX (abrir com python-pptx após download).
    """
    db = test_env["db"]
    pid = test_env["proj_a"]
    user_id = test_env["user_auth"]

    app.dependency_overrides[get_current_user] = lambda: {"id": user_id, "papel": "consultor"}
    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        gen_res = client.post(f"/projetos/{pid}/decks/gerar", json={"presentation_type": "entrega_final"})
        deck_id = gen_res.json()["deck_id"]

        dl_res = client.get(f"/projetos/{pid}/decks/{deck_id}/download")
        assert dl_res.status_code == 200

        # Abrir bytes baixados diretamente com python-pptx
        prs = Presentation(io.BytesIO(dl_res.content))
        assert len(prs.slides) > 0
        # Verificar que os slides possuem shapes e textos estruturados
        first_slide = prs.slides[0]
        assert len(first_slide.shapes) > 0


def test_7_checksum_validation_before_and_after_download(test_env):
    """
    Cenário 7: Validar integridade por checksum SHA-256 antes e depois do download.
    """
    db = test_env["db"]
    pid = test_env["proj_a"]
    user_id = test_env["user_auth"]

    app.dependency_overrides[get_current_user] = lambda: {"id": user_id, "papel": "consultor"}
    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        gen_res = client.post(f"/projetos/{pid}/decks/gerar", json={"presentation_type": "kickoff"})
        original_hash = gen_res.json()["hash_sha256"]

        dl_res = client.get(f"/projetos/{pid}/decks/{gen_res.json()['deck_id']}/download")
        downloaded_hash = hashlib.sha256(dl_res.content).hexdigest()

        assert original_hash == downloaded_hash
        assert dl_res.headers["x-deck-sha256"] == original_hash


def test_8_storage_upload_failure_rollback(test_env):
    """
    Cenário 8: Falha de upload para o Storage: rollback e banco consistente (sem registros corrompidos).
    """
    db = test_env["db"]
    pid = test_env["proj_a"]
    user_id = test_env["user_auth"]

    # Simular falha catastrófica no upload do storage
    mock_bucket = db.storage.from_("apresentacoes")
    mock_bucket.upload = MagicMock(side_effect=Exception("Timeout no Supabase Storage"))

    app.dependency_overrides[get_current_user] = lambda: {"id": user_id, "papel": "consultor"}
    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        res = client.post(f"/projetos/{pid}/decks/gerar", json={"presentation_type": "kickoff"})
        assert res.status_code == 500
        assert "Falha ao persistir apresentação no Supabase Storage" in res.json()["detail"]

        # O banco de dados não deve conter nenhum registro
        assert len(db.tables["decks"]) == 0


def test_9_metadata_db_failure_cleans_up_storage(test_env):
    """
    Cenário 9: Falha de persistência de metadados: limpeza automática do objeto no Storage (sem arquivos órfãos).
    """
    db = test_env["db"]
    pid = test_env["proj_a"]
    user_id = test_env["user_auth"]

    # Forçar erro no insert do banco de dados após o upload do storage
    original_table = db.table

    def failing_table(name: str):
        builder = original_table(name)
        if name == "decks":
            builder.insert = MagicMock(side_effect=Exception("Database Deadlock / Conexão Perdida"))
        return builder

    db.table = failing_table

    app.dependency_overrides[get_current_user] = lambda: {"id": user_id, "papel": "consultor"}
    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        res = client.post(f"/projetos/{pid}/decks/gerar", json={"presentation_type": "kickoff"})
        assert res.status_code == 500
        assert "Falha ao persistir metadados da apresentação no banco" in res.json()["detail"]

        # O bucket de apresentações deve ter sido limpo pelo rollback (sem arquivos órfãos)
        bucket = db.storage.from_("apresentacoes")
        assert len(bucket.files) == 0


def test_10_delete_deck_removes_from_storage_and_db(test_env):
    """
    Cenário 10: Exclusão de deck removendo o objeto do Storage e o registro no banco.
    """
    db = test_env["db"]
    pid = test_env["proj_a"]
    user_id = test_env["user_auth"]

    app.dependency_overrides[get_current_user] = lambda: {"id": user_id, "papel": "consultor"}
    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        gen_res = client.post(f"/projetos/{pid}/decks/gerar", json={"presentation_type": "kickoff"})
        deck_id = gen_res.json()["deck_id"]
        storage_path = gen_res.json()["caminho_storage"]

        # Confirmar que existe antes da exclusão
        assert storage_path in db.storage.from_("apresentacoes").files
        assert len(db.tables["decks"]) == 1

        # Executar exclusão
        del_res = client.delete(f"/projetos/{pid}/decks/{deck_id}")
        assert del_res.status_code == 200
        assert del_res.json()["message"] == "Apresentação e objeto no Storage excluídos com sucesso."

        # Confirmar remoção do storage e do banco
        assert storage_path not in db.storage.from_("apresentacoes").files
        assert len(db.tables["decks"]) == 0


def test_11_version_history_recovery_after_restart(test_env):
    """
    Cenário 11: Recuperar histórico de versões completo após reinicialização (v1 -> v2).
    """
    db = test_env["db"]
    pid = test_env["proj_a"]
    user_id = test_env["user_auth"]

    app.dependency_overrides[get_current_user] = lambda: {"id": user_id, "papel": "consultor"}
    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        # Gerar v1
        v1_res = client.post(f"/projetos/{pid}/decks/gerar", json={"presentation_type": "followup_semanal", "week_number": 1})
        v1_id = v1_res.json()["deck_id"]

        # Gerar v2 baseado em v1
        v2_res = client.post(f"/projetos/{pid}/decks/gerar", json={"presentation_type": "followup_semanal", "base_deck_id": v1_id, "week_number": 2})
        v2_id = v2_res.json()["deck_id"]
        assert v2_res.json()["version_number"] == 2

        # Simular reinicialização apagando todos os arquivos locais
        for d in db.tables["decks"]:
            lp = d["caminho_arquivo"]
            if os.path.exists(lp):
                os.remove(lp)

        # Consultar histórico
        hist_res = client.get(f"/projetos/{pid}/decks/{v2_id}/historico")
        assert hist_res.status_code == 200
        history = hist_res.json()
        assert len(history) == 2
        assert history[0]["version_number"] == 1
        assert history[1]["version_number"] == 2


def test_12_legacy_deck_compatibility_local_fallback_and_migration(test_env):
    """
    Cenário 12: Compatibilidade com decks legados que possuem apenas caminho local,
    e migração sob demanda para o Supabase Storage.
    """
    db = test_env["db"]
    pid = test_env["proj_a"]
    user_id = test_env["user_auth"]

    # Criar arquivo PPTX legado localmente
    local_dir = os.path.join(settings.DECKS_OUTPUT_DIR, pid)
    os.makedirs(local_dir, exist_ok=True)
    legacy_deck_id = "00000000-0000-0000-0000-000000000099"
    local_pptx = os.path.join(local_dir, f"{legacy_deck_id}.pptx")

    prs = Presentation()
    prs.slides.add_slide(prs.slide_layouts[0])
    prs.save(local_pptx)
    assert os.path.exists(local_pptx)

    # Inserir deck legado no banco (sem caminho_storage)
    db.tables["decks"].append({
        "id": legacy_deck_id,
        "projeto_id": pid,
        "tipo": "kickoff",
        "versao": 1,
        "semana": 1,
        "deck_anterior_id": None,
        "titulo_projeto": "Projeto Legado",
        "caminho_arquivo": local_pptx,
        "caminho_storage": None,
        "tamanho_bytes": None,
        "hash_sha256": None,
        "nome_arquivo_download": "Deck_Legado.pptx",
        "template_usado": None,
        "is_template_oficial": False,
        "status": "concluido",
        "status_revisao": "rascunho",
        "notas_revisao": None,
        "resumo_mudancas": None,
        "alertas": [],
        "slides": [],
        "metadados": {},
        "criado_por": user_id,
        "revisado_por": None,
        "criado_em": "2026-10-14T10:00:00Z",
        "revisado_em": None,
    })

    app.dependency_overrides[get_current_user] = lambda: {"id": user_id, "papel": "consultor"}
    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        # 1. Download deve funcionar via fallback local
        dl_res = client.get(f"/projetos/{pid}/decks/{legacy_deck_id}/download")
        assert dl_res.status_code == 200
        assert len(dl_res.content) > 0

        # 2. Executar migração sob demanda para o Storage
        mig_res = client.post(f"/projetos/{pid}/decks/{legacy_deck_id}/migrar-storage")
        assert mig_res.status_code == 200
        data = mig_res.json()
        assert data["caminho_storage"] == f"{pid}/{legacy_deck_id}.pptx"
        assert data["hash_sha256"] is not None
        assert data["tamanho_bytes"] is not None

        # 3. Confirmar que o objeto agora reside no Storage e o arquivo local foi preservado
        assert f"{pid}/{legacy_deck_id}.pptx" in db.storage.from_("apresentacoes").files
        assert os.path.exists(local_pptx)
