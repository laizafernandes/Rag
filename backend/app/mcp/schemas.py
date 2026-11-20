"""
Schemas Pydantic v2 para validação estrita das entradas das ferramentas MCP da Katalisis.
Garante sanitização de strings, limites seguros de consulta e mensagens de erro sem vazamento de segredos.
"""

from typing import Optional
from pydantic import BaseModel, Field, ValidationError, field_validator


class _MCPBaseInput(BaseModel):
    api_key: str = Field(..., min_length=1, max_length=512, description="Chave de API MCP (onto_live_...)")

    @field_validator("api_key", mode="before")
    @classmethod
    def strip_api_key(cls, v: object) -> str:
        if v is None:
            return ""
        return str(v).strip()


class ProjectBriefingInput(_MCPBaseInput):
    project_id: str = Field(..., min_length=2, max_length=128, description="ID do projeto Katalisis")

    @field_validator("project_id", mode="before")
    @classmethod
    def strip_project_id(cls, v: object) -> str:
        return str(v or "").strip()


class HybridExecutiveSearchInput(_MCPBaseInput):
    project_id: str = Field(..., min_length=2, max_length=128, description="ID do projeto Katalisis")
    pergunta: str = Field(..., min_length=2, max_length=2000, description="Pergunta analítica em linguagem natural")
    limite: int = Field(default=8, ge=1, le=20, description="Número máximo de trechos candidatos")
    usar_reranker: bool = Field(default=False, description="Ativar camada opcional de reranking")

    @field_validator("project_id", "pergunta", mode="before")
    @classmethod
    def strip_text_fields(cls, v: object) -> str:
        return str(v or "").strip()


class AcervoSearchInput(_MCPBaseInput):
    pergunta: str = Field(..., min_length=2, max_length=2000, description="Termo ou pergunta para o Acervo da Firma")
    setor: Optional[str] = Field(default=None, max_length=120, description="Filtro opcional por setor")
    limite: int = Field(default=6, ge=1, le=20, description="Máximo de trechos retornados")

    @field_validator("pergunta", mode="before")
    @classmethod
    def strip_pergunta(cls, v: object) -> str:
        return str(v or "").strip()

    @field_validator("setor", mode="before")
    @classmethod
    def normalize_setor(cls, v: object) -> Optional[str]:
        s = str(v or "").strip()
        return s if s else None


class SimilarProjectsInput(_MCPBaseInput):
    setor: Optional[str] = Field(default=None, max_length=120, description="Setor alvo para benchmarking")
    tipo: Optional[str] = Field(default=None, max_length=120, description="Tipo do projeto (ex: Crescimento)")
    natureza: Optional[str] = Field(default=None, max_length=150, description="Natureza (ex: Pricing, Go-to-market)")
    limite: int = Field(default=5, ge=1, le=15, description="Máximo de projetos semelhantes retornados")

    @field_validator("setor", "tipo", "natureza", mode="before")
    @classmethod
    def normalize_optional(cls, v: object) -> Optional[str]:
        s = str(v or "").strip()
        return s if s else None


class ListDecksInput(_MCPBaseInput):
    project_id: str = Field(..., min_length=2, max_length=128, description="ID do projeto Katalisis")

    @field_validator("project_id", mode="before")
    @classmethod
    def strip_project_id(cls, v: object) -> str:
        return str(v or "").strip()


class InspectDeckInput(_MCPBaseInput):
    project_id: str = Field(..., min_length=2, max_length=128, description="ID do projeto Katalisis")
    deck_id: str = Field(..., min_length=2, max_length=128, description="ID da apresentação executiva")

    @field_validator("project_id", "deck_id", mode="before")
    @classmethod
    def strip_ids(cls, v: object) -> str:
        return str(v or "").strip()


def format_validation_error(err: ValidationError) -> str:
    """
    Formata erros de validação Pydantic de forma amigável e segura,
    garantindo que nenhum valor sensível (como api_key) seja ecoado.
    """
    messages = []
    for item in err.errors():
        loc = ".".join(str(part) for part in item.get("loc", [])) or "entrada"
        if "api_key" in loc.lower():
            return "Acesso negado: API Key obrigatória."
        msg = item.get("msg", "valor inválido")
        messages.append(f"{loc}: {msg}")
    return f"Erro de validação de entrada: {'; '.join(messages)}."
