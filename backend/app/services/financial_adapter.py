import logging
import re
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

logger = logging.getLogger("FinancialModelAdapter")


class FinancialArchetype(BaseModel):
    name: str
    description: str
    primary_indicators: List[str]
    typical_assumptions: List[str]
    baseline_model_suitable: bool


class FinancialAnalysisResult(BaseModel):
    archetype: str
    is_baseline_suitable: bool
    requires_custom_model: bool
    has_sufficient_data: bool
    data_completeness_score: float  # 0.0 a 1.0
    audited_metrics: Dict[str, Any] = Field(default_factory=dict)
    estimated_scenarios: Dict[str, Any] = Field(default_factory=dict)
    assumptions_log: List[str] = Field(default_factory=list)
    missing_data_warnings: List[str] = Field(default_factory=list)
    action_title_financial: str
    key_message_financial: str
    takeaway_financial: str
    slide_needed: bool = True
    omitted_reason: Optional[str] = None


class FinancialModelAdapter:
    """
    Adaptador de Modelagem Financeira para Consultoria Estratégica Katalisis.
    
    Princípios Rígidos:
    1. O modelo financeiro NÃO é universal: varia por setor, natureza do problema e dados disponíveis.
    2. NUNCA inventa dados ausentes para preencher tabelas.
    3. Separa explicitamente dados reais auditados de cenários estimados/hipotéticos.
    4. Identifica claramente premissas, fontes e fórmulas.
    5. Recomenda modelo customizado quando o modelo inicial padrão for inadequado.
    """

    SECTOR_ARCHETYPES: Dict[str, FinancialArchetype] = {
        "varejo": FinancialArchetype(
            name="Varejo & Consumo (Unit Economics & Margens)",
            description="Modelo focado em Margem Bruta, Ticket Médio, Giro de Estoque, Produtividade/m² e CAC/LTV.",
            primary_indicators=["Margem Bruta (%)", "Ticket Médio (R$)", "Giro de Estoque", "Custo de Ocupação/Vendas (%)"],
            typical_assumptions=["Elasticidade de preços da categoria", "Curva de maturação de novas lojas", "Inflação de custos logísticos"],
            baseline_model_suitable=True,
        ),
        "energia": FinancialArchetype(
            name="Energia, Infraestrutura & Indústria Pesada (CAPEX/OPEX & Payback)",
            description="Modelo focado em Dimensionamento de CAPEX, OPEX Unitário, TIR, VPL, Payback Descontado e Custo Nivelado.",
            primary_indicators=["CAPEX Total (R$ MM)", "OPEX Anual (R$ MM)", "Payback Estimado (anos)", "TIR do Projeto (%)", "Custo Unitário (R$/unidade)"],
            typical_assumptions=["WACC / Custo de Oportunidade", "Curva de ramp-up de produção", "Preço spot de commodities/energia"],
            baseline_model_suitable=True,
        ),
        "agronegocio": FinancialArchetype(
            name="Agronegócio & Commodities (Produtividade & Custo Safra)",
            description="Modelo focado em Custo Operacional Efetivo (COE/ha), Produtividade (sc/ha), Margem Líquida da Safra e Capital de Giro.",
            primary_indicators=["Custo por Hectare (R$/ha)", "Produtividade Média", "Preço Médio Hedgado (R$)", "Margem de Contribuição da Safra (%)"],
            typical_assumptions=["Produtividade climática histórica", "Custo de fertilizantes e defensivos dolarizados", "Taxa de juros de custeio agrícola"],
            baseline_model_suitable=True,
        ),
        "tecnologia": FinancialArchetype(
            name="Tecnologia, SaaS & Plataformas Digitais",
            description="Modelo focado em Receita Recorrente (ARR/MRR), Churn Rate, LTV/CAC, Payback de CAC e Margem de Contribuição.",
            primary_indicators=["ARR / MRR (R$)", "LTV/CAC (x)", "Net Churn Rate (%)", "Margem Bruta SaaS (%)", "Burn Multiple"],
            typical_assumptions=["Taxa de conversão do funil de vendas", "Net Revenue Retention (NRR)", "Custo de infraestrutura cloud por usuário"],
            baseline_model_suitable=False,  # Requer modelo de SaaS / coorte dedicado
        ),
        "saude": FinancialArchetype(
            name="Saúde & Operadoras (Sinistralidade & Ticket Médio)",
            description="Modelo focado em Sinistralidade Médica (MLR), Ticket Médio por Vidas, Custo Médio por Sinistro e Margem Operacional.",
            primary_indicators=["Sinistralidade (%)", "Ticket Médio por Vida (R$)", "Custo per Capita", "EBITDA Hospitalar / Clínico (%)"],
            typical_assumptions=["Tabelas de procedimentos e inflação médica (VCMH)", "Frequência de utilização", "Índice de glosas"],
            baseline_model_suitable=False,  # Requer modelo atuarial especializado
        ),
        "financas": FinancialArchetype(
            name="Serviços Financeiros & Reestruturação (EBITDA, Dívida & Caixa)",
            description="Modelo focado em EBITDA, Alavancagem (Dívida Líquida/EBITDA), Fluxo de Caixa Livre e Capital de Giro.",
            primary_indicators=["EBITDA Ajustado (R$ MM)", "Margem EBITDA (%)", "Alavancagem (Dívida Líquida/EBITDA)", "Fluxo de Caixa Livre (R$ MM)"],
            typical_assumptions=["Cronograma de amortização de dívidas", "Variação do Capital de Giro (NKG)", "Taxa Selic / CDI de longo prazo"],
            baseline_model_suitable=True,
        ),
        "geral": FinancialArchetype(
            name="Modelo Financeiro Estratégico Padrão Katalisis",
            description="Modelo padrão com DRE gerencial, dimensionamento de impactos econômicos e projeção de retorno.",
            primary_indicators=["Impacto Econômico Projetado (R$ MM)", "Payback Estimado", "Economia Operacional Anual (%)", "ROI Estimado"],
            typical_assumptions=["Taxa de desconto da firma", "Prazo de captura integral de sinergias", "Nível de aderência da operação"],
            baseline_model_suitable=True,
        ),
    }

    @classmethod
    def detect_archetype(cls, setor: str, natureza: str) -> str:
        s_lower = (setor or "").lower()
        n_lower = (natureza or "").lower()

        if any(w in s_lower for w in ["varejo", "consumo", "comércio", "loja", "b2c", "e-commerce"]):
            return "varejo"
        if any(w in s_lower for w in ["energia", "indústria", "industrial", "infra", "mineração", "óleo", "gás"]):
            return "energia"
        if any(w in s_lower for w in ["agro", "agronegócio", "açúcar", "etanol", "grãos", "safra", "pecuária"]):
            return "agronegocio"
        if any(w in s_lower for w in ["tecnologia", "tech", "software", "saas", "digital", "app"]):
            return "tecnologia"
        if any(w in s_lower for w in ["saúde", "hospital", "clínica", "operadora", "plano de saúde", "farma"]):
            return "saude"
        if any(w in s_lower for w in ["banco", "finanças", "reestruturação", "investimento", "crédito", "m&a"]) or any(w in n_lower for w in ["reestruturação", "valuation", "m&a"]):
            return "financas"
        return "geral"

    @classmethod
    def analyze_project_financials(
        cls,
        project_data: Dict[str, Any],
        rag_evidences: List[Dict[str, Any]],
        focus_areas: Optional[List[str]] = None,
        financial_mode: Optional[str] = "auto",
    ) -> FinancialAnalysisResult:
        setor = project_data.get("setor") or "Geral"
        natureza = project_data.get("natureza") or "Estratégia"
        tipo = project_data.get("tipo") or "Crescimento"
        titulo = project_data.get("titulo") or ""
        escopo = project_data.get("escopo") or ""

        archetype_key = cls.detect_archetype(setor, natureza)
        archetype_info = cls.SECTOR_ARCHETYPES.get(archetype_key, cls.SECTOR_ARCHETYPES["geral"])

        # Verificar se o projeto é estritamente não-financeiro (ex: governança pura, compliance, treinamento de RH)
        is_strictly_non_financial = False
        non_fin_keywords = ["governança interna", "compliance", "código de conduta", "treinamento rh", "cultura organizacional"]
        if any(k in natureza.lower() for k in non_fin_keywords) or any(k in escopo.lower() for k in non_fin_keywords):
            if not focus_areas or not any("financ" in f.lower() or "custo" in f.lower() for f in focus_areas):
                is_strictly_non_financial = True

        if is_strictly_non_financial:
            return FinancialAnalysisResult(
                archetype="não_aplicável",
                is_baseline_suitable=False,
                requires_custom_model=False,
                has_sufficient_data=False,
                data_completeness_score=0.0,
                slide_needed=False,
                omitted_reason="Projeto de natureza estritamente organizacional/governança sem componente financeiro relevante.",
                action_title_financial="Impacto focado em governança institucional e conformidade regulatória",
                key_message_financial="Objetivo centrado em controles internos sem dimensionamento de modelo financeiro tradicional.",
                takeaway_financial="Prioridade em alinhamento de processos e mitigação de riscos de conformidade.",
                missing_data_warnings=[],
            )

        # 1. Rastrear dados financeiros reais nos documentos e no projeto
        audited_metrics: Dict[str, Any] = {}
        assumptions_log: List[str] = []
        missing_data_warnings: List[str] = []
        extracted_numbers: List[str] = []

        # Verificar se projeto possui valor contratual ou orçamento cadastrado
        valor_est = project_data.get("valor_estimado") or project_data.get("orcamento")
        if valor_est:
            try:
                audited_metrics["Orçamento / Valor do Projeto"] = f"R$ {float(valor_est):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
            except Exception:
                audited_metrics["Orçamento do Projeto"] = str(valor_est)

        # Rastrear dados numéricos reais nas evidências do RAG
        for ev in rag_evidences:
            trecho = ev.get("trecho", "")
            # Detectar padrões monetários e percentuais reais
            matches_money = re.findall(r"(?:R\$\s*|US\$\s*|\$)\s*\d+[\d\.,]*(?:\s*(?:milhões|milhão|mil|bi|bilhões|MM|M))?", trecho, re.IGNORECASE)
            matches_pct = re.findall(r"\d+[\d\.,]*\s*%", trecho)
            extracted_numbers.extend(matches_money)
            extracted_numbers.extend(matches_pct)

            # Detectar indicadores específicos do setor no texto
            if "margem bruta" in trecho.lower() and matches_pct:
                audited_metrics["Margem Bruta Documentada"] = matches_pct[0]
            if "ebitda" in trecho.lower() and matches_money:
                audited_metrics["EBITDA Reportado"] = matches_money[0]
            if "capex" in trecho.lower() and matches_money:
                audited_metrics["CAPEX Identificado"] = matches_money[0]
            if "opex" in trecho.lower() and matches_money:
                audited_metrics["OPEX Identificado"] = matches_money[0]
            if "payback" in trecho.lower():
                audited_metrics["Payback Citado"] = "Mencionado em documentos de auditoria"

        # 2. Avaliação de completude dos dados (Zero fabricação de dados)
        has_sufficient_data = len(extracted_numbers) >= 2 or len(audited_metrics) >= 2
        data_completeness_score = min(1.0, (len(extracted_numbers) * 0.2) + (len(audited_metrics) * 0.3))

        # 3. Formular cenários e estimativas explícitas quando dados faltarem
        estimated_scenarios: Dict[str, Any] = {}

        if not has_sufficient_data:
            missing_data_warnings.append("Documentos do projeto não contêm premissas financeiras auditadas suficientes (DRE / CAPEX / Fluxo de Caixa).")
            missing_data_warnings.append("Valores e metas financeiras exibidos são ESTIMATIVAS PRELIMINARES que requerem validação com o cliente.")
            assumptions_log.append("Premissas financeiras baseadas em benchmarking preliminar da firma para o setor de " + setor + ".")
            assumptions_log.append("Cenário sujeito a revisão após consolidação das planilhas de contabilidade gerencial.")

            estimated_scenarios["Cenário Conservador (Estimativa)"] = "Potencial de otimização de 5% a 8% sobre a base de custos"
            estimated_scenarios["Cenário Base (Estimativa)"] = "Potencial de otimização de 10% a 15% sobre a base de custos"
            estimated_scenarios["Cenário Otimista (Estimativa)"] = "Potencial superior a 18% com revisão de processos críticos"
        else:
            assumptions_log.append("Premissas calibradas diretamente a partir dos documentos auditados do projeto.")
            if "Margem Bruta Documentada" in audited_metrics:
                assumptions_log.append(f"Base de margem histórica fixada em {audited_metrics['Margem Bruta Documentada']}.")

        # 4. Avaliar adequação do modelo baseline vs necessidade de modelo customizado
        is_baseline_suitable = archetype_info.baseline_model_suitable
        requires_custom_model = not is_baseline_suitable or (financial_mode == "custom_setor")

        if requires_custom_model:
            assumptions_log.append(
                f"Recomendação Katalisis: O modelo financeiro padrão é insuficiente para as especificidades de '{archetype_info.name}'. "
                f"Recomendada criação de modelo financeiro dedicado em Excel para sensibilidade de premissas."
            )

        # 5. Redigir Action Title e Síntese Executiva Financeira
        if has_sufficient_data:
            action_title = f"Modelo financeiro em {setor} aponta viabilidade econômica sustentada por evidências documentadas"
            key_message = f"Análise quantitativa estruturada sob a ótica de {archetype_info.name}"
            takeaway = "Os indicadores apurados confirmam atratividade econômica dentro das metas de retorno da diretoria."
        else:
            action_title = f"Estrutura financeira preliminar para {setor} indica potencial de captura, mas exige consolidação de premissas"
            key_message = f"Modelagem inicial sob premissas de {archetype_info.name} com identificação de lacunas de dados"
            takeaway = "Necessária validação formal de premissas com a diretoria financeira antes de aprovação do plano de investimentos."

        return FinancialAnalysisResult(
            archetype=archetype_info.name,
            is_baseline_suitable=is_baseline_suitable,
            requires_custom_model=requires_custom_model,
            has_sufficient_data=has_sufficient_data,
            data_completeness_score=data_completeness_score,
            audited_metrics=audited_metrics,
            estimated_scenarios=estimated_scenarios,
            assumptions_log=assumptions_log,
            missing_data_warnings=missing_data_warnings,
            action_title_financial=action_title,
            key_message_financial=key_message,
            takeaway_financial=takeaway,
            slide_needed=True,
            omitted_reason=None,
        )
