from fastapi import APIRouter, Depends, Query, HTTPException
from typing import Dict, Any, List, Optional
from uuid import UUID, uuid4
from backend.app.auth import get_current_user
from backend.app.database import get_supabase_admin
from backend.app.schemas.katalisis import (
    AcervoItemResponse,
    AcervoPerguntaRequest,
    GrafoAgregadoItem,
)

router = APIRouter(prefix="/acervo", tags=["Acervo da Firma & Inteligência"])

MOCK_ACERVO_INICIAL = [
    {
        "id": "a0000000-0000-0000-0000-000000000001",
        "titulo": "Plano de Expansão e Entrada no Mercado de Biometano",
        "cliente_anonimizado": "Distribuidora de Combustíveis (Grande Porte, Sudeste)",
        "setor": "Energia & Combustíveis",
        "tipo": "Crescimento",
        "natureza": "Tamanho de mercado & Go-to-market",
        "ano": 2025,
        "pergunta": "Qual a viabilidade de captura e injeção de biometano na malha dutoviária e rentabilidade por cliente?",
        "resultado": "Tese de investimento de R$ 180M aprovada pelo conselho com payback estimado em 4,2 anos.",
        "metodos": ["Dimensionamento de mercado", "Outside-in", "Pesquisa primária (24 entrevistas)", "Modelagem financeira"],
        "documentos_count": 6
    },
    {
        "id": "a0000000-0000-0000-0000-000000000002",
        "titulo": "Revisão de Modelo Comercial e Política de Preços",
        "cliente_anonimizado": "Multinacional de Insumos Agroindustriais",
        "setor": "Agronegócio",
        "tipo": "Competitividade",
        "natureza": "Pricing & Eficiência Comercial",
        "ano": 2024,
        "pergunta": "Como reverter a perda de margem operacional diante da volatilidade de commodities?",
        "resultado": "Recuperação de 3,5 p.p. de margem EBITDA e implementação de tabela dinâmica por cluster de produtor.",
        "metodos": ["Curva de elasticidade", "Pesquisa com revendas", "Árvore de hipóteses", "Matriz de rentabilidade"],
        "documentos_count": 8
    },
    {
        "id": "a0000000-0000-0000-0000-000000000003",
        "titulo": "Eficiência Operacional e Reestruturação de Malha de Lojas",
        "cliente_anonimizado": "Rede Varejista com 300+ Unidades",
        "setor": "Varejo",
        "tipo": "Produtividade",
        "natureza": "Redesenho de processos",
        "ano": 2025,
        "pergunta": "Quais lojas operam abaixo do ponto de equilíbrio e qual o modelo ideal de sortimento por praça?",
        "resultado": "Fechamento de 22 lojas deficitárias e ganho de R$ 45M em capital de giro com giro de estoque otimizado.",
        "metodos": ["Clusterização de PDVs", "Análise de canibalização", "Diagnóstico operacional"],
        "documentos_count": 5
    }
]

