"""
Ferramentas MCP do Acervo Corporativo (Memória Institucional Anonimizada) da Katalisis:
1. buscar_acervo_firma: Busca híbrida estritamente restrita à zona='acervo' (documentos
   formalmente curados, aprovados e anonimizados no encerramento de projetos).
2. recomendar_projetos_semelhantes: Recomenda fichas anonimizadas de projetos passados
   por aderência de setor, tipo e natureza para benchmarking e propostas comerciais.
"""

from typing import Optional
from pydantic import ValidationError

from backend.app.database import get_supabase_admin
from backend.app.routes.acervo import MOCK_ACERVO_INICIAL
from backend.app.services.hybrid_search import HybridSearchService

from backend.app.mcp.schemas import (
    AcervoSearchInput,
    SimilarProjectsInput,
    format_validation_error,
)
from backend.app.mcp.security import (
    ApiKeyValidator,
    authorize_mcp_call,
    record_mcp_audit_event,
)

acervo_search_service = HybridSearchService()


async def buscar_acervo_firma(
    pergunta: str,
    api_key: str,
    setor: str = "",
    limite: int = 6,
    validator: Optional[ApiKeyValidator] = None,
) -> str:
    """
    Consulta o Acervo Corporativo da Katalisis (RAG Corporativo — zona='acervo').
    Retorna exclusivamente trechos de documentos aprovados e anonimizados na curadoria,
    preservando integralmente a confidencialidade de projetos em andamento.
    """
    try:
        params = AcervoSearchInput(
            pergunta=pergunta,
            api_key=api_key,
            setor=setor,
            limite=limite,
        )
    except ValidationError as exc:
        return format_validation_error(exc)

    ok, erro, key_data = authorize_mcp_call(
        tool_name="buscar_acervo_firma",
        api_key=params.api_key,
        project_id=None,
        validator=validator,
        tipo_recurso="acervo",
    )
    if not ok:
        return erro

    try:
        candidates = await acervo_search_service.search_acervo_hybrid(
            query=params.pergunta,
            setor=params.setor,
            limit=params.limite,
        )

        record_mcp_audit_event(
            tool_name="buscar_acervo_firma",
            resultado="sucesso",
            key_data=key_data,
            tipo_recurso="acervo",
            detalhes={
                "setor": params.setor,
                "resultados": len(candidates),
            },
        )

        if not candidates:
            setor_info = f" no setor '{params.setor}'" if params.setor else ""
            return (
                f"Nenhum trecho aprovado foi encontrado no Acervo Corporativo{setor_info} "
                f"para a consulta '{params.pergunta}'. "
                "Apenas documentos formalmente publicados e anonimizados compõem o acervo."
            )

        linhas = [
            f"RESULTADOS DO ACERVO CORPORATIVO (zona='acervo' | {len(candidates)} trecho(s)):",
        ]
        for idx, c in enumerate(candidates, start=1):
            snippet = c.conteudo.strip().replace("\n", " ")
            if len(snippet) > 360:
                snippet = snippet[:360] + "..."
            linhas.append(
                f"{idx}. {c.documento_nome} ({c.local}) [score RRF: {c.rrf_score:.4f}]\n"
                f"   Trecho: \"{snippet}\""
            )

        return "\n".join(linhas)
    except Exception as exc:
        record_mcp_audit_event(
            tool_name="buscar_acervo_firma",
            resultado="falha",
            key_data=key_data,
            tipo_recurso="acervo",
            detalhes={"erro": str(exc)},
        )
        return f"Erro ao consultar o Acervo Corporativo: {str(exc)}"


def recomendar_projetos_semelhantes(
    api_key: str,
    setor: str = "",
    tipo: str = "",
    natureza: str = "",
    limite: int = 5,
    validator: Optional[ApiKeyValidator] = None,
) -> str:
    """
    Recomenda fichas anonimizadas de projetos anteriores do Acervo da Firma
    com maior aderência de setor, tipo e natureza para apoiar propostas e hipóteses.
    """
    try:
        params = SimilarProjectsInput(
            api_key=api_key,
            setor=setor,
            tipo=tipo,
            natureza=natureza,
            limite=limite,
        )
    except ValidationError as exc:
        return format_validation_error(exc)

    ok, erro, key_data = authorize_mcp_call(
        tool_name="recomendar_projetos_semelhantes",
        api_key=params.api_key,
        project_id=None,
        validator=validator,
        tipo_recurso="acervo",
    )
    if not ok:
        return erro

    try:
        supabase = get_supabase_admin()
        res = supabase.table("acervo_projetos").select("*").order("ano", desc=True).execute()
        itens = res.data if res.data else MOCK_ACERVO_INICIAL

        def _score(item: dict) -> int:
            score = 0
            item_setor = str(item.get("setor") or "").lower()
            item_tipo = str(item.get("tipo") or "").lower()
            item_nat = str(item.get("natureza") or "").lower()
            if params.setor and (params.setor.lower() in item_setor or item_setor in params.setor.lower()):
                score += 3
            if params.tipo and (params.tipo.lower() in item_tipo or item_tipo in params.tipo.lower()):
                score += 2
            if params.natureza and item_nat and (params.natureza.lower() in item_nat or item_nat in params.natureza.lower()):
                score += 2
            return score

        ranqueados = sorted(itens, key=lambda x: (_score(x), int(x.get("ano") or 0)), reverse=True)[: params.limite]

        record_mcp_audit_event(
            tool_name="recomendar_projetos_semelhantes",
            resultado="sucesso",
            key_data=key_data,
            tipo_recurso="acervo",
            detalhes={
                "setor": params.setor,
                "tipo": params.tipo,
                "natureza": params.natureza,
                "retornados": len(ranqueados),
            },
        )

        if not ranqueados:
            return "Nenhuma ficha de projeto encontrada no Acervo Corporativo."

        linhas = [f"PROJETOS SEMELHANTES NO ACERVO DA FIRMA (Top {len(ranqueados)} | Clientes Anonimizados):"]
        for idx, item in enumerate(ranqueados, start=1):
            metodos = ", ".join(item.get("metodos") or []) or "N/A"
            linhas.append(
                f"{idx}. [{item.get('ano', 'N/A')}] {item.get('titulo', 'Projeto')}\n"
                f"   Perfil do Cliente: {item.get('cliente_anonimizado', 'Cliente Anonimizado')}\n"
                f"   Setor: {item.get('setor', 'N/A')} | Tipo: {item.get('tipo', 'N/A')} | Natureza: {item.get('natureza') or 'N/A'}\n"
                f"   Resultado: {item.get('resultado') or 'Não informado'}\n"
                f"   Métodos: {metodos}"
            )
        return "\n".join(linhas)
    except Exception as exc:
        record_mcp_audit_event(
            tool_name="recomendar_projetos_semelhantes",
            resultado="falha",
            key_data=key_data,
            tipo_recurso="acervo",
            detalhes={"erro": str(exc)},
        )
        return f"Erro ao recomendar projetos semelhantes do acervo: {str(exc)}"
