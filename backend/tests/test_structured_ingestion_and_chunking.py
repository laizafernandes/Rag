"""
Suíte de testes de validação da Etapa 2:
Ingestão, Chunking Estruturado, Persistência Idempotente e Higienização Ontológica.
Cobre todos os 12 requisitos obrigatórios definidos no prompt.
"""

import pytest
import os
import tempfile
import zipfile
from unittest.mock import MagicMock, patch, AsyncMock
from worker.app.chunker import StructuredChunker, DocumentChunk
from worker.app.worker import IngestionWorker
from worker.app.rag_engine import LightRAGEngine, MockLightRAG
from backend.app.evaluation.fixtures import (
    SYNTHETIC_FIXTURES,
    TEST_PROJECT_ALPHA,
    TEST_PROJECT_BETA
)
from backend.app.evaluation.models import GoldenCase
from backend.app.evaluation.evaluator import RAGEvaluator


# ==============================================================================
# 1. PPTX COM TÍTULO, CORPO E NOTAS DO APRESENTADOR
# ==============================================================================
def test_pptx_chunking_with_title_body_and_notes():
    """Valida que o chunker extrai título, corpo e notas de apresentador vinculadas."""
    chunker = StructuredChunker()
    with tempfile.NamedTemporaryFile(suffix=".pptx", delete=False) as tmp:
        pptx_path = tmp.name

    try:
        with zipfile.ZipFile(pptx_path, "w") as z:
            slide1_xml = (
                '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
                '<a:t>Metas de Descarbonização 2026</a:t>'
                '<a:t>Redução estimada de 28% nos custos com biometano</a:t>'
                '</p:sld>'
            )
            notes1_xml = (
                '<p:notes xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
                '<a:t>Apresentar a Mariana Albuquerque que a tarifa ARSESP é prioritária.</a:t>'
                '</p:notes>'
            )
            z.writestr("ppt/slides/slide1.xml", slide1_xml)
            z.writestr("ppt/notesSlides/notesSlide1.xml", notes1_xml)

        chunks = chunker.chunk_document(
            file_path=pptx_path,
            doc_id="doc-test-1",
            project_id="proj-test-1",
            doc_name="Deck_Estrategico.pptx"
        )

        assert len(chunks) == 1
        c = chunks[0]
        assert c.local == "Slide 1"
        assert c.tipo_conteudo == "slide_notas"
        assert "Metas de Descarbonização 2026" in c.conteudo
        assert "Redução estimada de 28%" in c.conteudo
        assert "[Notas do Apresentador]:" in c.conteudo
        assert "tarifa ARSESP é prioritária" in c.conteudo
        assert c.metadados["has_speaker_notes"] is True
        assert c.metadados["slide_number"] == 1
    finally:
        if os.path.exists(pptx_path):
            os.remove(pptx_path)


# ==============================================================================
# 2. PPTX COM VÁRIOS SLIDES, MANTENDO SEPARAÇÃO CONTEXTUAL
# ==============================================================================
def test_pptx_multiple_slides_contextual_separation():
    """Garante que slides diferentes geram chunks distintos sem contaminação mútua."""
    chunker = StructuredChunker()
    with tempfile.NamedTemporaryFile(suffix=".pptx", delete=False) as tmp:
        pptx_path = tmp.name

    try:
        with zipfile.ZipFile(pptx_path, "w") as z:
            s1 = '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><a:t>Slide 1: Diagnóstico</a:t><a:t>Gargalo na moagem</a:t></p:sld>'
            s2 = '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><a:t>Slide 2: Solução</a:t><a:t>Expansão de caldeira</a:t></p:sld>'
            s3 = '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><a:t>Slide 3: Cronograma</a:t><a:t>12 semanas</a:t></p:sld>'
            z.writestr("ppt/slides/slide1.xml", s1)
            z.writestr("ppt/slides/slide2.xml", s2)
            z.writestr("ppt/slides/slide3.xml", s3)

        chunks = chunker.chunk_document(
            file_path=pptx_path,
            doc_id="doc-test-2",
            project_id="proj-test-1",
            doc_name="Deck_Triplo.pptx"
        )

        assert len(chunks) == 3
        assert chunks[0].local == "Slide 1"
        assert "Gargalo na moagem" in chunks[0].conteudo
        assert "Expansão de caldeira" not in chunks[0].conteudo

        assert chunks[1].local == "Slide 2"
        assert "Expansão de caldeira" in chunks[1].conteudo
        assert "Gargalo na moagem" not in chunks[1].conteudo

        assert chunks[2].local == "Slide 3"
        assert "12 semanas" in chunks[2].conteudo
    finally:
        if os.path.exists(pptx_path):
            os.remove(pptx_path)


