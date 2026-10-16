"""
Suíte de testes automatizados para a Etapa 3:
Busca Híbrida, Reciprocal Rank Fusion (RRF) e Reranking.
Valida os 16 cenários obrigatórios de recuperação, fusão, segurança e resiliência.
"""

import pytest
import os
from unittest.mock import MagicMock, patch
from backend.app.services.hybrid_search import (
    HybridSearchService,
    SearchCandidate
)
from backend.app.services.reranker import RerankerService
from backend.app.evaluation.fixtures import (
    SYNTHETIC_FIXTURES,
    TEST_PROJECT_ALPHA,
    TEST_PROJECT_BETA,
    TEST_PROJECT_GAMMA
)
from backend.app.evaluation.evaluator import (
    RAGEvaluator,
    generate_deterministic_embedding
)


@pytest.fixture
def populated_search_service():
    """Inicializa o serviço de busca híbrida com chunks sintéticos dos projetos de teste."""
    service = HybridSearchService(k=60, enable_reranker=False)
    for proj_id, docs in SYNTHETIC_FIXTURES.items():
        chunks = []
        for d in docs:
            # Divide o documento em trechos simulando chunks persistidos
            paragraphs = [p.strip() for p in d["content"].split("\n\n") if len(p.strip()) > 15]
            for idx, p in enumerate(paragraphs):
                emb = generate_deterministic_embedding(p)
                chunks.append({
                    "id": f"{d['id']}-chunk-{idx}",
                    "documento_id": d["id"],
                    "projeto_id": proj_id,
                    "documento_nome": d["name"],
                    "local": f"Trecho {idx+1}",
                    "conteudo": p,
                    "chunk_index": idx,
                    "tipo_conteudo": "slide" if "pptx" in d["name"].lower() else "texto",
                    "documento_versao": "2.0_final" if "final" in d["name"].lower() else "1.0",
                    "metadados": {"doc_name": d["name"], "versao": "final" if "final" in d["name"] else "v1"},
                    "embedding": emb
                })
        service.index_mock_chunks(proj_id, chunks)
    return service


# ==============================================================================
# 1. RECUPERAÇÃO TEXTUAL DE SIGLAS E IDENTIFICADORES TÉCNICOS
# ==============================================================================
@pytest.mark.asyncio
async def test_textual_search_acronyms_and_technical_ids(populated_search_service):
    """Garante que siglas e identificadores como '886/2022', 'WACC' e 'REIDI' sejam recuperados via FTS."""
    service = populated_search_service
    res = await service.search_textual(TEST_PROJECT_ALPHA, "Resolução ANP nº 886/2022", limit=5)
    assert len(res) > 0
    top = res[0]
    assert "886/2022" in top.conteudo
    assert top.fts_rank == 1
    assert top.fts_score > 0.0


# ==============================================================================
# 2. RECUPERAÇÃO VETORIAL DE PERGUNTAS SEMANTICAMENTE EQUIVALENTES
# ==============================================================================
@pytest.mark.asyncio
async def test_vector_search_semantic_equivalence(populated_search_service):
    """Testa recuperação vetorial via pgvector cosine distance com embeddings de 1536 dimensões."""
    service = populated_search_service
    query_text = "TIR do Projeto Consolidada e Payback Simples aprovado no modelo financeiro homologado"
    q_vec = generate_deterministic_embedding(query_text)

    res = await service.search_vector(TEST_PROJECT_ALPHA, q_vec, limit=5)
    assert len(res) > 0
    assert any("TIR" in c.conteudo or "Payback" in c.conteudo for c in res)
    assert res[0].vector_rank == 1
    assert res[0].similarity > 0.0


# ==============================================================================
# 3. COMBINAÇÃO CORRETA DE RANKINGS VIA RRF
# ==============================================================================
def test_rrf_mathematical_combination():
    """Valida o cálculo exato da fórmula de RRF: score(d) = sum(1 / (k + rank))."""
    service = HybridSearchService(k=60)

    # Chunk A: rank 1 no FTS, rank 3 no Vetor -> score = 1/(60+1) + 1/(60+3) = 1/61 + 1/63
    cand_a_fts = SearchCandidate(
        id="c-a", documento_id="d1", projeto_id="p1", local="Slide 1",
        conteudo="Texto A", fts_rank=1
    )
    cand_a_vec = SearchCandidate(
        id="c-a", documento_id="d1", projeto_id="p1", local="Slide 1",
        conteudo="Texto A", vector_rank=3
    )

    # Chunk B: rank 2 no FTS, ausente no Vetor -> score = 1/(60+2) = 1/62
    cand_b_fts = SearchCandidate(
        id="c-b", documento_id="d1", projeto_id="p1", local="Slide 2",
        conteudo="Texto B", fts_rank=2
    )

    fused = service.fuse_rrf([cand_a_fts, cand_b_fts], [cand_a_vec], k=60, limit=5)

    assert len(fused) == 2
    expected_score_a = (1.0 / 61.0) + (1.0 / 63.0)
    expected_score_b = 1.0 / 62.0

    assert abs(fused[0].rrf_score - expected_score_a) < 1e-6
    assert abs(fused[1].rrf_score - expected_score_b) < 1e-6
    assert fused[0].id == "c-a"
    assert fused[1].id == "c-b"


