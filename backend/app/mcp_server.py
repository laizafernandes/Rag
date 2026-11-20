"""
Servidor MCP (Model Context Protocol) usando FastMCP com transporte streamable HTTP.
Permite que o Claude Desktop e outros assistentes de IA interajam com a plataforma da Katalisis.
Ferramentas:
1. listar_projetos (restrito aos projetos autorizados da chave)
2. buscar (RAG mix mode com fontes e localização)
3. listar_documentos
4. listar_entidades
5. ver_entidade (relações e proveniência)
"""
import os
import hashlib
from datetime import datetime, timezone
from typing import Optional, Dict, Any, Tuple
from fastmcp import FastMCP
from backend.app.database import get_supabase_admin
from worker.app.rag_engine import LightRAGEngine

mcp = FastMCP("Katalisis RAG Engine")
rag_engine = LightRAGEngine()

def _validar_api_key(api_key: str, project_id: Optional[str] = None) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """
    Valida a chave de API contra o banco de dados Supabase via hash SHA-256.
    Aplica checagem dinâmica de permissão do criador e expiração temporal.
    Retorna (autorizado, mensagem_de_erro, dados_da_chave).
    """
    if not api_key or not api_key.strip():
        return False, "Acesso negado: API Key obrigatória.", None

    hash_key = hashlib.sha256(api_key.strip().encode("utf-8")).hexdigest()
    try:
        supabase = get_supabase_admin()
        res = (
            supabase.table("api_keys")
            .select("id, projeto_id, criado_por, expira_em, revogada_em")
            .eq("hash_da_chave", hash_key)
            .execute()
        )
        if not res.data:
            return False, "Acesso negado: API Key inválida.", None

        key_data = res.data[0]
        if key_data.get("revogada_em") is not None:
            return False, "Acesso negado: API Key revogada.", None

        # 1. Validação temporal de expiração
        expira_em = key_data.get("expira_em")
        if expira_em:
            try:
                exp_dt = datetime.fromisoformat(expira_em.replace("Z", "+00:00"))
                if datetime.now(timezone.utc) > exp_dt:
                    return False, "Acesso negado: API Key expirada.", None
            except Exception:
                pass

        # 2. Checagem dinâmica: o criado_por ainda é líder do projeto, sócio ou admin E ativo?
        criador_id = key_data.get("criado_por")
        proj_id = key_data.get("projeto_id")
        if not criador_id:
            return False, "Acesso negado: Usuário criador da chave não encontrado ou inativo.", None

        perfil = supabase.table("perfis").select("papel, ativo").eq("id", str(criador_id)).execute()
        if not perfil.data or not perfil.data[0].get("ativo", False):
            return False, "Acesso negado: O usuário que gerou esta chave está inativo.", None

        is_partner_or_admin = perfil.data[0].get("papel") in ("socio", "admin")

        if proj_id and not is_partner_or_admin:
            membro = supabase.table("projeto_membros").select("papel").eq("projeto_id", str(proj_id)).eq("usuario_id", str(criador_id)).execute()
            is_active_leader = membro.data and membro.data[0].get("papel") in ("lider", "socio")
            if not is_active_leader:
                return False, "Acesso negado: O usuário que gerou esta chave não possui mais privilégios no projeto.", None

        # Se project_id foi fornecido, validar que a chave pertence ao projeto solicitado
        if project_id and key_data.get("projeto_id"):
            if str(key_data["projeto_id"]) != str(project_id):
                return False, f"Acesso negado: API Key não autorizada para o projeto {project_id}.", None

        return True, "OK", key_data
    except Exception as e:
        return False, f"Erro ao autenticar chave MCP: {str(e)}", None

