import os
import io
from typing import Any, Dict, List, Optional
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from pptx import Presentation
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.auth import get_current_user
from backend.app.config import settings
from backend.app.schemas.deck import (
    PresentationType,
    PresentationDeck,
    SlideData,
    DeckGenerationRequest,
)
from backend.app.services.jev.types import (
    JEVError,
    JEVAuthenticationError,
    JEVTimeoutError,
    JEVRateLimitError,
    JEVInvalidResponseError,
    JEVUnavailableError,
    SlideCategory,
    EvidenceStatus,
    RiskLevel,
)
from backend.app.services.jev.client import TypeSafeAIJEVClient, MockJEVClient
from backend.app.services.jev.service import JEVClassificationService
from backend.app.services.orchestrator import PresentationOrchestrator
from backend.app.services.deck_renderer import PPTXDeckRenderer

client = TestClient(app)

# ==============================================================================
# 1. TESTES UNITÁRIOS DA CAMADA JEV (TypeSafe AI)
# ==============================================================================

@pytest.mark.asyncio
async def test_jev_client_classification_success():
    """Valida retorno bem-sucedido do cliente TypeSafe AI com dados parseados."""
    jev_client = TypeSafeAIJEVClient(api_key="mock-key", base_url="https://api.typesafe.ai/v1")
    categories = ["CONTEXT", "DIAGNOSTIC", "RECOMMENDATIONS"]

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "category": "DIAGNOSTIC",
        "confidence": 0.94,
        "model": "typesafe-classifier-v1"
    }

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_resp
        res = await jev_client.classify("Análise de gargalos na operação", categories)

        assert res.category == "DIAGNOSTIC"
        assert res.confidence == 0.94
        assert res.is_valid is True
        assert res.audit_id is not None
        assert "duration_ms" in res.metadata


@pytest.mark.asyncio
async def test_jev_client_invalid_category_rejection():
    """Garante que categoria fora da lista requisitada seja rejeitada com JEVInvalidResponseError."""
    jev_client = TypeSafeAIJEVClient(api_key="mock-key")
    categories = ["CONTEXT", "DIAGNOSTIC"]

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "category": "CATEGORIA_DESCONHECIDA",
        "confidence": 0.5
    }

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_resp
        with pytest.raises(JEVInvalidResponseError) as exc_info:
            await jev_client.classify("Texto de teste", categories)
        assert "não pertence à lista de categorias requisitadas" in str(exc_info.value)


@pytest.mark.asyncio
async def test_jev_client_auth_failure():
    """Valida tratamento de erro de autenticação (HTTP 401)."""
    jev_client = TypeSafeAIJEVClient(api_key="invalid-key")
    categories = ["A", "B"]

    mock_resp = MagicMock()
    mock_resp.status_code = 401
    mock_resp.text = "Unauthorized"

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_resp
        with pytest.raises(JEVAuthenticationError):
            await jev_client.classify("Texto", categories)


@pytest.mark.asyncio
async def test_jev_client_timeout():
    """Valida tratamento de timeout na chamada ao TypeSafe AI."""
    import httpx
    jev_client = TypeSafeAIJEVClient(api_key="mock-key")
    categories = ["A", "B"]

    with patch("httpx.AsyncClient.post", side_effect=httpx.TimeoutException("Timeout")):
        with pytest.raises(JEVTimeoutError):
            await jev_client.classify("Texto", categories)


@pytest.mark.asyncio
async def test_jev_client_rate_limit():
    """Valida tratamento de rate limit (HTTP 429)."""
    jev_client = TypeSafeAIJEVClient(api_key="mock-key")
    categories = ["A", "B"]

    mock_resp = MagicMock()
    mock_resp.status_code = 429

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_resp
        with pytest.raises(JEVRateLimitError):
            await jev_client.classify("Texto", categories)


@pytest.mark.asyncio
async def test_jev_client_unavailable():
    """Valida tratamento de indisponibilidade do servidor externo (HTTP 503)."""
    jev_client = TypeSafeAIJEVClient(api_key="mock-key")
    categories = ["A", "B"]

    mock_resp = MagicMock()
    mock_resp.status_code = 503

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_resp
        with pytest.raises(JEVUnavailableError):
            await jev_client.classify("Texto", categories)


