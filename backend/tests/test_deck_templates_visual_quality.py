import os
import pytest
from uuid import uuid4
from datetime import datetime
from pptx import Presentation
from pptx.util import Inches
from pptx.enum.shapes import MSO_SHAPE_TYPE

from backend.app.schemas.deck import (
    PresentationType,
    PresentationDeck,
    SlideData,
    SlideSourceReference,
    DeckReviewStatus,
)
from backend.app.services.deck_renderer import (
    PPTXDeckRenderer,
    TEMPLATE_FILENAMES,
    COLOR_PRIMARY_NAVY,
    COLOR_ACCENT_MINT,
)


@pytest.fixture
def temp_output_dir(tmp_path):
    out = tmp_path / "decks_output"
    out.mkdir()
    return str(out)


@pytest.fixture
def renderer(temp_output_dir):
    return PPTXDeckRenderer(templates_dir="templates/decks", output_dir=temp_output_dir)


def _create_mock_deck(
    pres_type: PresentationType,
    slides: list[SlideData],
    project_title: str = "Projeto Horizonte Alfa",
    version_number: int = 1,
) -> PresentationDeck:
    deck_id = str(uuid4())
    project_id = str(uuid4())
    return PresentationDeck(
        deck_id=deck_id,
        project_id=project_id,
        project_title=project_title,
        presentation_type=pres_type,
        slides=slides,
        created_at=datetime.utcnow(),
        download_filename=f"Apresentacao_{pres_type.value}.pptx",
        version_number=version_number,
        review_status=DeckReviewStatus.RASCUNHO,
    )


# ==============================================================================
# 12 CENÁRIOS OBRIGATÓRIOS DA ETAPA 7
# ==============================================================================

def test_scenario_01_all_four_presentation_types(renderer):
    """Cenário 1: Geração e validação dos 4 tipos de apresentações prioritárias."""
    types = [
        PresentationType.PROPOSTA_COMERCIAL,
        PresentationType.KICKOFF,
        PresentationType.FOLLOWUP_SEMANAL,
        PresentationType.ENTREGA_FINAL,
    ]

    for p_type in types:
        slides = [
            SlideData(
                slide_number=1,
                slide_type="TITLE",
                layout_hint="TITLE",
                action_title=f"Apresentação Executiva: {p_type.value.replace('_', ' ').title()}",
                key_message="Alinhamento e decisões estratégicas",
            ),
            SlideData(
                slide_number=2,
                slide_type="CONTENT",
                layout_hint="CONTENT",
                action_title="Diagnóstico Preliminar Identifica Gargalos Operacionais Críticos",
                evidence=["Evidência apurada no acervo documental", "Volume de retrabalho atinge 18%"],
                takeaway="Necessária intervenção imediata no fluxo de aprovação.",
            ),
        ]
        deck = _create_mock_deck(p_type, slides)
        file_path = renderer.render_deck(deck)

        assert os.path.exists(file_path), f"Arquivo não foi gerado para {p_type}"
        assert os.path.getsize(file_path) > 1024
        prs = Presentation(file_path)
        assert len(prs.slides) == 2


def test_scenario_02_contingency_fallback_and_warning(renderer):
    """Cenário 2: Ausência de templates mestres .pptx ativa contingência com aviso explícito."""
    # Como templates/decks não possui arquivos .pptx oficiais, has_official_template deve ser False
    for p_type in PresentationType:
        assert renderer.has_official_template(p_type) is False
        assert renderer.get_template_path(p_type) is None

    deck = _create_mock_deck(
        PresentationType.PROPOSTA_COMERCIAL,
        [
            SlideData(slide_number=1, slide_type="TITLE", action_title="Proposta Alfa"),
            SlideData(slide_number=2, slide_type="CONTENT", action_title="Escopo Proposto"),
        ],
    )

    renderer.render_deck(deck)

    assert deck.is_official_template is False
    assert deck.template_used is None
    assert len(deck.warnings) > 0
    assert any("layout estrutural de contingência" in w.lower() for w in deck.warnings)


def test_scenario_03_widescreen_16_9_dimensions(renderer):
    """Cenário 3: Apresentações geradas devem ter proporção exata 16:9 Widescreen."""
    deck = _create_mock_deck(
        PresentationType.ENTREGA_FINAL,
        [
            SlideData(slide_number=1, slide_type="TITLE", action_title="Capa Executiva"),
            SlideData(slide_number=2, slide_type="CONTENT", action_title="Resultados"),
        ],
    )
    file_path = renderer.render_deck(deck)
    prs = Presentation(file_path)

    # 13.333 polegadas de largura x 7.5 polegadas de altura
    expected_width = Inches(13.333)
    expected_height = Inches(7.5)

    assert abs(prs.slide_width - expected_width) < 500, f"Largura incorreta: {prs.slide_width}"
    assert abs(prs.slide_height - expected_height) < 500, f"Altura incorreta: {prs.slide_height}"


