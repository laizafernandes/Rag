from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, Any
from datetime import datetime
from uuid import UUID

class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    projeto_id: UUID
    nome: str
    caminho_storage: str
    tipo: str
    tamanho: int
    status: str = Field(..., description="na_fila | processando | pronto | erro")
    erro: Optional[str] = None
    metadados: Optional[dict[str, Any]] = None
    criado_em: datetime
    atualizado_em: datetime

class DocumentListResponse(BaseModel):
    documentos: list[DocumentResponse]
    total: int