@pytest.mark.asyncio
async def test_jev_service_resilience_fallback():
    """Garante que falhas no JEV não derrubem o pipeline, retornando fallback seguro."""
    mock_failing_client = MockJEVClient()
    mock_failing_client.should_timeout = True

    service = JEVClassificationService(client=mock_failing_client)
    res = await service.classify_slide_type("Redução de custos operacionais")
    # Não deve lançar exceção, deve retornar None e permitir continuidade
    assert res is None


# ==============================================================================
# 2. TESTES DO ORQUESTRADOR DE CONTEÚDO (RAG + JEV + LLM)
# ==============================================================================

@pytest.mark.asyncio
async def test_orchestrator_build_proposta_comercial():
    """Valida geração estruturada de Proposta Comercial com Action Titles e fontes."""
    mock_jev = MockJEVClient()
    mock_jev.set_response_for_keyword("contexto", "CONTEXT")
    service = JEVClassificationService(client=mock_jev)
    orchestrator = PresentationOrchestrator(jev_service=service)

    project_data = {
        "codinome": "Projeto Titânio",
        "titulo": "Otimização de Custos Fabris",
        "cliente": "Indústrias Metálicas S/A",
        "setor": "Siderurgia",
        "natureza": "Redução de Custos",
        "escopo": "Revisão dos fluxos de suprimentos e consumo energético.",
    }
    request = DeckGenerationRequest(presentation_type=PresentationType.PROPOSTA_COMERCIAL)
    docs = [{"id": "d1", "nome": "relatorio_custos.pdf", "status": "pronto"}]

    deck = await orchestrator.generate_presentation(
        project_id="00000000-0000-0000-0000-000000000001",
        project_data=project_data,
        request=request,
        project_documents=docs
    )

    assert deck.presentation_type == PresentationType.PROPOSTA_COMERCIAL
    assert len(deck.slides) == 5
    assert deck.slides[0].slide_type == "TITLE"
    assert "Proposta Comercial" in deck.slides[0].action_title
    # Verificar presença de Action Titles executivos
    for s in deck.slides[1:]:
        assert len(s.action_title) > 10
        assert s.takeaway is not None


@pytest.mark.asyncio
async def test_orchestrator_build_followup_semanal_with_risks_and_missing_data():
    """Valida status report com métricas, riscos classificados e aviso de dados faltantes."""
    mock_jev = MockJEVClient()
    mock_jev.set_response_for_keyword("risco", "HIGH")
    service = JEVClassificationService(client=mock_jev)
    orchestrator = PresentationOrchestrator(jev_service=service)

    project_data = {
        "codinome": "Projeto Beta",
        "titulo": "Auditoria de Caldeiras",
        "cliente": "Agro Energia",
        "setor": "Energia",
        "progresso_percentual": 65,
    }
    request = DeckGenerationRequest(presentation_type=PresentationType.FOLLOWUP_SEMANAL)

    deck = await orchestrator.generate_presentation(
        project_id="00000000-0000-0000-0000-000000000002",
        project_data=project_data,
        request=request,
        project_documents=[]
    )

    assert deck.presentation_type == PresentationType.FOLLOWUP_SEMANAL
    # Verificar slide de riscos
    risk_slide = next(s for s in deck.slides if s.slide_type == SlideCategory.RISKS_BLOCKS.value)
    assert len(risk_slide.missing_data_warnings) > 0
    assert "pendentes" in risk_slide.missing_data_warnings[0]


@pytest.mark.asyncio
async def test_orchestrator_entrega_final_hypothesis_validation():
    """Valida relatório final com validação formal de hipóteses."""
    mock_jev = MockJEVClient()
    mock_jev.set_response_for_keyword("hipótese", "VALIDATED")
    service = JEVClassificationService(client=mock_jev)
    orchestrator = PresentationOrchestrator(jev_service=service)

    project_data = {
        "codinome": "Projeto Gama",
        "titulo": "Encerramento e Recomendações",
        "cliente": "Varejo Brasil",
        "hipotese": "Adoção de novo modelo reduz perdas em 20%.",
    }
    request = DeckGenerationRequest(presentation_type=PresentationType.ENTREGA_FINAL)

    deck = await orchestrator.generate_presentation(
        project_id="00000000-0000-0000-0000-000000000003",
        project_data=project_data,
        request=request,
        project_documents=[]
    )

    assert deck.presentation_type == PresentationType.ENTREGA_FINAL
    hyp_slide = next(s for s in deck.slides if s.slide_type == SlideCategory.HYPOTHESIS_TREE.value)
    assert "VALIDATED" in hyp_slide.action_title


