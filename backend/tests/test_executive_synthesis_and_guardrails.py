"""
Suíte de testes automatizados para a Etapa 4:
Geração Aprimorada, Síntese Executiva, Citação Rastreável e Guardrails de Alucinação.
Testa a estruturação BLUF, preservação de KPIs numéricos, extração de notas de apresentador,
reconciliação de versões (v1 preliminar vs v2 homologada), recusa transparente e isolamento multi-tenant.
"""

import pytest
from unittest.mock import patch, AsyncMock
from uuid import uuid4
from fastapi.testclient import TestClient

from backend.app.services.synthesizer import ExecutiveSynthesizer, SynthesizedResponse
from backend.app.services.hybrid_search import SearchCandidate, HybridSearchService
from backend.app.evaluation.fixtures import (
    SYNTHETIC_FIXTURES,
    TEST_PROJECT_ALPHA,
    TEST_PROJECT_BETA,
    TEST_PROJECT_GAMMA
)
from backend.app.main import app


@pytest.fixture
def synthesizer():
    return ExecutiveSynthesizer()


# ==============================================================================
# 1. ESTRUTURA BLUF (BOTTOM LINE UP FRONT) E PADRÃO EXECUTIVO
# ==============================================================================
@pytest.mark.asyncio
async def test_bluf_structure_and_executive_format(synthesizer):
    """Verifica se a resposta segue a estrutura executiva BLUF com seções claras."""
    candidates = [
        SearchCandidate(
            id="c1",
            documento_id="doc-1",
            projeto_id=TEST_PROJECT_ALPHA,
            documento_nome="Deck_Kickoff_Estrategia.pptx",
            local="Slide 3",
            conteudo="A estratégia visa a liderança de mercado com expansão acelerada nos setores de biometano e bioenergia.",
            score=0.95
        )
    ]

    res = await synthesizer.synthesize("Qual é a estratégia de expansão?", TEST_PROJECT_ALPHA, candidates)

    assert isinstance(res, SynthesizedResponse)
    assert "Com base na análise documental do projeto" in res.resposta
    assert "Principais Evidências e Constatações:" in res.resposta
    assert "Deck_Kickoff_Estrategia.pptx - Slide 3" in res.resposta
    assert len(res.fontes) == 1
    assert res.fontes[0]["documento"] == "Deck_Kickoff_Estrategia.pptx (Slide 3)"
    assert "Entidades da Ontologia Katalisis Mapeadas:" in res.resposta


# ==============================================================================
# 2. PRESERVAÇÃO DE NÚMEROS, KPIS E SIGLAS TÉCNICAS
# ==============================================================================
@pytest.mark.asyncio
async def test_exact_numbers_and_kpis_preserved(synthesizer):
    """Garante que números exatos, Capex, TIR, percentuais e normas regulatórias sejam preservados."""
    candidates = [
        SearchCandidate(
            id="c2",
            documento_id="doc-2",
            projeto_id=TEST_PROJECT_ALPHA,
            documento_nome="Modelo_Financeiro_Biometano_v2_final.xlsx",
            local="Aba Premissas",
            conteudo="Capex estimado em R$ 180M com TIR de 21,4% ao ano. Resolução ANP nº 886/2022 e enquadramento no REIDI.",
            score=0.98
        )
    ]

    res = await synthesizer.synthesize("Quais os indicadores financeiros e regulação?", TEST_PROJECT_ALPHA, candidates)

    assert "R$ 180M" in res.resposta or "180" in res.resposta
    assert "21,4%" in res.resposta or "21.4%" in res.resposta
    assert "886/2022" in res.resposta
    assert "REIDI" in res.resposta


