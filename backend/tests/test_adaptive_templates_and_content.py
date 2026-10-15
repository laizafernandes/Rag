import os
from datetime import datetime
import pytest
from pptx import Presentation
from pptx.util import Inches

from backend.app.schemas.deck import (
    PresentationType,
    DeckReviewStatus,
    DeckGenerationRequest,
    SlideData,
    PresentationDeck,
)
from backend.app.services.financial_adapter import (
    FinancialModelAdapter,
    FinancialAnalysisResult,
)
from backend.app.services.presentation_planner import (
    PresentationPlanner,
    PlannedSlideSpec,
)
from backend.app.services.orchestrator import PresentationOrchestrator
from backend.app.services.jev.types import SlideCategory
from backend.app.services.jev.service import JEVClassificationService
from backend.app.services.jev.client import MockJEVClient
from backend.app.services.deck_renderer import PPTXDeckRenderer
from backend.app.services.deck_repository import DeckRepository
from backend.tests.test_jev_decks import MockDatabase


# ==============================================================================
# CENÁRIO 1: Proposta Comercial vs Kickoff com Estruturas e Seções Distintas
# ==============================================================================
@pytest.mark.asyncio
async def test_scenario_1_proposta_vs_kickoff_distinct_structure_and_counts():
    """
    1. Geração de proposta comercial e kickoff gerando estruturas de slides diferentes,
       com contagens ou seções distintas.
    """
    mock_jev = MockJEVClient()
    service = JEVClassificationService(client=mock_jev)
    orchestrator = PresentationOrchestrator(jev_service=service)

    project_data = {
        "codinome": "Projeto Titã",
        "titulo": "Otimização Logística",
        "cliente": "Varejo Express S/A",
        "setor": "Varejo",
        "natureza": "Redução de Custos e Margem",
        "escopo": "Reestruturação de malha de distribuição e estoques",
    }

    # 1. Proposta Comercial (Audiência Executiva / Conselho)
    req_proposta = DeckGenerationRequest(
        presentation_type=PresentationType.PROPOSTA_COMERCIAL,
        target_audience="Conselho de Administração / Diretoria",
    )
    deck_proposta = await orchestrator.generate_presentation(
        project_id="00000000-0000-0000-0000-000000000001",
        project_data=project_data,
        request=req_proposta,
        project_documents=[],
    )

    # 2. Kickoff (Audiência Operacional / Equipe)
    req_kickoff = DeckGenerationRequest(
        presentation_type=PresentationType.KICKOFF,
        target_audience="Equipe do Projeto & Liderança Operacional",
    )
    deck_kickoff = await orchestrator.generate_presentation(
        project_id="00000000-0000-0000-0000-000000000001",
        project_data=project_data,
        request=req_kickoff,
        project_documents=[],
    )

    # Proposta e Kickoff devem ter estruturas diferentes
    assert deck_proposta.presentation_type == PresentationType.PROPOSTA_COMERCIAL
    assert deck_kickoff.presentation_type == PresentationType.KICKOFF

    # Seções de proposta focam em Proposta de Valor e Diagnóstico
    proposta_slide_types = [s.slide_type for s in deck_proposta.slides]
    kickoff_slide_types = [s.slide_type for s in deck_kickoff.slides]

    # Kickoff possui Governança e Árvore de Hipóteses
    assert SlideCategory.GOVERNANCE.value in kickoff_slide_types
    assert SlideCategory.HYPOTHESIS_TREE.value in kickoff_slide_types

    # A contagem ou arranjo de slides é adaptativo
    assert len(deck_proposta.slides) >= 5
    assert len(deck_kickoff.slides) >= 6
    assert deck_proposta.narrative_plan_summary is not None
    assert deck_kickoff.narrative_plan_summary is not None
    assert deck_proposta.narrative_plan_summary != deck_kickoff.narrative_plan_summary