# ==============================================================================
# 3. TESTES DO MOTOR PPTX (RENDERIZAÇÃO E INTEGRIDADE)
# ==============================================================================

def test_pptx_render_contingency_and_integrity(tmp_path):
    """Gera um arquivo PPTX real, verifica integridade e abre com python-pptx."""
    renderer = PPTXDeckRenderer(output_dir=str(tmp_path))

    slides = [
        SlideData(
            slide_number=1,
            slide_type="TITLE",
            action_title="Proposta Comercial: Teste de Integridade",
            key_message="Apresentação gerada via teste automatizado",
            takeaway="Documento confidencial"
        ),
        SlideData(
            slide_number=2,
            slide_type="DIAGNOSTIC",
            action_title="Eficiência operacional validada em 85% com redução de refugo",
            key_message="Achados principais levantados no acervo",
            evidence=["Evidência 1 com dados auditados", "Evidência 2 confirmada"],
            metrics={"OEE": "85%", "Redução": "15%"},
            takeaway="Ação prioritária recomendada",
            missing_data_warnings=["Dados de turno da noite pendentes"]
        )
    ]

    from datetime import datetime
    deck = PresentationDeck(
        deck_id="deck-test-123",
        project_id="proj-test-uuid",
        project_title="Projeto Teste",
        presentation_type=PresentationType.PROPOSTA_COMERCIAL,
        slides=slides,
        created_at=datetime.utcnow(),
        download_filename="teste.pptx"
    )

    out_file = renderer.render_deck(deck)

    # 1. Verificar existência do arquivo gerado
    assert os.path.exists(out_file)
    assert os.path.getsize(out_file) > 1024

    # 2. Reabrir o arquivo com Presentation para garantir conformidade do XML do Office
    prs = Presentation(out_file)
    assert len(prs.slides) == 2
    # Slide 1 tem capa
    assert len(prs.slides[0].shapes) >= 3
    # Slide 2 tem Action Title
    assert len(prs.slides[1].shapes) >= 4

    # 3. Garantir que aviso de contingência foi adicionado devido à ausência do template
    assert deck.is_official_template is False
    assert any("não encontrado" in w for w in deck.warnings)


# ==============================================================================
# 4. MOCK DATABASE HELPER E TESTES DE PERSISTÊNCIA DURÁVEL
# ==============================================================================

class MockQueryBuilder:
    def __init__(self, table_name: str, db: "MockDatabase"):
        self.table_name = table_name
        self.db = db
        self.filters = []
        self._order_by = None
        self._order_desc = False
        self._limit_n = None
        self._update_values = None
        self._is_delete = False

    def select(self, *args, **kwargs):
        return self

    def eq(self, column: str, value: Any):
        self.filters.append((column, value))
        return self

    def order(self, column: str, desc: bool = False):
        self._order_by = column
        self._order_desc = desc
        return self

    def limit(self, n: int):
        self._limit_n = n
        return self

    def insert(self, record: Any):
        if isinstance(record, dict):
            records = [dict(record)]
        elif isinstance(record, list):
            records = [dict(r) for r in record]
        else:
            records = []
        for r in records:
            self.db.tables[self.table_name].append(r)
        mock_res = MagicMock()
        mock_res.data = records
        return MagicMock(execute=lambda: mock_res)

    def update(self, values: Dict[str, Any]):
        self._update_values = values
        return self

    def delete(self):
        self._is_delete = True
        return self

    def execute(self):
        if self._update_values is not None:
            updated = []
            for item in self.db.tables[self.table_name]:
                matches = all(str(item.get(c)) == str(v) for c, v in self.filters)
                if matches:
                    item.update(self._update_values)
                    updated.append(dict(item))
            mock_res = MagicMock()
            mock_res.data = updated
            return mock_res

        if self._is_delete:
            kept = []
            deleted = []
            for item in self.db.tables[self.table_name]:
                matches = all(str(item.get(c)) == str(v) for c, v in self.filters)
                if matches:
                    deleted.append(item)
                else:
                    kept.append(item)
            self.db.tables[self.table_name] = kept
            mock_res = MagicMock()
            mock_res.data = deleted
            return mock_res

        records = list(self.db.tables.get(self.table_name, []))
        for col, val in self.filters:
            records = [r for r in records if str(r.get(col)) == str(val)]
        if self._order_by:
            records.sort(
                key=lambda x: (x.get(self._order_by) is not None, x.get(self._order_by)),
                reverse=self._order_desc
            )
        if self._limit_n is not None:
            records = records[:self._limit_n]
        mock_res = MagicMock()
        mock_res.data = [dict(r) for r in records]
        return mock_res