def test_scenario_04_executive_action_titles(renderer):
    """Cenário 4: Slides de conteúdo contêm Action Titles executivos com conclusão principal."""
    action_title_text = "Redução de Despesas Gerais Permite Atingir Meta Anual de Eficiência"
    deck = _create_mock_deck(
        PresentationType.FOLLOWUP_SEMANAL,
        [
            SlideData(
                slide_number=1,
                slide_type="CONTENT",
                action_title=action_title_text,
                key_message="Economia de R$ 3,2M identificada na revisão de contratos de fornecedores",
                evidence=["Fato 1 apurado", "Fato 2 comprovado"],
            )
        ],
    )
    file_path = renderer.render_deck(deck)
    prs = Presentation(file_path)
    slide = prs.slides[0]

    found_action_title = False
    for shape in slide.shapes:
        if shape.has_text_frame and action_title_text in shape.text_frame.text:
            found_action_title = True
            break

    assert found_action_title, "Action Title executivo não foi encontrado no texto do slide gerado"


def test_scenario_05_footer_and_confidentiality(renderer):
    """Cenário 5: Rodapé padronizado com projeto, confidencialidade e numeração de slides."""
    deck = _create_mock_deck(
        PresentationType.KICKOFF,
        [
            SlideData(slide_number=1, slide_type="TITLE", action_title="Kickoff"),
            SlideData(slide_number=2, slide_type="CONTENT", action_title="Objetivos do Projeto"),
            SlideData(slide_number=3, slide_type="CONTENT", action_title="Matriz de Governança"),
        ],
        project_title="Operação Titan",
    )
    file_path = renderer.render_deck(deck)
    prs = Presentation(file_path)

    # Inspecionar slide 2 e 3
    for s_idx in [1, 2]:
        slide = prs.slides[s_idx]
        all_text = " ".join(shape.text_frame.text for shape in slide.shapes if shape.has_text_frame)
        assert "Operação Titan" in all_text, f"Nome do projeto ausente no rodapé do slide {s_idx+1}"
        assert "CONFIDENCIAL" in all_text, f"Aviso de confidencialidade ausente no slide {s_idx+1}"
        assert f"Slide {s_idx+1} de 3" in all_text, f"Numeração 'Slide {s_idx+1} de 3' ausente no slide {s_idx+1}"


def test_scenario_06_source_attribution_traceability(renderer):
    """Cenário 6: Rastreabilidade das fontes documentais (RAG) no rodapé dos slides."""
    sources = [
        SlideSourceReference(documento="Relatorio_Auditoria_2025.pdf", local="Seção 3.2"),
        SlideSourceReference(documento="Balancete_Consolidado_Q3.xlsx", local="Aba DRE"),
    ]
    deck = _create_mock_deck(
        PresentationType.ENTREGA_FINAL,
        [
            SlideData(
                slide_number=1,
                slide_type="CONTENT",
                action_title="Conclusão Auditada com Rastreabilidade RAG Total",
                evidence=["Receita líquida confirmada em auditoria"],
                source_references=sources,
            )
        ],
    )
    file_path = renderer.render_deck(deck)
    prs = Presentation(file_path)
    slide = prs.slides[0]

    all_text = " ".join(shape.text_frame.text for shape in slide.shapes if shape.has_text_frame)
    assert "Relatorio_Auditoria_2025.pdf" in all_text
    assert "Balancete_Consolidado_Q3.xlsx" in all_text
    assert "Fontes Auditadas:" in all_text


def test_scenario_07_kpi_cards_and_estimates(renderer):
    """Cenário 7: Renderização de cartões de KPIs com separação clara entre fatos e estimativas."""
    metrics = {
        "Volume de Clientes Ativos": "14.500",
        "Estimativa de Ganho de Margem": "+2.4 p.p.",
        "Custo Operacional Auditado": "R$ 1.200.000",
    }
    deck = _create_mock_deck(
        PresentationType.PROPOSTA_COMERCIAL,
        [
            SlideData(
                slide_number=1,
                slide_type="CONTENT",
                action_title="Indicadores Operacionais e Projeções de Eficiência",
                evidence=["Base de clientes consolidada"],
                metrics=metrics,
            )
        ],
    )
    file_path = renderer.render_deck(deck)
    prs = Presentation(file_path)
    slide = prs.slides[0]

    all_text = " ".join(shape.text_frame.text for shape in slide.shapes if shape.has_text_frame)
    assert "14.500" in all_text
    assert "R$ 1.200.000" in all_text
    assert "[ESTIMATIVA]" in all_text
    assert "+2.4 p.p." in all_text


