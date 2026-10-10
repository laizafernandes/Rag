from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import date, datetime

# --- PERFIS & MEMBROS ---
class PerfilResponse(BaseModel):
    id: UUID
    nome: str
    cargo: Optional[str] = None
    papel: str  # admin, socio, gerente, consultor
    ativo: bool = True

class MembroItem(BaseModel):
    usuario_id: UUID
    nome: str
    papel: str  # lider, socio, membro
    funcao: Optional[str] = None

class MembroAddRequest(BaseModel):
    usuario_id: UUID
    papel: str = "membro"
    funcao: Optional[str] = None

# --- PROJETOS KATALISIS ---
class ProjetoKatalisisCreate(BaseModel):
    codinome: str = Field(..., description="Codinome do projeto, ex: Projeto Alpha")
    titulo: str = Field(..., description="Título descritivo do trabalho")
    cliente: str = Field(..., description="Nome real do cliente")
    setor: str = Field(..., description="Setor de atuação, ex: Energia, Varejo, Agro")
    tipo: str = Field(..., description="Tipo do projeto: Crescimento, Competitividade, Produtividade, Desenvolvimento")
    natureza: str = Field(..., description="Natureza do trabalho, ex: Tamanho de mercado, Diagnóstico")
    escopo: Optional[str] = None
    hipotese: Optional[str] = None
    perguntas: Optional[List[str]] = []
    inicio: Optional[date] = None
    fim: Optional[date] = None
    membros_iniciais: Optional[List[MembroAddRequest]] = []

class ProjetoKatalisisResponse(BaseModel):
    id: UUID
    codinome: str
    titulo: str
    cliente: str
    setor: str
    tipo: str
    natureza: str
    escopo: Optional[str] = None
    hipotese: Optional[str] = None
    perguntas: Optional[List[str]] = []
    inicio: Optional[date] = None
    fim: Optional[date] = None
    status: str
    progresso_percentual: Optional[int] = 0
    membros: Optional[List[MembroItem]] = []
    criado_em: datetime

class ProjetoPainelResumo(BaseModel):
    id: UUID
    codinome: str
    titulo: Optional[str] = None
    cliente: Optional[str] = None  # Oculto se o requisitante não for membro
    setor: str
    tipo: str
    natureza: str
    lider_nome: Optional[str] = None
    progresso: int = 0
    is_membro: bool = False

# --- FUNIL DE OPORTUNIDADES & PROPOSTAS ---
class OportunidadeCreate(BaseModel):
    cliente: str
    titulo: str
    setor: str
    tipo: str
    natureza: Optional[str] = None
    descricao: Optional[str] = None
    valor_estimado: Optional[float] = None
    enviar_ate: Optional[date] = None
    referencias: Optional[List[UUID]] = []

class OportunidadeUpdate(BaseModel):
    etapa: Optional[str] = None
    titulo: Optional[str] = None
    descricao: Optional[str] = None
    valor_estimado: Optional[float] = None
    referencias: Optional[List[UUID]] = []

class OportunidadeResponse(BaseModel):
    id: UUID
    cliente: str
    titulo: str
    setor: str
    tipo: str
    natureza: Optional[str] = None
    descricao: Optional[str] = None
    valor_estimado: Optional[float] = None
    enviar_ate: Optional[date] = None
    etapa: str
    projeto_id: Optional[UUID] = None
    etapa_desde: datetime
    criado_em: datetime

# --- ENCERRAMENTO & CURADORIA ---
class DocumentoEncerramentoItem(BaseModel):
    id: UUID
    nome: str
    tamanho_kb: float
    origem: str
    decisao: str  # 'vai', 'anon', 'nao'
    alertas_sensibilidade: Optional[Dict[str, Any]] = None

class DecisaoCuradoriaRequest(BaseModel):
    documento_id: UUID
    decisao: str  # 'vai', 'anon', 'nao'

class PublicarAcervoRequest(BaseModel):
    cliente_anonimizado: str
    pergunta_negocio: str
    resultado_alcancado: str
    metodos_utilizados: List[str]
    confirmacao_lider: bool = True

# --- ACERVO & ESTÚDIO ---
class AcervoItemResponse(BaseModel):
    id: UUID
    titulo: str
    cliente_anonimizado: str
    setor: str
    tipo: str
    natureza: Optional[str] = None
    ano: int
    resultado: Optional[str] = None
    metodos: Optional[List[str]] = []
    documentos_count: int = 0

class AcervoPerguntaRequest(BaseModel):
    pergunta: str
    setor: Optional[str] = None
    tipo: Optional[str] = None
    natureza: Optional[str] = None

class EstudioChatRequest(BaseModel):
    mensagem: str
    escopo: str = "projeto"  # "projeto" ou "projeto_acervo"

class GrafoAgregadoItem(BaseModel):
    setor: str
    natureza: str
    quantidade_projetos: int
    exemplos_titulos: List[str]
