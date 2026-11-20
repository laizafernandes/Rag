"""
Suíte de testes unitários, de protocolo MCP (FastMCP) e de integração para as extensões
modulares do servidor MCP da Plataforma Katalisis (backend/app/mcp/).
"""

import json
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch
import pytest

from backend.app.mcp_server import mcp
from backend.app.mcp.registry import register_katalisis_mcp_extensions
from backend.app.mcp import tools_projetos, tools_acervo, tools_decks
from backend.app.schemas.deck import (
    DeckReviewStatus,
    PresentationDeck,
    PresentationType,
    SlideData,
)
from backend.app.services.hybrid_search import HybridSearchService


VALID_KEY = "onto_live_katalisis_secret_test_key_999"
VALID_KEY_DATA = {"id": "key-uuid-01", "projeto_id": "proj-alpha", "criado_por": "user-lider-01"}


@pytest.fixture
def mock_valid_auth():
    with patch("backend.app.mcp_server._validar_api_key") as mock_val, \
         patch("backend.app.mcp.security.audit_service.record_event") as mock_audit:
        mock_val.return_value = (True, "OK", VALID_KEY_DATA)
        yield mock_val, mock_audit


# =====================================================================
# 1. VALIDAÇÃO DO PROTOCOLO MCP (TOOLS, RESOURCES, PROMPTS E CALL_TOOL)
# =====================================================================

@pytest.mark.asyncio
async def test_mcp_protocol_lists_all_11_tools():
    """Confirma que todas as 5 ferramentas legadas + 6 novas ferramentas Katalisis estão registradas."""
    tools = await mcp.list_tools()
    tool_names = {t.name for t in tools}

    expected_legacy = {
        "listar_projetos",
        "listar_documentos",
        "buscar",
        "listar_entidades",
        "ver_entidade",
    }
    expected_new = {
        "obter_briefing_projeto",
        "busca_hibrida_executiva",
        "buscar_acervo_firma",
        "recomendar_projetos_semelhantes",
        "listar_decks_projeto",
        "inspecionar_deck",
    }

    assert expected_legacy.issubset(tool_names)
    assert expected_new.issubset(tool_names)
    assert len(tool_names) >= 11


@pytest.mark.asyncio
async def test_mcp_protocol_registration_is_idempotent():
    """Garante que registrar novamente não duplica ferramentas nem quebra o servidor."""
    before = len(await mcp.list_tools())
    register_katalisis_mcp_extensions(mcp)
    after = len(await mcp.list_tools())
    assert before == after


@pytest.mark.asyncio
async def test_mcp_protocol_resources_ontologia_e_templates():
    """Valida leitura dos MCP Resources oficiais da metodologia Katalisis."""
    resources = await mcp.list_resources()
    uris = {str(r.uri) for r in resources}
    assert "katalisis://ontologia" in uris
    assert "katalisis://templates-decks" in uris

    ontologia_raw = await mcp.read_resource("katalisis://ontologia")
    ontologia_text = ontologia_raw if isinstance(ontologia_raw, str) else str(ontologia_raw)
    assert "Cliente" in ontologia_text
    assert "Indicador" in ontologia_text

    templates_raw = await mcp.read_resource("katalisis://templates-decks")
    templates_text = templates_raw if isinstance(templates_raw, str) else str(templates_raw)
    assert "proposta_comercial" in templates_text
    assert "entrega_final" in templates_text


@pytest.mark.asyncio
async def test_mcp_protocol_prompts_guiados():
    """Valida listagem e renderização dos MCP Prompts oficiais."""
    prompts = await mcp.list_prompts()
    prompt_names = {p.name for p in prompts}
    assert "briefing_executivo_projeto" in prompt_names
    assert "benchmarking_com_acervo" in prompt_names

    p1 = await mcp.get_prompt("briefing_executivo_projeto", {"project_id": "proj-alpha"})
    assert "proj-alpha" in str(p1)
    assert "obter_briefing_projeto" in str(p1)

    p2 = await mcp.get_prompt("benchmarking_com_acervo", {"setor": "Energia", "desafio": "Biometano"})
    assert "Energia" in str(p2)
    assert "buscar_acervo_firma" in str(p2)