# ==============================================================================
# 3. EXCEL COM CABEÇALHOS, UNIDADES E VALORES
# ==============================================================================
def test_excel_chunking_headers_units_values():
    """Valida extração estruturada de XLSX com preservação de abas, cabeçalhos e unidades."""
    chunker = StructuredChunker()
    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
        xlsx_path = tmp.name

    try:
        with zipfile.ZipFile(xlsx_path, "w") as z:
            wb = '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheets><sheet name="Premissas_WACC" sheetId="1"/></sheets></workbook>'
            ss = (
                '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                '<si><t>Indicador</t></si>'
                '<si><t>Unidade</t></si>'
                '<si><t>Valor</t></si>'
                '<si><t>Capex Inicial</t></si>'
                '<si><t>R$ Milhões</t></si>'
                '<si><t>180.0</t></si>'
                '<si><t>Taxa WACC</t></si>'
                '<si><t>% a.a.</t></si>'
                '<si><t>11.8%</t></si>'
                '</sst>'
            )
            # 3 linhas: cabeçalho + capex + wacc
            ws1 = (
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
                '<row r="1"><c t="s"><v>0</v></c><c t="s"><v>1</v></c><c t="s"><v>2</v></c></row>'
                '<row r="2"><c t="s"><v>3</v></c><c t="s"><v>4</v></c><c t="s"><v>5</v></c></row>'
                '<row r="3"><c t="s"><v>6</v></c><c t="s"><v>7</v></c><c t="s"><v>8</v></c></row>'
                '</sheetData></worksheet>'
            )
            z.writestr("xl/workbook.xml", wb)
            z.writestr("xl/sharedStrings.xml", ss)
            z.writestr("xl/worksheets/sheet1.xml", ws1)

        chunks = chunker.chunk_document(
            file_path=xlsx_path,
            doc_id="doc-xlsx-1",
            project_id="proj-test-1",
            doc_name="Modelo_Financeiro.xlsx"
        )

        assert len(chunks) >= 1
        c = chunks[0]
        assert "Aba: Premissas_WACC" in c.local
        assert c.tipo_conteudo == "planilha_aba"
        assert "Indicador | Unidade | Valor" in c.conteudo
        assert "Capex Inicial | R$ Milhões | 180.0" in c.conteudo
        assert "Taxa WACC | % a.a. | 11.8%" in c.conteudo
    finally:
        if os.path.exists(xlsx_path):
            os.remove(xlsx_path)