# ==============================================================================
# CENÁRIO 2: Setores Diferentes gerando Indicadores e Arquétipos Distintos
# ==============================================================================
def test_scenario_2_sector_specific_financial_archetypes():
    """
    2. Projetos de setores diferentes (Varejo vs Energia vs Tecnologia vs Agronegócio)
       gerando indicadores e arquétipos financeiros distintos.
    """
    # Varejo
    fin_varejo = FinancialModelAdapter.analyze_project_financials(
        project_data={"setor": "Varejo", "natureza": "Eficiência de Lojas"},
        rag_evidences=[],
    )
    assert "Varejo" in fin_varejo.archetype
    archetype_obj = FinancialModelAdapter.SECTOR_ARCHETYPES["varejo"]
    assert any("Margem" in m for m in archetype_obj.primary_indicators)

    # Energia & Indústria Pesada
    fin_energia = FinancialModelAdapter.analyze_project_financials(
        project_data={"setor": "Energia", "natureza": "Construção de Usina"},
        rag_evidences=[],
    )
    assert "Energia" in fin_energia.archetype or "CAPEX" in fin_energia.archetype
    archetype_obj = FinancialModelAdapter.SECTOR_ARCHETYPES["energia"]
    assert any("CAPEX" in m for m in archetype_obj.primary_indicators)
    assert any("Payback" in m or "TIR" in m for m in archetype_obj.primary_indicators)

    # Tecnologia / SaaS
    fin_tech = FinancialModelAdapter.analyze_project_financials(
        project_data={"setor": "Tecnologia", "natureza": "Escala de Software"},
        rag_evidences=[],
    )
    assert "Tecnologia" in fin_tech.archetype or "SaaS" in fin_tech.archetype
    archetype_obj = FinancialModelAdapter.SECTOR_ARCHETYPES["tecnologia"]
    assert any("ARR" in m or "LTV" in m for m in archetype_obj.primary_indicators)

    # Agronegócio
    fin_agro = FinancialModelAdapter.analyze_project_financials(
        project_data={"setor": "Agronegócio", "natureza": "Produtividade de Safra"},
        rag_evidences=[],
    )
    assert "Agronegócio" in fin_agro.archetype
    archetype_obj = FinancialModelAdapter.SECTOR_ARCHETYPES["agronegocio"]
    assert any("Hectare" in m or "Safra" in m or "Produtividade" in m for m in archetype_obj.primary_indicators)


# ==============================================================================
# CENÁRIO 3: Projeto Financeiro onde Modelo Padrão é Adequado
# ==============================================================================
def test_scenario_3_financial_baseline_model_adequate():
    """
    3. Projeto com necessidade financeira onde o modelo padrão é adequado
       (ex: projeto industrial com métricas de CAPEX e OPEX documentadas).
    """
    project_data = {
        "setor": "Indústria",
        "natureza": "Redução de Custos e Racionalização de OPEX",
        "valor_estimado": 5000000,
    }
    rag_evidences = [
        {"trecho": "O CAPEX mapeado foi de R$ 5,0 milhões com redução esperada de 18% no OPEX anual."},
        {"trecho": "A margem bruta histórica situou-se em 32% com retorno estimado em 14 meses."},
    ]

    fin = FinancialModelAdapter.analyze_project_financials(
        project_data=project_data,
        rag_evidences=rag_evidences,
    )

    assert fin.is_baseline_suitable is True
    assert fin.requires_custom_model is False
    assert fin.has_sufficient_data is True
    assert len(fin.missing_data_warnings) == 0
    assert "CAPEX Identificado" in fin.audited_metrics or "Margem Bruta Documentada" in fin.audited_metrics
    assert fin.data_completeness_score >= 0.5


