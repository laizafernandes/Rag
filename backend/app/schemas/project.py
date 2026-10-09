from pydantic import BaseModel, Field, ConfigDict
from typing import Optional
from datetime import datetime
from uuid import UUID

class ProjectCreate(BaseModel):
    nome: str = Field(..., min_length=2, max_length=100, description="Nome do projeto")
    descricao: Optional[str] = Field(None, max_length=500, description="Descrição opcional do projeto")

class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    nome: str
    descricao: Optional[str] = None
    criado_por: UUID
    criado_em: datetime

class ProjectListResponse(BaseModel):
    projetos: list[ProjectResponse]
    total: int