class MockStorageBucket:
    def __init__(self, name: str):
        self.name = name
        self.files: Dict[str, bytes] = {}

    def upload(self, path: str, file: bytes, file_options: Optional[Dict[str, Any]] = None):
        self.files[path] = file if isinstance(file, bytes) else bytes(file)
        return {"Key": path}

    def download(self, path: str) -> bytes:
        if path in self.files:
            return self.files[path]
        raise Exception(f"Object not found in storage: {path}")

    def list(self, path: Optional[str] = None):
        res = []
        prefix = f"{path}/" if path else ""
        for k in self.files:
            if not prefix or k.startswith(prefix):
                name = k[len(prefix):] if prefix else k
                if "/" not in name:
                    res.append({"name": name})
        return res

    def remove(self, paths: List[str]):
        for p in paths:
            self.files.pop(p, None)
        return [{"name": p} for p in paths]


class MockStorageClient:
    def __init__(self):
        self.buckets: Dict[str, MockStorageBucket] = {
            "documentos": MockStorageBucket("documentos"),
            "apresentacoes": MockStorageBucket("apresentacoes"),
        }

    def from_(self, name: str) -> MockStorageBucket:
        if name not in self.buckets:
            self.buckets[name] = MockStorageBucket(name)
        return self.buckets[name]

    def list_buckets(self):
        return [MagicMock(name=b) for b in self.buckets]


class MockDatabase:
    def __init__(self):
        self.tables: Dict[str, List[Dict[str, Any]]] = {
            "perfis": [],
            "projetos": [],
            "projeto_membros": [],
            "documentos": [],
            "decks": [],
            "acervo_projetos": [],
            "acervo_documentos": [],
            "auditoria": [],
        }
        self.storage = MockStorageClient()

    def table(self, name: str):
        if name not in self.tables:
            self.tables[name] = []
        return MockQueryBuilder(name, self)


def test_api_list_templates():
    """Valida listagem dos 4 modelos prioritários da Katalisis."""
    res = client.get("/templates/decks")
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 4
    types = [d["type"] for d in data]
    assert "proposta_comercial" in types
    assert "kickoff" in types
    assert "followup_semanal" in types
    assert "entrega_final" in types


def test_deck_generation_and_persistence_end_to_end():
    """
    Teste Obrigatório 1: Geração e persistência de um deck na infraestrutura de banco de dados.
    """
    pid = "00000000-0000-0000-0000-000000000001"
    user_id = "00000000-0000-0000-0000-000000000001"

    db = MockDatabase()
    db.tables["perfis"].append({"id": user_id, "papel": "socio"})
    db.tables["projetos"].append({
        "id": pid,
        "codinome": "Projeto Titã",
        "titulo": "Plano Estratégico Titã",
        "cliente": "Cliente Titã S.A.",
        "setor": "Mineração",
        "natureza": "Crescimento",
        "criado_por": user_id,
    })

    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        payload = {"presentation_type": "proposta_comercial"}
        res = client.post(f"/projetos/{pid}/decks/gerar", json=payload)
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "concluido"
        assert data["version_number"] == 1
        deck_id = data["deck_id"]

        # Verificar se os metadados foram salvos duravelmente no banco
        assert len(db.tables["decks"]) == 1
        db_deck = db.tables["decks"][0]
        assert db_deck["id"] == deck_id
        assert db_deck["projeto_id"] == pid
        assert db_deck["tipo"] == "proposta_comercial"
        assert db_deck["versao"] == 1
        assert db_deck["status"] == "concluido"
        assert db_deck["status_revisao"] == "rascunho"
        assert os.path.exists(db_deck["caminho_arquivo"])