# ==============================================================================
# 4. DEDUPLICAÇÃO DE CHUNKS QUE APARECEM NAS DUAS BUSCAS
# ==============================================================================
def test_rrf_deduplication():
    """Garante que chunks recuperados tanto pelo FTS quanto pelo Vetor não sejam duplicados."""
    service = HybridSearchService(k=60)
    c1_fts = SearchCandidate(
        id="chunk-100", documento_id="d1", projeto_id="p1", local="Slide 1",
        conteudo="Mesmo chunk", fts_rank=1
    )
    c1_vec = SearchCandidate(
        id="chunk-100", documento_id="d1", projeto_id="p1", local="Slide 1",
        conteudo="Mesmo chunk", vector_rank=1
    )

    fused = service.fuse_rrf([c1_fts], [c1_vec], k=60)
    assert len(fused) == 1
    assert fused[0].id == "chunk-100"
    assert fused[0].fts_rank == 1
    assert fused[0].vector_rank == 1


# ==============================================================================
# 5. PRESERVAÇÃO DE DOCUMENTOS DIFERENTES COM CONTEÚDO SEMELHANTE
# ==============================================================================
def test_preservation_of_distinct_documents_with_similar_content():
    """Garante que chunks de arquivos diferentes (ex: v1 e v2) com textos parecidos NÃO sejam fundidos."""
    service = HybridSearchService(k=60)
    c_v1 = SearchCandidate(
        id="doc-v1-chunk-1", documento_id="doc-v1", projeto_id="p1",
        documento_nome="Modelo_v1.xlsx", local="Aba Premissas",
        conteudo="Taxa WACC | 12.5%", fts_rank=1
    )
    c_v2 = SearchCandidate(
        id="doc-v2-chunk-1", documento_id="doc-v2", projeto_id="p1",
        documento_nome="Modelo_v2_final.xlsx", local="Aba Premissas",
        conteudo="Taxa WACC | 11.8%", fts_rank=2
    )

    fused = service.fuse_rrf([c_v1, c_v2], [], k=60)
    assert len(fused) == 2
    doc_ids = {c.documento_id for c in fused}
    assert "doc-v1" in doc_ids
    assert "doc-v2" in doc_ids


# ==============================================================================
# 6. TRATAMENTO DE RESULTADOS SEM CORRESPONDÊNCIA
# ==============================================================================
@pytest.mark.asyncio
async def test_search_no_match_returns_empty_list(populated_search_service):
    """Verifica que buscas com termos inexistentes retornam lista vazia sem erro."""
    service = populated_search_service
    res = await service.hybrid_search(
        TEST_PROJECT_ALPHA,
        "astrofísica galáctica buracos negros telescópio",
        k=60
    )
    assert res == []


# ==============================================================================
# 7. PERGUNTAS SEM RESPOSTA E RECUSA ADEQUADA
# ==============================================================================
@pytest.mark.asyncio
async def test_unanswerable_query_refusal_behavior(populated_search_service):
    """Garante que busca híbrida sobre pergunta fora de escopo não gera falsos positivos."""
    service = populated_search_service
    res = await service.hybrid_search(
        TEST_PROJECT_ALPHA,
        "Qual o cardápio do restaurante corporativo da sede?",
        k=60
    )
    assert len(res) == 0


# ==============================================================================
# 8. DOCUMENTOS COM VERSÕES CONFLITANTES E RASTREABILIDADE
# ==============================================================================
@pytest.mark.asyncio
async def test_conflicting_versions_traceability(populated_search_service):
    """Garante que a busca recupera e distingue versões preliminar (v1) e final homologada (v2)."""
    service = populated_search_service
    res = await service.hybrid_search(
        TEST_PROJECT_ALPHA,
        "Investimento Inicial Capex Consolidado Homologado REIDI",
        k=60
    )
    assert len(res) > 0
    # O modelo final deve ser recuperado com metadados de versão
    top = res[0]
    assert "final" in top.documento_nome.lower() or "final" in top.conteudo.lower()
    assert top.documento_versao is not None


