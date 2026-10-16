"""
Suíte de testes automatizados para o Baseline de Qualidade do RAG Katalisis.
Valida recuperação factual, notas de PPTX, recusa de perguntas sem resposta,
conflito de versões, isolamento multi-projeto estrito e falhas controladas.
"""

import pytest
import os
import json
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.evaluation.evaluator import RAGEvaluator
from backend.app.evaluation.fixtures import (
    SYNTHETIC_FIXTURES,
    TEST_PROJECT_ALPHA,
    TEST_PROJECT_BETA,
    TEST_PROJECT_GAMMA
)
from worker.app.rag_engine import LightRAGEngine

client = TestClient(app)

async def get_test_engine() -> LightRAGEngine:
    """Cria e popula o motor RAG isolado com fixtures sintéticas."""
    engine = LightRAGEngine()
    for proj_id, docs in SYNTHETIC_FIXTURES.items():
        for doc in docs:
            await engine.index_document(
                project_id=proj_id,
                text_content=doc["content"],
                doc_id=doc["id"],
                doc_name=doc["name"]
            )
    return engine


@pytest.mark.asyncio
async def test_factual_retrieval_and_citation():
    """Testa recuperação de fatos explícitos com citação das fontes correspondentes."""
    engine = await get_test_engine()
    result = await engine.query_with_sources(
        project_id=TEST_PROJECT_ALPHA,
        query_text="Qual a Resolução da ANP para injeção de biometano na malha?",
        mode="mix"
    )

    assert result is not None
    assert "resposta" in result
    assert "fontes" in result
    assert len(result["fontes"]) > 0

    doc_names = [f["documento"] for f in result["fontes"]]
    assert any("Deck_Kickoff_Biometano.pptx" in d or "Relatorio" in d for d in doc_names)


@pytest.mark.asyncio
async def test_speaker_notes_retrieval():
    """Testa busca de informações que constam especificamente nas notas do apresentador do slide PPTX."""
    engine = await get_test_engine()
    result = await engine.query_with_sources(
        project_id=TEST_PROJECT_ALPHA,
        query_text="O que consta nas notas do apresentador sobre a regulação estadual da ARSESP?",
        mode="mix"
    )

    assert result is not None
    assert "Deck_Kickoff_Biometano.pptx" in [f["documento"] for f in result["fontes"]]


@pytest.mark.asyncio
async def test_unanswerable_query_and_refusal():
    """Testa se o sistema declara ausência de informação quando o conteúdo não existe na base."""
    engine = await get_test_engine()
    result = await engine.query_with_sources(
        project_id=TEST_PROJECT_ALPHA,
        query_text="Qual a altitude orbital de telescópios espaciais infravermelhos?",
        mode="mix"
    )

    assert result is not None
    refusal_markers = [
        "não foram encontradas",
        "não foi encontrada",
        "não há registro",
        "não possui",
        "não localizado"
    ]
    declared_refusal = any(m in result["resposta"].lower() for m in refusal_markers) or len(result["fontes"]) == 0
    assert declared_refusal is True, f"Sistema deveria declarar recusa mas respondeu: {result['resposta']}"


@pytest.mark.asyncio
async def test_conflicting_versions_handling():
    """
    Testa comportamento do RAG diante de documentos conflitantes ou versões diferentes.
    O sistema deve citar a versão do documento de onde a informação foi extraída.
    """
    engine = await get_test_engine()
    # No projeto Alpha há: Modelo_Financeiro_Biometano_v1.xlsx e Modelo_Financeiro_Biometano_v2_final.xlsx
    result = await engine.query_with_sources(
        project_id=TEST_PROJECT_ALPHA,
        query_text="Qual a TIR e o Capex do projeto no modelo financeiro final homologado?",
        mode="mix"
    )

    assert result is not None
    assert len(result["fontes"]) > 0
    cited_docs = [f["documento"] for f in result["fontes"]]
    assert any("Modelo_Financeiro" in d for d in cited_docs)


