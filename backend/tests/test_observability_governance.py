"""
Suíte de Testes Automatizados — Etapa 9: Observabilidade, Auditoria Administrativa e Governança Operacional
Cobre autorização estrita de sócio/admin, imutabilidade, sanitização de segredos,
filtros da API administrativa, prevenção de CSV formula injection, motor de alertas,
deduplicação, reconciliação em modo somente leitura e prontidão operacional.
"""

import pytest
import io
import csv
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.auth import get_current_user
from backend.app.services.audit_service import (
    audit_service,
    sanitize_audit_metadata,
    sanitize_csv_cell,
)
from backend.app.services.security_alert_engine import security_alert_engine
from backend.app.services.reconciliation_service import reconciliation_service

USER_SOCIO = "11111111-1111-1111-1111-111111111111"
USER_ADMIN = "22222222-2222-2222-2222-222222222222"
USER_CONSULTOR = "33333333-3333-3333-3333-333333333333"
USER_INATIVO = "44444444-4444-4444-4444-444444444444"


class MockMemoryDB:
    def __init__(self):
        self.tables = {
            "perfis": [
                {"id": USER_SOCIO, "nome": "Dr. Sócio", "email": "socio@katalisis.com.br", "papel": "socio", "ativo": True},
                {"id": USER_ADMIN, "nome": "Admin Sistema", "email": "admin@katalisis.com.br", "papel": "admin", "ativo": True},
                {"id": USER_CONSULTOR, "nome": "Consultor Junior", "email": "consultor@katalisis.com.br", "papel": "consultor", "ativo": True},
                {"id": USER_INATIVO, "nome": "Ex-Sócio", "email": "inativo@katalisis.com.br", "papel": "socio", "ativo": False},
            ],
            "auditoria": [
                {
                    "id": 101,
                    "usuario_id": USER_SOCIO,
                    "acao": "download_documento",
                    "alvo": "documento_abc",
                    "projeto_id": "proj-1",
                    "tipo_recurso": "documento",
                    "recurso_id": "doc-abc",
                    "resultado": "sucesso",
                    "request_id": "req-001",
                    "detalhes": {"tamanho": 1024, "nome_arquivo": "relatorio.pdf"},
                    "em": "2026-10-17T12:00:00Z"
                },
                {
                    "id": 102,
                    "usuario_id": USER_CONSULTOR,
                    "acao": "download_documento",
                    "alvo": "documento_confidencial",
                    "projeto_id": "proj-2",
                    "tipo_recurso": "documento",
                    "recurso_id": "doc-secret",
                    "resultado": "negado",
                    "request_id": "req-002",
                    "detalhes": {"motivo": "nao_membro"},
                    "em": "2026-10-17T12:05:00Z"
                }
            ],
            "alertas_seguranca": [
                {
                    "id": 1,
                    "regra": "tentativas_acesso_negado",
                    "severidade": "media",
                    "status": "aberto",
                    "titulo": "Pico de Acessos Negados",
                    "descricao": "Usuário atingiu 10 falhas de acesso",
                    "primeira_ocorrencia": "2026-10-17T12:00:00Z",
                    "ultima_ocorrencia": "2026-10-17T12:05:00Z",
                    "total_eventos": 10,
                    "chave_deduplicacao": "dedup-1",
                    "detalhes": {"usuario_id": USER_CONSULTOR},
                    "resolvido_por": None,
                    "resolvido_em": None
                }
            ],
            "alertas_entregas": [],
            "documentos": [
                {"id": "doc-1", "projeto_id": "proj-1", "nome": "doc1.pdf", "caminho_storage": "proj-1/doc1.pdf", "status": "concluido", "tamanho_bytes": 500}
            ],
            "trechos": [
                {"id": "t-1", "documento_id": "doc-1", "projeto_id": "proj-1", "zona": "projeto", "chunk_index": 0}
            ],
            "decks": [],
            "acervo_documentos": []
        }

    def table(self, table_name: str):
        db_self = self

        class MockQuery:
            def __init__(self):
                self._table = table_name
                self._filters = {}
                self._gte_filters = {}
                self._lte_filters = {}
                self._ilike_filters = {}
                self._is_delete = False
                self._is_update = False
                self._update_data = {}
                self._is_insert = False
                self._insert_payload = None
                self._range = None
                self._limit = None
                self._count_exact = False

            def select(self, *args, **kwargs):
                if kwargs.get("count") == "exact":
                    self._count_exact = True
                return self

            def insert(self, payload):
                self._is_insert = True
                self._insert_payload = payload
                return self

            def update(self, payload):
                self._is_update = True
                self._update_data = payload
                return self

            def delete(self):
                self._is_delete = True
                return self

            def eq(self, col, val):
                self._filters[col] = str(val)
                return self

            def gte(self, col, val):
                self._gte_filters[col] = str(val)
                return self

            def lte(self, col, val):
                self._lte_filters[col] = str(val)
                return self

            def ilike(self, col, val):
                self._ilike_filters[col] = val.replace("%", "").lower()
                return self

            def order(self, *args, **kwargs):
                return self

            def range(self, start, end):
                self._range = (start, end)
                return self

            def limit(self, count):
                self._limit = count
                return self

            def execute(self):
                res = MagicMock()

                if self._is_insert:
                    items = self._insert_payload if isinstance(self._insert_payload, list) else [self._insert_payload]
                    if self._table not in db_self.tables:
                        db_self.tables[self._table] = []
                    created = []
                    for item in items:
                        item_copy = dict(item)
                        if "id" not in item_copy:
                            item_copy["id"] = len(db_self.tables[self._table]) + 1
                        if "em" not in item_copy:
                            item_copy["em"] = datetime.now(timezone.utc).isoformat()
                        db_self.tables[self._table].append(item_copy)
                        created.append(item_copy)
                    res.data = created
                    return res

                rows = db_self.tables.get(self._table, [])
                filtered = []
                for r in rows:
                    match = True
                    for c, v in self._filters.items():
                        if str(r.get(c)) != v:
                            match = False
                            break
                    for c, v in self._gte_filters.items():
                        if str(r.get(c, "")) < v:
                            match = False
                            break
                    for c, v in self._lte_filters.items():
                        if str(r.get(c, "")) > v:
                            match = False
                            break
                    for c, v in self._ilike_filters.items():
                        if v not in str(r.get(c, "")).lower():
                            match = False
                            break
                    if match:
                        filtered.append(dict(r))

                res.count = len(filtered)

                if self._is_update:
                    for r in filtered:
                        r.update(self._update_data)
                    for orig in rows:
                        for f in filtered:
                            if orig.get("id") == f.get("id"):
                                orig.update(self._update_data)
                    res.data = filtered
                    return res

                if self._range:
                    s, e = self._range
                    filtered = filtered[s:e+1]
                elif self._limit:
                    filtered = filtered[:self._limit]

                res.data = filtered
                return res

        return MockQuery()

    @property
    def storage(self):
        storage_mock = MagicMock()
        storage_mock.list_buckets.return_value = [{"name": "documentos"}, {"name": "apresentacoes"}]
        bucket_mock = MagicMock()
        bucket_mock.list.return_value = [{"name": "doc1.pdf"}]
        storage_mock.from_.return_value = bucket_mock
        return storage_mock


