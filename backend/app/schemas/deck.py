from enum import Enum
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from datetime import datetime
from uuid import UUID

class PresentationType(str, Enum):
    """Os 4 tipos de apresentações prioritárias exigidas pela Katalisis."""
    PROPOSTA_COMERCIAL = "proposta_comercial"
    KICKOFF = "kickoff"
    FOLLOWUP_SEMANAL = "followup_semanal"
    ENTREGA_FINAL = "entrega_final"


class DeckReviewStatus(str, Enum):
    """Fluxo de governança e revisão humana para apresentações executivas."""
    RASCUNHO = "rascunho"
    EM_REVISAO = "em_revisao"
    APROVADO = "aprovado"
    ARQUIVADO = "arquivado"


class SlideSourceReference(BaseModel):
    """Referência auditável de onde o dado do slide foi extraído."""
    documento: str = Field(..., description="Nome do arquivo no acervo")
    local: Optional[str] = Field(default=None, description="Localização exata (ex: slide 4, aba Preços, seção 2.1)")
    trecho: Optional[str] = Field(default=None, description="Trecho literal ou citação auditável")
    tipo: str = Field(default="RAG", description="Tipo de origem (ex: RAG, Ontologia, Metadados do Projeto)")


class SlideData(BaseModel):
    """
    Estrutura de dados de um slide executivo segundo o padrão de consultoria Katalisis.
    Contém Action Title (título de conclusão), mensagem-chave, evidências, métricas e takeaway.
    """
    slide_number: int = Field(..., ge=1, description="Número ordinal do slide")
    slide_type: str = Field(default="CONTENT", description="Tipo estrutural do slide (ex: TITLE, CONTEXT, DIAGNOSTIC, RECOMMENDATIONS)")
    layout_hint: str = Field(default="CONTENT", description="Diretriz de layout visual: TITLE, CONTENT, FINANCIAL_FOCUS, WORKPLAN_ROADMAP, GOVERNANCE, DIAGNOSTIC_MATRIX")
    action_title: str = Field(..., description="Título de ação comunicando a conclusão executiva principal do slide")
    key_message: Optional[str] = Field(default=None, description="Mensagem executiva de suporte ou subtítulo do slide")
    evidence: List[str] = Field(default_factory=list, description="Bullets de fatos comprovados e evidências documentadas")
    metrics: Dict[str, Any] = Field(default_factory=dict, description="Dados quantitativos, KPIs ou números de impacto")
    takeaway: Optional[str] = Field(default=None, description="Conclusão ou implicação de negócio destacada no rodapé do slide")
    source_references: List[SlideSourceReference] = Field(default_factory=list, description="Rastreabilidade das fontes documentais")
    missing_data_warnings: List[str] = Field(default_factory=list, description="Lacunas identificadas de informações ausentes")
    jev_classification: Optional[Dict[str, Any]] = Field(default=None, description="Metadados de classificação e validação pelo JEV (TypeSafe AI)")
    financial_breakdown: Optional[Dict[str, Any]] = Field(default=None, description="Detalhamento de premissas, estimativas e modelo financeiro")