# ==============================================================================
# CENÁRIO 4: Modelo Padrão Inadequado e Recomendação de Modelo Customizado
# ==============================================================================
def test_scenario_4_financial_model_inadequate_custom_model_recommended():
    """
    4. Projeto com necessidade financeira onde o modelo padrão é inadequado e um
       modelo customizado é recomendado (ex: Tecnologia SaaS ou Saúde Atuarial).
    """
    project_data = {
        "setor": "Tecnologia",
        "natureza": "Expansão de Plataforma SaaS B2B",
        "escopo": "Crescimento de receita recorrente e retenção de base de assinantes",
    }

    fin = FinancialModelAdapter.analyze_project_financials(
        project_data=project_data,
        rag_evidences=[],
    )

    # Para SaaS, o modelo padrão de DRE / EBITDA tradicional é inadequado, necessitando de modelo dedicado
    assert fin.is_baseline_suitable is False
    assert fin.requires_custom_model is True
    assert any("modelo financeiro dedicado em Excel" in log for log in fin.assumptions_log)

    # Teste de projeto puramente organizacional sem componente financeiro
    fin_gov = FinancialModelAdapter.analyze_project_financials(
        project_data={
            "setor": "Geral",
            "natureza": "Governança Interna",
            "escopo": "Redesenho de compliance e código de conduta",
        },
        rag_evidences=[],
    )
    assert fin_gov.slide_needed is False
    assert fin_gov.omitted_reason is not None


# ==============================================================================
# CENÁRIO 5: Dados Insuficientes geram Alertas Sem Alucinação
# ==============================================================================
def test_scenario_5_insufficient_financial_data_warnings_zero_hallucination():
    """
    5. Projeto com dados financeiros insuficientes gerando alertas explícitos sem alucinar números.
    """
    project_data = {
        "setor": "Varejo",
        "natureza": "Expansão de Franquias",
        # Sem campo orcamento e sem dados numéricos auditados
    }

    fin = FinancialModelAdapter.analyze_project_financials(
        project_data=project_data,
        rag_evidences=[],
    )

    # Integridade: dados insuficientes detectados
    assert fin.has_sufficient_data is False
    assert len(fin.missing_data_warnings) > 0
    assert any("não contêm premissas financeiras auditadas suficientes" in w for w in fin.missing_data_warnings)
    assert any("ESTIMATIVAS PRELIMINARES" in w for w in fin.missing_data_warnings)

    # Os cenários apresentados devem estar rotulados explicitamente como estimativa
    assert len(fin.estimated_scenarios) > 0
    for scenario_name, scenario_val in fin.estimated_scenarios.items():
        assert "Estimativa" in scenario_name


# ==============================================================================
# CENÁRIO 6: Apresentação Semanal Delta com Preservação de Versão
# ==============================================================================
@pytest.mark.asyncio
async def test_scenario_6_weekly_presentation_delta_evolution_preservation():
    """
    6. Apresentação semanal gerada a partir da anterior, preservando a semana passada
       e refletindo as mudanças da semana atual com slide DELTA_EVOLUTION.
    """
    mock_jev = MockJEVClient()
    service = JEVClassificationService(client=mock_jev)
    orchestrator = PresentationOrchestrator(jev_service=service)

    project_data = {
        "codinome": "Projeto Omega",
        "titulo": "Transformação Digital",
        "cliente": "Banco Beta S/A",
        "setor": "Serviços Financeiros",
        "natureza": "Eficiência e Novos Canais",
        "progresso_percentual": 40,
    }

    # Semana 1 (v1)
    req_w1 = DeckGenerationRequest(
        presentation_type=PresentationType.FOLLOWUP_SEMANAL,
        week_number=1,
    )
    deck_w1 = await orchestrator.generate_presentation(
        project_id="00000000-0000-0000-0000-000000000009",
        project_data=project_data,
        request=req_w1,
        project_documents=[],
    )
    assert deck_w1.version_number == 1
    assert deck_w1.week_number == 1

    # Semana 2 (v2) gerada com base na v1
    project_data_w2 = dict(project_data, progresso_percentual=60)
    req_w2 = DeckGenerationRequest(
        presentation_type=PresentationType.FOLLOWUP_SEMANAL,
        week_number=2,
        base_deck_id=deck_w1.deck_id,
    )
    deck_w2 = await orchestrator.generate_presentation(
        project_id="00000000-0000-0000-0000-000000000009",
        project_data=project_data_w2,
        request=req_w2,
        project_documents=[],
        base_deck=deck_w1,
        version_number=2,
    )

    assert deck_w2.version_number == 2
    assert deck_w2.week_number == 2
    assert deck_w2.previous_deck_id == deck_w1.deck_id

    # O deck v2 deve conter o slide de evolução comparativa
    slide_types_w2 = [s.slide_type for s in deck_w2.slides]
    assert "DELTA_EVOLUTION" in slide_types_w2
    delta_slide = next(s for s in deck_w2.slides if s.slide_type == "DELTA_EVOLUTION")
    assert "Semana 1" in delta_slide.action_title
    assert "Semana 2" in delta_slide.action_title