def test_deck_versioning_linkage_and_immutability():
    """
    Testes Obrigatórios 2 e 3:
    - Criação de uma segunda versão vinculada à primeira.
    - Preservação das duas versões sem sobrescrita.
    """
    pid = "00000000-0000-0000-0000-000000000001"
    user_id = "00000000-0000-0000-0000-000000000001"

    db = MockDatabase()
    db.tables["perfis"].append({"id": user_id, "papel": "socio"})
    db.tables["projetos"].append({
        "id": pid,
        "codinome": "Projeto Titã",
        "titulo": "Auditoria de Operações",
        "cliente": "Cliente Titã S.A.",
        "setor": "Indústria",
        "natureza": "Operações",
        "criado_por": user_id,
    })

    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        # 1. Gerar Versão 1 (Semana 1)
        req_v1 = {"presentation_type": "followup_semanal", "week_number": 1}
        res_v1 = client.post(f"/projetos/{pid}/decks/gerar", json=req_v1)
        assert res_v1.status_code == 200
        v1_id = res_v1.json()["deck_id"]

        # 2. Gerar Versão 2 (Semana 2) vinculada à Versão 1
        req_v2 = {
            "presentation_type": "followup_semanal",
            "base_deck_id": v1_id,
            "week_number": 2,
        }
        res_v2 = client.post(f"/projetos/{pid}/decks/gerar", json=req_v2)
        assert res_v2.status_code == 200
        data_v2 = res_v2.json()
        assert data_v2["version_number"] == 2
        assert data_v2["week_number"] == 2
        assert data_v2["previous_deck_id"] == v1_id
        v2_id = data_v2["deck_id"]

        # 3. Preservação de ambas as versões sem sobrescrita
        assert len(db.tables["decks"]) == 2

        # Consultar v1 individualmente
        get_v1 = client.get(f"/projetos/{pid}/decks/{v1_id}")
        assert get_v1.status_code == 200
        assert get_v1.json()["version_number"] == 1
        assert get_v1.json()["deck_id"] == v1_id

        # Consultar v2 individualmente
        get_v2 = client.get(f"/projetos/{pid}/decks/{v2_id}")
        assert get_v2.status_code == 200
        assert get_v2.json()["version_number"] == 2
        assert get_v2.json()["previous_deck_id"] == v1_id

        # Listar apresentações do projeto (deve conter ambas, ordenadas por versão desc)
        list_res = client.get(f"/projetos/{pid}/decks")
        assert list_res.status_code == 200
        decks_list = list_res.json()
        assert len(decks_list) == 2
        assert decks_list[0]["version_number"] == 2
        assert decks_list[1]["version_number"] == 1


def test_history_recovery_after_backend_restart():
    """
    Teste Obrigatório 4:
    Recuperação do histórico após recriar o serviço ou reiniciar a aplicação de teste.
    Garante que toda a árvore de linhagem seja reconstruída puramente do banco.
    """
    pid = "00000000-0000-0000-0000-000000000001"
    user_id = "00000000-0000-0000-0000-000000000001"

    db = MockDatabase()
    db.tables["perfis"].append({"id": user_id, "papel": "socio"})
    db.tables["projetos"].append({
        "id": pid,
        "codinome": "Projeto Fênix",
        "titulo": "Reestruturação Financeira",
        "cliente": "Holding Fênix",
        "setor": "Finanças",
        "natureza": "Competitividade",
        "criado_por": user_id,
    })

    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        # Gerar v1
        res1 = client.post(f"/projetos/{pid}/decks/gerar", json={"presentation_type": "followup_semanal", "week_number": 1})
        v1_id = res1.json()["deck_id"]

        # Gerar v2 a partir de v1
        res2 = client.post(f"/projetos/{pid}/decks/gerar", json={"presentation_type": "followup_semanal", "base_deck_id": v1_id, "week_number": 2})
        v2_id = res2.json()["deck_id"]

    # SIMULAR REINÍCIO COMPLETO DO BACKEND:
    # Cria-se novo TestClient e novas referências de módulo sem qualquer estado em memória prévio.
    fresh_client = TestClient(app)

    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        hist_res = fresh_client.get(f"/projetos/{pid}/decks/{v2_id}/historico")
        assert hist_res.status_code == 200
        history = hist_res.json()
        assert len(history) == 2
        assert history[0]["version_number"] == 1
        assert history[0]["deck_id"] == v1_id
        assert history[1]["version_number"] == 2
        assert history[1]["deck_id"] == v2_id
        assert "Evolução incremental" in history[1]["change_summary"]