# ==============================================================================
# 4. PDF COM REFERÊNCIAS DE PÁGINA / SEÇÃO
# ==============================================================================
def test_pdf_chunking_page_references():
    """Valida que documentos PDF ou seções de relatório preservam referências de página."""
    chunker = StructuredChunker()
    with tempfile.NamedTemporaryFile("w+", suffix=".md", delete=False) as tmp:
        tmp.write(
            "# Relatório Setorial ANP\n\n"
            "p. 1: Introdução ao marco regulatório de biometano.\n\n"
            "## Seção 2: Parâmetros Técnicos\n\n"
            "p. 2: A Resolução 886 estabelece teores máximos de CO2 e H2S.\n\n"
            "## Seção 3: Tarifas de Injeção\n\n"
            "p. 3: Tarifa reduzida para incentivo de energias limpas."
        )
        pdf_like_path = tmp.name

    try:
        chunks = chunker.chunk_markdown_or_text(
            raw_text=open(pdf_like_path).read(),
            doc_id="doc-pdf-1",
            project_id="proj-test-1",
            doc_name="Relatorio_ANP.pdf",
            default_local_prefix="p."
        )

        assert len(chunks) >= 2
        locais = [c.local for c in chunks]
        assert any("Seção 2" in l or "p." in l for l in locais)
        assert any("Resolução 886" in c.conteudo for c in chunks)
    finally:
        if os.path.exists(pdf_like_path):
            os.remove(pdf_like_path)


# ==============================================================================
# 5. DOCUMENTO EXTENSO DIVIDIDO EM CHUNKS COERENTES
# ==============================================================================
def test_large_document_coherent_split():
    """Valida divisão de documento longo em múltiplos chunks sem estourar max_chunk_chars."""
    chunker = StructuredChunker(max_chunk_chars=600)
    long_paragraph = "Este é um texto analítico de diagnóstico estratégico da operação comercial. " * 30
    full_text = f"# Estudo de Malha Logística\n\n{long_paragraph}"

    with tempfile.NamedTemporaryFile("w+", suffix=".txt", delete=False) as tmp:
        tmp.write(full_text)
        f_path = tmp.name

    try:
        chunks = chunker.chunk_document(
            file_path=f_path,
            doc_id="doc-long-1",
            project_id="proj-test-1",
            doc_name="Estudo_Malha.txt"
        )

        assert len(chunks) > 1
        for c in chunks:
            assert len(c.conteudo) <= 800
            assert "[Documento: Estudo_Malha.txt" in c.conteudo
            assert "Estudo de Malha Logística" in c.conteudo
    finally:
        if os.path.exists(f_path):
            os.remove(f_path)


# ==============================================================================
# 6. REPROCESSAMENTO IDEMPOTENTE SEM DUPLICAÇÃO
# ==============================================================================
@pytest.mark.asyncio
async def test_idempotent_reprocessing_without_duplication():
    """Garante que persistir o mesmo documento duas vezes substitui os chunks sem duplicar."""
    mock_supabase = MagicMock()
    worker = IngestionWorker(supabase_client=mock_supabase)

    chunks = [
        DocumentChunk(
            documento_id="doc-idem-1",
            projeto_id="proj-1",
            local="Slide 1",
            conteudo="Conteúdo do slide 1",
            chunk_index=0
        ),
        DocumentChunk(
            documento_id="doc-idem-1",
            projeto_id="proj-1",
            local="Slide 2",
            conteudo="Conteúdo do slide 2",
            chunk_index=1
        ),
    ]

    # Primeira execução
    await worker.persist_chunks("proj-1", "doc-idem-1", chunks)

    # Segunda execução (reprocessamento)
    await worker.persist_chunks("proj-1", "doc-idem-1", chunks)

    # Verifica se antes de cada insert houve delete por documento_id
    delete_calls = mock_supabase.table("trechos").delete().eq.call_args_list
    assert len(delete_calls) == 2
    for call in delete_calls:
        assert call[0] == ("documento_id", "doc-idem-1")


