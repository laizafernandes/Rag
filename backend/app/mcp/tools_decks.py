"""
Ferramentas MCP de Governança e Inspeção de Apresentações Executivas (Decks) da Katalisis:
1. listar_decks_projeto: Lista todas as versões de apresentações do projeto autorizado.
2. inspecionar_deck: Retorna o roteiro estruturado de slides (action titles, mensagens-chave,
   takeaways, alertas e governança de revisão) de um deck específico com isolamento estrito.
"""

from typing import Optional
from pydantic import ValidationError

from backend.app.database import get_supabase_admin
from backend.app.services.deck_repository import DeckRepository

from backend.app.mcp.schemas import (
    ListDecksInput,
    InspectDeckInput,
    format_validation_error,
)
from backend.app.mcp.security import (
    ApiKeyValidator,
    authorize_mcp_call,
    record_mcp_audit_event,
)


def listar_decks_projeto(
    project_id: str,
    api_key: str,
    validator: Optional[ApiKeyValidator] = None,
) -> str:
    """
    Lista todas as apresentações executivas (PPTX) geradas e versionadas para um projeto,
    exibindo tipo, versão, semana, status de revisão humana e contagem de slides.
    """
    try:
        params = ListDecksInput(project_id=project_id, api_key=api_key)
    except ValidationError as exc:
        return format_validation_error(exc)

    ok, erro, key_data = authorize_mcp_call(
        tool_name="listar_decks_projeto",
        api_key=params.api_key,
        project_id=params.project_id,
        validator=validator,
        tipo_recurso="apresentacao",
        recurso_id=params.project_id,
    )
    if not ok:
        return erro

    try:
        supabase = get_supabase_admin()
        decks = DeckRepository.list_project_decks(supabase, params.project_id)

        record_mcp_audit_event(
            tool_name="listar_decks_projeto",
            resultado="sucesso",
            project_id=params.project_id,
            key_data=key_data,
            tipo_recurso="apresentacao",
            detalhes={"total_decks": len(decks)},
        )

        if not decks:
            return f"Nenhuma apresentação executiva (deck) encontrada para o projeto {params.project_id}."

        linhas = [f"APRESENTAÇÕES EXECUTIVAS DO PROJETO {params.project_id} (Total: {len(decks)}):"]
        for d in decks:
            semana_str = f" | Semana {d.week_number}" if d.week_number else ""
            hash_short = f" | SHA256: {d.hash_sha256[:12]}..." if d.hash_sha256 else ""
            linhas.append(
                f"- [{d.deck_id}] {d.presentation_type.value} (v{d.version_number}{semana_str}) "
                f"- Revisão: {d.review_status.value} | Slides: {len(d.slides)}{hash_short}"
            )
        return "\n".join(linhas)
    except Exception as exc:
        record_mcp_audit_event(
            tool_name="listar_decks_projeto",
            resultado="falha",
            project_id=params.project_id,
            key_data=key_data,
            tipo_recurso="apresentacao",
            detalhes={"erro": str(exc)},
        )
        return f"Erro ao listar apresentações do projeto: {str(exc)}"


def inspecionar_deck(
    project_id: str,
    deck_id: str,
    api_key: str,
    validator: Optional[ApiKeyValidator] = None,
) -> str:
    """
    Inspeciona detalhadamente uma apresentação executiva do projeto:
    governança de revisão, resumo de alterações, alertas/lacunas e roteiro slide-a-slide
    com Action Titles, mensagens-chave, evidências e takeaways.
    """
    try:
        params = InspectDeckInput(project_id=project_id, deck_id=deck_id, api_key=api_key)
    except ValidationError as exc:
        return format_validation_error(exc)

    ok, erro, key_data = authorize_mcp_call(
        tool_name="inspecionar_deck",
        api_key=params.api_key,
        project_id=params.project_id,
        validator=validator,
        tipo_recurso="apresentacao",
        recurso_id=params.deck_id,
    )
    if not ok:
        return erro

    try:
        supabase = get_supabase_admin()
        deck = DeckRepository.get_deck(supabase, params.deck_id, params.project_id)
        if not deck:
            return f"Apresentação '{params.deck_id}' não encontrada no projeto {params.project_id}."

        record_mcp_audit_event(
            tool_name="inspecionar_deck",
            resultado="sucesso",
            project_id=params.project_id,
            key_data=key_data,
            tipo_recurso="apresentacao",
            recurso_id=params.deck_id,
            detalhes={"versao": deck.version_number, "total_slides": len(deck.slides)},
        )

        cabecalho = [
            f"INSPEÇÃO DE APRESENTAÇÃO EXECUTIVA [{deck.deck_id}]",
            f"Projeto: {deck.project_title} ({deck.project_id})",
            f"Tipo: {deck.presentation_type.value} | Versão: v{deck.version_number}"
            + (f" | Semana {deck.week_number}" if deck.week_number else ""),
            f"Status de Revisão: {deck.review_status.value}",
            f"Template: {deck.template_used or 'Padrão'} (Oficial: {'Sim' if deck.is_official_template else 'Contingência'})",
        ]
        if deck.change_summary:
            cabecalho.append(f"Resumo de Mudanças: {deck.change_summary}")
        if deck.review_notes:
            cabecalho.append(f"Notas de Revisão: {deck.review_notes}")
        if deck.warnings:
            cabecalho.append("Alertas/Lacunas:")
            for w in deck.warnings:
                cabecalho.append(f"  ! {w}")

        cabecalho.append(f"\nROTEIRO DE SLIDES ({len(deck.slides)} slide(s)):")
        for s in deck.slides:
            cabecalho.append(f"  Slide {s.slide_number} [{s.slide_type}]: {s.action_title}")
            if s.key_message:
                cabecalho.append(f"    Mensagem-chave: {s.key_message}")
            if s.evidence:
                cabecalho.append(f"    Evidências ({len(s.evidence)}): {'; '.join(s.evidence[:3])}")
            if s.takeaway:
                cabecalho.append(f"    Takeaway: {s.takeaway}")

        return "\n".join(cabecalho)
    except Exception as exc:
        record_mcp_audit_event(
            tool_name="inspecionar_deck",
            resultado="falha",
            project_id=params.project_id,
            key_data=key_data,
            tipo_recurso="apresentacao",
            recurso_id=params.deck_id,
            detalhes={"erro": str(exc)},
        )
        return f"Erro ao inspecionar apresentação: {str(exc)}"
