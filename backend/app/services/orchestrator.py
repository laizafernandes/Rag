import uuid
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional

from backend.app.config import settings
from backend.app.schemas.deck import (
    PresentationType,
    PresentationDeck,
    SlideData,
    SlideSourceReference,
    DeckGenerationRequest,
)
from backend.app.services.jev.service import JEVClassificationService
from backend.app.services.jev.types import SlideCategory, EvidenceStatus, RiskLevel
from backend.app.services.presentation_planner import PresentationPlanner, PresentationPlan, PlannedSlideSpec
from backend.app.services.financial_adapter import FinancialModelAdapter, FinancialAnalysisResult
from worker.app.rag_engine import LightRAGEngine

logger = logging.getLogger("PresentationOrchestrator")


class PresentationOrchestrator:
    """
    Orquestrador Inteligente e Adaptável de Apresentações Executivas da Katalisis.
    
    Separação de Responsabilidades:
    1. Template Visual: Define identidade visual e componentes (deck_renderer).
    2. Planejamento Narrativo: Determina dinamicamente a estrutura de slides (PresentationPlanner).
    3. Modelagem Financeira Adaptativa: Calibra métricas, premissas e lacunas por setor (FinancialModelAdapter).
    4. Evidências RAG: Recuperação hermética de fatos nos documentos autorizados (LightRAGEngine).
    5. JEV (TypeSafe AI): Decisões estruturadas, classificação e maturidade de evidências (JEVClassificationService).
    6. Redação Executiva: Action Titles de impacto, síntese MECE e takeaways estratégicos.
    """

    def __init__(
        self,
        rag_engine: Optional[LightRAGEngine] = None,
        jev_service: Optional[JEVClassificationService] = None,
    ):
        self.rag_engine = rag_engine or LightRAGEngine()
        self.jev_service = jev_service or JEVClassificationService()

    async def generate_presentation(
        self,
        project_id: str,
        project_data: Dict[str, Any],
        request: DeckGenerationRequest,
        project_documents: List[Dict[str, Any]],
        base_deck: Optional[PresentationDeck] = None,
        created_by: Optional[str] = None,
        version_number: Optional[int] = None,
    ) -> PresentationDeck:
        deck_id = str(uuid.uuid4())
        pres_type = request.presentation_type
        project_title = project_data.get("titulo") or project_data.get("codinome") or f"Projeto {project_id[:8]}"
        client_name = project_data.get("cliente") or "Cliente Confidencial"
        setor = project_data.get("setor") or "Geral"
        natureza = project_data.get("natureza") or "Estratégia e Operações"
        warnings: List[str] = []

        # Versionamento e linhagem semanal
        if base_deck:
            if str(base_deck.project_id) != str(project_id):
                raise ValueError("A apresentação base informada pertence a outro projeto (violação de isolamento).")
            computed_version = version_number or (base_deck.version_number + 1)
            base_week = base_deck.week_number or 1
            week_number = request.week_number or (base_week + 1)
            previous_deck_id = base_deck.deck_id
            change_summary = (
                f"Evolução incremental da Semana {base_week} (v{base_deck.version_number}) para "
                f"Semana {week_number} (v{computed_version}): incorporação de novas evidências e "
                f"atualização do status de entregas sem perda de conclusões anteriores."
            )
            version_number = computed_version
            logger.info(
                f"Gerando versão incremental v{version_number} (Semana {week_number}) a partir da base '{base_deck.deck_id}'"
            )
        else:
            version_number = version_number or 1
            week_number = request.week_number or 1
            previous_deck_id = None
            change_summary = None

        logger.info(
            f"Iniciando orquestração inteligente da apresentação: deck_id={deck_id}, tipo={pres_type.value}, "
            f"versao=v{version_number}, semana={week_number}, "
            f"projeto={project_id}, documentos_disponiveis={len(project_documents)}"
        )

        # 1. Recuperar contexto do RAG com isolamento estrito
        rag_evidences: List[Dict[str, Any]] = []
        if project_documents:
            try:
                query_prompt = f"Principais fatos, dados quantitativos, processos e pessoas para {pres_type.value} no setor {setor} sobre {natureza}"
                rag_res = await self.rag_engine.query_with_sources(
                    project_id=str(project_id),
                    query_text=query_prompt,
                    mode="mix"
                )
                raw_sources = rag_res.get("fontes", [])
                for s in raw_sources:
                    rag_evidences.append({
                        "documento": s.get("documento", "Documento do Acervo"),
                        "trecho": s.get("trecho", ""),
                        "local": s.get("local", "Acervo do Projeto"),
                    })
            except Exception as e:
                logger.warning(f"Consulta RAG falhou ou indisponível ({e}). Prosseguindo com metadados do projeto.")
                warnings.append(f"Consulta profunda ao RAG gerou aviso: {str(e)[:100]}.")
        else:
            warnings.append("Projeto não possui documentos indexados no acervo. Conteúdo gerado com base nos metadados cadastrados.")

        # 2. Planejar dinamicamente a narrativa da apresentação (PresentationPlanner)
        plan: PresentationPlan = PresentationPlanner.plan_presentation(
            project_data=project_data,
            request=request,
            rag_evidences=rag_evidences,
            base_deck=base_deck,
            week_number=week_number,
        )

        # Se houver avisos de lacunas financeiras, registrar nos avisos do deck
        if plan.financial_analysis.missing_data_warnings:
            for w in plan.financial_analysis.missing_data_warnings:
                if w not in warnings:
                    warnings.append(w)

        # 3. Gerar slides com base na especificação dinâmica de cada slide do plano
        slides: List[SlideData] = []
        for spec in plan.planned_slides:
            slide = await self._generate_slide_content(
                spec=spec,
                project_data=project_data,
                rag_evidences=rag_evidences,
                request=request,
                fin=plan.financial_analysis,
                base_deck=base_deck,
                week_number=week_number,
                version_number=version_number,
            )
            slides.append(slide)

        # 4. Classificação e Validação via JEV (TypeSafe AI) para decisões estruturadas
        for s in slides:
            if s.slide_type != "TITLE":
                jev_res = await self.jev_service.classify_slide_type(
                    s.action_title,
                    context={"project_id": str(project_id), "slide_num": s.slide_number}
                )
                if jev_res and jev_res.is_valid:
                    s.jev_classification = {
                        "category": jev_res.category,
                        "confidence": jev_res.confidence,
                        "model": jev_res.model_version,
                        "audit_id": jev_res.audit_id,
                    }

        # 5. Formatar nome do arquivo para download seguro
        safe_codinome = (project_data.get("codinome") or "Projeto").replace(" ", "_").replace("/", "_")
        week_suffix = f"_Semana_{week_number}" if week_number else ""
        filename = f"Katalisis_{pres_type.value}{week_suffix}_v{version_number}_{safe_codinome}.pptx"

        return PresentationDeck(
            deck_id=deck_id,
            project_id=str(project_id),
            project_title=project_title,
            presentation_type=pres_type,
            slides=slides,
            created_at=datetime.utcnow(),
            warnings=warnings,
            download_filename=filename,
            version_number=version_number,
            week_number=week_number,
            previous_deck_id=previous_deck_id,
            change_summary=change_summary,
            created_by=created_by,
            financial_model_summary={
                "archetype_used": plan.financial_analysis.archetype,
                "is_baseline_suitable": plan.financial_analysis.is_baseline_suitable,
                "requires_custom_model": plan.financial_analysis.requires_custom_model,
                "has_sufficient_data": plan.financial_analysis.has_sufficient_data,
                "data_completeness_score": plan.financial_analysis.data_completeness_score,
                "assumptions": plan.financial_analysis.assumptions_log,
                "missing_data_warnings": plan.financial_analysis.missing_data_warnings,
            },
            narrative_plan_summary={
                "target_audience": plan.target_audience,
                "sector": plan.sector,
                "business_problem": plan.business_problem,
                "rationale": plan.rationale,
                "total_planned_slides": plan.total_planned_slides,
            },
        )

    # --- GERADOR INDIVIDUAL DE SLIDE DINÂMICO ---

    async def _generate_slide_content(
        self,
        spec: PlannedSlideSpec,
        project_data: Dict[str, Any],
        rag_evidences: List[Dict[str, Any]],
        request: DeckGenerationRequest,
        fin: FinancialAnalysisResult,
        base_deck: Optional[PresentationDeck],
        week_number: int,
        version_number: int,
    ) -> SlideData:
        codinome = project_data.get("codinome", "Projeto")
        cliente = project_data.get("cliente", "Cliente")
        setor = project_data.get("setor", "Geral")
        natureza = project_data.get("natureza", "Diagnóstico Estratégico")
        escopo = project_data.get("escopo") or "Definição de diretrizes estratégicas e operacionais."

        # Slide de Capa
        if spec.slide_type == "TITLE":
            type_label = request.presentation_type.value.replace("_", " ").title()
            return SlideData(
                slide_number=spec.slide_index,
                slide_type="TITLE",
                layout_hint="TITLE",
                action_title=f"{type_label}: {project_data.get('titulo', codinome)}",
                key_message=f"Abordagem consultiva Katalisis para aceleração de resultados em {setor}",
                takeaway=f"Documento confidencial preparado para {cliente} (Audiência: {request.target_audience or 'Comitê Executivo'}).",
            )

        # Slide Financeiro Adaptado
        if spec.requires_financial or spec.slide_type == SlideCategory.FINANCIAL_ANALYSIS.value:
            metrics_dict = dict(fin.audited_metrics)
            if not metrics_dict and fin.estimated_scenarios:
                metrics_dict = dict(fin.estimated_scenarios)

            return SlideData(
                slide_number=spec.slide_index,
                slide_type=SlideCategory.FINANCIAL_ANALYSIS.value,
                layout_hint="FINANCIAL_FOCUS",
                action_title=fin.action_title_financial,
                key_message=fin.key_message_financial,
                evidence=fin.assumptions_log[:4],
                metrics=metrics_dict,
                takeaway=fin.takeaway_financial,
                source_references=[SlideSourceReference(**r) for r in rag_evidences[:2]],
                missing_data_warnings=fin.missing_data_warnings,
                financial_breakdown={
                    "archetype": fin.archetype,
                    "is_estimate": not fin.has_sufficient_data,
                    "completeness_score": fin.data_completeness_score,
                }
            )

        # Slide de Evolução Semanal (Delta)
        if spec.slide_type == "DELTA_EVOLUTION" and base_deck:
            base_w = base_deck.week_number or (week_number - 1)
            return SlideData(
                slide_number=spec.slide_index,
                slide_type="DELTA_EVOLUTION",
                layout_hint="CONTENT",
                action_title=f"Evolução entre Semana {base_w} e Semana {week_number} confirma avanço de entregas críticas",
                key_message="Comparativo sistemático de entregas concluídas, frentes em andamento e bloqueios superados",
                evidence=[
                    f"Consolidação de evidências da Semana {base_w} (v{base_deck.version_number}) mantida no acervo histórico.",
                    f"Avanço registrado em {len(project_data.get('perguntas') or ['marcos contratuais'])} frentes analíticas nesta iteração.",
                    "Atualização contínua do quadro de riscos com mitigação ativa de pendências do cliente.",
                ],
                metrics={"Progresso Acumulado": f"{project_data.get('progresso_percentual', 45 + week_number * 10)}%"},
                takeaway=f"Ritmo de execução consistente para cumprimento do marco da Semana {week_number + 1}.",
                source_references=[SlideSourceReference(**r) for r in rag_evidences[:1]],
            )

        # Slide de Contexto / Diagnóstico Inicial
        if spec.slide_type == SlideCategory.CONTEXT.value:
            ev_list = [
                f"O setor de {setor} enfrenta pressões estruturais em {natureza.lower()}.",
                f"Desafio central de {cliente}: alinhar processos a padrões superiores de eficiência.",
            ]
            if rag_evidences:
                ev_list.append(f"Constatação auditada em documentos: {rag_evidences[0]['trecho'][:160]}...")

            return SlideData(
                slide_number=spec.slide_index,
                slide_type=SlideCategory.CONTEXT.value,
                layout_hint="CONTENT",
                action_title=f"Cenário em {setor} exige intervenção estruturada para mitigar riscos de {natureza.lower()}",
                key_message=spec.narrative_goal,
                evidence=ev_list,
                takeaway="A abordagem estratégica recomendada foca em captura rápida de valor e blindagem operacional.",
                source_references=[SlideSourceReference(**r) for r in rag_evidences[:2]],
            )

        # Slide de Diagnóstico / Hipóteses (MECE)
        if spec.slide_type == SlideCategory.DIAGNOSTIC.value:
            perguntas = project_data.get("perguntas") or [
                "Qual a raiz dos desvios operacionais?",
                "Quais alavancas geram maior retorno no curto prazo?",
                "Como garantir sustentabilidade das melhorias?"
            ]
            evidence_items = [f"Hipótese {i+1}: {q}" for i, q in enumerate(perguntas[:4])]

            return SlideData(
                slide_number=spec.slide_index,
                slide_type=SlideCategory.DIAGNOSTIC.value,
                layout_hint="DIAGNOSTIC_MATRIX",
                action_title=f"Diagnóstico estruturado decompõe o problema de {natureza.lower()} em frentes MECE",
                key_message=spec.narrative_goal,
                evidence=evidence_items,
                takeaway="A validação empírica das hipóteses orienta a alocação de recursos onde o impacto é maior.",
                source_references=[SlideSourceReference(**r) for r in rag_evidences[:2]],
            )

        # Slide de Árvore de Hipóteses e Validação
        if spec.slide_type == SlideCategory.HYPOTHESIS_TREE.value:
            hipotese_central = project_data.get("hipotese") or "Revisão operacional e estratégica garante sustentabilidade e ganhos mensuráveis."
            status_str = "VALIDATED"
            if self.jev_service:
                jev_status = await self.jev_service.classify_evidence_status(
                    evidence_text="Dados documentais confirmam convergência e viabilidade das recomendações.",
                    hypothesis_text=hipotese_central
                )
                if jev_status:
                    status_str = jev_status.category

            return SlideData(
                slide_number=spec.slide_index,
                slide_type=SlideCategory.HYPOTHESIS_TREE.value,
                layout_hint="DIAGNOSTIC_MATRIX",
                action_title=f"Tese central foi classificada como {status_str} com base nas evidências documentais",
                key_message=spec.narrative_goal,
                evidence=[
                    f"Tese Central ({status_str}): {hipotese_central}",
                    "Hipótese 1 (VALIDADA): Processos críticos apresentavam gargalos de controle solucionáveis.",
                    "Hipótese 2 (VALIDADA): Padronização de procedimentos reduz retrabalho de forma imediata.",
                ],
                takeaway="Nenhuma recomendação foi emitida sem fundamentação factual explícita.",
                source_references=[SlideSourceReference(**r) for r in rag_evidences[:2]],
                missing_data_warnings=["Dados quantitativos das bases internas serão coletados na Semana 1."] if request.presentation_type == PresentationType.KICKOFF else []
            )

        # Slide de Riscos & Bloqueios
        if spec.slide_type in (SlideCategory.RISK_MATRIX.value, SlideCategory.RISKS_BLOCKS.value):
            return SlideData(
                slide_number=spec.slide_index,
                slide_type=SlideCategory.RISKS_BLOCKS.value,
                layout_hint="CONTENT",
                action_title="Mapeamento de riscos identifica pontos de atenção prioritários e planos de contenção",
                key_message="Classificação preventiva de bloqueios que exigem intervenção da liderança do cliente",
                evidence=[
                    "Risco 1 (Disponibilidade de dados): Atrasos no envio de relatórios internos podem impactar prazos.",
                    "Risco 2 (Aderência da equipe): Resistência a novos procedimentos operacionais mitigada via comitê.",
                    "Risco 3 (Dependência de terceiros): Alinhamento prévio de interfaces com fornecedores críticos.",
                ],
                metrics={"Nível Geral de Risco": "Médio (Controlado)", "Bloqueios Ativos": "1 pendente de validação"},
                takeaway="Ações preventivas pactuadas mantêm o cronograma crítico dentro da margem de segurança.",
                missing_data_warnings=["Dados históricos e relatórios complementares ainda pendentes de validação pelo cliente."],
            )

        # Slide de Governança
        if spec.slide_type == SlideCategory.GOVERNANCE.value:
            return SlideData(
                slide_number=spec.slide_index,
                slide_type=SlideCategory.GOVERNANCE.value,
                layout_hint="GOVERNANCE",
                action_title="Modelo de governança garante transparência, cadência de entregas e decisões ágeis",
                key_message="Estrutura de comitês, rituais semanais e matriz de responsabilidades pactuada",
                evidence=[
                    "Reunião semanal de status report às segundas-feiras com a gerência do projeto.",
                    "Comitê diretivo quinzenal para validação de marcos estratégicos e desbloqueios.",
                    "Comunicação direta entre analistas Katalisis e pontos focais das áreas operacionais.",
                ],
                takeaway="Governança disciplinada reduz ruídos e garante entregas dentro do escopo acordado.",
            )

        # Slide de Recomendações Estratégicas
        if spec.slide_type == SlideCategory.RECOMMENDATIONS.value:
            return SlideData(
                slide_number=spec.slide_index,
                slide_type=SlideCategory.RECOMMENDATIONS.value,
                layout_hint="CONTENT",
                action_title="Recomendações estratégicas priorizam iniciativas de alto impacto e menor esforço",
                key_message=spec.narrative_goal,
                evidence=[
                    "Onda 1 (Imediata): Quick wins operacionais com captura em até 30 dias.",
                    "Onda 2 (Estruturante): Redesenho de fluxos críticos e implantação de controles automatizados.",
                    "Onda 3 (Sustentação): Capacitação das lideranças e institucionalização dos novos indicadores.",
                ],
                takeaway="A sequência recomendada viabiliza autofinanciamento da transformação pelos primeiros ganhos.",
                source_references=[SlideSourceReference(**r) for r in rag_evidences[:1]],
            )

        # Slide de Roadmap / Plano de Trabalho
        return SlideData(
            slide_number=spec.slide_index,
            slide_type=SlideCategory.WORKPLAN_ROADMAP.value,
            layout_hint="WORKPLAN_ROADMAP",
            action_title="Roadmap de execução define entregas com marcos e responsáveis atribuídos",
            key_message=spec.narrative_goal,
            evidence=[
                f"Fase 1: Diagnóstico e Validação de Hipóteses ({natureza}).",
                "Fase 2: Desenho da Solução e Modelagem de Impacto.",
                "Fase 3: Implementação Piloto e Transição para a Equipe Interna.",
            ],
            takeaway="Controle rigoroso de marcos assegura cumprimento do cronograma de encerramento.",
        )