@pytest.mark.asyncio
async def test_mcp_protocol_call_tool_end_to_end(mock_valid_auth):
    """Valida invocação real via mcp.call_tool (camada de protocolo FastMCP)."""
    _, mock_audit = mock_valid_auth
    with patch("backend.app.mcp.tools_acervo.get_supabase_admin") as mock_sb:
        mock_client = MagicMock()
        mock_sb.return_value = mock_client
        mock_client.table().select().order().execute.return_value.data = []

        result = await mcp.call_tool(
            "recomendar_projetos_semelhantes",
            {"api_key": VALID_KEY, "setor": "Energia", "limite": 2},
        )
        text = str(result)
        assert "PROJETOS SEMELHANTES NO ACERVO DA FIRMA" in text
        assert "Biometano" in text
        assert mock_audit.called


# =====================================================================
# 2. FERRAMENTAS DE INTELIGÊNCIA DE PROJETO E BUSCA HÍBRIDA EXECUTIVA
# =====================================================================

def test_obter_briefing_projeto_sucesso(mock_valid_auth):
    _, mock_audit = mock_valid_auth
    with patch("backend.app.mcp.tools_projetos.get_supabase_admin") as mock_sb, \
         patch("backend.app.mcp.tools_projetos.DeckRepository.list_project_decks", return_value=[]):
        mock_client = MagicMock()
        mock_sb.return_value = mock_client

        def table_side_effect(name):
            builder = MagicMock()
            if name == "projetos":
                builder.select().eq().execute.return_value.data = [
                    {
                        "id": "proj-alpha",
                        "codinome": "Projeto Alpha",
                        "titulo": "Entrada no Mercado de Biometano",
                        "setor": "Energia",
                        "tipo": "Crescimento",
                        "natureza": "Go-to-market",
                        "escopo": "Dimensionar mercado regulado e livre no Sudeste.",
                        "hipotese": "Payback abaixo de 5 anos com contratos take-or-pay.",
                        "perguntas": ["Qual o CAPEX médio?", "Quais players lideram a oferta?"],
                        "status": "andamento",
                        "inicio": "2026-09-01",
                        "fim": "2026-12-15",
                    }
                ]
            elif name == "documentos":
                builder.select().eq().execute.return_value.data = [
                    {"id": "d1", "status": "pronto"},
                    {"id": "d2", "status": "pronto"},
                    {"id": "d3", "status": "na_fila"},
                ]
            return builder

        mock_client.table.side_effect = table_side_effect

        res = tools_projetos.obter_briefing_projeto(project_id="proj-alpha", api_key=VALID_KEY)
        assert "BRIEFING EXECUTIVO DO PROJETO [proj-alpha]" in res
        assert "Projeto Alpha" in res
        assert "Payback abaixo de 5 anos" in res
        assert "Qual o CAPEX médio?" in res
        assert "pronto: 2" in res
        assert mock_audit.called
        # Garantir que a API key nunca é enviada nos detalhes da auditoria
        audit_kwargs = mock_audit.call_args.kwargs
        assert VALID_KEY not in json.dumps(audit_kwargs, default=str)


@pytest.mark.asyncio
async def test_busca_hibrida_executiva_com_sintese_e_reconciliacao(mock_valid_auth):
    """Testa integração real com HybridSearchService + ExecutiveSynthesizer (incluindo versão v1 vs v2)."""
    _, mock_audit = mock_valid_auth
    local_hybrid = HybridSearchService()
    local_hybrid.index_mock_chunks(
        "proj-alpha",
        [
            {
                "id": "c1",
                "documento_id": "doc-v1",
                "projeto_id": "proj-alpha",
                "documento_nome": "Modelo_Financeiro_Biometano_v1.xlsx",
                "local": "Aba Premissas",
                "conteudo": "Versão preliminar: CAPEX estimado em R$ 150 milhões e payback em 5,0 anos.",
                "documento_versao": "1.0",
                "zona": "projeto",
            },
            {
                "id": "c2",
                "documento_id": "doc-v2",
                "projeto_id": "proj-alpha",
                "documento_nome": "Modelo_Financeiro_Biometano_v2_final.xlsx",
                "local": "Aba Resumo Executivo",
                "conteudo": "Versão final homologada: CAPEX aprovado de R$ 180 milhões com payback em 4,2 anos e TIR de 18%.",
                "documento_versao": "2.0",
                "zona": "projeto",
            },
        ],
    )

    with patch("backend.app.mcp.tools_projetos.hybrid_search_service", local_hybrid), \
         patch("backend.app.mcp.tools_projetos.get_supabase_admin", return_value=None):
        res = await tools_projetos.busca_hibrida_executiva(
            project_id="proj-alpha",
            pergunta="Qual o CAPEX e payback do projeto de biometano?",
            api_key=VALID_KEY,
            limite=5,
        )
        assert "SÍNTESE EXECUTIVA (Projeto proj-alpha | Motor: Busca Híbrida RRF)" in res
        assert "FONTES AUDITADAS:" in res
        assert "Modelo_Financeiro_Biometano_v2_final.xlsx" in res
        assert mock_audit.called


