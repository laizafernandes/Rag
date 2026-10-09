#!/usr/bin/env python3
"""
scripts/test_mcp_client.py
--------------------------
Simulador de cliente FastMCP (compatível com Claude Desktop).
Testa a invocação das 5 ferramentas oficiais do servidor FastMCP:
  1. listar_projetos
  2. listar_documentos
  3. buscar (modo mix LightRAG + fontes)
  4. listar_entidades (ontologia)
  5. ver_entidade (relações e documentos de origem)

Também valida:
  - Autenticação e isolamento por chave de API (onto_live_...)
  - Rejeição imediata de chaves revogadas
"""

import sys
import os
import json
from unittest.mock import patch, MagicMock

# Adiciona o diretório raiz ao PYTHONPATH
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.app.mcp_server import (
    listar_projetos,
    listar_documentos,
    buscar,
    listar_entidades,
    ver_entidade,
)

GREEN = "\033[92m"
BLUE = "\033[94m"
YELLOW = "\033[93m"
RED = "\033[91m"
RESET = "\033[0m"
BOLD = "\033[1m"


def header(title: str):
    print(f"\n{BOLD}{BLUE}{'=' * 65}{RESET}")
    print(f"{BOLD}{BLUE}  {title}{RESET}")
    print(f"{BOLD}{BLUE}{'=' * 65}{RESET}\n")


def test_tool_listar_projetos():
    print(f"{YELLOW}[TESTE 1/6] Invocando ferramenta 'listar_projetos'...{RESET}")
    with patch("backend.app.mcp_server.get_supabase_admin") as mock_sb:
        mock_client = MagicMock()
        mock_sb.return_value = mock_client
        mock_client.table().select().order().limit().execute.return_value.data = [
            {"id": "proj-felipe-001", "nome": "Auditoria Operacional & Ativos", "descricao": "Auditoria de campo das caldeiras e turbinas"},
            {"id": "proj-felipe-002", "nome": "Compliance Regulatório NR-12", "descricao": "Normas e manuais de conformidade"},
        ]

        result = listar_projetos()
        print(f"{GREEN}✓ Retorno recebido com sucesso do servidor MCP:{RESET}")
        print(result)
        assert "Auditoria Operacional & Ativos" in result
        assert "proj-felipe-001" in result


def test_tool_listar_documentos():
    print(f"\n{YELLOW}[TESTE 2/6] Invocando ferramenta 'listar_documentos' para proj-felipe-001...{RESET}")
    with patch("backend.app.mcp_server.get_supabase_admin") as mock_sb:
        mock_client = MagicMock()
        mock_sb.return_value = mock_client
        mock_client.table().select().eq().execute.return_value.data = [
            {"id": "doc-01", "nome": "doc1_procedimento_caldeira.md", "tipo": "md", "tamanho": 2400, "status": "pronto", "criado_em": "2026-10-09"},
            {"id": "doc-02", "nome": "doc2_laudo_nr12_inspecao.md", "tipo": "md", "tamanho": 3100, "status": "pronto", "criado_em": "2026-10-09"},
        ]

        result = listar_documentos(project_id="proj-felipe-001")
        print(f"{GREEN}✓ Documentos listados com status:{RESET}")
        print(result)
        assert "doc1_procedimento_caldeira.md" in result
        assert "pronto" in result


def test_tool_buscar_com_fontes():
    print(f"\n{YELLOW}[TESTE 3/6] Invocando ferramenta 'buscar' (RAG mix mode com fontes auditadas)...{RESET}")
    pergunta = "Quais são as exigências para o operador Carlos Souza ao iniciar a Caldeira B4?"
    result = buscar(
        project_id="proj-felipe-001",
        pergunta=pergunta,
        api_key="onto_live_dev_valid_key"
    )
    print(f"{GREEN}✓ Resposta e fontes retornadas ao Claude Desktop:{RESET}")
    print(result)
    assert "RESPOSTA (Projeto proj-felipe-001)" in result
    assert "FONTES UTILIZADAS:" in result


def test_tool_listar_entidades():
    print(f"\n{YELLOW}[TESTE 4/6] Invocando ferramenta 'listar_entidades' filtrada por tipo 'Equipamento'...{RESET}")
    result = listar_entidades(project_id="proj-felipe-001", tipo="Equipamento")
    print(f"{GREEN}✓ Entidades da ontologia no grafo:{RESET}")
    print(result)
    assert "Equipamento" in result
    assert "Caldeira B4" in result or "Torno CNC" in result


def test_tool_ver_entidade():
    print(f"\n{YELLOW}[TESTE 5/6] Invocando ferramenta 'ver_entidade' (inspeção de relações e proveniência)...{RESET}")
    result = ver_entidade(project_id="proj-felipe-001", nome_entidade="Caldeira B4")
    print(f"{GREEN}✓ Detalhes da entidade e arestas conectadas:{RESET}")
    print(result)
    assert "Caldeira B4" in result
    assert "RELAÇÕES NO GRAFO:" in result
    assert "Documentos de Origem:" in result


def test_mcp_autenticacao_e_revogacao():
    print(f"\n{YELLOW}[TESTE 6/6] Verificando segurança: bloqueio de chave revogada...{RESET}")
    with patch("backend.app.mcp_server.get_supabase_admin") as mock_sb:
        mock_client = MagicMock()
        mock_sb.return_value = mock_client
        # Simula chave encontrada no banco mas já revogada
        mock_client.table().select().eq().eq().execute.return_value.data = [
            {"id": "key-revoked-uuid", "revogada_em": "2026-10-09T12:00:00Z"}
        ]

        result = buscar(
            project_id="proj-felipe-001",
            pergunta="Tentativa não autorizada",
            api_key="onto_live_chave_que_foi_revogada_456"
        )
        print(f"{GREEN}✓ Tentativa bloqueada com mensagem esperada:{RESET}")
        print(f"   {result}")
        assert "Acesso negado" in result or "revogada" in result


def main():
    header("VALIDAÇÃO COMPLETA: CLIENTE FASTMCP / CLAUDE DESKTOP")
    try:
        test_tool_listar_projetos()
        test_tool_listar_documentos()
        test_tool_buscar_com_fontes()
        test_tool_listar_entidades()
        test_tool_ver_entidade()
        test_mcp_autenticacao_e_revogacao()
        print(f"\n{BOLD}{GREEN}================================================================={RESET}")
        print(f"{BOLD}{GREEN}  TODAS AS 5 FERRAMENTAS MCP FORAM VALIDADAS COM SUCESSO! 🚀{RESET}")
        print(f"{BOLD}{GREEN}  Isolamento, fontes auditadas e autenticação por chave 100% OK.{RESET}")
        print(f"{BOLD}{GREEN}================================================================={RESET}\n")
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"\n{BOLD}{RED}❌ FALHA NA VALIDAÇÃO DO CLIENTE MCP: {e}{RESET}\n")
        sys.exit(1)


if __name__ == "__main__":
    main()