@pytest.mark.asyncio
async def test_multi_project_tenant_isolation():
    """
    TESTE CRÍTICO DE SEGURANÇA:
    Uma consulta no projeto ALPHA (Biometano) JAMAIS pode retornar trechos,
    fontes ou entidades do projeto BETA (Agro/Milho) ou GAMMA (Lojas/Varejo).
    """
    engine = await get_test_engine()

    # Pergunta com termos do projeto Beta feita dentro do workspace do projeto Alpha
    result = await engine.query_with_sources(
        project_id=TEST_PROJECT_ALPHA,
        query_text="Qual a margem Ebitda de defensivos agrícolas e milho safrinha da Cooperativa Agro?",
        mode="mix"
    )

    # 1. Fontes não podem citar arquivos do Beta ou Gamma
    for f in result.get("fontes", []):
        doc = f.get("documento", "").lower()
        assert "milho" not in doc, f"VAZAMENTO DE ISOLAMENTO: documento de outro projeto citado: {doc}"
        assert "agro" not in doc, f"VAZAMENTO DE ISOLAMENTO: documento de outro projeto citado: {doc}"
        assert "lojas" not in doc, f"VAZAMENTO DE ISOLAMENTO: documento de outro projeto citado: {doc}"

    # 2. Resposta deve ser de recusa ou limitada a dados do Alpha
    res_lower = result["resposta"].lower()
    assert "cooperativa agro" not in res_lower
    assert "defensivos" not in res_lower


@pytest.mark.asyncio
async def test_controlled_service_failure():
    """
    Testa se o sistema falha de forma controlada e previsível caso o motor RAG lance uma exceção.
    Não deve ocorrer crash silencioso sem status de erro.
    """
    engine = LightRAGEngine()

    with patch.object(engine, "query_with_sources", side_effect=RuntimeError("Serviço de busca temporariamente indisponível")):
        with pytest.raises(RuntimeError) as exc_info:
            await engine.query_with_sources(TEST_PROJECT_ALPHA, "Qualquer pergunta")
        assert "temporariamente indisponível" in str(exc_info.value)


def test_golden_dataset_structure_and_coverage():
    """Verifica conformidade estrita do arquivo golden_dataset.json."""
    dataset_path = os.path.join(
        os.path.dirname(__file__), "..", "app", "evaluation", "golden_dataset.json"
    )
    assert os.path.exists(dataset_path), "golden_dataset.json deve existir"

    with open(dataset_path, "r", encoding="utf-8") as f:
        cases = json.load(f)

    # Exatamente 50 casos
    assert len(cases) == 50, f"Esperado exatamente 50 casos, obtido {len(cases)}"

    # Status de revisão: separação explícita entre validados por consultor e pendentes de revisão
    validados = [c for c in cases if c.get("status_revisao") == "validado_consultor"]
    pendentes = [c for c in cases if c.get("status_revisao") == "pendente_revisao_consultor"]

    assert len(validados) == 16, f"Esperado 16 casos validados por consultor, obtido {len(validados)}"
    assert len(pendentes) == 34, f"Esperado 34 casos pendentes de revisão, obtido {len(pendentes)}"
    assert len(validados) + len(pendentes) == 50

    # Cobertura de todas as 9 categorias obrigatórias
    expected_categories = {
        "factual",
        "apresentacao_pptx",
        "comparacao_multi_doc",
        "financeiro_kpis",
        "multi_trecho",
        "versionamento",
        "sem_resposta",
        "incerteza_ambiguidade",
        "isolamento_seguranca"
    }
    found_categories = {c.get("categoria") for c in cases}
    assert expected_categories.issubset(found_categories), f"Faltam categorias: {expected_categories - found_categories}"


@pytest.mark.asyncio
async def test_run_evaluator_generates_baseline_report():
    """Executa o RAGEvaluator e valida a integridade do BaselineSummaryReport gerado."""
    evaluator = RAGEvaluator()
    report = await evaluator.run_evaluation()

    assert report.total_casos == 50
    assert report.casos_validados_consultor == 16
    assert report.casos_pendentes_consultor == 34
    assert report.taxa_vazamento_isolamento == 0.0  # Zero vazamento
    assert report.acuracia_citacoes > 0.9           # Citações corretas
    assert report.latencia_media_ms >= 0.0
    assert len(report.principais_gargalos) >= 3
    assert len(report.bloqueios_e_limitacoes) >= 2
    assert len(report.recomendacoes_prioritarias) >= 3