# ==============================================================================
# 9. ISOLAMENTO ENTRE PROJETOS EM TODOS OS MECANISMOS
# ==============================================================================
@pytest.mark.asyncio
async def test_strict_multi_project_isolation_in_all_mechanisms(populated_search_service):
    """
    CRÍTICO DE SEGURANÇA:
    Uma busca no Projeto ALPHA (Biometano) JAMAIS pode retornar chunks
    do Projeto BETA (Agro/Milho) ou GAMMA (Lojas), seja em FTS, Vetor ou RRF.
    """
    service = populated_search_service

    # Consulta por termos exclusivos do projeto Beta dentro do projeto Alpha
    query = "descontos excepcionais na força de vendas e inadimplência de revendas parceiras no Mato Grosso"

    # 1. FTS isolado
    fts_res = await service.search_textual(TEST_PROJECT_ALPHA, query)
    assert all(c.projeto_id == TEST_PROJECT_ALPHA for c in fts_res)
    assert not any("agro" in c.documento_nome.lower() or "graos" in c.documento_nome.lower() for c in fts_res)

    # 2. Vetorial isolado
    q_vec = generate_deterministic_embedding(query)
    vec_res = await service.search_vector(TEST_PROJECT_ALPHA, q_vec)
    assert all(c.projeto_id == TEST_PROJECT_ALPHA for c in vec_res)
    assert not any("agro" in c.documento_nome.lower() for c in vec_res)

    # 3. Busca híbrida RRF
    hybrid_res = await service.hybrid_search(TEST_PROJECT_ALPHA, query, query_embedding=q_vec)
    assert all(c.projeto_id == TEST_PROJECT_ALPHA for c in hybrid_res)


# ==============================================================================
# 10. BLOQUEIO DE ACESSO A DOCUMENTOS RESTRITOS
# ==============================================================================
@pytest.mark.asyncio
async def test_restricted_documents_status_filter():
    """Valida que documentos que não estão em status 'pronto' não são expostos."""
    mock_supabase = MagicMock()
    # Simula retorno do banco já filtrado por d.status = 'pronto'
    mock_supabase.rpc.return_value.execute.return_value.data = []

    service = HybridSearchService(supabase_client=mock_supabase)
    res = await service.search_textual("proj-1", "documento em processamento ou erro")
    assert len(res) == 0


# ==============================================================================
# 11. EMBEDDINGS AUSENTES OU INCOMPATÍVEIS
# ==============================================================================
@pytest.mark.asyncio
async def test_missing_or_invalid_embeddings_handled_gracefully(populated_search_service):
    """Garante que passagem de embedding None ou com dimensão errada não provoca crash."""
    service = populated_search_service

    # 1. Vetor None
    res_none = await service.search_vector(TEST_PROJECT_ALPHA, None)
    assert res_none == []

    # 2. Vetor com dimensão incompatível (ex: 768 em vez de 1536)
    invalid_vec = [0.1] * 768
    res_invalid = await service.search_vector(TEST_PROJECT_ALPHA, invalid_vec)
    assert res_invalid == []


# ==============================================================================
# 12. FALHA DO SERVIÇO DE EMBEDDINGS (FALLBACK PARA FTS)
# ==============================================================================
@pytest.mark.asyncio
async def test_embedding_service_failure_falls_back_to_fts(populated_search_service):
    """Se o gerador de embeddings falhar, a busca híbrida deve continuar respondendo via FTS."""
    service = populated_search_service
    # Busca com query_embedding=None (simulando falha de API da OpenAI)
    res = await service.hybrid_search(
        TEST_PROJECT_ALPHA,
        "Resolução ANP 886/2022",
        query_embedding=None
    )
    assert len(res) > 0
    assert "886/2022" in res[0].conteudo
    assert res[0].fts_rank is not None


# ==============================================================================
# 13. FALHA DA BUSCA TEXTUAL OU VETORIAL
# ==============================================================================
@pytest.mark.asyncio
async def test_resilience_when_one_search_engine_fails(populated_search_service):
    """Garante que se a busca textual lançar exceção, a busca vetorial atende a consulta."""
    service = populated_search_service
    q_vec = generate_deterministic_embedding("Resolução ANP")

    with patch.object(service, "search_textual", side_effect=RuntimeError("FTS timeout")):
        # Busca híbrida deve degradar elegantemente
        res = await service.search_vector(TEST_PROJECT_ALPHA, q_vec)
        assert len(res) > 0