@pytest.mark.asyncio
async def test_busca_hibrida_executiva_fallback_lightrag(mock_valid_auth):
    """Se não houver chunks na tabela híbrida, faz fallback transparente para LightRAGEngine."""
    empty_hybrid = HybridSearchService()
    with patch("backend.app.mcp.tools_projetos.hybrid_search_service", empty_hybrid), \
         patch("backend.app.mcp.tools_projetos.get_supabase_admin", return_value=None):
        res = await tools_projetos.busca_hibrida_executiva(
            project_id="proj-vazio",
            pergunta="Qual a recomendação de mercado?",
            api_key=VALID_KEY,
        )
        assert "LightRAG Fallback" in res
        assert "FONTES AUDITADAS:" in res


# =====================================================================
# 3. ACERVO CORPORATIVO (ISOLAMENTO ESTRITO DE ZONA='ACERVO')
# =====================================================================

@pytest.mark.asyncio
async def test_buscar_acervo_firma_respeita_fronteira_de_zona(mock_valid_auth):
    """Garante que chunks privados (zona='projeto') NUNCA vazam na busca do Acervo Corporativo."""
    local_hybrid = HybridSearchService()
    local_hybrid.index_mock_chunks(
        "proj-sigiloso",
        [
            {
                "id": "c-privado",
                "documento_id": "doc-priv",
                "projeto_id": "proj-sigiloso",
                "documento_nome": "Contrato_Confidencial_ClienteX.pdf",
                "local": "Página 1",
                "conteudo": "Informação ultrassecreta de biometano do ClienteX não aprovada para o acervo.",
                "zona": "projeto",
            },
            {
                "id": "c-acervo",
                "documento_id": "doc-pub",
                "projeto_id": "proj-encerrado",
                "documento_nome": "Estudo_Biometano_Anonimizado.pptx",
                "local": "Slide 5",
                "conteudo": "Metodologia Katalisis para biometano: payback médio de 4,2 anos no Sudeste.",
                "zona": "acervo",
                "metadados": {"setor": "Energia"},
            },
        ],
    )

    with patch("backend.app.mcp.tools_acervo.acervo_search_service", local_hybrid):
        res = await tools_acervo.buscar_acervo_firma(
            pergunta="biometano payback",
            api_key=VALID_KEY,
        )
        assert "Estudo_Biometano_Anonimizado.pptx" in res
        assert "Contrato_Confidencial_ClienteX.pdf" not in res
        assert "ultrassecreta" not in res


def test_recomendar_projetos_semelhantes_ranqueamento(mock_valid_auth):
    with patch("backend.app.mcp.tools_acervo.get_supabase_admin") as mock_sb:
        mock_client = MagicMock()
        mock_sb.return_value = mock_client
        mock_client.table().select().order().execute.return_value.data = []

        res = tools_acervo.recomendar_projetos_semelhantes(
            api_key=VALID_KEY,
            setor="Agronegócio",
            tipo="Competitividade",
            limite=3,
        )
        assert "PROJETOS SEMELHANTES NO ACERVO DA FIRMA" in res
        # O item #1 deve ser o de Agronegócio / Competitividade
        first_item_line = res.splitlines()[1]
        assert "Revisão de Modelo Comercial" in first_item_line


# =====================================================================
# 4. GOVERNANÇA E INSPEÇÃO DE DECKS EXECUTIVOS
# =====================================================================

def _sample_deck() -> PresentationDeck:
    return PresentationDeck(
        deck_id="deck-uuid-100",
        project_id="proj-alpha",
        project_title="Projeto Alpha - Biometano",
        presentation_type=PresentationType.FOLLOWUP_SEMANAL,
        slides=[
            SlideData(
                slide_number=1,
                slide_type="TITLE",
                action_title="Status Report Semana 3 — Tese de Biometano validada",
                key_message="Avanço de 75% nas entrevistas primárias",
                evidence=["18 de 24 entrevistas concluídas"],
                takeaway="Decisão de CAPEX pronta para comitê da Semana 4",
            )
        ],
        created_at=datetime.now(timezone.utc),
        template_used="followup_semanal.pptx",
        is_official_template=True,
        warnings=["Aguardando validação final da curva de frete"],
        download_filename="followup_s3_v2.pptx",
        version_number=2,
        week_number=3,
        review_status=DeckReviewStatus.EM_REVISAO,
        change_summary="Incorporados novos dados de CAPEX homologados",
        hash_sha256="abcdef1234567890abcdef1234567890",
    )


