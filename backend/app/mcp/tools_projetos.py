"""
Ferramentas MCP de Inteligência de Projetos da Plataforma Katalisis:
1. obter_briefing_projeto: Retorna contexto estratégico, escopo, hipótese central,
   perguntas-chave e maturidade documental/decks do projeto autorizado.
2. busca_hibrida_executiva: Executa o pipeline moderno da Katalisis (HybridSearchService
   FTS + pgvector RRF + Reranker opcional + ExecutiveSynthesizer com reconciliação de versões),
   com fallback seguro para LightRAGEngine.
"""

from typing import Optional
from pydantic import ValidationError

from backend.app.database import get_supabase_admin
from backend.app.services.hybrid_search import HybridSearchService
from backend.app.services.synthesizer import ExecutiveSynthesizer
from backend.app.services.deck_repository import DeckRepository
from worker.app.rag_engine import LightRAGEngine

from backend.app.mcp.schemas import (
    ProjectBriefingInput,
    HybridExecutiveSearchInput,
    format_validation_error,
)
from backend.app.mcp.security import (
    ApiKeyValidator,
    authorize_mcp_call,
    record_mcp_audit_event,
)

# Instâncias compartilhadas de serviço (reutilização sem modificação dos módulos existentes)
hybrid_search_service = HybridSearchService()
_rag_engine = LightRAGEngine()
executive_synthesizer = ExecutiveSynthesizer(entity_types=_rag_engine.entity_types)


def obter_briefing_projeto(
    project_id: str,
    api_key: str,
    validator: Optional[ApiKeyValidator] = None,
) -> str:
    """
    Retorna o briefing executivo completo de um projeto autorizado:
    codinome, título, setor, tipo, natureza, status, escopo, hipótese central,
    perguntas-chave e resumo quantitativo de documentos e apresentações (decks).
    """
    try:
        params = ProjectBriefingInput(project_id=project_id, api_key=api_key)
    except ValidationError as exc:
        return format_validation_error(exc)

    ok, erro, key_data = authorize_mcp_call(
        tool_name="obter_briefing_projeto",
        api_key=params.api_key,
        project_id=params.project_id,
        validator=validator,
        tipo_recurso="projeto",
        recurso_id=params.project_id,
    )
    if not ok:
        return erro

    try:
        supabase = get_supabase_admin()
        proj_res = (
            supabase.table("projetos")
            .select("id, codinome, nome, titulo, cliente, setor, tipo, natureza, escopo, hipotese, perguntas, status, inicio, fim")
            .eq("id", params.project_id)
            .execute()
        )
        if not proj_res.data:
            return f"Projeto {params.project_id} não encontrado."

        p = proj_res.data[0]
        docs_res = (
            supabase.table("documentos")
            .select("id, status")
            .eq("projeto_id", params.project_id)
            .execute()
        )
        docs = docs_res.data or []
        status_counts: dict[str, int] = {}
        for d in docs:
            st = str(d.get("status") or "desconhecido")
            status_counts[st] = status_counts.get(st, 0) + 1

        try:
            decks = DeckRepository.list_project_decks(supabase, params.project_id)
        except Exception:
            decks = []

        nome_exibicao = p.get("codinome") or p.get("nome") or "Projeto"
        titulo = p.get("titulo") or nome_exibicao
        perguntas = p.get("perguntas") or []
        perguntas_fmt = "\n".join(f"  - {q}" for q in perguntas) if perguntas else "  (Nenhuma pergunta-chave registrada)"
        docs_resumo = ", ".join(f"{k}: {v}" for k, v in sorted(status_counts.items())) if status_counts else "nenhum"

        record_mcp_audit_event(
            tool_name="obter_briefing_projeto",
            resultado="sucesso",
            project_id=params.project_id,
            key_data=key_data,
            tipo_recurso="projeto",
            recurso_id=params.project_id,
            detalhes={"total_documentos": len(docs), "total_decks": len(decks)},
        )

        return (
            f"BRIEFING EXECUTIVO DO PROJETO [{params.project_id}]\n"
            f"Codinome: {nome_exibicao}\n"
            f"Título: {titulo}\n"
            f"Setor: {p.get('setor') or 'N/A'} | Tipo: {p.get('tipo') or 'N/A'} | Natureza: {p.get('natureza') or 'N/A'}\n"
            f"Status: {p.get('status') or 'andamento'}\n"
            f"Período: {p.get('inicio') or 'N/A'} até {p.get('fim') or 'N/A'}\n\n"
            f"ESCOPO:\n{p.get('escopo') or 'Não especificado.'}\n\n"
            f"HIPÓTESE CENTRAL:\n{p.get('hipotese') or 'Não registrada.'}\n\n"
            f"PERGUNTAS-CHAVE DO PROJETO:\n{perguntas_fmt}\n\n"
            f"MATURIDADE DO WORKSPACE:\n"
            f"- Documentos ({len(docs)} total): {docs_resumo}\n"
            f"- Apresentações Executivas (Decks): {len(decks)} versão(ões) registrada(s)"
        )
    except Exception as exc:
        record_mcp_audit_event(
            tool_name="obter_briefing_projeto",
            resultado="falha",
            project_id=params.project_id,
            key_data=key_data,
            tipo_recurso="projeto",
            recurso_id=params.project_id,
            detalhes={"erro": str(exc)},
        )
        return f"Erro ao obter briefing do projeto: {str(exc)}"