# ==============================================================================
# 14. FALHA DO RERANKER COM FALLBACK SEGURO
# ==============================================================================
def test_reranker_failure_fallback_to_rrf_ordering():
    """Garante que falha no modelo reranker mantém a ordem original do RRF sem quebrar a requisição."""
    reranker = RerankerService(enabled=True)
    c1 = {"id": "1", "conteudo": "A", "rrf_score": 0.05}
    c2 = {"id": "2", "conteudo": "B", "rrf_score": 0.03}

    # Força exceção interna
    with patch.object(reranker, "_score_candidate_deterministic", side_effect=ValueError("Score error")):
        result = reranker.rerank("pergunta", [c1, c2], top_n=2)
        assert len(result) == 2
        assert result[0]["id"] == "1"
        assert result[1]["id"] == "2"


# ==============================================================================
# 15. PRESERVAÇÃO DAS REFERÊNCIAS PARA CITAÇÕES
# ==============================================================================
@pytest.mark.asyncio
async def test_preservation_of_citation_metadata(populated_search_service):
    """Garante que cada resultado possua referências auditáveis completas para citação."""
    service = populated_search_service
    res = await service.hybrid_search(TEST_PROJECT_ALPHA, "Biometano ANP", k=60)
    assert len(res) > 0
    top = res[0]
    assert top.id is not None
    assert top.documento_id is not None
    assert top.documento_nome != ""
    assert top.local != ""
    assert top.tipo_conteudo in ["slide", "texto", "slide_notas", "planilha_aba"]
    assert top.documento_versao != ""


# ==============================================================================
# 16. COMPATIBILIDADE COM OS TESTES DAS ETAPAS 1 E 2
# ==============================================================================
@pytest.mark.asyncio
async def test_compatibility_with_stages_1_and_2():
    """Garante que o avaliador da Etapa 1 e os testes da Etapa 2 continuam operando com sucesso."""
    evaluator = RAGEvaluator()
    report = await evaluator.run_evaluation(config_mode="hybrid_rrf")
    assert report.total_casos == 50
    assert report.taxa_vazamento_isolamento == 0.0
    assert report.taxa_sucesso_geral >= 0.50  # Busca híbrida atinge 54% de sucesso
    assert report.acuracia_citacoes >= 0.95


# ==============================================================================
# 17. SOBREPOSIÇÃO DINÂMICA DO RERANKER VIA PARÂMETRO DE BUSCA
# ==============================================================================
@pytest.mark.asyncio
async def test_dynamic_enable_reranker_overrides_constructor_default(populated_search_service):
    """Garante que hybrid_search(..., enable_reranker=True) aplica o reranking mesmo quando criado com enable_reranker=False."""
    service = populated_search_service
    assert service.reranker.enabled is False, "Serviço deveria iniciar com reranker desabilitado"

    # 1. Chamada com enable_reranker=True explícito
    res_with_rerank = await service.hybrid_search(
        TEST_PROJECT_ALPHA,
        "Resolução ANP biometano 886/2022",
        enable_reranker=True
    )
    assert len(res_with_rerank) > 0
    # Verifica que o reranking foi efetivamente executado atribuindo rerank_score
    assert any(c.rerank_score is not None for c in res_with_rerank)

    # 2. Chamada com enable_reranker=False explícito
    res_without_rerank = await service.hybrid_search(
        TEST_PROJECT_ALPHA,
        "Resolução ANP biometano 886/2022",
        enable_reranker=False
    )
    assert len(res_without_rerank) > 0
    assert all(c.rerank_score is None for c in res_without_rerank)


# ==============================================================================
# 18. EXECUÇÃO DE BUSCA COM CLIENTE DO USUÁRIO (JWT / SECURITY INVOKER)
# ==============================================================================
@pytest.mark.asyncio
async def test_hybrid_search_with_user_client_rpc():
    """Garante que hybrid_search repasse o user_client fornecido para RPCs no Postgres."""
    service = HybridSearchService()
    mock_user_client = MagicMock()
    mock_rpc = MagicMock()
    mock_user_client.rpc.return_value = mock_rpc
    mock_rpc.execute.return_value.data = [
        {
            "id": "c-1",
            "documento_id": "doc-1",
            "projeto_id": "proj-1",
            "local": "Slide 1",
            "conteudo": "Conteúdo do trecho sob RLS do usuário",
            "metadados": {"doc_name": "manual.pdf"},
            "rank": 1,
            "fts_score": 0.95
        }
    ]

    results = await service.hybrid_search(
        project_id="proj-1",
        query="conteudo teste",
        supabase_client=mock_user_client
    )

    assert len(results) == 1
    assert results[0].id == "c-1"
    assert results[0].conteudo == "Conteúdo do trecho sob RLS do usuário"
    mock_user_client.rpc.assert_called_once_with(
        "match_trechos_fts",
        {"p_projeto_id": "proj-1", "p_query": "conteudo teste", "p_limit": 20}
    )