@mcp.tool()
def listar_projetos(api_key: str) -> str:
    """
    Lista os projetos acessíveis para a chave de API fornecida.
    Exige API Key válida e não expõe projetos de outros clientes.
    """
    ok, erro, key_data = _validar_api_key(api_key)
    if not ok or not key_data:
        return erro

    try:
        supabase = get_supabase_admin()
        proj_id = key_data.get("projeto_id")
        if proj_id:
            res = (
                supabase.table("projetos")
                .select("id, nome, codinome, descricao, criado_em")
                .eq("id", str(proj_id))
                .execute()
            )
        else:
            res = (
                supabase.table("projetos")
                .select("id, nome, codinome, descricao, criado_em")
                .order("criado_em", desc=True)
                .limit(20)
                .execute()
            )

        projs = res.data or []
        if not projs:
            return "Nenhum projeto acessível encontrado para esta chave de API."

        linhas = ["Projetos Acessíveis:"]
        for p in projs:
            nome_exibicao = p.get("codinome") or p.get("nome") or "Projeto"
            linhas.append(f"- [{p['id']}] {nome_exibicao}: {p.get('descricao') or 'Sem descrição'}")
        return "\n".join(linhas)
    except Exception as e:
        return f"Erro ao listar projetos: {str(e)}"

@mcp.tool()
def listar_documentos(project_id: str, api_key: str) -> str:
    """
    Lista os documentos de um projeto de consultoria específico.
    Exige API Key válida com permissão no projeto.
    """
    ok, erro, _ = _validar_api_key(api_key, project_id=project_id)
    if not ok:
        return erro

    try:
        supabase = get_supabase_admin()
        res = (
            supabase.table("documentos")
            .select("id, nome, tipo, tamanho, status, criado_em")
            .eq("projeto_id", project_id)
            .execute()
        )
        docs = res.data or []
        if not docs:
            return f"Nenhum documento encontrado para o projeto {project_id}."

        relatorio = [f"Documentos no projeto {project_id} (Total: {len(docs)}):"]
        for d in docs:
            tam_kb = round(d.get("tamanho", 0) / 1024, 1)
            tipo_doc = d.get("tipo", "doc").upper()
            relatorio.append(f"- {d['nome']} ({tipo_doc}, {tam_kb} KB) - Status: {d['status']}")
        return "\n".join(relatorio)
    except Exception as e:
        return f"Erro ao acessar documentos do projeto: {str(e)}"

# Alias
listar_documentos_projeto = listar_documentos

@mcp.tool()
async def buscar(project_id: str, pergunta: str, api_key: str, modo: str = "mix") -> str:
    """
    Executa busca contextual no acervo do projeto via LightRAG (modo mix: grafo + vetores).
    Retorna resposta fundamentada citando fontes reais e trechos.
    """
    ok, erro, _ = _validar_api_key(api_key, project_id=project_id)
    if not ok:
        return erro

    try:
        res = await rag_engine.query_with_sources(project_id, pergunta, mode=modo)
        fontes_texto = []
        for f in res.get("fontes", []):
            doc = f.get("documento", "Documento")
            trecho = f.get("trecho", "")
            loc = f.get("local", "")
            loc_str = f" ({loc})" if loc else ""
            fontes_texto.append(f"  * {doc}{loc_str}\n    Trecho: \"{trecho}\"")

        fontes_bloco = "\n".join(fontes_texto) if fontes_texto else "  * Documentos do projeto."

        return (
            f"RESPOSTA (Projeto {project_id}):\n"
            f"{res.get('resposta')}\n\n"
            f"FONTES UTILIZADAS:\n"
            f"{fontes_bloco}"
        )
    except Exception as e:
        return f"Erro na consulta ao motor RAG: {str(e)}"

consultar_projeto = buscar

@mcp.tool()
def listar_entidades(project_id: str, api_key: str, tipo: str = "") -> str:
    """
    Lista entidades do Grafo de Conhecimento do projeto filtradas opcionalmente por tipo.
    """
    ok, erro, _ = _validar_api_key(api_key, project_id=project_id)
    if not ok:
        return erro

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
def ver_entidade(project_id: str, nome_entidade: str, api_key: str) -> str:
    """
    Retorna os detalhes completos de uma entidade específica no grafo do projeto:
    suas relações direcionadas e os documentos de origem.
    """
    ok, erro, _ = _validar_api_key(api_key, project_id=project_id)
    if not ok:
        return erro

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


# Registro modular das extensões MCP da Plataforma Katalisis (preserva integralmente as 5 ferramentas acima)
from backend.app.mcp.registry import register_katalisis_mcp_extensions  # noqa: E402

register_katalisis_mcp_extensions(mcp)

if __name__ == "__main__":
    mcp.run()