def test_listar_e_inspecionar_decks_projeto(mock_valid_auth):
    deck = _sample_deck()
    with patch("backend.app.mcp.tools_decks.get_supabase_admin", return_value=MagicMock()), \
         patch("backend.app.mcp.tools_decks.DeckRepository.list_project_decks", return_value=[deck]), \
         patch("backend.app.mcp.tools_decks.DeckRepository.get_deck", return_value=deck):
        lista = tools_decks.listar_decks_projeto(project_id="proj-alpha", api_key=VALID_KEY)
        assert "deck-uuid-100" in lista
        assert "followup_semanal" in lista
        assert "v2 | Semana 3" in lista
        assert "em_revisao" in lista

        detalhe = tools_decks.inspecionar_deck(project_id="proj-alpha", deck_id="deck-uuid-100", api_key=VALID_KEY)
        assert "INSPEÇÃO DE APRESENTAÇÃO EXECUTIVA [deck-uuid-100]" in detalhe
        assert "Status Report Semana 3" in detalhe
        assert "Aguardando validação final da curva de frete" in detalhe
        assert "Takeaway: Decisão de CAPEX pronta para comitê da Semana 4" in detalhe


def test_inspecionar_deck_isolamento_outro_projeto(mock_valid_auth):
    with patch("backend.app.mcp.tools_decks.get_supabase_admin", return_value=MagicMock()), \
         patch("backend.app.mcp.tools_decks.DeckRepository.get_deck", return_value=None):
        res = tools_decks.inspecionar_deck(project_id="proj-alpha", deck_id="deck-de-outro-proj", api_key=VALID_KEY)
        assert "não encontrada no projeto proj-alpha" in res


# =====================================================================
# 5. VALIDAÇÃO DE ENTRADAS, SEGURANÇA E AUDITORIA RESILIENTE
# =====================================================================

@pytest.mark.asyncio
async def test_validacao_pydantic_sem_vazamento_de_chave():
    """Valida rejeição de entradas inválidas e garante que a api_key nunca aparece na mensagem de erro."""
    res_empty_key = tools_projetos.obter_briefing_projeto(project_id="proj-alpha", api_key="")
    assert "Acesso negado: API Key obrigatória." in res_empty_key

    res_short_query = await tools_projetos.busca_hibrida_executiva(
        project_id="proj-alpha",
        pergunta="a",
        api_key=VALID_KEY,
    )
    assert "Erro de validação de entrada" in res_short_query
    assert VALID_KEY not in res_short_query

    res_bad_limit = await tools_acervo.buscar_acervo_firma(
        pergunta="biometano",
        api_key=VALID_KEY,
        limite=999,
    )
    assert "Erro de validação de entrada" in res_bad_limit
    assert VALID_KEY not in res_bad_limit


def test_tentativa_nao_autorizada_registra_evento_negado_na_auditoria():
    """Garante que acessos bloqueados no MCP alimentam a trilha de auditoria (resultado='negado')."""
    with patch("backend.app.mcp_server._validar_api_key") as mock_val, \
         patch("backend.app.mcp.security.audit_service.record_event") as mock_audit:
        mock_val.return_value = (False, "Acesso negado: API Key revogada.", None)

        res = tools_decks.listar_decks_projeto(project_id="proj-alpha", api_key="onto_live_revogada")
        assert "Acesso negado: API Key revogada." in res
        assert mock_audit.called
        kwargs = mock_audit.call_args.kwargs
        assert kwargs["resultado"] == "negado"
        assert kwargs["acao"] == "mcp.listar_decks_projeto"
        assert "onto_live_revogada" not in json.dumps(kwargs, default=str)


def test_auditoria_nao_bloqueante_em_caso_de_falha_no_banco(mock_valid_auth):
    """Falha na persistência de auditoria não deve quebrar a ferramenta MCP legítima."""
    _, mock_audit = mock_valid_auth
    mock_audit.side_effect = RuntimeError("Supabase temporariamente indisponível")

    with patch("backend.app.mcp.tools_decks.get_supabase_admin", return_value=MagicMock()), \
         patch("backend.app.mcp.tools_decks.DeckRepository.list_project_decks", return_value=[]):
        res = tools_decks.listar_decks_projeto(project_id="proj-alpha", api_key=VALID_KEY)
        assert "Nenhuma apresentação executiva" in res