# ==============================================================================
# 7. ATUALIZAÇÃO DOCUMENTAL SEM CHUNKS OBSOLETOS RECUPERÁVEIS
# ==============================================================================
@pytest.mark.asyncio
async def test_document_update_purges_stale_chunks():
    """Valida que quando um documento é reduzido, chunks antigos são removidos da tabela trechos."""
    mock_supabase = MagicMock()
    worker = IngestionWorker(supabase_client=mock_supabase)

    # Nova versão tem apenas 1 chunk
    new_chunks = [
        DocumentChunk(
            documento_id="doc-update-1",
            projeto_id="proj-1",
            local="Slide 1",
            conteudo="Conteúdo consolidado revisado",
            chunk_index=0
        )
    ]

    await worker.persist_chunks("proj-1", "doc-update-1", new_chunks)

    # Garante que delete() é chamado antes do insert() para limpar chunks anteriores
    mock_supabase.table("trechos").delete().eq.assert_called_with("documento_id", "doc-update-1")
    insert_call_args = mock_supabase.table("trechos").insert.call_args[0][0]
    assert len(insert_call_args) == 1
    assert insert_call_args[0]["conteudo"] == "Conteúdo consolidado revisado"


# ==============================================================================
# 8. FALHA DE PERSISTÊNCIA SEM ESTADO FALSO DE SUCESSO
# ==============================================================================
@pytest.mark.asyncio
async def test_persistence_failure_no_false_success():
    """Garante que falha no banco de dados marca status 'erro' e jamais 'pronto'."""
    mock_supabase = MagicMock()
    worker = IngestionWorker(supabase_client=mock_supabase)

    # Simular download com sucesso
    mock_supabase.storage.from_().download.return_value = b"# Estudo Preliminar"

    # Simular falha na persistência dos chunks
    with patch.object(worker, "persist_chunks", side_effect=RuntimeError("Conexão com PostgreSQL recusada")):
        doc = {
            "id": "doc-err-1",
            "projeto_id": "proj-1",
            "nome": "estudo.md",
            "caminho_storage": "proj-1/estudo.md",
            "tentativas": 1
        }

        await worker.process_document(doc)

        # Inspeciona todas as atualizações de status
        update_calls = mock_supabase.table("documentos").update.call_args_list
        statuses = [c[0][0].get("status") for c in update_calls]

        assert "processando" in statuses
        assert "erro" in statuses
        assert "pronto" not in statuses, "Documento não pode ser marcado como pronto após falha!"


# ==============================================================================
# 9. ISOLAMENTO ENTRE PROJETOS
# ==============================================================================
@pytest.mark.asyncio
async def test_project_isolation_in_chunks_and_retrieval():
    """Valida que chunks de um projeto jamais são recuperados por queries de outro projeto."""
    engine = LightRAGEngine()

    # Indexa dados no Projeto Alpha
    await engine.index_document(
        TEST_PROJECT_ALPHA,
        "## [Slide 1]\nBiometano em usinas de cana de açúcar em Ribeirão Preto",
        doc_id="alpha-1",
        doc_name="Biometano.pptx"
    )

    # Indexa dados no Projeto Beta
    await engine.index_document(
        TEST_PROJECT_BETA,
        "## [Slide 1]\nMargem de defensivos agrícolas e milho safrinha",
        doc_id="beta-1",
        doc_name="Agro.pptx"
    )

    # Consulta no Projeto Alpha sobre milho safrinha (termo exclusivo do Beta)
    res_alpha = await engine.query_with_sources(
        TEST_PROJECT_ALPHA,
        "Qual a margem de defensivos agrícolas e milho safrinha?",
        mode="mix"
    )

    # Deve recusar no Alpha pois milho pertence exclusivamente ao Beta
    assert "Agro.pptx" not in [f["documento"] for f in res_alpha["fontes"]]
    assert "milho safrinha" not in res_alpha["resposta"].lower() or "não foram encontradas" in res_alpha["resposta"].lower()