def test_scenario_08_missing_data_warnings(renderer):
    """Cenário 8: Alertas de lacunas documentais renderizados em cartão de advertência."""
    warnings = [
        "Detalhamento de custo por SKU não localizado no acervo.",
        "Projeções tributárias dependem de validação do parecer jurídico.",
    ]
    deck = _create_mock_deck(
        PresentationType.FOLLOWUP_SEMANAL,
        [
            SlideData(
                slide_number=1,
                slide_type="CONTENT",
                action_title="Progresso das Atividades com Riscos de Dependência",
                evidence=["Entrevistas com diretores concluídas"],
                missing_data_warnings=warnings,
            )
        ],
    )
    file_path = renderer.render_deck(deck)
    prs = Presentation(file_path)
    slide = prs.slides[0]

    all_text = " ".join(shape.text_frame.text for shape in slide.shapes if shape.has_text_frame)
    assert "LACUNAS DE INFORMAÇÃO" in all_text
    assert "Detalhamento de custo por SKU" in all_text


def test_scenario_09_native_powerpoint_tables(renderer):
    """Cenário 9: Renderização de tabelas nativas editáveis (shapes.add_table) no PowerPoint."""
    financial_breakdown = {
        "Licenciamento": {"tipo": "Software", "valor": "R$ 180.000", "fonte": "Proposta Comercial"},
        "Implementação": {"tipo": "Serviços", "valor": "R$ 320.000", "fonte": "Tabela de Horas"},
        "Suporte Anual": {"tipo": "Sustentação", "valor": "R$ 60.000", "fonte": "Contrato Padrão"},
    }
    deck = _create_mock_deck(
        PresentationType.PROPOSTA_COMERCIAL,
        [
            SlideData(
                slide_number=1,
                slide_type="CONTENT",
                layout_hint="FINANCIAL_FOCUS",
                action_title="Composição Orçamentária Detalhada da Implementação",
                metrics={"Investimento Total": "R$ 560.000", "Payback": "4 meses"},
                financial_breakdown=financial_breakdown,
                takeaway="Modelo com retorno comprovado no primeiro ano fiscal.",
            ),
            SlideData(
                slide_number=2,
                slide_type="CONTENT",
                layout_hint="WORKPLAN_ROADMAP",
                action_title="Roadmap de Execução com Marcos e Entregáveis",
                evidence=[
                    "Fase 1 - Imersão: Mapeamento de processos e entrevistas",
                    "Fase 2 - Construção: Desenvolvimento dos fluxos e regras",
                    "Fase 3 - Homologação: Testes e validação em ambiente real",
                ],
                takeaway="Cronograma previsto para 12 semanas com entregas quinzenais.",
            ),
        ],
    )
    file_path = renderer.render_deck(deck)
    prs = Presentation(file_path)

    # Validar presença de tabela nativa no slide 1 (FINANCIAL_FOCUS)
    slide1 = prs.slides[0]
    tables_s1 = [s for s in slide1.shapes if s.has_table]
    assert len(tables_s1) >= 1, "Slide FINANCIAL_FOCUS deve conter tabela nativa do PowerPoint"
    table1 = tables_s1[0].table
    assert len(table1.columns) == 4
    assert len(table1.rows) >= 4  # Header + 3 rows
    assert "RUBRICA / COMPONENTE" in table1.cell(0, 0).text

    # Validar presença de tabela nativa no slide 2 (WORKPLAN_ROADMAP)
    slide2 = prs.slides[1]
    tables_s2 = [s for s in slide2.shapes if s.has_table]
    assert len(tables_s2) >= 1, "Slide WORKPLAN_ROADMAP deve conter tabela nativa do PowerPoint"
    table2 = tables_s2[0].table
    assert len(table2.columns) == 4
    assert "FRENTE / MARCO" in table2.cell(0, 0).text