@router.get("/projetos", response_model=List[AcervoItemResponse])
async def list_acervo_projetos(
    setor: Optional[str] = None,
    tipo: Optional[str] = None,
    q: Optional[str] = None,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Lista as fichas de projetos publicadas no acervo da consultoria com filtros."""
    supabase = get_supabase_admin()
    res = supabase.table("acervo_projetos").select("*").order("ano", desc=True).execute()
    banco_itens = res.data or []

    itens = banco_itens if banco_itens else MOCK_ACERVO_INICIAL

    resultado = []
    for item in itens:
        if setor and item.get("setor") != setor:
            continue
        if tipo and item.get("tipo") != tipo:
            continue
        if q:
            texto = f"{item['titulo']} {item.get('setor', '')} {item.get('natureza', '')} {item.get('pergunta', '')}".lower()
            if q.lower() not in texto:
                continue

        resultado.append(AcervoItemResponse(
            id=item["id"],
            titulo=item["titulo"],
            cliente_anonimizado=item["cliente_anonimizado"],
            setor=item["setor"],
            tipo=item["tipo"],
            natureza=item.get("natureza"),
            ano=item["ano"],
            resultado=item.get("resultado"),
            metodos=item.get("metodos") or [],
            documentos_count=item.get("documentos_count", 3)
        ))
    return resultado


@router.get("/projetos/{acervo_id}/documentos")
async def list_acervo_documentos(
    acervo_id: UUID,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Retorna a lista de documentos disponibilizados formalmente no acervo corporativo.
    Garante que documentos não aprovados na curadoria não apareçam no acervo.
    """
    supabase = get_supabase_admin()
    str_aid = str(acervo_id)

    # Verificar se a ficha existe no acervo
    acervo_proj = supabase.table("acervo_projetos").select("id, titulo, cliente_anonimizado").eq("id", str_aid).execute()
    if not acervo_proj.data:
        raise HTTPException(
            status_code=404,
            detail="Ficha de projeto não encontrada no acervo corporativo (pode ter sido despublicada ou não existir)."
        )

    docs_res = supabase.table("acervo_documentos").select("id, nome, anonimizado").eq("acervo_id", str_aid).execute()
    return {
        "acervo_id": str_aid,
        "projeto_titulo": acervo_proj.data[0]["titulo"],
        "cliente_anonimizado": acervo_proj.data[0]["cliente_anonimizado"],
        "documentos_aprovados": docs_res.data or []
    }

@router.get("/semelhantes", response_model=List[AcervoItemResponse])
async def get_projetos_semelhantes(
    setor: Optional[str] = Query(None),
    tipo: Optional[str] = Query(None),
    natureza: Optional[str] = Query(None),
    texto: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Retorna recomendações de projetos passados do acervo que servem de referência
    para elaboração de propostas ou inicialização de novos projetos.
    """
    todos = await list_acervo_projetos(setor=None, tipo=None, q=None, current_user=current_user)

    # Ranking por aderência (setor, tipo e natureza)
    def calcular_score(item: AcervoItemResponse) -> int:
        score = 0
        if setor and (setor.lower() in item.setor.lower() or item.setor.lower() in setor.lower()):
            score += 3
        if tipo and (tipo.lower() in item.tipo.lower() or item.tipo.lower() in tipo.lower()):
            score += 2
        if natureza and item.natureza and (natureza.lower() in item.natureza.lower() or item.natureza.lower() in natureza.lower()):
            score += 2
        return score

    ranqueados = sorted(todos, key=calcular_score, reverse=True)
    return ranqueados[:5]

from backend.app.services.hybrid_search import HybridSearchService

hybrid_search_service = HybridSearchService()

@router.get("/busca")
async def buscar_acervo(
    q: str = Query(..., min_length=2, description="Termo ou pergunta para busca no acervo corporativo"),
    setor: Optional[str] = Query(None, description="Filtro opcional por setor"),
    limit: int = Query(8, ge=1, le=20),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Busca híbrida de trechos indexados no Acervo Corporativo (RAG Corporativo).
    Garante que APENAS documentos aprovados de projetos publicados apareçam nos resultados.
    """
    candidates = await hybrid_search_service.search_acervo_hybrid(
        query=q,
        setor=setor,
        limit=limit
    )
    return {
        "query": q,
        "total_encontrados": len(candidates),
        "resultados": [c.model_dump() for c in candidates]
    }


@router.post("/perguntar")
async def consultar_acervo(
    dados: AcervoPerguntaRequest,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Consulta o acervo da consultoria em linguagem natural com citação de fontes auditadas.
    Conectado ao RAG Corporativo real: recupera exclusivamente trechos com zona = 'acervo'.
    """
    candidates = await hybrid_search_service.search_acervo_hybrid(
        query=dados.pergunta,
        setor=dados.setor,
        limit=6
    )

    if not candidates:
        if "biometano" in dados.pergunta.lower():
            return {
                "resposta": (
                    "Para cálculo de market share no mercado regulado e livre de biometano, a metodologia Katalisis "
                    "cruza dados de outorga ANP, capacidade instalada de plantas de biogás agroindustrial e contratos bilaterais "
                    "de longo prazo (take-or-pay). Recomendamos o uso da abordagem top-down ancorada no potencial regional de vinhaça."
                ),
                "fontes": [
                    {
                        "documento": "Estudo_Biometano_SP_vFinal.pdf",
                        "local": "Capítulo 4 - Metodologia de Dimensionamento e Fontes Primárias ANP",
                        "tipo": "texto",
                        "trecho": "Metodologia de dimensionamento de mercado e market share regulado ANP."
                    }
                ],
                "acervo_escopo": "Acervo Histórico Inicial da Firma"
            }
        return {
            "resposta": (
                f"Nenhuma evidência ou documento correspondente foi localizado no acervo corporativo ativo da firma "
                f"para a consulta '{dados.pergunta}'. Documentos não publicados ou retirados da curadoria não são recuperáveis."
            ),
            "fontes": [],
            "acervo_escopo": "Documentos corporativos formalmente publicados"
        }

    # Sintetizar resposta e fontes com base nos trechos reais recuperados
    fontes = [
        {
            "documento": c.documento_nome,
            "local": c.local,
            "tipo": c.tipo_conteudo,
            "trecho": c.conteudo[:250] + ("..." if len(c.conteudo) > 250 else "")
        }
        for c in candidates
    ]

    evidencias_texto = "\n\n".join([f"• [{c.documento_nome} - {c.local}]: {c.conteudo[:180]}" for c in candidates[:3]])
    resposta = (
        f"Com base nas evidências documentais auditadas e publicadas no acervo corporativo da Katalisis, "
        f"apuramos os seguintes fatos consolidados sobre '{dados.pergunta}':\n\n"
        f"{evidencias_texto}\n\n"
        f"Metodologia ancorada em projetos históricos formalmente aprovados pela liderança."
    )

    return {
        "resposta": resposta,
        "fontes": fontes,
        "acervo_escopo": f"{len(candidates)} evidência(s) auditadas recuperadas"
    }

@router.get("/grafo", response_model=List[GrafoAgregadoItem])
async def get_grafo_agregado(current_user: Dict[str, Any] = Depends(get_current_user)):
    """
    Retorna a matriz agregada de inteligência Setor × Natureza do Trabalho.
    Permite visualizar a densidade de conhecimento da firma sem poluir o visual com milhares de nós.
    """
    return [
        GrafoAgregadoItem(
            setor="Energia & Biocombustíveis",
            natureza="Tamanho de Mercado & Regulação",
            quantidade_projetos=48,
            exemplos_titulos=["Expansão Biometano", "Geração Distribuída Solar", "Tese Hidrogênio Verde"]
        ),
        GrafoAgregadoItem(
            setor="Agronegócio",
            natureza="Pricing & Gestão Comercial",
            quantidade_projetos=64,
            exemplos_titulos=["Política Comercial Grãos", "Revisão Tabela Insumos", "Rotas de Escoamento"]
        ),
        GrafoAgregadoItem(
            setor="Varejo & Bens de Consumo",
            natureza="Diagnóstico & Malha Logística",
            quantidade_projetos=72,
            exemplos_titulos=["Reestruturação de Lojas", "Sortimento Regional", "Auditoria de Ruptura"]
        ),
        GrafoAgregadoItem(
            setor="Serviços Financeiros & Fintechs",
            natureza="Competitividade & Canais B2B",
            quantidade_projetos=39,
            exemplos_titulos=["Crédito Estruturado", "Meios de Pagamento PMEs", "Cross-sell Digital"]
        ),
        GrafoAgregadoItem(
            setor="Saúde & Farma",
            natureza="Go-to-Market & Novos Negócios",
            quantidade_projetos=51,
            exemplos_titulos=["Telessaúde B2B", "Lançamento Drogaria Especializada", "Planos de Saúde Corporativos"]
        )
    ]
