from pydantic import BaseModel, Field, ConfigDict
from typing import Optional
from datetime import datetime
from uuid import UUID

class ApiKeyCreate(BaseModel):
    nome: str = Field(default="Chave MCP Claude Desktop", min_length=2, max_length=100)

class ApiKeyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    projeto_id: UUID
    nome: str
    prefixo: Optional[str] = None
    criado_por: Optional[UUID] = None
    criada_em: datetime
    expira_em: Optional[datetime] = None
    revogada_em: Optional[datetime] = None

class ApiKeyCreatedResponse(ApiKeyResponse):
    chave_secreta: str = Field(..., description="Chave em texto claro exibida apenas na criação")

class ApiKeyListResponse(BaseModel):
    chaves: list[ApiKeyResponse]
    total: int