def test_scenario_10_specialized_layouts_governance_and_matrix(renderer):
    """Cenário 10: Suporte dedicado aos layouts especializados GOVERNANCE e DIAGNOSTIC_MATRIX."""
    deck = _create_mock_deck(
        PresentationType.KICKOFF,
        [
            SlideData(
                slide_number=1,
                slide_type="CONTENT",
                layout_hint="GOVERNANCE",
                action_title="Estrutura de Governança Garante Rituais Ágeis e Tomada de Decisão",
                evidence=["Alinhamentos diários de 15 minutos com os responsáveis técnicos"],
                takeaway="Decisões críticas escalonadas em no máximo 24 horas.",
            ),
            SlideData(
                slide_number=2,
                slide_type="CONTENT",
                layout_hint="DIAGNOSTIC_MATRIX",
                action_title="Árvore de Problemas Isola Causas Raízes e Direciona Soluções",
                evidence=[
                    "Lentidão no processo de conciliação bancária",
                    "Falta de integração automática com o ERP",
                    "Necessidade de digitação manual de notas fiscais",
                    "Erros de preenchimento causam atrasos nos fechamentos",
                ],
                takeaway="Automação do fluxo resolverá 85% dos atrasos apurados.",
            ),
        ],
    )
    file_path = renderer.render_deck(deck)
    prs = Presentation(file_path)

    # Inspecionar slide de governança
    slide_gov = prs.slides[0]
    gov_text = " ".join(s.text_frame.text for s in slide_gov.shapes if s.has_text_frame)
    assert "RITUAIS" in gov_text
    assert "MATRIZ DE PAPÉIS" in gov_text or "ACORDOS" in gov_text

    # Inspecionar slide de matriz diagnóstica
    slide_matrix = prs.slides[1]
    matrix_text = " ".join(s.text_frame.text for s in slide_matrix.shapes if s.has_text_frame)
    assert "DESAFIO" in matrix_text
    assert "EVIDÊNCIAS" in matrix_text
    assert "DIRECIONAMENTO" in matrix_text


def test_scenario_11_long_text_and_dynamic_wrap_safety(renderer):
    """Cenário 11: Proteção contra sobreposição com Action Titles e textos muito longos."""
    very_long_title = (
        "Reestruturação Estratégica Completa dos Canais de Distribuição em Toda a Região Sudeste "
        "com Foco em Redução de Custos Logísticos e Aceleração do Time-to-Market de Novos Produtos "
        "Permite Elevar a Competitividade em 35% no Primeiro Semestre"
    )
    very_long_km = (
        "Esta mensagem é intencionalmente extensa para validar que o gerador de apresentações "
        "não estoura limites verticais, calcula proporções dinâmicas de quebra e aplica "
        "auto-wrap adequado sem lançar exceções durante o salvamento do arquivo PPTX."
    )
    deck = _create_mock_deck(
        PresentationType.ENTREGA_FINAL,
        [
            SlideData(
                slide_number=1,
                slide_type="CONTENT",
                action_title=very_long_title,
                key_message=very_long_km,
                evidence=[
                    "Evidência com texto longo " * 10,
                    "Segunda evidência longa com detalhes e especificações técnicas " * 5,
                ],
                takeaway="Conclusão executiva também com conteúdo rico " * 3,
            )
        ],
    )
    file_path = renderer.render_deck(deck)
    assert os.path.exists(file_path)
    prs = Presentation(file_path)
    assert len(prs.slides) == 1


def test_scenario_12_pptx_integrity_and_editability(renderer):
    """Cenário 12: Integridade estrutural e verificação de que slides são nativos e editáveis."""
    deck = _create_mock_deck(
        PresentationType.PROPOSTA_COMERCIAL,
        [
            SlideData(slide_number=1, slide_type="TITLE", action_title="Capa da Proposta"),
            SlideData(
                slide_number=2,
                slide_type="CONTENT",
                action_title="Escopo Proposto",
                evidence=["Entregável 1", "Entregável 2"],
            ),
        ],
    )
    file_path = renderer.render_deck(deck)

    # 1. Abrir com Presentation
    prs = Presentation(file_path)
    assert len(prs.slides) == 2

    # 2. Verificar que NENHUM slide é uma imagem plana (rasterizada)
    for slide in prs.slides:
        image_shapes = [s for s in slide.shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]
        # Não deve haver imagem que ocupe todo o slide (slide rasterizado em imagem única)
        for img in image_shapes:
            assert img.width < Inches(12.0) or img.height < Inches(6.5), "Detectado slide achatado em imagem rasterizada!"

        # Deve conter caixas de texto com propriedades editáveis
        text_shapes = [s for s in slide.shapes if s.has_text_frame]
        assert len(text_shapes) >= 1, "Slide deve conter shapes de texto nativos editáveis"