class PresentationDeck(BaseModel):
    """Objeto completo de uma apresentação gerada e versionada."""
    deck_id: str
    project_id: str
    project_title: str
    presentation_type: PresentationType
    slides: List[SlideData]
    created_at: datetime
    template_used: Optional[str] = None
    is_official_template: bool = False
    warnings: List[str] = Field(default_factory=list)
    download_filename: str

    # Versionamento e Linhagem Semanal
    version_number: int = Field(default=1, ge=1, description="Número da versão incremental (v1, v2, v3...)")
    week_number: Optional[int] = Field(default=None, ge=1, description="Semana de referência do projeto")
    previous_deck_id: Optional[str] = Field(default=None, description="ID da versão anterior usada como base estrutural")
    change_summary: Optional[str] = Field(default=None, description="Resumo executivo do delta em relação à versão anterior")
    created_by: Optional[str] = Field(default=None, description="ID do consultor que solicitou a geração")

    # Governança e Revisão Humana
    review_status: DeckReviewStatus = Field(default=DeckReviewStatus.RASCUNHO, description="Estado de revisão do deck")
    review_notes: Optional[str] = Field(default=None, description="Comentários e anotações do revisor/líder")
    reviewed_by: Optional[str] = Field(default=None, description="ID do usuário que realizou a revisão")
    reviewed_at: Optional[datetime] = Field(default=None, description="Data/hora da última revisão")

    # Resumo Narrativo e Financeiro Adaptável
    financial_model_summary: Optional[Dict[str, Any]] = Field(default=None, description="Resumo da modelagem financeira e premissas adaptadas")
    narrative_plan_summary: Optional[Dict[str, Any]] = Field(default=None, description="Plano de narrativa adaptativo e objetivos dos slides")

    # Storage na Nuvem e Integridade Criptográfica
    caminho_storage: Optional[str] = Field(default=None, description="Caminho determinístico do objeto no bucket privado Supabase Storage")
    tamanho_bytes: Optional[int] = Field(default=None, description="Tamanho exato do arquivo PPTX no storage em bytes")
    hash_sha256: Optional[str] = Field(default=None, description="Hash SHA-256 de integridade criptográfica do PPTX")


class DeckGenerationRequest(BaseModel):
    """Payload para solicitar a geração de uma apresentação."""
    presentation_type: PresentationType = Field(..., description="Tipo de apresentação desejada")
    base_deck_id: Optional[str] = Field(default=None, description="ID do deck da semana anterior para evolução incremental")
    week_number: Optional[int] = Field(default=None, description="Semana de referência (ex: Semana 2)")
    focus_areas: Optional[List[str]] = Field(default=None, description="Áreas de foco prioritárias (ex: Custos, Governança, Prazos)")
    include_acervo_benchmarks: bool = Field(default=False, description="Cruzar com o Acervo Geral da Firma para benchmarking")
    custom_instructions: Optional[str] = Field(default=None, description="Diretrizes específicas do consultor líder")
    target_audience: Optional[str] = Field(default=None, description="Público-alvo da apresentação (ex: Conselho/Diretoria, Comitê Executivo, Operações)")
    financial_model_mode: Optional[str] = Field(default="auto", description="Modo do modelo financeiro: auto, padrao_katalisis, custom_setor, nenhum")


class DeckGenerationResponse(BaseModel):
    """Resposta imediata da geração da apresentação."""
    deck_id: str
    project_id: str
    presentation_type: PresentationType
    status: str = Field(default="concluido", description="Status do deck: concluido | processando | erro")
    total_slides: int
    download_url: str
    is_official_template: bool
    template_filename: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)
    slides_preview: List[SlideData] = Field(default_factory=list)

    # Metadados de versionamento e governança
    version_number: int = 1
    week_number: Optional[int] = None
    previous_deck_id: Optional[str] = None
    review_status: DeckReviewStatus = DeckReviewStatus.RASCUNHO
    change_summary: Optional[str] = None
    financial_model_summary: Optional[Dict[str, Any]] = None
    narrative_plan_summary: Optional[Dict[str, Any]] = None
    caminho_storage: Optional[str] = None
    tamanho_bytes: Optional[int] = None
    hash_sha256: Optional[str] = None


class DeckStatusUpdateRequest(BaseModel):
    """Payload para atualização de estado de revisão humana da apresentação."""
    status: DeckReviewStatus = Field(..., description="Novo estado de revisão ('rascunho', 'em_revisao', 'aprovado', 'arquivado')")
    notes: Optional[str] = Field(default=None, description="Parecer ou notas de validação do líder/consultor")


class DeckVersionHistoryItem(BaseModel):
    """Item do histórico de linhagem de versões de um deck."""
    deck_id: str
    version_number: int
    week_number: Optional[int] = None
    review_status: DeckReviewStatus
    created_at: datetime
    created_by: Optional[str] = None
    reviewed_by: Optional[str] = None
    change_summary: Optional[str] = None
    download_url: str


class DeckTemplateInfo(BaseModel):
    """Metadados de um modelo oficial de apresentação."""
    type: PresentationType
    name: str
    description: str
    available: bool
    template_filename: str
    expected_sections: List[str]