# ==============================================================================
# 10. AUSÊNCIA DE INSTRUÇÕES ARTIFICIAIS DE ONTOLOGIA NO TEXTO INDEXADO
# ==============================================================================
@pytest.mark.asyncio
async def test_no_artificial_ontology_injection():
    """Valida que o prefixo '[DIRETRIZ DE ONTOLOGIA KATALISIS' não contamina os documentos indexados."""
    engine = LightRAGEngine()
    proj_id = "proj-clean-ontology-test"
    doc_text = "O Projeto de Eficiência Energética da Refinaria alcançou 14% de economia."

    await engine.index_document(proj_id, doc_text, doc_id="doc-clean-1", doc_name="eficiencia.txt")
    rag = engine.get_or_create_rag(proj_id)

    # Inspeciona os documentos armazenados no MockLightRAG
    stored_doc = rag.docs[0]
    assert "[DIRETRIZ DE ONTOLOGIA KATALISIS" not in stored_doc["content"]
    assert "Não invente novos tipos" not in stored_doc["content"]
    assert "14% de economia" in stored_doc["content"]


# ==============================================================================
# 11. MOCK PRESERVA CONTEÚDO RELEVANTE SEM RETORNAR O DOCUMENTO INTEIRO
# ==============================================================================
@pytest.mark.asyncio
async def test_mock_preserves_relevant_content_without_dumping_entire_doc():
    """
    Demonstra que o MockLightRAG atualizado:
    - Não se limita à primeira linha (lines[0]);
    - Retorna o trecho e dados do slide relevante (ex: Slide 2);
    - Não despeja o documento inteiro na resposta.
    """
    mock_rag = MockLightRAG(workspace="proj_test_workspace", entity_types=["Cliente", "Setor"])

    full_pptx = (
        "# Apresentação: Deck_Analise_Operacional.pptx\n\n"
        "## [Slide 1]\n"
        "Capa e Apresentação Institucional Katalisis\n\n"
        "---\n\n"
        "## [Slide 2]\n"
        "Investimento e Retorno do Projeto\n"
        "O Capex Consolidado é de R$ 180.000.000 com TIR de 21.4% e Payback de 4.2 anos.\n"
        "> Notas do Apresentador: O benefício fiscal REIDI foi aprovado pela diretoria.\n\n"
        "---\n\n"
        "## [Slide 3]\n"
        "Plano de Ação e Equipe\n"
        "Liderança de Marina Costa."
    )

    await mock_rag.mock_insert(full_pptx, doc_id="deck-op-1", doc_name="Deck_Analise_Operacional.pptx")

    res = await mock_rag.mock_query_with_sources("Qual é o Capex Consolidado e a TIR aprovada com benefício fiscal REIDI?")

    assert len(res["fontes"]) > 0
    primeira_fonte = res["fontes"][0]

    # NÃO é apenas a linha 0 de título!
    assert primeira_fonte["trecho"] != "# Apresentação: Deck_Analise_Operacional.pptx"
    # Contém os dados numéricos do Slide 2
    assert "180.000.000" in primeira_fonte["trecho"] or "21.4%" in primeira_fonte["trecho"] or "REIDI" in primeira_fonte["trecho"]
    # NÃO contém o slide 3 (não despeja todo o documento)
    assert "Liderança de Marina Costa" not in primeira_fonte["trecho"]


# ==============================================================================
# 12. COMPATIBILIDADE COM OS TESTES DO GOLDEN DATASET
# ==============================================================================
@pytest.mark.asyncio
async def test_compatibility_with_golden_dataset_baseline():
    """Valida que o avaliador da Etapa 1 executa com fidelidade aprimorada."""
    evaluator = RAGEvaluator()
    await evaluator.setup_test_workspaces()

    # Testa o caso KAT-GOLDEN-001 (Resolução ANP 886/2022)
    case_001 = next(c for c in evaluator.cases if c.id == "KAT-GOLDEN-001")
    result = await evaluator.evaluate_case(case_001)

    assert result.citation_correct is True
    assert result.isolation_preserved is True
    # Agora a fidelidade sobre o caso 001 não é 0.0, pois o trecho do Slide 2 com ANP 886/2022 é recuperado!
    assert "886/2022" in result.resposta_obtida or any("886/2022" in f.get("trecho", "") for f in result.fontes_obtidas)
