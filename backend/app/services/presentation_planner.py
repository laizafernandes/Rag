import logging
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

from backend.app.schemas.deck import PresentationType, DeckGenerationRequest
from backend.app.services.financial_adapter import FinancialModelAdapter, FinancialAnalysisResult
from backend.app.services.jev.types import SlideCategory

logger = logging.getLogger("PresentationPlanner")


class PlannedSlideSpec(BaseModel):
    """Especificação individual de um slide planejado pela IA."""
    slide_index: int
    slide_type: str
    layout_hint: str
    narrative_goal: str
    target_section: str
    requires_financial: bool = False
    requires_evidence: bool = True
    adaptation_reason: Optional[str] = None


class PresentationPlan(BaseModel):
    """Plano narrativo dinâmico gerado pela IA antes da redação do conteúdo."""
    presentation_type: PresentationType
    target_audience: str
    sector: str
    business_problem: str
    rationale: str
    planned_slides: List[PlannedSlideSpec]
    financial_analysis: FinancialAnalysisResult
    total_planned_slides: int


class PresentationPlanner:
    """
    Planejador Narrativo Inteligente da Plataforma Katalisis.
    
    Responsabilidade:
    Determinar DYNAMICAMENTE quais slides são necessários, sua ordem lógica e objetivo,
    adaptando-se ao:
    - Tipo de apresentação (Proposta, Kickoff, Follow-up, Entrega Final)
    - Setor do cliente (Varejo, Energia, Tech, Agro, Finanças)
    - Natureza e problema de negócio (Crescimento, Eficiência, M&A, Reestruturação)
    - Público-alvo (Conselho de Administração, Comitê Executivo, Operações)
    - Evidências documentais e maturidade dos dados
    - Evolução semanal (delta em relação ao deck anterior)
    """

    @classmethod
    def plan_presentation(
        cls,
        project_data: Dict[str, Any],
        request: DeckGenerationRequest,
        rag_evidences: List[Dict[str, Any]],
        base_deck: Optional[Any] = None,
        week_number: Optional[int] = None,
    ) -> PresentationPlan:
        pres_type = request.presentation_type
        setor = project_data.get("setor") or "Geral"
        natureza = project_data.get("natureza") or "Estratégia e Operações"
        tipo = project_data.get("tipo") or "Crescimento"
        titulo = project_data.get("titulo") or project_data.get("codinome") or "Projeto"
        audience = request.target_audience or cls._infer_default_audience(pres_type)

        # 1. Executar análise financeira adaptável
        financial_analysis = FinancialModelAdapter.analyze_project_financials(
            project_data=project_data,
            rag_evidences=rag_evidences,
            focus_areas=request.focus_areas,
            financial_mode=request.financial_model_mode,
        )

        planned_slides: List[PlannedSlideSpec] = []
        rationale_items: List[str] = []

        # 2. Planejar a narrativa adaptativa por tipo de apresentação
        if pres_type == PresentationType.PROPOSTA_COMERCIAL:
            planned_slides, rationale = cls._plan_proposta_comercial(
                project_data, request, audience, financial_analysis, rag_evidences
            )
        elif pres_type == PresentationType.KICKOFF:
            planned_slides, rationale = cls._plan_kickoff(
                project_data, request, audience, financial_analysis, rag_evidences
            )
        elif pres_type == PresentationType.FOLLOWUP_SEMANAL:
            planned_slides, rationale = cls._plan_followup_semanal(
                project_data, request, audience, financial_analysis, rag_evidences, base_deck, week_number
            )
        elif pres_type == PresentationType.ENTREGA_FINAL:
            planned_slides, rationale = cls._plan_entrega_final(
                project_data, request, audience, financial_analysis, rag_evidences
            )
        else:
            raise ValueError(f"Tipo de apresentação desconhecido: {pres_type}")

        # Garantir renumeração sequencial correta dos slides (1-indexed)
        for i, s in enumerate(planned_slides, start=1):
            s.slide_index = i

        logger.info(
            f"Plano narrativo elaborado: tipo={pres_type.value}, publico={audience}, setor={setor}, "
            f"total_slides={len(planned_slides)}, modelo_financeiro={financial_analysis.archetype}"
        )

        return PresentationPlan(
            presentation_type=pres_type,
            target_audience=audience,
            sector=setor,
            business_problem=natureza,
            rationale=rationale,
            planned_slides=planned_slides,
            financial_analysis=financial_analysis,
            total_planned_slides=len(planned_slides),
        )

    @classmethod
    def _infer_default_audience(cls, pres_type: PresentationType) -> str:
        if pres_type == PresentationType.PROPOSTA_COMERCIAL:
            return "Comitê Executivo / Patrocinador"
        elif pres_type == PresentationType.KICKOFF:
            return "Equipe do Projeto & Liderança"
        elif pres_type == PresentationType.FOLLOWUP_SEMANAL:
            return "Comitê de Acompanhamento / Gerência"
        elif pres_type == PresentationType.ENTREGA_FINAL:
            return "Conselho de Administração / Diretoria"
        return "Comitê Executivo"

    # --- ESTRATÉGIAS DE PLANEJAMENTO NARRATIVO ---

    @classmethod
    def _plan_proposta_comercial(
        cls,
        p: Dict[str, Any],
        req: DeckGenerationRequest,
        audience: str,
        fin: FinancialAnalysisResult,
        rag_evidences: List[Dict[str, Any]],
    ) -> (List[PlannedSlideSpec], str):
        slides: List[PlannedSlideSpec] = []
        setor = p.get("setor", "Geral")
        natureza = p.get("natureza", "Estratégia")

        # Slide 1: Capa
        slides.append(PlannedSlideSpec(
            slide_index=1,
            slide_type="TITLE",
            layout_hint="TITLE",
            narrative_goal="Apresentar o título do projeto, cliente e posicionamento da Katalisis",
            target_section="Capa",
            requires_evidence=False,
        ))

        # Slide 2: Contexto & Desafio de Negócio
        slides.append(PlannedSlideSpec(
            slide_index=2,
            slide_type=SlideCategory.CONTEXT.value,
            layout_hint="CONTENT",
            narrative_goal=f"Mapear o contexto setorial de {setor} e enquadrar o desafio de {natureza}",
            target_section="Contexto & Diagnóstico",
            requires_evidence=True,
        ))

        # Slide 3: Tese de Impacto Econômico / Financeiro (Adaptado pelo setor)
        if fin.slide_needed:
            slides.append(PlannedSlideSpec(
                slide_index=3,
                slide_type=SlideCategory.FINANCIAL_ANALYSIS.value,
                layout_hint="FINANCIAL_FOCUS",
                narrative_goal=f"Demonstrar a lógica de retorno econômico sob a ótica de {fin.archetype}",
                target_section="Impacto Financeiro & Viabilidade",
                requires_financial=True,
                adaptation_reason=f"Adaptado ao arquétipo financeiro de {fin.archetype} ({'com premissas estimadas' if not fin.has_sufficient_data else 'com dados auditados'})",
            ))

        # Slide 4: Escopo de Trabalho & Frentes de Atuação
        slides.append(PlannedSlideSpec(
            slide_index=4,
            slide_type=SlideCategory.WORKPLAN_ROADMAP.value,
            layout_hint="WORKPLAN_ROADMAP",
            narrative_goal="Estruturar as frentes de trabalho com entregáveis e critérios de sucesso claros",
            target_section="Escopo Proposto",
            requires_evidence=True,
        ))

        # Slide 5 (Opcional por audiência): Se audiência for técnica/operacional, insere slide de rituais e governança detalhada
        if "operaç" in audience.lower() or "técnic" in audience.lower():
            slides.append(PlannedSlideSpec(
                slide_index=5,
                slide_type=SlideCategory.GOVERNANCE.value,
                layout_hint="GOVERNANCE",
                narrative_goal="Detalhar os rituais semanais, matriz RACI e canais de comunicação com a equipe do cliente",
                target_section="Governança da Parceria",
                requires_evidence=False,
                adaptation_reason="Slide inserido especificamente para audiência operacional/técnica",
            ))

        # Slide Final: Mobilização & Próximos Passos
        slides.append(PlannedSlideSpec(
            slide_index=len(slides) + 1,
            slide_type=SlideCategory.RECOMMENDATIONS.value,
            layout_hint="CONTENT",
            narrative_goal="Definir os passos imediatos de formalização, alocação e agenda da Semana 1",
            target_section="Mobilização & Próximos Passos",
            requires_evidence=False,
        ))

        rationale = f"Proposta comercial planejada para audiência '{audience}' no setor '{setor}'. Estrutura com {len(slides)} slides focada em tese de negócio e mobilização ágil."
        return slides, rationale

    @classmethod
    def _plan_kickoff(
        cls,
        p: Dict[str, Any],
        req: DeckGenerationRequest,
        audience: str,
        fin: FinancialAnalysisResult,
        rag_evidences: List[Dict[str, Any]],
    ) -> (List[PlannedSlideSpec], str):
        slides: List[PlannedSlideSpec] = []
        setor = p.get("setor", "Geral")

        # 1. Capa
        slides.append(PlannedSlideSpec(
            slide_index=1,
            slide_type="TITLE",
            layout_hint="TITLE",
            narrative_goal="Alinhamento inicial do projeto e abertura oficial dos trabalhos",
            target_section="Capa",
            requires_evidence=False,
        ))

        # 2. Objetivos & Metas de Sucesso
        slides.append(PlannedSlideSpec(
            slide_index=2,
            slide_type=SlideCategory.CONTEXT.value,
            layout_hint="CONTENT",
            narrative_goal="Estabelecer os objetivos estratégicos e critérios tangíveis de sucesso do projeto",
            target_section="Objetivos & Metas",
            requires_evidence=True,
        ))

        # 3. Árvore de Hipóteses & Perguntas Críticas (MECE)
        slides.append(PlannedSlideSpec(
            slide_index=3,
            slide_type=SlideCategory.HYPOTHESIS_TREE.value,
            layout_hint="DIAGNOSTIC_MATRIX",
            narrative_goal="Apresentar a árvore de problemas e hipóteses investigadas pela metodologia Katalisis",
            target_section="Árvore de Hipóteses",
            requires_evidence=True,
        ))

        # 4. Matriz de Riscos Iniciais & Dependências
        slides.append(PlannedSlideSpec(
            slide_index=4,
            slide_type=SlideCategory.RISK_MATRIX.value,
            layout_hint="CONTENT",
            narrative_goal="Mapear os riscos críticos iniciais, acessos necessários e potenciais bloqueios",
            target_section="Riscos & Bloqueios",
            requires_evidence=True,
        ))

        # 5. Governança e Rituais
        slides.append(PlannedSlideSpec(
            slide_index=5,
            slide_type=SlideCategory.GOVERNANCE.value,
            layout_hint="GOVERNANCE",
            narrative_goal="Definir papéis, rituais semanais de alinhamento e comitês de decisão",
            target_section="Governança",
            requires_evidence=False,
        ))

        # 6. Plano da Semana 1 & Entrevistas
        slides.append(PlannedSlideSpec(
            slide_index=6,
            slide_type=SlideCategory.WORKPLAN_ROADMAP.value,
            layout_hint="WORKPLAN_ROADMAP",
            narrative_goal="Apresentar o cronograma detalhado de entrevistas e solicitações da Semana 1",
            target_section="Plano da Semana 1",
            requires_evidence=False,
        ))

        rationale = f"Kickoff com 6 slides estruturados para alinhamento total de expectativas, governança e plano da Semana 1 no setor de {setor}."
        return slides, rationale

    @classmethod
    def _plan_followup_semanal(
        cls,
        p: Dict[str, Any],
        req: DeckGenerationRequest,
        audience: str,
        fin: FinancialAnalysisResult,
        rag_evidences: List[Dict[str, Any]],
        base_deck: Optional[Any],
        week_number: Optional[int],
    ) -> (List[PlannedSlideSpec], str):
        slides: List[PlannedSlideSpec] = []
        w_num = week_number or 1

        # 1. Capa
        slides.append(PlannedSlideSpec(
            slide_index=1,
            slide_type="TITLE",
            layout_hint="TITLE",
            narrative_goal=f"Relatório de Acompanhamento Semanal da Semana {w_num}",
            target_section="Capa",
            requires_evidence=False,
        ))

        # 2. Resumo de Progresso & Entregas Realizadas
        slides.append(PlannedSlideSpec(
            slide_index=2,
            slide_type=SlideCategory.WORKPLAN_ROADMAP.value,
            layout_hint="WORKPLAN_ROADMAP",
            narrative_goal="Demonstrar as entregas concluídas na semana e evolução dos marcos acordados",
            target_section="Progresso & Entregas",
            requires_evidence=True,
        ))

        # 3. Se houver versão anterior (base_deck), insere slide específico de Delta / Evolução
        if base_deck:
            slides.append(PlannedSlideSpec(
                slide_index=3,
                slide_type="DELTA_EVOLUTION",
                layout_hint="CONTENT",
                narrative_goal=f"Evidenciar a evolução comparativa entre a Semana {base_deck.week_number or (w_num - 1)} e a Semana {w_num}",
                target_section="Evolução Semanal",
                requires_evidence=True,
                adaptation_reason=f"Slide de evolução gerado automaticamente com base na versão v{base_deck.version_number}",
            ))

        # 4. Evidências Auditadas & Constatações da Semana
        slides.append(PlannedSlideSpec(
            slide_index=len(slides) + 1,
            slide_type=SlideCategory.DIAGNOSTIC.value,
            layout_hint="CONTENT",
            narrative_goal="Apresentar as constatações factuais validadas nos documentos analisados na semana",
            target_section="Evidências Auditadas",
            requires_evidence=True,
        ))

        # 5. Riscos, Bloqueios & Decisões Necessárias
        slides.append(PlannedSlideSpec(
            slide_index=len(slides) + 1,
            slide_type=SlideCategory.RISK_MATRIX.value,
            layout_hint="CONTENT",
            narrative_goal="Sinalizar riscos emergentes, bloqueios que dependem do cliente e decisões imediatas",
            target_section="Riscos & Bloqueios",
            requires_evidence=True,
        ))

        # 6. Compromissos e Metas da Próxima Semana
        slides.append(PlannedSlideSpec(
            slide_index=len(slides) + 1,
            slide_type=SlideCategory.WORKPLAN_ROADMAP.value,
            layout_hint="WORKPLAN_ROADMAP",
            narrative_goal=f"Fixar os compromissos, responsáveis e entregas da Semana {w_num + 1}",
            target_section="Metas da Próxima Semana",
            requires_evidence=False,
        ))

        rationale = f"Follow-up Semanal (Semana {w_num}) adaptado com {len(slides)} slides, priorizando entregas, bloqueios operacionais e delta comparativo."
        return slides, rationale

    @classmethod
    def _plan_entrega_final(
        cls,
        p: Dict[str, Any],
        req: DeckGenerationRequest,
        audience: str,
        fin: FinancialAnalysisResult,
        rag_evidences: List[Dict[str, Any]],
    ) -> (List[PlannedSlideSpec], str):
        slides: List[PlannedSlideSpec] = []
        setor = p.get("setor", "Geral")

        # 1. Capa
        slides.append(PlannedSlideSpec(
            slide_index=1,
            slide_type="TITLE",
            layout_hint="TITLE",
            narrative_goal="Relatório Executivo Final com conclusões estratégicas e recomendações",
            target_section="Capa",
            requires_evidence=False,
        ))

        # 2. Conclusões Executivas Principais (Executive Summary)
        slides.append(PlannedSlideSpec(
            slide_index=2,
            slide_type=SlideCategory.CONTEXT.value,
            layout_hint="CONTENT",
            narrative_goal="Sintetizar as conclusões mais relevantes para a tomada de decisão da diretoria",
            target_section="Conclusões Executivas",
            requires_evidence=True,
        ))

        # 3. Hipóteses Validadas vs Refutadas (Matriz de Resultados)
        slides.append(PlannedSlideSpec(
            slide_index=3,
            slide_type=SlideCategory.HYPOTHESIS_TREE.value,
            layout_hint="DIAGNOSTIC_MATRIX",
            narrative_goal="Expor o resultado da validação das hipóteses iniciais com suporte nas evidências apuradas",
            target_section="Hipóteses Validadas",
            requires_evidence=True,
        ))

        # 4. Impacto Financeiro Consolidado (se aplicável ao projeto)
        if fin.slide_needed:
            slides.append(PlannedSlideSpec(
                slide_index=4,
                slide_type=SlideCategory.FINANCIAL_ANALYSIS.value,
                layout_hint="FINANCIAL_FOCUS",
                narrative_goal=f"Consolidar o impacto financeiro, retornos e sensibilidade sob o modelo {fin.archetype}",
                target_section="Impacto Financeiro & Retorno",
                requires_financial=True,
                adaptation_reason=f"Modelagem final calibrada para {fin.archetype}",
            ))

        # 5. Recomendações Estratégicas Priorizadas
        slides.append(PlannedSlideSpec(
            slide_index=len(slides) + 1,
            slide_type=SlideCategory.RECOMMENDATIONS.value,
            layout_hint="CONTENT",
            narrative_goal="Apresentar as recomendações estratégicas priorizadas por impacto e esforço",
            target_section="Recomendações Estratégicas",
            requires_evidence=True,
        ))

        # 6. Roadmap de Transição e Próximos Passos
        slides.append(PlannedSlideSpec(
            slide_index=len(slides) + 1,
            slide_type=SlideCategory.WORKPLAN_ROADMAP.value,
            layout_hint="WORKPLAN_ROADMAP",
            narrative_goal="Definir o roadmap de sustentação e transição para a operação interna do cliente",
            target_section="Roadmap de Transição",
            requires_evidence=False,
        ))

        rationale = f"Apresentação final de projeto com {len(slides)} slides densos e executivos, desenhada para '{audience}' no setor de {setor}."
        return slides, rationale