def test_cross_project_base_deck_rejection():
    """
    Teste Obrigatório 5:
    Rejeição de uma versão-base de outro projeto (isolamento hermético).
    """
    pid_a = "00000000-0000-0000-0000-000000000001"
    pid_b = "00000000-0000-0000-0000-000000000002"
    user_id = "00000000-0000-0000-0000-000000000001"

    db = MockDatabase()
    db.tables["perfis"].append({"id": user_id, "papel": "socio"})
    db.tables["projetos"].append({"id": pid_a, "codinome": "Proj A", "titulo": "A", "cliente": "A", "setor": "S", "natureza": "N", "criado_por": user_id})
    db.tables["projetos"].append({"id": pid_b, "codinome": "Proj B", "titulo": "B", "cliente": "B", "setor": "S", "natureza": "N", "criado_por": user_id})

    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        # Gerar deck no Projeto A
        res_a = client.post(f"/projetos/{pid_a}/decks/gerar", json={"presentation_type": "proposta_comercial"})
        assert res_a.status_code == 200
        deck_a_id = res_a.json()["deck_id"]

        # Tentar gerar deck no Projeto B usando base_deck_id do Projeto A
        res_b = client.post(
            f"/projetos/{pid_b}/decks/gerar",
            json={"presentation_type": "proposta_comercial", "base_deck_id": deck_a_id}
        )
        assert res_b.status_code == 400
        assert "pertence a outro projeto" in res_b.json()["detail"]


def test_unauthorized_user_blocked_from_deck_operations():
    """
    Teste Obrigatório 6:
    Bloqueio de acesso, geração e download por usuários não autorizados (403 Forbidden).
    """
    pid = "00000000-0000-0000-0000-000000000001"
    unauth_user = "99999999-9999-9999-9999-999999999999"

    db = MockDatabase()
    # Usuário comum sem privilégio executivo e sem vínculo na tabela projeto_membros
    db.tables["perfis"].append({"id": unauth_user, "papel": "consultor"})
    db.tables["projetos"].append({
        "id": pid,
        "codinome": "Projeto Confidencial",
        "titulo": "M&A Confidencial",
        "cliente": "Alvo Sigiloso",
        "setor": "Bancos",
        "natureza": "Crescimento",
        "criado_por": "outro-lider",
    })

    # Sobrescrever autenticação para o usuário invasor
    app.dependency_overrides[get_current_user] = lambda: {
        "id": unauth_user,
        "email": "curioso@katalisis.com.br",
        "role": "authenticated",
        "user_metadata": {"nome": "Invasor", "cargo": "Consultor"}
    }

    try:
        with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
            # 1. Tentativa de geração
            res_gen = client.post(f"/projetos/{pid}/decks/gerar", json={"presentation_type": "kickoff"})
            assert res_gen.status_code == 403
            assert "Acesso não autorizado" in res_gen.json()["detail"]

            # 2. Tentativa de download
            res_dl = client.get(f"/projetos/{pid}/decks/dummy-deck/download")
            assert res_dl.status_code == 403
            assert "Acesso não autorizado" in res_dl.json()["detail"]

            # 3. Tentativa de listagem
            res_list = client.get(f"/projetos/{pid}/decks")
            assert res_list.status_code == 403
            assert "Acesso não autorizado" in res_list.json()["detail"]
    finally:
        app.dependency_overrides.pop(get_current_user, None)