@pytest.fixture
def mock_db():
    return MockMemoryDB()


@pytest.fixture
def client():
    return TestClient(app)


# ==============================================================================
# 1. TESTES DE AUTORIZAÇÃO ADMINISTRATIVA
# ==============================================================================

def test_admin_audit_logs_blocked_for_unauthenticated(client):
    """Requisições sem token devem receber 401 Unauthorized."""
    app.dependency_overrides.clear()
    resp = client.get("/api/v1/admin/audit-logs")
    assert resp.status_code == 401


def test_admin_audit_logs_blocked_for_consultant(client, mock_db):
    """Consultores comuns devem receber 403 Forbidden ao acessar auditoria global."""
    app.dependency_overrides[get_current_user] = lambda: {
        "id": USER_CONSULTOR,
        "email": "consultor@katalisis.com.br",
        "papel": "consultor"
    }
    with patch("backend.app.database.get_supabase_admin", return_value=mock_db):
        resp = client.get("/api/v1/admin/audit-logs")
        assert resp.status_code == 403
        assert "Acesso restrito" in resp.json()["detail"]


def test_admin_audit_logs_blocked_for_inactive_user(client, mock_db):
    """Usuários desativados devem receber 403 Forbidden mesmo se tiverem papel de sócio."""
    app.dependency_overrides[get_current_user] = lambda: {
        "id": USER_INATIVO,
        "email": "inativo@katalisis.com.br",
        "papel": "socio"
    }
    with patch("backend.app.database.get_supabase_admin", return_value=mock_db):
        resp = client.get("/api/v1/admin/audit-logs")
        assert resp.status_code == 403
        assert "Conta de usuário inativa" in resp.json()["detail"]


def test_admin_audit_logs_allowed_for_socio_and_admin(client, mock_db):
    """Sócios e administradores ativos devem acessar com 200 OK."""
    for role, uid in [("socio", USER_SOCIO), ("admin", USER_ADMIN)]:
        app.dependency_overrides[get_current_user] = lambda r=role, u=uid: {
            "id": u,
            "email": f"{r}@katalisis.com.br",
            "papel": r
        }
        with patch("backend.app.database.get_supabase_admin", return_value=mock_db):
            resp = client.get("/api/v1/admin/audit-logs")
            assert resp.status_code == 200
            assert "items" in resp.json()
            assert resp.json()["total"] >= 2