# ==============================================================================
# 3. EXTRAÇÃO DE NOTAS DO APRESENTADOR COMO DIRETRIZES ESTRATÉGICAS
# ==============================================================================
@pytest.mark.asyncio
async def test_speaker_notes_extracted_as_strategic_guidelines(synthesizer):
    """Valida a extração e distinção de notas do apresentador de slides como diretrizes táticas."""
    candidates = [
        SearchCandidate(
            id="c3",
            documento_id="doc-3",
            projeto_id=TEST_PROJECT_ALPHA,
            documento_nome="Deck_Kickoff_Estrategia.pptx",
            local="Slide 5",
            conteudo=(
                "Meta de fechamento de 3 novos contratos de offtake até Q4.\n"
                "[Notas do Apresentador]: Destacar ao comitê que a margem Ebitda é sensível à tarifa de injeção na malha dutoviária."
            ),
            score=0.92
        )
    ]

    res = await synthesizer.synthesize("Quais as notas estratégicas do deck?", TEST_PROJECT_ALPHA, candidates)

    assert "Diretrizes Estratégicas (Notas do Apresentador):" in res.resposta
    assert "Destacar ao comitê que a margem Ebitda é sensível à tarifa de injeção" in res.resposta


# ==============================================================================
# 4. RECONCILIAÇÃO DE CONFLITOS DE VERSÃO (v1 PRELIMINAR vs v2 HOMOLOGADA)
# ==============================================================================
@pytest.mark.asyncio
async def test_version_conflict_reconciliation_v1_vs_v2(synthesizer):
    """Garante a identificação de conflito de versões e a priorização da versão final homologada."""
    candidates = [
        SearchCandidate(
            id="c4_v1",
            documento_id="doc-4-v1",
            projeto_id=TEST_PROJECT_ALPHA,
            documento_nome="Modelo_Financeiro_Biometano_v1_preliminar.xlsx",
            local="Aba Premissas",
            conteudo="Versão preliminar: Capex estimado em R$ 210M, sem considerar incentivo do REIDI.",
            score=0.88,
            documento_versao="1.0"
        ),
        SearchCandidate(
            id="c4_v2",
            documento_id="doc-4-v2",
            projeto_id=TEST_PROJECT_ALPHA,
            documento_nome="Modelo_Financeiro_Biometano_v2_final.xlsx",
            local="Aba Premissas",
            conteudo="Versão final homologada: Capex otimizado para R$ 180M com benefício fiscal REIDI aprovado.",
            score=0.96,
            documento_versao="2.0_final"
        )
    ]

    res = await synthesizer.synthesize("Qual é o Capex aprovado para o projeto?", TEST_PROJECT_ALPHA, candidates)

    assert res.tem_ressalva_versao is True
    assert "Nota de Governança e Versionamento:" in res.resposta
    assert "prevalece sobre a preliminar" in res.resposta or "prevalec" in res.resposta


# ==============================================================================
# 5. RECUSA TRANSPARENTE E GUARDRAILS CONTRA ALUCINAÇÃO
# ==============================================================================
@pytest.mark.asyncio
async def test_transparent_refusal_when_no_candidates(synthesizer):
    """Verifica se perguntas sem evidências indexadas retornam recusa explícita sem inventar fatos."""
    res = await synthesizer.synthesize("Qual o faturamento da empresa em 1990?", TEST_PROJECT_ALPHA, [])

    assert not res.fontes
    assert "Não foram encontradas informações sobre 'Qual o faturamento da empresa em 1990?'" in res.resposta
    assert TEST_PROJECT_ALPHA in res.resposta


# ==============================================================================
# 6. ISOLAMENTO MULTI-TENANT ENTRE PROJETOS
# ==============================================================================
@pytest.mark.asyncio
async def test_multi_tenant_workspace_isolation(synthesizer):
    """Garante que respostas para o Projeto Beta referenciem apenas o escopo de Beta."""
    candidates_beta = [
        SearchCandidate(
            id="cb1",
            documento_id="doc-beta-1",
            projeto_id=TEST_PROJECT_BETA,
            documento_nome="Plano_Logistica_Agro_Beta.docx",
            local="Capítulo 2",
            conteudo="Estruturação da malha ferroviária no corredor Centro-Oeste para escoamento de grãos.",
            score=0.91
        )
    ]

    res = await synthesizer.synthesize("Como será o escoamento?", TEST_PROJECT_BETA, candidates_beta)

    assert TEST_PROJECT_BETA in res.resposta
    assert TEST_PROJECT_ALPHA not in res.resposta
    assert "Deck_Kickoff_Estrategia.pptx" not in res.resposta


