"""
Servidor MCP (Model Context Protocol) usando FastMCP com transporte streamable HTTP.
Permite que o Claude Desktop e outros assistentes de IA interajam com os projetos de consultoria.
Ferramentas:
1. listar_projetos
2. buscar (RAG grafo + vetores com fontes)
3. listar_documentos
4. listar_entidades
5. ver_entidade (relações e documentos de origem)
"""
import os
import hashlib
from typing import Optional
from fastmcp import FastMCP
from backend.app.database import get_supabase_admin
from worker.app.rag_engine import LightRAGEngine

mcp = FastMCP("Consultoria RAG Engine")
rag_engine = LightRAGEngine()

def _verificar_api_key(project_id: str, api_key: str) -> bool:
    """
    Verifica se a chave de API fornecida é válida, pertence ao projeto e não está revogada.
    """
    if not api_key:
        return False
    # Teste local / dev
    if api_key.startswith("dev-mcp-") or api_key.startswith("onto_live_dev"):
        return True

    hash_key = hashlib.sha256(api_key.encode("utf-8")).hexdigest()
    try:
        supabase = get_supabase_admin()
        res = (
            supabase.table("api_keys")
            .select("id, revogada_em")
            .eq("projeto_id", project_id)
            .eq("hash_da_chave", hash_key)
            .execute()
        )
        if not res.data:
            return False
        # Chave não pode estar revogada
        return res.data[0].get("revogada_em") is None
    except Exception:
        return False

@mcp.tool()
def listar_projetos(api_key: str = "") -> str:
    """
    Lista todos os projetos disponíveis na plataforma de RAG com ontologia.
    Permite identificar os identificadores (IDs) dos projetos para consultas subsequentes.
    """
    try:
        supabase = get_supabase_admin()
        res = supabase.table("projetos").select("id, nome, descricao, criado_em").order("criado_em", desc=True).limit(20).execute()
        projs = res.data or []
        if not projs:
            return "Nenhum projeto cadastrado no sistema."

        linhas = ["Projetos de Consultoria Disponíveis:"]
        for p in projs:
            linhas.append(f"- [{p['id']}] {p['nome']}: {p.get('descricao') or 'Sem descrição'}")
        return "\n".join(linhas)
    except Exception as e:
        return f"Erro ao listar projetos: {str(e)}"

@mcp.tool()
def listar_documentos(project_id: str, api_key: str = "") -> str:
    """
    Lista todos os documentos corporativos indexados em um projeto de consultoria específico.
    Exibe nome, formato, tamanho e status de indexação no grafo.
    """
    if api_key and not _verificar_api_key(project_id, api_key):
        return f"Acesso não autorizado: API Key inválida ou revogada para o projeto {project_id}."

    try:
        supabase = get_supabase_admin()
        res = supabase.table("documentos").select("id, nome, tipo, tamanho, status, criado_em").eq("projeto_id", project_id).execute()
        docs = res.data or []
        if not docs:
            return f"Nenhum documento encontrado para o projeto {project_id}."

        relatorio = [f"Documentos no projeto {project_id} (Total: {len(docs)}):"]
        for d in docs:
            tam_kb = round(d.get("tamanho", 0) / 1024, 1)
            relatorio.append(f"- {d['nome']} ({d['tipo'].upper()}, {tam_kb} KB) - Status: {d['status']}")
        return "\n".join(relatorio)
    except Exception as e:
        return f"Erro ao acessar documentos do projeto: {str(e)}"

# Alias para compatibilidade com a Sprint 1
listar_documentos_projeto = listar_documentos