# ==============================================================================
# 2. TESTES DE SANITIZAÇÃO E IMUTABILIDADE DA AUDITORIA
# ==============================================================================

def test_sanitize_audit_metadata_strips_sensitive_keys():
    """Valida remoção estrita de tokens, senhas e chaves de criptografia em metadados."""
    raw = {
        "nome_arquivo": "proposta.pdf",
        "token": "secret-jwt-token-1234",
        "nested": {
            "password": "super-secret-password",
            "api_key": "typesafe-key-5678",
            "tamanho": 2048
        },
        "lista": [{"bearer": "token-abc", "val": 10}]
    }
    clean = sanitize_audit_metadata(raw)
    assert clean["token"] == "[REDACTED]"
    assert clean["nested"]["password"] == "[REDACTED]"
    assert clean["nested"]["api_key"] == "[REDACTED]"
    assert clean["nested"]["tamanho"] == 2048
    assert clean["lista"][0]["bearer"] == "[REDACTED]"
    assert clean["lista"][0]["val"] == 10


def test_sanitize_csv_cell_prevents_formula_injection():
    """Células que começam com =, +, -, @, tab ou cr devem ser prefixadas com apóstrofo."""
    assert sanitize_csv_cell("=1+1") == "'=1+1"
    assert sanitize_csv_cell("+cmd|' /C calc'!A0") == "'+cmd|' /C calc'!A0"
    assert sanitize_csv_cell("-123") == "'-123"
    assert sanitize_csv_cell("@SUM(1,2)") == "'@SUM(1,2)"
    assert sanitize_csv_cell("Texto normal") == "Texto normal"
    assert sanitize_csv_cell(123) == "123"


def test_audit_event_structure_and_persistence(mock_db):
    """Garante que a gravação de auditoria estrutura campos padronizados e executa com sucesso."""
    with patch("backend.app.database.get_supabase_admin", return_value=mock_db):
        event = audit_service.record_event(
            acao="teste_evento",
            alvo="recurso_teste",
            usuario_id=USER_SOCIO,
            projeto_id="proj-123",
            tipo_recurso="documento",
            recurso_id="doc-999",
            resultado="sucesso",
            request_id="req-999",
            detalhes={"token": "vazar_nunca", "status": "ok"}
        )
        assert event["acao"] == "teste_evento"
        assert event["resultado"] == "sucesso"
        assert event["request_id"] == "req-999"
        assert event["detalhes"]["token"] == "[REDACTED]"
        assert event["detalhes"]["status"] == "ok"


# ==============================================================================
# 3. TESTES DA API ADMINISTRATIVA (FILTROS, ESTATÍSTICAS E EXPORTAÇÃO)
# ==============================================================================

def test_audit_logs_filters(client, mock_db):
    """Filtros combinados por ação e resultado retornam apenas registros correspondentes."""
    app.dependency_overrides[get_current_user] = lambda: {
        "id": USER_SOCIO,
        "email": "socio@katalisis.com.br",
        "papel": "socio"
    }
    with patch("backend.app.database.get_supabase_admin", return_value=mock_db):
        resp = client.get("/api/v1/admin/audit-logs?acao=download_documento&resultado=negado")
        assert resp.status_code == 200
        items = resp.json()["items"]
        assert len(items) == 1
        assert items[0]["resultado"] == "negado"
        assert items[0]["alvo"] == "documento_confidencial"


def test_audit_statistics(client, mock_db):
    """Endpoint de estatísticas retorna contadores consolidados para o dashboard."""
    app.dependency_overrides[get_current_user] = lambda: {
        "id": USER_SOCIO,
        "email": "socio@katalisis.com.br",
        "papel": "socio"
    }
    with patch("backend.app.database.get_supabase_admin", return_value=mock_db):
        resp = client.get("/api/v1/admin/audit-logs/estatisticas")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_eventos"] >= 2
        assert data["total_sucessos"] >= 1
        assert data["total_negados"] >= 1
        assert "download_documento" in data["eventos_por_acao"]


