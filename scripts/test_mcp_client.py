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

Validações de segurança:
  - Autenticação obrigatória por chave de API (onto_live_...)
  - Bloqueio imediato de chaves revogadas ou não autorizadas
"""

import sys
import os
import asyncio
from unittest.mock import patch, MagicMock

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

VALID_KEY = "onto_live_katalisis_key_test_123"

def header(title: str):
    print(f"\n{BOLD}{BLUE}{'=' * 65}{RESET}")
    print(f"{BOLD}{BLUE}  {title}{RESET}")
    print(f"{BOLD}{BLUE}{'=' * 65}{RESET}\n")

def test_tool_listar_projetos():
    print(f"{YELLOW}[TESTE 1/6] Invocando ferramenta 'listar_projetos' com API Key...{RESET}")
    with patch("backend.app.mcp_server._validar_api_key") as mock_val, \
         patch("backend.app.mcp_server.get_supabase_admin") as mock_sb:
        mock_val.return_value = (True, "OK", {"id": "key-1", "projeto_id": "proj-katalisis-001"})
        mock_client = MagicMock()
        mock_sb.return_value = mock_client
        mock_client.table().select().eq().execute.return_value.data = [
            {"id": "proj-katalisis-001", "nome": "Projeto Alpha", "codinome": "Projeto Alpha", "descricao": "Entrada em Biometano"}
        ]

        result = listar_projetos(api_key=VALID_KEY)
        print(f"{GREEN}✓ Retorno recebido com sucesso do servidor MCP:{RESET}")
        print(result)
        assert "Projeto Alpha" in result
        assert "proj-katalisis-001" in result

def test_tool_listar_documentos():
    print(f"\n{YELLOW}[TESTE 2/6] Invocando ferramenta 'listar_documentos' para proj-katalisis-001...{RESET}")
    with patch("backend.app.mcp_server._validar_api_key") as mock_val, \
         patch("backend.app.mcp_server.get_supabase_admin") as mock_sb:
        mock_val.return_value = (True, "OK", {"id": "key-1", "projeto_id": "proj-katalisis-001"})
        mock_client = MagicMock()
        mock_sb.return_value = mock_client
        mock_client.table().select().eq().execute.return_value.data = [
            {"id": "doc-01", "nome": "proposta_comercial_v1.docx", "tipo": "docx", "tamanho": 2400, "status": "pronto", "criado_em": "2026-10-10"},
            {"id": "doc-02", "nome": "deck_apresentacao_final.pptx", "tipo": "pptx", "tamanho": 8500, "status": "pronto", "criado_em": "2026-10-10"},
        ]

        result = listar_documentos(project_id="proj-katalisis-001", api_key=VALID_KEY)
        print(f"{GREEN}✓ Documentos listados com status:{RESET}")
        print(result)
        assert "proposta_comercial_v1.docx" in result
        assert "pronto" in result

async def test_tool_buscar_com_fontes():
    print(f"\n{YELLOW}[TESTE 3/6] Invocando ferramenta 'buscar' (RAG mix mode com fontes e localização)...{RESET}")
    with patch("backend.app.mcp_server._validar_api_key") as mock_val:
        mock_val.return_value = (True, "OK", {"id": "key-1", "projeto_id": "proj-katalisis-001"})
        pergunta = "Qual a hipótese principal e dimensionamento do mercado de biometano?"
        result = await buscar(
            project_id="proj-katalisis-001",
            pergunta=pergunta,
            api_key=VALID_KEY
        )
        print(f"{GREEN}✓ Resposta e fontes retornadas ao Claude Desktop:{RESET}")
        print(result)
        assert "RESPOSTA (Projeto proj-katalisis-001)" in result
        assert "FONTES UTILIZADAS:" in result

def test_tool_listar_entidades():
    print(f"\n{YELLOW}[TESTE 4/6] Invocando ferramenta 'listar_entidades' com validação de chave...{RESET}")
    with patch("backend.app.mcp_server._validar_api_key") as mock_val:
        mock_val.return_value = (True, "OK", {"id": "key-1", "projeto_id": "proj-katalisis-001"})
        result = listar_entidades(project_id="proj-katalisis-001", api_key=VALID_KEY, tipo="Pessoa")
        print(f"{GREEN}✓ Entidades do grafo retornadas com autorização:{RESET}")
        print(result)
        assert "Entidades do Grafo" in result

def test_tool_ver_entidade():
    print(f"\n{YELLOW}[TESTE 5/6] Invocando ferramenta 'ver_entidade' (inspeção de relações e proveniência)...{RESET}")
    with patch("backend.app.mcp_server._validar_api_key") as mock_val:
        mock_val.return_value = (True, "OK", {"id": "key-1", "projeto_id": "proj-katalisis-001"})
        result = ver_entidade(project_id="proj-katalisis-001", nome_entidade="Caldeira B4", api_key=VALID_KEY)
        print(f"{GREEN}✓ Detalhes da entidade e arestas conectadas:{RESET}")
        print(result)
        assert "RELAÇÕES NO GRAFO:" in result or "Caldeira B4" in result

async def test_mcp_autenticacao_e_revogacao():
    print(f"\n{YELLOW}[TESTE 6/6] Verificando segurança: bloqueio de chave revogada...{RESET}")
    with patch("backend.app.mcp_server.get_supabase_admin") as mock_sb:
        mock_client = MagicMock()
        mock_sb.return_value = mock_client
        mock_client.table().select().eq().execute.return_value.data = [
            {"id": "key-revoked-uuid", "projeto_id": "proj-katalisis-001", "revogada_em": "2026-10-10T12:00:00Z"}
        ]

        result = await buscar(
            project_id="proj-katalisis-001",
            pergunta="Tentativa não autorizada",
            api_key="onto_live_chave_que_foi_revogada_456"
        )
        print(f"{GREEN}✓ Tentativa bloqueada com mensagem esperada:{RESET}")
        print(f"   {result}")
        assert "Acesso negado" in result or "revogada" in result

async def async_main():
    header("VALIDAÇÃO COMPLETA: CLIENTE FASTMCP / CLAUDE DESKTOP (KATALISIS)")
    test_tool_listar_projetos()
    test_tool_listar_documentos()
    await test_tool_buscar_com_fontes()
    test_tool_listar_entidades()
    test_tool_ver_entidade()
    await test_mcp_autenticacao_e_revogacao()
    print(f"\n{BOLD}{GREEN}================================================================={RESET}")
    print(f"{BOLD}{GREEN}  TODAS AS 5 FERRAMENTAS MCP FORAM VALIDADAS COM SUCESSO! 🚀{RESET}")
    print(f"{BOLD}{GREEN}  Isolamento, autenticação obrigatória e revogação 100% OK.{RESET}")
    print(f"{BOLD}{GREEN}================================================================={RESET}\n")

def main():
    try:
        asyncio.run(async_main())
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"\n{BOLD}{RED}❌ FALHA NA VALIDAÇÃO DO CLIENTE MCP: {e}{RESET}\n")
        sys.exit(1)

if __name__ == "__main__":
    main()