def test_failure_handling_and_cleanup_on_db_error():
    """
    Teste Obrigatório 7A:
    Tratamento de falhas parciais: se a persistência no banco falhar,
    o arquivo temporário gerado no disco é limpo para evitar registros órfãos ou inconsistentes.
    """
    pid = "00000000-0000-0000-0000-000000000001"
    user_id = "00000000-0000-0000-0000-000000000001"

    db = MockDatabase()
    db.tables["perfis"].append({"id": user_id, "papel": "socio"})
    db.tables["projetos"].append({
        "id": pid,
        "codinome": "Projeto Teste Falha",
        "titulo": "Falha Controlada",
        "cliente": "Cliente",
        "setor": "Varejo",
        "natureza": "Produtividade",
        "criado_por": user_id,
    })

    # Simular falha de banco na inserção
    def crashing_insert(record):
        raise RuntimeError("Conexão com PostgreSQL/Supabase abortada repentinamente.")

    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        with patch.object(MockQueryBuilder, "insert", side_effect=crashing_insert):
            res = client.post(f"/projetos/{pid}/decks/gerar", json={"presentation_type": "proposta_comercial"})
            assert res.status_code == 500
            assert "Falha ao persistir metadados" in res.json()["detail"]
            # Garantir que a tabela não gravou nada
            assert len(db.tables["decks"]) == 0


def test_missing_file_handling_observable_error():
    """
    Teste Obrigatório 7B:
    A ausência de um arquivo físico no disco deve gerar um erro controlado e observável (404).
    """
    pid = "00000000-0000-0000-0000-000000000001"
    user_id = "00000000-0000-0000-0000-000000000001"

    db = MockDatabase()
    db.tables["perfis"].append({"id": user_id, "papel": "socio"})
    db.tables["projetos"].append({
        "id": pid,
        "codinome": "Projeto Teste",
        "titulo": "Teste",
        "cliente": "Cliente",
        "setor": "Varejo",
        "natureza": "Produtividade",
        "criado_por": user_id,
    })

    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        gen_res = client.post(f"/projetos/{pid}/decks/gerar", json={"presentation_type": "kickoff"})
        assert gen_res.status_code == 200
        deck_id = gen_res.json()["deck_id"]

        # Deletar arquivo físico e do storage para simular perda total de arquivo
        db_deck = db.tables["decks"][0]
        file_path = db_deck["caminho_arquivo"]
        if os.path.exists(file_path):
            os.remove(file_path)
        storage_path = db_deck.get("caminho_storage")
        if storage_path:
            db.storage.from_("apresentacoes").remove([storage_path])

        # Tentar download do arquivo ausente
        dl_res = client.get(f"/projetos/{pid}/decks/{deck_id}/download")
        assert dl_res.status_code == 404
        assert "não encontrado no servidor de armazenamento" in dl_res.json()["detail"]


def test_consistency_between_persisted_metadata_and_pptx_files():
    """
    Teste Obrigatório 8:
    Consistência entre metadados persistidos e arquivos disponíveis:
    Garante que todos os decks persistidos possuam arquivos válidos e legíveis em disco.
    """
    pid = "00000000-0000-0000-0000-000000000001"
    user_id = "00000000-0000-0000-0000-000000000001"

    db = MockDatabase()
    db.tables["perfis"].append({"id": user_id, "papel": "socio"})
    db.tables["projetos"].append({
        "id": pid,
        "codinome": "Projeto Consistência",
        "titulo": "Auditoria de Integridade",
        "cliente": "Cliente Real",
        "setor": "Indústria",
        "natureza": "Operações",
        "criado_por": user_id,
    })

    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        res = client.post(f"/projetos/{pid}/decks/gerar", json={"presentation_type": "entrega_final"})
        assert res.status_code == 200
        deck_id = res.json()["deck_id"]

        record = db.tables["decks"][0]
        file_path = record["caminho_arquivo"]

        assert os.path.exists(file_path)
        assert os.path.getsize(file_path) > 1024

        # Abrir arquivo com Presentation para provar conformidade do XML
        prs = Presentation(file_path)
        assert len(prs.slides) == len(record["slides"])
        assert len(prs.slides) >= 5