def test_audit_export_csv_and_auto_audit_record(client, mock_db):
    """Exportação gera arquivo CSV sanitizado e registra o próprio evento de exportação."""
    app.dependency_overrides[get_current_user] = lambda: {
        "id": USER_SOCIO,
        "email": "socio@katalisis.com.br",
        "papel": "socio"
    }
    with patch("backend.app.database.get_supabase_admin", return_value=mock_db):
        resp = client.get("/api/v1/admin/audit-logs/export")
        assert resp.status_code == 200
        assert "text/csv" in resp.headers["content-type"]
        assert "attachment; filename=" in resp.headers["content-disposition"]
        csv_text = resp.text
        assert "ID,Data/Hora (UTC),Acao,Resultado" in csv_text

        # Verifica se a própria exportação foi registrada na trilha
        export_events = [a for a in mock_db.tables["auditoria"] if a["acao"] == "exportacao_auditoria"]
        assert len(export_events) == 1
        assert export_events[0]["usuario_id"] == USER_SOCIO


def test_audit_event_detail_by_id(client, mock_db):
    """Busca individual por ID retorna evento ou 404 se inexistente."""
    app.dependency_overrides[get_current_user] = lambda: {
        "id": USER_SOCIO,
        "email": "socio@katalisis.com.br",
        "papel": "socio"
    }
    with patch("backend.app.database.get_supabase_admin", return_value=mock_db):
        resp = client.get("/api/v1/admin/audit-logs/101")
        assert resp.status_code == 200
        assert resp.json()["id"] == 101

        resp_404 = client.get("/api/v1/admin/audit-logs/99999")
        assert resp_404.status_code == 404


# ==============================================================================
# 4. TESTES DO MOTOR DE ALERTAS E DEDUPLICAÇÃO
# ==============================================================================

def test_security_alert_deduplication(mock_db):
    """Eventos repetidos sob a mesma chave devem agregar em vez de duplicar alertas."""
    with patch("backend.app.database.get_supabase_admin", return_value=mock_db):
        # Dispara alerta 1
        res1 = security_alert_engine.record_alert(
            regra="tentativas_acesso_negado",
            severidade="media",
            titulo="Alerta Teste",
            descricao="Desc",
            chave_identificador="user-test-dedup"
        )
        assert res1["total_eventos"] == 1

        # Dispara alerta 2 idêntico (deve incrementar total_eventos)
        res2 = security_alert_engine.record_alert(
            regra="tentativas_acesso_negado",
            severidade="media",
            titulo="Alerta Teste",
            descricao="Desc",
            chave_identificador="user-test-dedup"
        )
        assert res2["total_eventos"] == 2
        assert res2["id"] == res1["id"]


def test_alert_status_workflow(client, mock_db):
    """Sócios podem atualizar status do alerta ('reconhecido', 'resolvido') registrando auditoria."""
    app.dependency_overrides[get_current_user] = lambda: {
        "id": USER_SOCIO,
        "email": "socio@katalisis.com.br",
        "papel": "socio"
    }
    with patch("backend.app.database.get_supabase_admin", return_value=mock_db):
        resp = client.patch(
            "/api/v1/admin/alerts/1/status",
            json={"status": "resolvido", "notas": "Falso positivo analisado pela segurança"}
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "resolvido"
        assert resp.json()["resolvido_por"] == USER_SOCIO

        # Verifica registro de auditoria da resolução
        resolucoes = [a for a in mock_db.tables["auditoria"] if a["acao"] == "resolucao_alerta"]
        assert len(resolucoes) == 1


# ==============================================================================
# 5. TESTES DE OBSERVABILIDADE E RECONCILIAÇÃO
# ==============================================================================

def test_readiness_probe(client, mock_db):
    """Endpoint /health/ready deve validar disponibilidade sem expor credenciais."""
    with patch("backend.app.database.get_supabase_admin", return_value=mock_db):
        resp = client.get("/health/ready")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ready"
        assert data["dependencies"]["database"] is True
        assert data["dependencies"]["storage"] is True


def test_reconciliation_read_only_diagnostic(mock_db):
    """Rotina de reconciliação executa em modo estritamente read-only."""
    with patch("backend.app.database.get_supabase_admin", return_value=mock_db):
        report = reconciliation_service.run_diagnostic()
        assert report["modo"] == "somente_leitura"
        assert "total_documentos_auditados" in report
        assert "total_divergencias" in report


def test_reconciliation_detects_acervo_zone_divergence(mock_db):
    """Detecta divergência se um documento constar em acervo_documentos com acervo_id inexistente."""
    with patch("backend.app.database.get_supabase_admin", return_value=mock_db):
        mock_db.tables["acervo_documentos"].append({
            "id": "acervo-doc-1",
            "nome": "Doc Acervo",
            "caminho_storage": "acervo/doc.pdf",
            "acervo_id": "acervo-inexistente-999"
        })
        report = reconciliation_service.run_diagnostic()
        divergencias = [d for d in report["divergencias"] if d["tipo"] == "acervo_documento_orfa"]
        assert len(divergencias) == 1
        assert "referencia acervo_id" in divergencias[0]["descricao"]