# ==============================================================================
# 7. RESILIÊNCIA E FALLBACK QUANDO OPENAI FALHA OU TIMEOUT
# ==============================================================================
@pytest.mark.asyncio
async def test_openai_api_failure_fallback_to_deterministic(caplog):
    """Garante que falhas de rede na chamada da OpenAI ativem o modo_fallback=True com log de WARNING explicativo."""
    synth_with_key = ExecutiveSynthesizer()
    synth_with_key.api_key = "sk-live-simulated-key"

    candidates = [
        SearchCandidate(
            id="c_fall",
            documento_id="doc-fall",
            projeto_id=TEST_PROJECT_ALPHA,
            documento_nome="Relatorio_Auditoria.pdf",
            local="Página 12",
            conteudo="Conclusão da auditoria: todas as licenças operacionais foram deferidas com ressalvas mínimas.",
            score=0.90
        )
    ]

    import logging
    with caplog.at_level(logging.WARNING):
        with patch("httpx.AsyncClient.post", side_effect=Exception("Connection timeout to api.openai.com")):
            res = await synth_with_key.synthesize("Qual o resultado da auditoria?", TEST_PROJECT_ALPHA, candidates)

            assert res is not None
            assert res.modo_fallback is True
            assert res.motivo_fallback is not None
            assert "Exceção na chamada OpenAI" in res.motivo_fallback
            assert "Conclusão da auditoria" in res.resposta
            assert res.modelo_utilizado == "katalisis-deterministic-synthesizer"
            # Confirma que foi emitido log de nível WARNING
            assert any("Fallback determinístico ativado" in record.message and record.levelno == logging.WARNING for record in caplog.records)


@pytest.mark.asyncio
async def test_fallback_when_api_key_missing_or_placeholder(caplog):
    """Valida que ausência ou placeholder de API key ativa fallback determinístico com flag e log explicativo."""
    synth_no_key = ExecutiveSynthesizer()
    synth_no_key.api_key = "sk-placeholder-key"

    candidates = [
        SearchCandidate(
            id="c_no_key",
            documento_id="doc-1",
            projeto_id=TEST_PROJECT_ALPHA,
            documento_nome="Doc.pdf",
            local="Página 1",
            conteudo="Conteúdo demonstrativo para validação de chave ausente.",
            score=0.90
        )
    ]

    import logging
    with caplog.at_level(logging.WARNING):
        res = await synth_no_key.synthesize("Qual o conteúdo?", TEST_PROJECT_ALPHA, candidates)
        assert res.modo_fallback is True
        assert "placeholder" in (res.motivo_fallback or "").lower()
        assert any(record.levelno == logging.WARNING for record in caplog.records)


# ==============================================================================
# 8. TESTE DE INTEGRAÇÃO DA ROTA POST /projects/{project_id}/query
# ==============================================================================
def test_query_route_integration_with_synthesizer():
    """Valida o funcionamento do endpoint HTTP FastAPI com síntese e fontes estruturadas."""
    client = TestClient(app)

    # Simula autenticação e permissão de acesso
    headers = {"Authorization": "Bearer test-token"}
    mock_user = {"id": "test-user-uuid", "email": "consultor@katalisis.com"}

    with patch("backend.app.routes.query.get_current_user", return_value=mock_user), \
         patch("backend.app.routes.query.verify_project_membership", return_value={"id": TEST_PROJECT_ALPHA}), \
         patch("backend.app.routes.query.get_supabase_admin") as mock_db:

        mock_db.return_value.table.return_value.select.return_value.eq.return_value.execute.return_value.data = [
            {"id": "doc-1", "nome": "Plano_Estrategico.pdf", "status": "pronto"}
        ]

        payload = {
            "query": "Qual a diretriz estratégica?",
            "mode": "hybrid",
            "rerank": False
        }

        resp = client.post(f"/projects/{TEST_PROJECT_ALPHA}/query", json=payload, headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "resposta" in data
        assert "fontes" in data
        assert data["projeto_id"] == TEST_PROJECT_ALPHA
        assert "modo_fallback" in data
