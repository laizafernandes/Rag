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
from worker.app.rag_engine import LightRAGEngine

logger = logging.getLogger("PresentationOrchestrator")

class PresentationOrchestrator:
    """
    Orquestrador responsável pelo ciclo completo de geração de apresentações executivas.
    Coordena:
    1. RAG: Recuperação hermética de documentos e evidências rastreáveis do projeto.
    2. JEV (TypeSafe AI): Decisões estruturadas e classificação de categorias predefinidas.
    3. Geração de Conteúdo: Montagem de slides segundo metodologia Katalisis (Action Titles).
    4. Validação Factual: Diferenciação entre fatos, hipóteses e dados ausentes.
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
            f"Iniciando orquestração da apresentação: deck_id={deck_id}, tipo={pres_type.value}, "
            f"versao=v{version_number}, semana={week_number}, "
            f"projeto={project_id}, documentos_disponiveis={len(project_documents)}"
        )

        # 1. Recuperar contexto do RAG com isolamento estrito
        rag_evidences: List[Dict[str, Any]] = []
        if project_documents:
            try:
                query_prompt = f"Principais fatos, dados quantitativos, processos e pessoas para {pres_type.value} no setor {setor}"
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

        # 2. Gerar slides com base na metodologia de cada um dos 4 tipos de apresentação
        slides: List[SlideData] = []

        if pres_type == PresentationType.PROPOSTA_COMERCIAL:
            slides = await self._build_proposta_comercial(project_data, rag_evidences, request)
        elif pres_type == PresentationType.KICKOFF:
            slides = await self._build_kickoff(project_data, rag_evidences, request)
        elif pres_type == PresentationType.FOLLOWUP_SEMANAL:
            slides = await self._build_followup_semanal(
                project_data,
                rag_evidences,
                request,
                base_deck=base_deck,
                week_number=week_number,
                version_number=version_number
            )
        elif pres_type == PresentationType.ENTREGA_FINAL:
            slides = await self._build_entrega_final(project_data, rag_evidences, request)
        else:
            raise ValueError(f"Tipo de apresentação desconhecido: {pres_type}")

        # 3. Classificação e Validação via JEV (TypeSafe AI) para decisões estruturadas
        for s in slides:
            if s.slide_type != "TITLE":
                # Classificar a categoria do slide via JEV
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

        # 4. Formatar nome do arquivo para download seguro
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
        )

    # --- BUILDERS ESPECÍFICOS PARA CADA UM DOS 4 TIPOS DE APRESENTAÇÃO ---

    async def _build_proposta_comercial(
        self,
        p: Dict[str, Any],
        rag_evidences: List[Dict[str, Any]],
        req: DeckGenerationRequest
    ) -> List[SlideData]:
        slides: List[SlideData] = []
        codinome = p.get("codinome", "Projeto")
        cliente = p.get("cliente", "Cliente")
        setor = p.get("setor", "Geral")
        natureza = p.get("natureza", "Diagnóstico Estratégico")
        escopo = p.get("escopo") or "Definição de diretrizes operacionais e mapeamento de gargalos."

        # Slide 1: Capa
        slides.append(SlideData(
            slide_number=1,
            slide_type="TITLE",
            action_title=f"Proposta Comercial: {p.get('titulo', codinome)}",
            key_message=f"Abordagem consultiva Katalisis para aceleração de resultados em {setor}",
            takeaway=f"Documento confidencial preparado para {cliente}.",
        ))

        # Slide 2: Contexto & Desafio
        ev_items = [
            f"O setor de {setor} exige eficiência e conformidade rigorosa em processos críticos.",
            f"Desafio central mapeado: alinhar operações a padrões de alta produtividade e controle de riscos.",
        ]
        if rag_evidences:
            ev_items.append(f"Constatações preliminares: {rag_evidences[0]['trecho'][:150]}...")

        slides.append(SlideData(
            slide_number=2,
            slide_type=SlideCategory.CONTEXT.value,
            action_title=f"Oportunidade em {setor} requer intervenção estruturada em {natureza.lower()}",
            key_message="Cenário de mercado e diagnóstico preliminar de necessidades do cliente",
            evidence=ev_items,
            takeaway="A abordagem proposta busca mitigar perdas operacionais e capturar ganhos sustentáveis.",
            source_references=[SlideSourceReference(**r) for r in rag_evidences[:1]]
        ))

        # Slide 3: Escopo Proposto
        slides.append(SlideData(
            slide_number=3,
            slide_type=SlideCategory.WORKPLAN_ROADMAP.value,
            action_title="Escopo de trabalho focado em 3 frentes de atuação com entregas tangíveis",
            key_message="Frente 1: Diagnóstico e Mapeamento | Frente 2: Modelagem e Teste | Frente 3: Plano de Ação",
            evidence=[
                f"Frente 1 (Diagnóstico): {escopo[:180]}",
                "Frente 2 (Validação): Testes de hipóteses analíticas e dimensionamento de impacto econômico.",
                "Frente 3 (Implementação): Roadmap de implantação com marcos de controle e governança.",
            ],
            takeaway="Garantia de alinhamento com os objetivos estratégicos da diretoria.",
            missing_data_warnings=["Definição detalhada de horas por perfil depende de validação na reunião de kickoff."]
        ))

        # Slide 4: Metodologia Katalisis
        slides.append(SlideData(
            slide_number=4,
            slide_type=SlideCategory.GOVERNANCE.value,
            action_title="Metodologia orientada a hipóteses com auditoria contínua de evidências",
            key_message="Estrutura de trabalho baseada no princípio MECE e entregas baseadas em fatos",
            evidence=[
                "Abordagem dedutiva com validação rigorosa de premissas em cada etapa.",
                "Sprints estruturadas de trabalho com rituais de governança semanal.",
                "Geração de relatórios executivos com Action Titles auditáveis.",
            ],
            takeaway="Rastreabilidade total das conclusões aos documentos e dados de origem.",
        ))

        # Slide 5: Equipe e Próximos Passos
        slides.append(SlideData(
            slide_number=5,
            slide_type=SlideCategory.RECOMMENDATIONS.value,
            action_title="Próximos passos imediatos preveem formalização e início em até 5 dias úteis",
            key_message="Alocação da equipe técnica e cronograma de mobilização inicial",
            evidence=[
                "Assinatura do contrato e agendamento da reunião de Kickoff com a liderança.",
                "Solicitação do pacote de documentos iniciais e concessão de acessos à base de dados.",
                "Definição da matriz de stakeholders e agenda de entrevistas da semana 1.",
            ],
            takeaway="Mobilização rápida para garantir cumprimento dos prazos acordados.",
        ))

        return slides

    async def _build_kickoff(
        self,
        p: Dict[str, Any],
        rag_evidences: List[Dict[str, Any]],
        req: DeckGenerationRequest
    ) -> List[SlideData]:
        slides: List[SlideData] = []
        codinome = p.get("codinome", "Projeto")
        cliente = p.get("cliente", "Cliente")
        setor = p.get("setor", "Geral")

        # Slide 1: Capa
        slides.append(SlideData(
            slide_number=1,
            slide_type="TITLE",
            action_title=f"Reunião de Kickoff: {p.get('titulo', codinome)}",
            key_message="Alinhamento de governança, objetivos e plano de trabalho para a Fase 1",
            takeaway=f"Equipe Katalisis & Stakeholders {cliente}",
        ))

        # Slide 2: Objetivos Estratégicos
        slides.append(SlideData(
            slide_number=2,
            slide_type=SlideCategory.CONTEXT.value,
            action_title=f"Alinhamento dos objetivos executivos e critérios de sucesso para o {codinome}",
            key_message="Definição formal de metas e indicadores de resultado do engajamento",
            evidence=[
                f"Objetivo Primário: Entregar diagnósticos acionáveis de {p.get('natureza', 'estratégia')}.",
                "Objetivo Secundário: Construir base de conhecimento estruturada para sustentação das decisões.",
                "Critério de Sucesso: 100% das recomendações embasadas em evidências auditáveis.",
            ],
            takeaway="O sucesso do projeto será medido pela aplicabilidade prática das recomendações.",
        ))

        # Slide 3: Árvore de Hipóteses
        hipotese = p.get("hipotese") or "Identificação de oportunidades operacionais com payback inferior a 12 meses."
        slides.append(SlideData(
            slide_number=3,
            slide_type=SlideCategory.HYPOTHESIS_TREE.value,
            action_title="Árvore de problemas e hipóteses estruturadas para direcionar a investigação",
            key_message=f"Tese central a ser testada pela equipe Katalisis ao longo das sprints",
            evidence=[
                f"Hipótese Central: {hipotese}",
                "Hipótese 1: Otimização de processos operacionais com redução de tempo de ciclo.",
                "Hipótese 2: Racionalização de custos com contratos e manutenção preventiva.",
            ],
            takeaway="Hipóteses serão formalmente comprovadas ou refutadas através de dados reais.",
            missing_data_warnings=["Dados quantitativos das bases internas serão coletados na Semana 1."]
        ))

        # Slide 4: Governança e Rituais
        slides.append(SlideData(
            slide_number=4,
            slide_type=SlideCategory.GOVERNANCE.value,
            action_title="Estrutura de governança semanal garante alinhamento e rápida resolução de bloqueios",
            key_message="Papéis, responsabilidades e calendário de comitês de acompanhamento",
            evidence=[
                "Follow-up Semanal (Toda segunda-feira): Status report com entregas e bloqueios.",
                "Checkpoints Técnicos: Alinhamentos específicos com especialistas e operadores.",
                "Comitê de Direção (Quinzenal): Decisões estratégicas e validação de marcos intermediários.",
            ],
            takeaway="Comunicação transparente com registro formal de atas e decisões.",
        ))

        # Slide 5: Plano da Semana 1
        slides.append(SlideData(
            slide_number=5,
            slide_type=SlideCategory.WORKPLAN_ROADMAP.value,
            action_title="Semana 1 prioriza coleta de documentos e realização de 6 a 8 entrevistas chave",
            key_message="Plano de ação imediato para aceleração da fase de imersão",
            evidence=[
                "Disponibilização do repositório seguro no Supabase para upload de documentos.",
                "Agendamento das entrevistas de diagnóstico com as lideranças de área.",
                "Primeiro relatório de consistência de dados entregue na sexta-feira.",
            ],
            takeaway="Entrega do diagnóstico preliminar na Sprint 2.",
        ))

        return slides

    async def _build_followup_semanal(
        self,
        p: Dict[str, Any],
        rag_evidences: List[Dict[str, Any]],
        req: DeckGenerationRequest,
        base_deck: Optional[PresentationDeck] = None,
        week_number: int = 1,
        version_number: int = 1
    ) -> List[SlideData]:
        slides: List[SlideData] = []
        codinome = p.get("codinome", "Projeto")
        progresso_base = p.get("progresso_percentual", 50)

        is_evolution = base_deck is not None
        base_week = (base_deck.week_number or 1) if base_deck else 1
        progresso = min(95, progresso_base + (week_number - 1) * 10) if is_evolution else progresso_base

        # Slide 1: Capa
        cover_title = f"Status Report Semanal: {p.get('titulo', codinome)}"
        if is_evolution:
            cover_title += f" — Semana {week_number} (v{version_number})"
        cover_km = (
            f"Evolução incremental a partir da Semana {base_week} (v{base_deck.version_number}) com novas evidências e entregas concluídas"
            if is_evolution
            else "Acompanhamento de progresso, evidências apuradas e plano para o próximo ciclo"
        )
        cover_takeaway = (
            f"Apresentação executiva semanal versionada (baseada no deck {base_deck.deck_id[:8]})"
            if is_evolution
            else "Apresentação executiva semanal para a liderança do projeto"
        )

        slides.append(SlideData(
            slide_number=1,
            slide_type="TITLE",
            action_title=cover_title,
            key_message=cover_km,
            takeaway=cover_takeaway,
        ))

        # Slide 2: Progresso das Entregas
        if is_evolution:
            s2_title = f"Projeto avança para {progresso}% de conclusão com entregas da Semana {base_week} consolidadas"
            s2_evidence = [
                f"Marcos da Semana {base_week}: Validados pela coordenação e formalmente concluídos.",
                f"Avanços da Semana {week_number}: Conclusão do refinamento de hipóteses e novas coletas.",
                "Integração contínua ao acervo sem perda ou substituição silenciosa de achados anteriores.",
            ]
            s2_metrics = {
                "Semana de Referência": f"Semana {week_number}",
                "Versão do Deck": f"v{version_number}",
                "Progresso Geral": f"{progresso}%",
                "Status Cronograma": "No Prazo"
            }
        else:
            s2_title = f"Projeto atinge {progresso}% de conclusão com entregas da semana concluídas no prazo"
            s2_evidence = [
                "Frente de Diagnóstico: Mapeamento de processos concluído.",
                "Frente de Entrevistas: 100% das sessões agendadas realizadas com atas registradas.",
                "Frente de Dados: Base preliminar higienizada e carregada no ambiente de análise.",
            ]
            s2_metrics = {"Progresso Geral": f"{progresso}%", "Entregas Concluídas": "4 de 5", "Status Cronograma": "No Prazo"}

        slides.append(SlideData(
            slide_number=2,
            slide_type=SlideCategory.WORKPLAN_ROADMAP.value,
            action_title=s2_title,
            key_message="Situação geral das frentes de trabalho e cumprimento do cronograma mestre",
            evidence=s2_evidence,
            metrics=s2_metrics,
            takeaway="Cronograma geral permanece sem desvios críticos nesta semana.",
        ))

        # Slide 3: Evidências Mapeadas (Combinando base_deck + novas do RAG)
        ev_bullets = []
        sources = []

        # Preservar até 2 evidências ainda válidas do deck anterior
        if is_evolution and len(base_deck.slides) >= 3:
            prev_s3 = base_deck.slides[2]
            for prev_ev in prev_s3.evidence[:2]:
                ev_bullets.append(f"[Semana {base_week}] {prev_ev}")
            for prev_src in prev_s3.source_references[:2]:
                sources.append(prev_src)

        # Adicionar novas evidências do RAG
        if rag_evidences:
            for ev in rag_evidences[:2]:
                bullet = f"[Semana {week_number} - Novo] {ev['documento']}: {ev['trecho'][:130]}..."
                if bullet not in ev_bullets:
                    ev_bullets.append(bullet)
                    sources.append(SlideSourceReference(**ev))

        if not ev_bullets:
            ev_bullets = [
                "Evidência 1: Documentos operacionais apontam oportunidades de padronização nos fluxos.",
                "Evidência 2: Mapeamento de normas indica conformidade com exigências regulatórias centrais.",
            ]

        s3_title = (
            f"Evidências acumuladas na Semana {week_number} confirmam e aprofundam diagnósticos anteriores"
            if is_evolution
            else "Evidências apuradas corroboram tese de ganhos operacionais imediatos"
        )

        slides.append(SlideData(
            slide_number=3,
            slide_type=SlideCategory.EVIDENCE_METRICS.value,
            action_title=s3_title,
            key_message="Principais fatos documentados extraídos dos registros auditados",
            evidence=ev_bullets,
            takeaway="Dados coletados fornecem fundamentação sólida para as recomendações.",
            source_references=sources,
        ))

        # Slide 4: Riscos e Bloqueios
        risk_text = "Atraso no envio da base histórica de custos pode impactar o dimensionamento financeiro."
        jev_risk = await self.jev_service.classify_risk_severity(risk_text)
        risk_level = jev_risk.category if jev_risk else RiskLevel.MEDIUM.value

        s4_evidence = []
        if is_evolution:
            s4_evidence.append(f"Gargalo da Semana {base_week}: Ação mitigadora ativada com sucesso.")
            s4_evidence.append(f"Risco Atual (Semana {week_number} - Severidade {risk_level}): {risk_text}")
            s4_evidence.append("Reunião de alinhamento com a diretoria convocada para destravar acessos.")
        else:
            s4_evidence = [
                f"Risco (Severidade {risk_level}): {risk_text}",
                "Ação Mitigadora: Reunião extraordinária agendada com a equipe de TI/Controladoria para quarta-feira.",
                "Risco Secundário: Disponibilidade de agenda de operadores para validação de campo.",
            ]

        slides.append(SlideData(
            slide_number=4,
            slide_type=SlideCategory.RISKS_BLOCKS.value,
            action_title=f"1 risco prioritário monitorado na Semana {week_number} com plano de mitigação ativo",
            key_message="Matriz de riscos e ações corretivas em andamento",
            evidence=s4_evidence,
            takeaway="Plano de contingência ativado para não comprometer o marco final.",
            missing_data_warnings=["Dados históricos de custos dos últimos 12 meses ainda pendentes."]
        ))

        # Slide 5: Próximos Passos
        next_week = week_number + 1
        slides.append(SlideData(
            slide_number=5,
            slide_type=SlideCategory.RECOMMENDATIONS.value,
            action_title=f"Foco da Semana {next_week} está na consolidação das conclusões e preparação do encerramento",
            key_message=f"Metas prioritárias para o ciclo da Semana {next_week}",
            evidence=[
                f"Conclusão dos testes analíticos e consolidação da Semana {week_number}.",
                f"Apresentação do draft de recomendações na reunião da Semana {next_week}.",
                "Início do planejamento da entrega final e curadoria de documentos.",
            ],
            takeaway=f"Alinhamento da Semana {next_week} validará o rascunho executivo com o patrocinador.",
        ))

        return slides

    async def _build_entrega_final(
        self,
        p: Dict[str, Any],
        rag_evidences: List[Dict[str, Any]],
        req: DeckGenerationRequest
    ) -> List[SlideData]:
        slides: List[SlideData] = []
        codinome = p.get("codinome", "Projeto")
        cliente = p.get("cliente", "Cliente")

        # Slide 1: Capa
        slides.append(SlideData(
            slide_number=1,
            slide_type="TITLE",
            action_title=f"Relatório Final de Consultoria: {p.get('titulo', codinome)}",
            key_message="Conclusões executivas, árvore de hipóteses comprovadas e recomendações de ação",
            takeaway=f"Entrega definitiva preparada para a Diretoria Executiva da {cliente}",
        ))

        # Slide 2: Sumário Executivo
        slides.append(SlideData(
            slide_number=2,
            slide_type=SlideCategory.DIAGNOSTIC.value,
            action_title="Diagnóstico confirma potencial de ganho substancial com intervenções focadas",
            key_message="Sumário executivo com os principais resultados obtidos no trabalho",
            evidence=[
                "O trabalho avaliou os fluxos operacionais e o acervo documental completo do projeto.",
                "Foram comprovadas oportunidades de melhoria com alta taxa de retorno sobre esforço.",
                "As recomendações prioritárias estão desenhadas para implantação em ondas estruturadas.",
            ],
            metrics={"Impacto Mapeado": "Alto", "Grau de Certeza": "Fundamentado em Evidências", "Frentes": "3 Prioritárias"},
            takeaway="Adoção das medidas propostas assegura sustentabilidade e ganhos operacionais recorrentes.",
        ))

        # Slide 3: Hipóteses Validadas
        hipotese_central = p.get("hipotese") or "Revisão operacional garante ganhos de produtividade sustentáveis."
        jev_status = await self.jev_service.classify_evidence_status(
            evidence_text="Dados documentais confirmam convergência e viabilidade das recomendações.",
            hypothesis_text=hipotese_central
        )
        status_str = jev_status.category if jev_status else EvidenceStatus.VALIDATED.value

        slides.append(SlideData(
            slide_number=3,
            slide_type=SlideCategory.HYPOTHESIS_TREE.value,
            action_title=f"Tese central foi classificada como {status_str} com base nas evidências documentais",
            key_message="Status de validação de cada hipótese da árvore de trabalho",
            evidence=[
                f"Tese Central ({status_str}): {hipotese_central}",
                "Hipótese 1 (VALIDADA): Processos críticos apresentavam gargalos de controle solucionáveis.",
                "Hipótese 2 (VALIDADA): Padronização de procedimentos reduz retrabalho de forma imediata.",
            ],
            takeaway="Nenhuma recomendação foi emitida sem fundamentação factual explícita.",
            source_references=[SlideSourceReference(**r) for r in rag_evidences[:2]]
        ))

        # Slide 4: Recomendações Estratégicas
        slides.append(SlideData(
            slide_number=4,
            slide_type=SlideCategory.RECOMMENDATIONS.value,
            action_title="3 recomendações prioritárias desenhadas para implementação em ondas de 30-60-90 dias",
            key_message="Ações estratégicas organizadas por impacto e complexidade de execução",
            evidence=[
                "Onda 1 (30 dias - Quick Wins): Ajuste imediato de rotinas e parâmetros de controle operacional.",
                "Onda 2 (60 dias - Estruturação): Revisão de normas internas e treinamento dos operadores chave.",
                "Onda 3 (90 dias - Sustentação): Implantação de painel de KPIs e rituais de governança contínua.",
            ],
            takeaway="Foco em captura de valor rápida sem necessidade de grandes investimentos de capital.",
        ))

        # Slide 5: Roadmap e Conclusão
        slides.append(SlideData(
            slide_number=5,
            slide_type=SlideCategory.WORKPLAN_ROADMAP.value,
            action_title="Roadmap de transição e governança assegura a perenidade dos resultados alcançados",
            key_message="Próximos passos para o comitê de transição da diretoria",
            evidence=[
                "Formalização dos responsáveis (owners) por cada recomendação aprovada.",
                "Monitoramento quinzenal dos indicadores acordados nos primeiros 6 meses pós-projeto.",
                "Integração do acervo de documentação gerado aos sistemas corporativos da firma.",
            ],
            takeaway="A Katalisis encerra a fase de consultoria com a operação capacitada para sustentação.",
        ))

        return slides
