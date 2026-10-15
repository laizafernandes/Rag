from enum import Enum
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

# --- EXCEÇÕES CUSTOMIZADAS DO JEV (TypeSafe AI) ---

class JEVError(Exception):
    """Exceção base para erros do subsistema JEV (TypeSafe AI)."""
    pass

class JEVAuthenticationError(JEVError):
    """Falha de autenticação com a API TypeSafe AI (HTTP 401 ou 403)."""
    pass

class JEVTimeoutError(JEVError):
    """Tempo limite de conexão ou resposta excedido ao consultar o TypeSafe AI."""
    pass

class JEVRateLimitError(JEVError):
    """Limite de requisições por minuto atingido no provedor (HTTP 429)."""
    pass

class JEVInvalidResponseError(JEVError):
    """Resposta corrompida, não-parseável ou com categoria fora da lista requisitada."""
    pass

class JEVUnavailableError(JEVError):
    """Serviço TypeSafe AI temporariamente indisponível (HTTP 500/502/503/504)."""
    pass


# --- ENUMS E CATEGORIAS DA METODOLOGIA KATALISIS ---

class SlideCategory(str, Enum):
    """Categorias estruturais de slides da consultoria."""
    TITLE = "TITLE"
    CONTEXT = "CONTEXT"
    DIAGNOSTIC = "DIAGNOSTIC"
    HYPOTHESIS_TREE = "HYPOTHESIS_TREE"
    EVIDENCE_METRICS = "EVIDENCE_METRICS"
    WORKPLAN_ROADMAP = "WORKPLAN_ROADMAP"
    RISKS_BLOCKS = "RISKS_BLOCKS"
    RISK_MATRIX = "RISKS_BLOCKS"
    RECOMMENDATIONS = "RECOMMENDATIONS"
    GOVERNANCE = "GOVERNANCE"
    FINANCIAL_ANALYSIS = "FINANCIAL_ANALYSIS"

class EvidenceStatus(str, Enum):
    """Classificação de maturidade e solidez de uma hipótese com base em evidências."""
    VALIDATED = "VALIDATED"
    REFUTED = "REFUTED"
    INCONCLUSIVE_INSUFFICIENT_DATA = "INCONCLUSIVE_INSUFFICIENT_DATA"
    UNTESTED = "UNTESTED"

class RiskLevel(str, Enum):
    """Classificação de severidade de riscos e bloqueios identificados."""
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


# --- CONTRATOS DE DADOS PARA CLASSIFICAÇÃO ---

class JEVClassificationRequest(BaseModel):
    """Payload de entrada para classificação estruturada via JEV."""
    input_text: str = Field(..., min_length=1, description="Texto de entrada a ser classificado")
    candidate_categories: List[str] = Field(..., min_length=2, description="Lista estrita de categorias candidatas permitidas")
    context: Optional[Dict[str, Any]] = Field(default=None, description="Metadados contextuais adicionais (ex: projeto_id, etapa)")

class JEVClassificationResult(BaseModel):
    """Resultado validado retornado pelo JEV."""
    category: str = Field(..., description="Categoria vencedora validada")
    confidence: Optional[float] = Field(default=None, description="Score ou probabilidade da decisão, se disponível")
    model_version: str = Field(default="typesafe-classifier-v1", description="Versão do modelo JEV utilizado")
    audit_id: Optional[str] = Field(default=None, description="Identificador único para auditoria da inferência")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Metadados adicionais sem dados sensíveis")
    is_valid: bool = Field(default=True, description="Indica se a categoria retornada foi formalmente validada contra as candidatas")
