"""
Schemas Pydantic para a API Administrativa de Auditoria, Alertas e Governança (Etapa 9)
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime

class AuditEventResponse(BaseModel):
    id: int
    em: str
    acao: str
    alvo: str
    resultado: str = "sucesso"
    usuario_id: Optional[str] = None
    projeto_id: Optional[str] = None
    tipo_recurso: Optional[str] = None
    recurso_id: Optional[str] = None
    request_id: Optional[str] = None
    detalhes: Dict[str, Any] = {}
    perfis: Optional[Dict[str, Any]] = None

class AuditListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    items: List[Dict[str, Any]]

class AuditStatisticsResponse(BaseModel):
    total_eventos: int
    total_sucessos: int
    total_negados: int
    total_falhas: int
    total_downloads: int
    eventos_ultimas_24h: int
    eventos_por_acao: Dict[str, int]

class SecurityAlertResponse(BaseModel):
    id: int
    regra: str
    severidade: str
    status: str
    titulo: str
    descricao: Optional[str] = None
    primeira_ocorrencia: str
    ultima_ocorrencia: str
    total_eventos: int
    chave_deduplicacao: str
    detalhes: Dict[str, Any] = {}
    resolvido_por: Optional[str] = None
    resolvido_em: Optional[str] = None

class UpdateAlertStatusRequest(BaseModel):
    status: str = Field(..., description="Novo status: 'reconhecido', 'resolvido' ou 'descartado'")
    notas: Optional[str] = None