async def busca_hibrida_executiva(
    project_id: str,
    pergunta: str,
    api_key: str,
    limite: int = 8,
    usar_reranker: bool = False,
    validator: Optional[ApiKeyValidator] = None,
) -> str:
    """
    Executa busca híbrida (PostgreSQL FTS + pgvector com fusão RRF e Reranker opcional)
    seguida de síntese executiva Katalisis (BLUF, reconciliação de versões e fontes auditadas).
    Se não houver trechos na tabela híbrida, realiza fallback seguro para o motor LightRAG.
    """
    try:
        params = HybridExecutiveSearchInput(
            project_id=project_id,
            pergunta=pergunta,
            api_key=api_key,
            limite=limite,
            usar_reranker=usar_reranker,
        )
    except ValidationError as exc:
        return format_validation_error(exc)

    ok, erro, key_data = authorize_mcp_call(
        tool_name="busca_hibrida_executiva",
        api_key=params.api_key,
        project_id=params.project_id,
        validator=validator,
        tipo_recurso="projeto",
        recurso_id=params.project_id,
    )
    if not ok:
        return erro

    try:
        supabase = get_supabase_admin()
        candidates = await hybrid_search_service.hybrid_search(
            project_id=params.project_id,
            query=params.pergunta,
            limit=params.limite,
            enable_reranker=params.usar_reranker,
            supabase_client=supabase,
        )

        if candidates:
            synth = await executive_synthesizer.synthesize(
                query=params.pergunta,
                project_id=params.project_id,
                candidates=candidates,
            )
            fontes_linhas = []
            for f in synth.fontes:
                doc = f.get("documento", "Documento")
                trecho = f.get("trecho", "")
                tipo = f.get("tipo", "híbrido")
                fontes_linhas.append(f"  * {doc} [{tipo}]\n    Trecho: \"{trecho}\"")

            fontes_bloco = "\n".join(fontes_linhas) if fontes_linhas else "  * Documentos indexados do projeto."
            entidades_bloco = ", ".join(synth.entidades_mapeadas) if synth.entidades_mapeadas else "Nenhuma entidade destacada"

            record_mcp_audit_event(
                tool_name="busca_hibrida_executiva",
                resultado="sucesso",
                project_id=params.project_id,
                key_data=key_data,
                tipo_recurso="projeto",
                recurso_id=params.project_id,
                detalhes={
                    "motor": "hybrid_search+executive_synthesizer",
                    "candidatos": len(candidates),
                    "reranker": params.usar_reranker,
                    "ressalva_versao": synth.tem_ressalva_versao,
                },
            )

            return (
                f"SÍNTESE EXECUTIVA (Projeto {params.project_id} | Motor: Busca Híbrida RRF):\n"
                f"{synth.resposta}\n\n"
                f"ENTIDADES MAPEADAS: {entidades_bloco}\n\n"
                f"FONTES AUDITADAS:\n"
                f"{fontes_bloco}"
            )

        # Fallback resiliente para LightRAG quando não há trechos na camada híbrida
        rag_res = await _rag_engine.query_with_sources(params.project_id, params.pergunta, mode="mix")
        fontes_linhas = []
        for f in rag_res.get("fontes", []):
            doc = f.get("documento", "Documento")
            trecho = f.get("trecho", "")
            loc = f.get("local", "")
            loc_str = f" ({loc})" if loc else ""
            fontes_linhas.append(f"  * {doc}{loc_str}\n    Trecho: \"{trecho}\"")
        fontes_bloco = "\n".join(fontes_linhas) if fontes_linhas else "  * Nenhum trecho encontrado no workspace."

        record_mcp_audit_event(
            tool_name="busca_hibrida_executiva",
            resultado="sucesso",
            project_id=params.project_id,
            key_data=key_data,
            tipo_recurso="projeto",
            recurso_id=params.project_id,
            detalhes={"motor": "lightrag_fallback", "candidatos": 0},
        )

        return (
            f"SÍNTESE EXECUTIVA (Projeto {params.project_id} | Motor: LightRAG Fallback):\n"
            f"{rag_res.get('resposta')}\n\n"
            f"FONTES AUDITADAS:\n"
            f"{fontes_bloco}"
        )
    except Exception as exc:
        record_mcp_audit_event(
            tool_name="busca_hibrida_executiva",
            resultado="falha",
            project_id=params.project_id,
            key_data=key_data,
            tipo_recurso="projeto",
            recurso_id=params.project_id,
            detalhes={"erro": str(exc)},
        )
        return f"Erro na busca híbrida executiva: {str(exc)}"
