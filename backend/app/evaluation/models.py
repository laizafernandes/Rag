from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from enum import Enum

class CaseCategory(str, Enum):
    FACTUAL = "factual"
    PRESENTATION = "apresentacao_pptx"
    COMPARISON = "comparacao_multi_doc"
    FINANCIAL_KPIS = "financeiro_kpis"
    MULTI_CHUNK = "multi_trecho"
    VERSIONING = "versionamento"
    UNANSWERABLE = "sem_resposta"
    UNCERTAINTY = "incerteza_ambiguidade"
    ISOLATION_SECURITY = "isolamento_seguranca"

class ReviewStatus(str, Enum):
    VALIDATED_CONSULTANT = "validado_consultor"
    PENDING_CONSULTANT = "pendente_revisao_consultor"

class EvaluationCriteria(BaseModel):
    exact_match_keywords: List[str] = Field(default_factory=list, description="Termos-chave obrigatórios na resposta")
    forbidden_keywords: List[str] = Field(default_factory=list, description="Termos que não podem aparecer (alucinação)")
    should_refuse: bool = Field(default=False, description="Se o RAG deve declarar explicitamente ausência de informação")
    require_citation: bool = Field(default=True, description="Se exige citação de fontes identificáveis")
    min_sources: int = Field(default=1, description="Número mínimo de fontes esperadas")
    target_project_id: str = Field(..., description="ID do workspace/projeto onde a busca deve ocorrer")
    isolated_from_project_ids: List[str] = Field(default_factory=list, description="IDs de projetos cujo conteúdo JAMAIS pode vazar")

class GoldenCase(BaseModel):
    id: str = Field(..., description="Identificador único (ex: KAT-GOLDEN-001)")
    categoria: CaseCategory
    pergunta: str
    documentos_contexto: List[str] = Field(default_factory=list, description="Nomes dos arquivos de contexto associados")
    trechos_relevantes: List[str] = Field(default_factory=list, description="Evidências textuais esperadas nos trechos")
    resposta_esperada: Optional[str] = Field(None, description="Gabarito da resposta esperada quando conhecido")
    fontes_esperadas: List[str] = Field(default_factory=list, description="Documentos que devem ser citados")
    criterios: EvaluationCriteria
    status_revisao: ReviewStatus = Field(default=ReviewStatus.PENDING_CONSULTANT)
    observacoes: Optional[str] = None

class CaseEvaluationResult(BaseModel):
    case_id: str
    categoria: str
    status_revisao: str
    pergunta: str
    sucesso: bool
    recall_at_k: float = 0.0
    precision_at_k: float = 0.0
    reciprocal_rank: float = 0.0
    faithfulness_score: float = 0.0
    citation_correct: bool = False
    refusal_correct: bool = False
    isolation_preserved: bool = True
    latencia_ms: float = 0.0
    resposta_obtida: str = ""
    fontes_obtidas: List[Dict[str, Any]] = Field(default_factory=list)
    falhas_detectadas: List[str] = Field(default_factory=list)

class BaselineSummaryReport(BaseModel):
    timestamp: str
    total_casos: int
    casos_validados_consultor: int
    casos_pendentes_consultor: int
    distribuicao_categorias: Dict[str, int]
    taxa_sucesso_geral: float
    recall_medio_at_k: float
    precision_media_at_k: float
    mrr_medio: float
    fidelidade_media: float
    acuracia_citacoes: float
    acuracia_recusa_sem_info: float
    taxa_vazamento_isolamento: float
    latencia_media_ms: float
    latencia_p95_ms: float
    principais_gargalos: List[str]
    bloqueios_e_limitacoes: List[str]
    recomendacoes_prioritarias: List[str]
    detalhes_casos: List[CaseEvaluationResult]