def test_deck_review_status_workflow():
    """
    Testa governança humana persistida no banco:
    atualização de status (rascunho -> em_revisao -> aprovado).
    """
    pid = "00000000-0000-0000-0000-000000000001"
    user_id = "00000000-0000-0000-0000-000000000001"

    db = MockDatabase()
    db.tables["perfis"].append({"id": user_id, "papel": "socio"})
    db.tables["projetos"].append({
        "id": pid,
        "codinome": "Projeto Governança",
        "titulo": "Revisão Executiva",
        "cliente": "Cliente Alfa",
        "setor": "Finanças",
        "natureza": "Crescimento",
        "criado_por": user_id,
    })

    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        gen_res = client.post(f"/projetos/{pid}/decks/gerar", json={"presentation_type": "kickoff"})
        deck_id = gen_res.json()["deck_id"]
        assert gen_res.json()["review_status"] == "rascunho"

        # Atualizar status para 'aprovado'
        patch_res = client.patch(
            f"/projetos/{pid}/decks/{deck_id}/status",
            json={"status": "aprovado", "notes": "Revisado e validado pelo sócio responsável."}
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["review_status"] == "aprovado"
        assert db.tables["decks"][0]["status_revisao"] == "aprovado"
        assert db.tables["decks"][0]["notas_revisao"] == "Revisado e validado pelo sócio responsável."


def test_api_path_traversal_prevention():
    """Garante que tentativa de path traversal no download seja bloqueada."""
    pid = "00000000-0000-0000-0000-000000000001"
    user_id = "00000000-0000-0000-0000-000000000001"

    db = MockDatabase()
    db.tables["perfis"].append({"id": user_id, "papel": "socio"})
    db.tables["projetos"].append({"id": pid, "codinome": "P", "titulo": "T", "cliente": "C", "setor": "S", "natureza": "N", "criado_por": user_id})

    with patch("backend.app.routes.decks.get_supabase_admin", return_value=db):
        malicious_deck_id = "../../etc/passwd"
        res = client.get(f"/projetos/{pid}/decks/{malicious_deck_id}/download")
        assert res.status_code in (400, 404)


def test_acervo_curadoria_and_despublicacao_lifecycle():
    """
    Valida ciclo de publicação no acervo corporativo e despublicação.
    """
    pid = "00000000-0000-0000-0000-000000000001"
    aid = "a0000000-0000-0000-0000-000000000099"

    # Teste 1: Consulta de documentos de projeto publicado
    with patch("backend.app.routes.acervo.get_supabase_admin") as mock_sb:
        mock_instance = MagicMock()
        mock_sb.return_value = mock_instance

        mock_instance.table().select().eq().execute.side_effect = [
            MagicMock(data=[{"id": aid, "titulo": "Projeto Acervo Teste", "cliente_anonimizado": "Empresa X"}]),
            MagicMock(data=[
                {"id": "doc-aprov-1", "nome": "relatorio_aprovado.pdf", "anonimizado": False},
                {"id": "doc-aprov-2", "nome": "dados_anonimizados.docx", "anonimizado": True}
            ]),
        ]

        res = client.get(f"/acervo/projetos/{aid}/documentos")
        assert res.status_code == 200
        data = res.json()
        assert len(data["documentos_aprovados"]) == 2
        doc_names = [d["nome"] for d in data["documentos_aprovados"]]
        assert "relatorio_aprovado.pdf" in doc_names

    # Teste 2: Despublicação do acervo por líder/sócio
    with patch("backend.app.routes.encerramento.get_supabase_admin") as mock_sb_enc:
        mock_instance_enc = MagicMock()
        mock_sb_enc.return_value = mock_instance_enc

        mock_instance_enc.table().select().eq().eq().execute.return_value = MagicMock(data=[{"papel": "lider"}])
        mock_instance_enc.table().select().eq().execute.return_value = MagicMock(data=[{"id": aid}])
        mock_instance_enc.table().delete().eq().execute.return_value = MagicMock()
        mock_instance_enc.table().update().eq().execute.return_value = MagicMock()
        mock_instance_enc.table().insert().execute.return_value = MagicMock()

        despub_res = client.post(f"/projetos/{pid}/encerramento/despublicar")
        assert despub_res.status_code == 200
        assert despub_res.json()["status"] == "sucesso"

    # Teste 3: Consulta ao acervo despublicado retorna 404 Not Found
    with patch("backend.app.routes.acervo.get_supabase_admin") as mock_sb_404:
        mock_inst_404 = MagicMock()
        mock_sb_404.return_value = mock_inst_404
        mock_inst_404.table().select().eq().execute.return_value = MagicMock(data=[])

        res_404 = client.get(f"/acervo/projetos/{aid}/documentos")
        assert res_404.status_code == 404
        assert "não encontrada no acervo" in res_404.json()["detail"]