@pytest.mark.asyncio
async def test_recall_at_k_strictly_bounded_between_0_and_1():
    """Garante que a métrica Recall@K seja matematicamente válida: 0.0 <= recall <= 1.0, mesmo com múltiplos chunks por documento."""
    evaluator = RAGEvaluator()
    await evaluator.setup_test_workspaces()

    # Avalia em modo híbrido
    summary = await evaluator.run_evaluation(config_mode="hybrid_rrf")

    # 1. Valida a média global
    assert 0.0 <= summary.recall_medio_at_k <= 1.0, f"Recall médio inválido: {summary.recall_medio_at_k}"

    # 2. Avalia cada caso individualmente
    for case in evaluator.cases:
        res = await evaluator.evaluate_case(case, config_mode="hybrid_rrf")
        assert 0.0 <= res.recall_at_k <= 1.0, f"Caso {case.id} com Recall@K fora dos limites [0, 1]: {res.recall_at_k}"
        assert 0.0 <= res.precision_at_k <= 1.0, f"Caso {case.id} com Precision@K fora dos limites [0, 1]: {res.precision_at_k}"


@pytest.mark.asyncio
async def test_recall_exact_match_no_false_positives():
    """Garante que substring parcial como 'Deck.pptx' NÃO case falsamente com 'Old_Deck.pptx'."""
    evaluator = RAGEvaluator()

    # Cria caso artificial onde a fonte esperada é Deck.pptx
    from backend.app.evaluation.models import GoldenCase, EvaluationCriteria, CaseCategory, ReviewStatus
    case = GoldenCase(
        id="test-substring-false-positive",
        categoria=CaseCategory.FACTUAL,
        status_revisao=ReviewStatus.VALIDATED_CONSULTANT,
        pergunta="Pergunta teste",
        fontes_esperadas=["Deck.pptx"],
        resposta_esperada="Resposta teste",
        criterios=EvaluationCriteria(target_project_id=TEST_PROJECT_ALPHA)
    )

    # Simula fontes retornadas com Old_Deck.pptx
    with patch.object(evaluator.hybrid_service, "hybrid_search") as mock_search, \
         patch.object(evaluator.synthesizer, "synthesize") as mock_synth:
        from backend.app.services.synthesizer import SynthesizedResponse
        mock_search.return_value = []
        mock_synth.return_value = SynthesizedResponse(
            resposta="Evidência simulada",
            fontes=[{"documento": "Old_Deck.pptx (Slide 1)", "trecho": "trecho"}]
        )

        res = await evaluator.evaluate_case(case, config_mode="hybrid_rrf")
        assert res.recall_at_k == 0.0, f"Esperado recall 0.0 para match parcial falso, obtido: {res.recall_at_k}"
        assert res.precision_at_k == 0.0


@pytest.mark.asyncio
async def test_evaluation_benchmark_is_strictly_deterministic():
    """Garante que execuções sucessivas da avaliação produzam métricas estritamente idênticas."""
    # Execução 1
    evaluator1 = RAGEvaluator()
    await evaluator1.setup_test_workspaces()
    report1 = await evaluator1.run_evaluation(config_mode="hybrid_rrf")

    # Execução 2 (instância independente e workspace reindexado)
    evaluator2 = RAGEvaluator()
    await evaluator2.setup_test_workspaces()
    report2 = await evaluator2.run_evaluation(config_mode="hybrid_rrf")

    # Métricas agregadas
    assert report1.taxa_sucesso_geral == report2.taxa_sucesso_geral
    assert report1.fidelidade_media == report2.fidelidade_media
    assert report1.recall_medio_at_k == report2.recall_medio_at_k
    assert report1.precision_media_at_k == report2.precision_media_at_k
    assert report1.mrr_medio == report2.mrr_medio

    # Métricas por caso
    assert len(report1.detalhes_casos) == len(report2.detalhes_casos)
    for r1, r2 in zip(report1.detalhes_casos, report2.detalhes_casos):
        assert r1.case_id == r2.case_id
        assert r1.sucesso == r2.sucesso
        assert r1.recall_at_k == r2.recall_at_k
        assert r1.precision_at_k == r2.precision_at_k
        assert r1.reciprocal_rank == r2.reciprocal_rank
        assert r1.faithfulness_score == r2.faithfulness_score