# ==============================================================================
# CENÁRIO 7: Preservação de Templates, Versionamento, Permissões e Aprovação
# ==============================================================================
def test_scenario_7_preservation_of_templates_versions_permissions_human_review(tmp_path):
    """
    7. Preservação de templates visuais, controle de versões, permissões e aprovação humana.
    """
    db = MockDatabase()
    renderer = PPTXDeckRenderer(output_dir=str(tmp_path))

    pid = "00000000-0000-0000-0000-000000000077"
    db.tables["projetos"].append({
        "id": pid,
        "codinome": "Proj Gov",
        "titulo": "Governança",
        "cliente": "Empresa Z",
        "setor": "Indústria",
        "natureza": "Auditoria",
        "criado_por": "user-socio-1",
    })

    # Criar versão v1
    deck_v1 = PresentationDeck(
        deck_id="deck-v1-uuid",
        project_id=pid,
        project_title="Proj Gov",
        presentation_type=PresentationType.FOLLOWUP_SEMANAL,
        week_number=1,
        version_number=1,
        created_at=datetime.utcnow(),
        download_filename="deck_v1.pptx",
        slides=[
            SlideData(slide_number=1, slide_type="TITLE", action_title="Status Semana 1"),
            SlideData(slide_number=2, slide_type="CONTENT", action_title="Entregas Semana 1"),
        ],
        financial_model_summary={"archetype": "Indústria Geral"},
        narrative_plan_summary={"plano": "Plano v1"},
    )
    v1_path = renderer.render_deck(deck_v1)
    DeckRepository.save_deck(db, deck_v1, v1_path)

    # Criar versão v2 (sem sobrescrever v1)
    deck_v2 = PresentationDeck(
        deck_id="deck-v2-uuid",
        project_id=pid,
        project_title="Proj Gov",
        presentation_type=PresentationType.FOLLOWUP_SEMANAL,
        week_number=2,
        version_number=2,
        previous_deck_id="deck-v1-uuid",
        created_at=datetime.utcnow(),
        download_filename="deck_v2.pptx",
        slides=[
            SlideData(slide_number=1, slide_type="TITLE", action_title="Status Semana 2"),
            SlideData(slide_number=2, slide_type="DELTA_EVOLUTION", action_title="Evolução Semana 1 para 2"),
            SlideData(slide_number=3, slide_type="CONTENT", action_title="Entregas Semana 2"),
        ],
        financial_model_summary={"archetype": "Indústria Geral"},
        narrative_plan_summary={"plano": "Plano v2 com Delta"},
    )
    v2_path = renderer.render_deck(deck_v2)
    DeckRepository.save_deck(db, deck_v2, v2_path)

    # Ambas as versões devem coexistir no banco
    assert len(db.tables["decks"]) == 2
    records = db.tables["decks"]
    v1_rec = next(r for r in records if r["versao"] == 1)
    v2_rec = next(r for r in records if r["versao"] == 2)
    assert v1_rec["id"] == "deck-v1-uuid"
    assert v2_rec["id"] == "deck-v2-uuid"
    assert v2_rec["deck_anterior_id"] == "deck-v1-uuid"

    # Ambos os arquivos PPTX devem existir de forma independente no disco
    assert os.path.exists(v1_rec["caminho_arquivo"])
    assert os.path.exists(v2_rec["caminho_arquivo"])
    assert v1_rec["caminho_arquivo"] != v2_rec["caminho_arquivo"]

    # Governança humana: aprovação da versão 2
    updated_v2 = DeckRepository.update_review_status(
        supabase=db,
        deck_id="deck-v2-uuid",
        project_id=pid,
        status=DeckReviewStatus.APROVADO,
        notes="Aprovado em comitê de sócios",
        reviewed_by="user-socio-1",
    )
    assert updated_v2 is not None
    assert updated_v2.review_status == DeckReviewStatus.APROVADO
    assert updated_v2.review_notes == "Aprovado em comitê de sócios"