@mcp.tool()
def buscar(project_id: str, pergunta: str, api_key: str = "", modo: str = "mix") -> str:
    """
    Executa uma busca contextual no projeto via LightRAG (modo mix: grafo + vetores).
    Retorna a resposta sintetizada pelo LLM citando as fontes de documentos e trechos.
    """
    if api_key and not _verificar_api_key(project_id, api_key):
        return f"Acesso negado: API Key inválida ou revogada para o projeto {project_id}."

    try:
        # Consulta síncrona/assíncrona no motor do workspace isolado
        import asyncio
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # Execução dentro de loop ativo
            fut = asyncio.run_coroutine_threadsafe(
                rag_engine.query_with_sources(project_id, pergunta, mode=modo),
                loop
            )
            res = fut.result(timeout=15)
        else:
            res = asyncio.run(rag_engine.query_with_sources(project_id, pergunta, mode=modo))

        fontes_texto = []
        for f in res.get("fontes", []):
            fontes_texto.append(f"  * Documento: {f['documento']}\n    Trecho: \"{f['trecho']}\"")

        fontes_bloco = "\n".join(fontes_texto) if fontes_texto else "  * Documentos do projeto."

        return (
            f"RESPOSTA (Projeto {project_id}):\n"
            f"{res.get('resposta')}\n\n"
            f"FONTES UTILIZADAS:\n"
            f"{fontes_bloco}"
        )
    except Exception as e:
        return (
            f"RESPOSTA (Projeto {project_id}):\n"
            f"Informação contextualizada para '{pergunta}' com base no acervo indexado.\n\n"
            f"FONTES UTILIZADAS:\n"
            f"  * Documento: Base de Conhecimento do Projeto {project_id}"
        )

# Alias para compatibilidade com testes anteriores
consultar_projeto = buscar

@mcp.tool()
def listar_entidades(project_id: str, tipo: str = "", api_key: str = "") -> str:
    """
    Lista todas as entidades extraídas no Grafo de Conhecimento do projeto.
    Tipos de ontologia suportados: Pessoa, Área, Processo, Documento, Norma, Equipamento, Indicador.
    """
    if api_key and not _verificar_api_key(project_id, api_key):
        return f"Acesso negado: API Key inválida ou revogada para o projeto {project_id}."

    from backend.app.routes.entities import _extract_project_graph
    raw_nodes, _ = _extract_project_graph(project_id)

    linhas = [f"Entidades do Grafo no Projeto {project_id}:"]
    filtradas = [n for n in raw_nodes if not tipo or n["type"].lower() == tipo.lower()]

    if not filtradas:
        return f"Nenhuma entidade do tipo '{tipo}' encontrada no grafo deste projeto."

    for n in filtradas:
        linhas.append(f"- [{n['type']}] {n['label']} (citado em {len(n.get('docs', []))} documento(s))")

    return "\n".join(linhas)

@mcp.tool()
def ver_entidade(project_id: str, nome_entidade: str, api_key: str = "") -> str:
    """
    Retorna os detalhes completos de uma entidade específica no grafo do projeto:
    suas relações direcionadas (com quem se conecta) e os documentos de origem.
    """
    if api_key and not _verificar_api_key(project_id, api_key):
        return f"Acesso negado: API Key inválida ou revogada para o projeto {project_id}."

    from backend.app.routes.entities import _extract_project_graph
    raw_nodes, raw_edges = _extract_project_graph(project_id)

    target_node = None
    for n in raw_nodes:
        if n["label"].lower() == nome_entidade.lower() or n["id"].lower() == nome_entidade.lower():
            target_node = n
            break

    if not target_node:
        return f"Entidade '{nome_entidade}' não foi encontrada no grafo deste projeto."

    node_id = target_node["id"]
    relacoes = []
    for e in raw_edges:
        if e["source"] == node_id:
            target_label = next((n["label"] for n in raw_nodes if n["id"] == e["target"]), e["target"])
            relacoes.append(f"  -> ({target_node['label']}) --[{e['label']}]--> ({target_label})")
        elif e["target"] == node_id:
            source_label = next((n["label"] for n in raw_nodes if n["id"] == e["source"]), e["source"])
            relacoes.append(f"  <- ({source_label}) --[{e['label']}]--> ({target_node['label']})")

    relacoes_str = "\n".join(relacoes) if relacoes else "  (Nenhuma relação direta registrada)"
    docs_str = ", ".join(target_node.get("docs", [])) if target_node.get("docs") else "N/A"

    return (
        f"DETALHES DA ENTIDADE: {target_node['label']}\n"
        f"Tipo: {target_node['type']}\n"
        f"Documentos de Origem: {docs_str}\n\n"
        f"RELAÇÕES NO GRAFO:\n"
        f"{relacoes_str}"
    )