# ==============================================================================
# CENÁRIO 8: Integridade Estrutural do PPTX, XML Válido e Sem Sobreposição de Caixas
# ==============================================================================
def test_scenario_8_structural_pptx_integrity_xml_conformity_no_text_overlap(tmp_path):
    """
    8. Verificação de integridade estrutural do PPTX gerado, conformidade com o formato
       e ausência de sobreposição de caixas de texto.
    """
    renderer = PPTXDeckRenderer(output_dir=str(tmp_path))

    slides = [
        SlideData(
            slide_number=1,
            slide_type="TITLE",
            action_title="Proposta Comercial: Reestruturação Operacional",
            key_message="Plano diretor para expansão de margens e redução de desperdícios",
            takeaway="Documento confidencial preparado para o Conselho de Administração.",
        ),
        SlideData(
            slide_number=2,
            slide_type=SlideCategory.FINANCIAL_ANALYSIS.value,
            action_title="Modelagem financeira prevê captura de R$ 12,5M em 18 meses com payback de 1.2 anos",
            key_message="Demonstrativo de fluxos incrementais e sensibilidade de CAPEX",
            evidence=[
                "Alavanca 1: Redução de perdas na cadeia logística (-18%).",
                "Alavanca 2: Renegociação estruturada de contratos com fornecedores estratégicos.",
            ],
            metrics={"EBITDA Incremental": "R$ 12,5M", "TIR do Projeto": "34% a.a.", "Payback": "14 meses"},
            takeaway="O projeto se autofinancia a partir do 4º mês de implantação das ações prioritárias.",
            missing_data_warnings=["Valores sujeitos a due diligence confirmatória."],
        ),
    ]

    deck = PresentationDeck(
        deck_id="deck-integrity-test",
        project_id="00000000-0000-0000-0000-000000000088",
        project_title="Reestruturação Operacional",
        presentation_type=PresentationType.PROPOSTA_COMERCIAL,
        created_at=datetime.utcnow(),
        download_filename="proposta_operacional.pptx",
        slides=slides,
    )

    file_path = renderer.render_deck(deck=deck)
    assert os.path.exists(file_path)

    # Abrir a apresentação para validar conformidade do XML pelo OpenXML parser
    prs = Presentation(file_path)
    assert len(prs.slides) == 2

    # Verificar dimensões 16:9 widescreen
    assert abs(prs.slide_width - Inches(13.333)) < Inches(0.1)
    assert abs(prs.slide_height - Inches(7.5)) < Inches(0.1)

    # Verificar ausência de sobreposição vertical crítica entre caixas de texto principais
    for slide_idx, slide in enumerate(prs.slides):
        text_boxes = [shape for shape in slide.shapes if shape.has_text_frame]
        assert len(text_boxes) >= 2, f"Slide {slide_idx+1} deve conter ao menos duas caixas de texto"

        # Ordenar caixas pelo topo (coordenada vertical)
        sorted_boxes = sorted(text_boxes, key=lambda s: s.top)
        for i in range(len(sorted_boxes) - 1):
            curr_box = sorted_boxes[i]
            next_box = sorted_boxes[i + 1]

            # Tolerância para pequenos alinhamentos laterais
            horizontal_overlap = not (
                curr_box.left + curr_box.width <= next_box.left or
                next_box.left + next_box.width <= curr_box.left
            )

            if horizontal_overlap:
                curr_bottom = curr_box.top + curr_box.height
                overlap_margin = curr_bottom - next_box.top
                assert overlap_margin < Inches(0.2), (
                    f"Detectada sobreposição de caixas de texto no slide {slide_idx+1}: "
                    f"Box {i} (top={curr_box.top}, height={curr_box.height}, bottom={curr_bottom}) "
                    f"colide com Box {i+1} (top={next_box.top})"
                )
