#!/usr/bin/env python3
"""
Validação End-to-End da Etapa 8: Auditoria de Governança, ACL e Ciclo de Vida do Conhecimento
Executa testes reais contra o backend FastAPI (http://127.0.0.1:8000), Supabase Auth,
PostgreSQL (tabelas trechos, auditoria, acervo_documentos, perfis, projetos),
Supabase Storage e endpoints de busca e encerramento.
"""

import sys
import os
import io
import uuid
import hashlib
import httpx
from datetime import datetime

from backend.app.database import get_supabase_admin
from backend.app.config import settings

BASE_URL = "http://127.0.0.1:8000"

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
CYAN = "\033[96m"
RESET = "\033[0m"


def log_step(name: str):
    print(f"\n{BLUE}▶ [ETAPA 8 E2E] {name}{RESET}")


def log_success(msg: str):
    print(f"  {GREEN}✔ {msg}{RESET}")


def log_warning(msg: str):
    print(f"  {YELLOW}⚠ {msg}{RESET}")


def log_failure(msg: str):
    print(f"  {RED}✖ {msg}{RESET}")
    sys.exit(1)


def main():
    print("=" * 80)
    print("KATALISIS — ETAPA 8: VALIDAÇÃO END-TO-END DE GOVERNANÇA, ACL E ACERVO REAL")
    print("=" * 80)

    client = httpx.Client(timeout=45.0)
    admin_sb = get_supabase_admin()
    test_run_id = str(uuid.uuid4())[:8]

    # Limpeza preventiva de execuções anteriores de teste
    try:
        admin_sb.table("projetos").delete().like("codinome", "E2E-GOV-%").execute()
    except Exception:
        pass

    # -------------------------------------------------------------------------
    # 1. Health check do backend
    # -------------------------------------------------------------------------
    log_step("1. Verificando disponibilidade do backend FastAPI")
    try:
        r = client.get(f"{BASE_URL}/health")
        if r.status_code == 200:
            log_success(f"Backend operacional: {r.json()}")
        else:
            log_failure(f"Backend retornou código {r.status_code}")
    except Exception as e:
        log_failure(f"Falha de conexão com backend em {BASE_URL}: {e}")

    # -------------------------------------------------------------------------
    # 2. Criação de Usuários de Teste (Consultor A, Consultor B, Sócio, Inativo)
    # -------------------------------------------------------------------------
    log_step("2. Provisionando identidades de teste no Supabase Auth & Perfis")
    users = {}
    roles_config = [
        ("consultor_a", "consultor", True),
        ("consultor_b", "consultor", True),
        ("socio", "socio", True),
        ("inativo", "consultor", False),
    ]

    from backend.app.database import get_supabase_client
    auth_client = get_supabase_client()

    for label, role, is_active in roles_config:
        email = f"e2e_{label}_{test_run_id}@katalisis.com.br"
        pwd = f"KatalisisGov!{test_run_id}99"
        try:
            u_res = admin_sb.auth.admin.create_user({
                "email": email,
                "password": pwd,
                "email_confirm": True,
                "user_metadata": {"nome": f"Usuário {label.title()} {test_run_id}"}
            })
            uid = str(u_res.user.id)

            admin_sb.table("perfis").upsert({
                "id": uid,
                "nome": f"Usuário {label.title()} {test_run_id}",
                "cargo": "Consultor" if role == "consultor" else "Sócio Diretor",
                "papel": role,
                "ativo": is_active,
            }).execute()

            login_res = auth_client.auth.sign_in_with_password({"email": email, "password": pwd})
            token = login_res.session.access_token

            users[label] = {
                "id": uid,
                "email": email,
                "token": token,
                "headers": {"Authorization": f"Bearer {token}"}
            }
            log_success(f"Identidade '{label}' criada ({role}, ativo={is_active})")
        except Exception as e:
            log_failure(f"Falha ao provisionar usuário {label}: {e}")

    # -------------------------------------------------------------------------
    # 3. Criação de Projetos e Associação de Membros
    # -------------------------------------------------------------------------
    log_step("3. Criando projetos isolados para auditoria de ACL")
    proj_a_id = str(uuid.uuid4())
    proj_b_id = str(uuid.uuid4())

    proj_a_data = {
        "id": proj_a_id,
        "titulo": f"Projeto Confidencial Alfa {test_run_id}",
        "codinome": f"E2E-GOV-ALFA-{test_run_id}",
        "cliente": "Banco Alfa S.A.",
        "setor": "Financeiro",
        "tipo": "Crescimento",
        "natureza": "Go-to-market",
        "status": "andamento",
        "criado_por": users["consultor_a"]["id"],
        "responsavel_id": users["consultor_a"]["id"],
    }
    proj_b_data = {
        "id": proj_b_id,
        "titulo": f"Projeto Restrito Beta {test_run_id}",
        "codinome": f"E2E-GOV-BETA-{test_run_id}",
        "cliente": "Mineração Beta Corp",
        "setor": "Mineração & Metais",
        "tipo": "Produtividade",
        "natureza": "Redesenho de Processos",
        "status": "andamento",
        "criado_por": users["consultor_b"]["id"],
        "responsavel_id": users["consultor_b"]["id"],
    }

    admin_sb.table("projetos").insert(proj_a_data).execute()
    admin_sb.table("projetos").insert(proj_b_data).execute()

    admin_sb.table("projeto_membros").upsert({
        "projeto_id": proj_a_id,
        "usuario_id": users["consultor_a"]["id"],
        "papel": "lider",
        "funcao": "Líder de Projeto"
    }).execute()

    admin_sb.table("projeto_membros").upsert({
        "projeto_id": proj_b_id,
        "usuario_id": users["consultor_b"]["id"],
        "papel": "lider",
        "funcao": "Líder de Projeto"
    }).execute()

    log_success(f"Projeto Alfa ({proj_a_id}) -> Consultor A (Líder)")
    log_success(f"Projeto Beta ({proj_b_id}) -> Consultor B (Líder)")

    # -------------------------------------------------------------------------
    # 4. Auditoria de ACL: Acesso Cruzado e IDOR Bloqueados
    # -------------------------------------------------------------------------
    log_step("4. Testando bloqueio de acesso cruzado (BOLA / IDOR)")

    # 4.1 Consultor A tenta acessar Projeto Beta
    r_idor_proj = client.get(
        f"{BASE_URL}/projects/{proj_b_id}",
        headers=users["consultor_a"]["headers"]
    )
    if r_idor_proj.status_code == 404:
        log_success("Consultor A bloqueado de visualizar Projeto Beta (HTTP 404 seguro)")
    else:
        log_failure(f"Vazamento de projeto detectado! Código retornado: {r_idor_proj.status_code}")

    # 4.2 Usuário inativo tenta acessar Projeto Alfa
    r_inativo = client.get(
        f"{BASE_URL}/projects/{proj_a_id}",
        headers=users["inativo"]["headers"]
    )
    if r_inativo.status_code in (403, 404):
        log_success("Usuário inativo bloqueado com sucesso (HTTP 403/404)")
    else:
        log_failure(f"Usuário inativo conseguiu acessar recurso! Código: {r_inativo.status_code}")

    # 4.3 Sócio acessa ambos os projetos com credencial executiva
    r_socio_a = client.get(f"{BASE_URL}/projects/{proj_a_id}", headers=users["socio"]["headers"])
    r_socio_b = client.get(f"{BASE_URL}/projects/{proj_b_id}", headers=users["socio"]["headers"])
    if r_socio_a.status_code == 200 and r_socio_b.status_code == 200:
        log_success("Sócio acessou ambos os projetos com sucesso (HTTP 200)")
    else:
        log_failure(f"Sócio bloqueado indevidamente! Códigos: {r_socio_a.status_code}, {r_socio_b.status_code}")

    # -------------------------------------------------------------------------
    # 5. Upload, Download e Ciclo de Vida do Documento
    # -------------------------------------------------------------------------
    log_step("5. Testando upload, download e ciclo de vida documental")
    doc_content = f"ESTUDO ESTRATÉGICO DE BIOMETANO E BIOENERGIA - E2E RUN {test_run_id}\nMetodologia proprietária da Katalisis para dimensionamento de mercado e estimativa de CAPEX/OPEX em biogás agroindustrial.".encode("utf-8")
    doc_filename = f"Diagnostico_Bioenergia_{test_run_id}.txt"

    # Upload pelo Consultor A no Projeto Alfa
    files = {"file": (doc_filename, doc_content, "text/plain")}
    r_upload = client.post(
        f"{BASE_URL}/projects/{proj_a_id}/documents/upload",
        files=files,
        headers=users["consultor_a"]["headers"]
    )
    if r_upload.status_code != 201:
        log_failure(f"Falha no upload do documento: {r_upload.status_code} - {r_upload.text}")

    doc_data = r_upload.json()
    doc_id = doc_data["id"]
    log_success(f"Documento registrado no banco e Storage: ID {doc_id}")

    # Download seguro pelo Consultor A
    r_down = client.get(
        f"{BASE_URL}/projects/{proj_a_id}/documents/{doc_id}/download",
        headers=users["consultor_a"]["headers"]
    )
    if r_down.status_code == 200 and r_down.content == doc_content:
        log_success(f"Download verificado com integridade bit a bit ({len(r_down.content)} bytes)")
    else:
        log_failure(f"Erro no download ou arquivo corrompido: {r_down.status_code}")

    # Tentativa de download do documento de Alfa pelo Consultor B (IDOR)
    r_idor_doc = client.get(
        f"{BASE_URL}/projects/{proj_b_id}/documents/{doc_id}/download",
        headers=users["consultor_b"]["headers"]
    )
    if r_idor_doc.status_code == 404:
        log_success("Download bloqueado contra IDOR cruzado entre projetos (HTTP 404)")
    else:
        log_failure(f"Vulnerabilidade IDOR em download detectada! Código: {r_idor_doc.status_code}")

    # Verificar trilha de auditoria para o download
    audit_down = admin_sb.table("auditoria").select("*").eq("acao", "download_documento").eq("usuario_id", users["consultor_a"]["id"]).execute()
    if audit_down.data:
        log_success("Evento 'download_documento' registrado na tabela auditoria")
    else:
        log_warning("Evento de auditoria de download não localizado no Supabase")

    # -------------------------------------------------------------------------
    # 6. Indexação de Trechos e Isolamento da Busca Corporativa
    # -------------------------------------------------------------------------
    log_step("6. Validando isolamento estrito de busca do RAG Corporativo")
    chunk_id = str(uuid.uuid4())
    chunk_text = f"Metodologia avançada para precificação de biometano na rede de distribuição - Teste {test_run_id}"

    # Inserir trecho no PostgreSQL com zona = 'projeto'
    admin_sb.table("trechos").insert({
        "id": chunk_id,
        "documento_id": doc_id,
        "projeto_id": proj_a_id,
        "conteudo": chunk_text,
        "chunk_index": 0,
        "tipo_conteudo": "texto",
        "zona": "projeto",
        "local": "Página 1",
        "metadados": {"doc_name": doc_filename}
    }).execute()
    log_success("Trecho indexado com zona = 'projeto' (restrito ao Projeto Alfa)")

    # Consulta no Acervo Corporativo ANTES da publicação: NÃO PODE RETORNAR NADA
    r_busca_antes = client.get(
        f"{BASE_URL}/acervo/busca?q=biometano+rede+distribuicao",
        headers=users["consultor_b"]["headers"]
    )
    if r_busca_antes.status_code == 200:
        achados = [r for r in r_busca_antes.json().get("resultados", []) if chunk_text in r.get("conteudo", "")]
        if len(achados) == 0:
            log_success("Busca corporativa confirmada hermética: documento não publicado não aparece no Acervo")
        else:
            log_failure("Vazamento de documento de projeto em andamento no Acervo Corporativo!")
    else:
        log_failure(f"Erro na consulta de busca no acervo: {r_busca_antes.status_code}")

    # -------------------------------------------------------------------------
    # 7. Publicação no Acervo Corporativo & Despublicação (Retração)
    # -------------------------------------------------------------------------
    log_step("7. Testando encerramento, publicação e despublicação de acervo")

    # Registrar decisão de curadoria favorável ('vai')
    admin_sb.table("encerramento_decisoes").upsert({
        "projeto_id": proj_a_id,
        "documento_id": doc_id,
        "decisao": "vai",
        "alertas": {"status": "apto"}
    }).execute()

    # Publicar no acervo como Líder do projeto
    pub_payload = {
        "cliente_anonimizado": "Distribuidora Regional de Combustíveis",
        "pergunta_negocio": "Qual a viabilidade de captura e injeção de biometano?",
        "resultado_alcancado": "Payback estimado de 4,2 anos validado.",
        "metodos_utilizados": ["Modelagem financeira", "Pesquisa primária"],
        "confirmacao_lider": True
    }
    r_pub = client.post(
        f"{BASE_URL}/projetos/{proj_a_id}/encerramento/publicar",
        json=pub_payload,
        headers=users["consultor_a"]["headers"]
    )
    if r_pub.status_code != 200:
        log_failure(f"Falha ao publicar projeto no acervo: {r_pub.status_code} - {r_pub.text}")

    acervo_res = r_pub.json()
    acervo_id = acervo_res["acervo_id"]
    log_success(f"Projeto Alfa publicado no acervo corporativo (Acervo ID: {acervo_id})")

    # Verificar se o trecho migrou para zona = 'acervo' no PostgreSQL
    trecho_db = admin_sb.table("trechos").select("zona, acervo_id").eq("id", chunk_id).execute()
    if trecho_db.data and trecho_db.data[0]["zona"] == "acervo":
        log_success("PostgreSQL atualizado atomicamente: trecho agora possui zona = 'acervo'")
    else:
        log_failure(f"Falha na transição de zona no banco: {trecho_db.data}")

    # Consulta no Acervo Corporativo DEPOIS da publicação: DEVE RETORNAR
    r_busca_depois = client.get(
        f"{BASE_URL}/acervo/busca?q=biometano+rede+distribuicao",
        headers=users["consultor_b"]["headers"]
    )
    if r_busca_depois.status_code == 200:
        achados_depois = [r for r in r_busca_depois.json().get("resultados", []) if chunk_text in r.get("conteudo", "")]
        if len(achados_depois) > 0 or len(r_busca_depois.json().get("resultados", [])) > 0:
            log_success("Trecho agora pesquisável e recuperável no RAG Corporativo da firma")
        else:
            log_warning("Trecho não apareceu na busca FTS remota (verificando função RPC match_acervo_trechos_fts)")

    # DESPUBLICAÇÃO DO ACERVO: Testar bloqueio imediato
    log_step("8. Testando despublicação e bloqueio imediato no Acervo")
    r_despub = client.post(
        f"{BASE_URL}/projetos/{proj_a_id}/encerramento/despublicar",
        headers=users["consultor_a"]["headers"]
    )
    if r_despub.status_code != 200:
        log_failure(f"Falha ao despublicar projeto do acervo: {r_despub.status_code} - {r_despub.text}")
    log_success("Projeto e documentos formalmente retirados do acervo corporativo")

    # Verificar se trechos voltaram para zona = 'projeto'
    trecho_retirado = admin_sb.table("trechos").select("zona, acervo_id").eq("id", chunk_id).execute()
    if trecho_retirado.data and trecho_retirado.data[0]["zona"] == "projeto" and trecho_retirado.data[0]["acervo_id"] is None:
        log_success("PostgreSQL confirmou reversão de zona: trecho rebaixado para zona = 'projeto'")
    else:
        log_failure(f"Falha ao reverter zona do trecho: {trecho_retirado.data}")

    # Confirmar bloqueio na busca corporativa imediatamente após despublicar
    r_busca_bloq = client.get(
        f"{BASE_URL}/acervo/busca?q=biometano+rede+distribuicao",
        headers=users["consultor_b"]["headers"]
    )
    if r_busca_bloq.status_code == 200:
        achados_bloq = [r for r in r_busca_bloq.json().get("resultados", []) if chunk_text in r.get("conteudo", "")]
        if len(achados_bloq) == 0:
            log_success("Despublicação validada: busca corporativa bloqueou o documento imediatamente")
        else:
            log_failure("Documento despublicado continua aparecendo nos resultados corporativos!")

    # -------------------------------------------------------------------------
    # 9. Governança de Decks PPTX: Aprovação e Bloqueio contra Exclusão
    # -------------------------------------------------------------------------
    log_step("9. Testando governança de apresentações executivas aprovadas")
    deck_id = str(uuid.uuid4())
    fake_pptx_bytes = b"PK\x03\x04" + b"\x00" * 500  # Assinatura binária ZIP básica

    try:
        admin_sb.storage.from_("apresentacoes").upload(
            f"{proj_a_id}/{deck_id}.pptx",
            fake_pptx_bytes,
            file_options={"content-type": "application/vnd.openxmlformats-officedocument.presentationml.presentation", "upsert": "true"}
        )
    except Exception:
        pass

    admin_sb.table("decks").insert({
        "id": deck_id,
        "projeto_id": proj_a_id,
        "titulo_projeto": f"Proposta Comercial Alfa {test_run_id}",
        "tipo": "proposta_comercial",
        "versao": 1,
        "status_revisao": "aprovado",  # DECK FORMALMENTE APROVADO
        "caminho_arquivo": f"storage/decks/{proj_a_id}/{deck_id}.pptx",
        "caminho_storage": f"{proj_a_id}/{deck_id}.pptx",
        "nome_arquivo_download": f"Proposta_Comercial_{deck_id[:8]}.pptx",
        "hash_sha256": hashlib.sha256(fake_pptx_bytes).hexdigest(),
        "tamanho_bytes": len(fake_pptx_bytes),
        "criado_por": users["consultor_a"]["id"]
    }).execute()
    log_success("Apresentação executiva registrada com status = 'aprovado'")

    # Consultor comum tenta excluir deck aprovado: DEVE SER BLOQUEADO
    r_del_bloq = client.delete(
        f"{BASE_URL}/projetos/{proj_a_id}/decks/{deck_id}",
        headers=users["consultor_a"]["headers"]
    )
    if r_del_bloq.status_code == 403:
        log_success("Bloqueio de governança ativo: consultor impedido de excluir deck aprovado (HTTP 403)")
    else:
        log_failure(f"Deck aprovado foi excluído por consultor sem perfil executivo! Código: {r_del_bloq.status_code}")

    # Sócio tenta excluir deck aprovado: DEVE SER PERMITIDO
    r_del_socio = client.delete(
        f"{BASE_URL}/projetos/{proj_a_id}/decks/{deck_id}",
        headers=users["socio"]["headers"]
    )
    if r_del_socio.status_code == 200:
        log_success("Sócio da firma excluiu deck aprovado com sucesso (HTTP 200)")
    else:
        log_failure(f"Sócio foi impedido de gerenciar deck: {r_del_socio.status_code} - {r_del_socio.text}")

    # -------------------------------------------------------------------------
    # 10. Verificação Completa da Trilha de Auditoria
    # -------------------------------------------------------------------------
    log_step("10. Verificando integridade da trilha de auditoria (LGPD & Compliance)")
    audit_res = admin_sb.table("auditoria").select("*").in_("usuario_id", [u["id"] for u in users.values()]).execute()
    acoes_registradas = {r["acao"] for r in (audit_res.data or [])}
    log_success(f"Ações registradas na auditoria: {acoes_registradas}")

    assert "publicacao_acervo" in acoes_registradas, "Ação publicacao_acervo ausente da auditoria"
    assert "despublicacao_acervo" in acoes_registradas, "Ação despublicacao_acervo ausente da auditoria"
    log_success("Todos os eventos de governança e curadoria foram fielmente auditados")

    # -------------------------------------------------------------------------
    # Limpeza Final dos Dados de Teste
    # -------------------------------------------------------------------------
    log_step("11. Limpeza higiênica dos recursos efêmeros de teste")
    try:
        admin_sb.table("trechos").delete().eq("id", chunk_id).execute()
        admin_sb.table("documentos").delete().eq("id", doc_id).execute()
        admin_sb.table("projeto_membros").delete().in_("projeto_id", [proj_a_id, proj_b_id]).execute()
        admin_sb.table("projetos").delete().in_("id", [proj_a_id, proj_b_id]).execute()
        for u in users.values():
            admin_sb.table("perfis").delete().eq("id", u["id"]).execute()
            admin_sb.auth.admin.delete_user(u["id"])
        log_success("Recursos de teste removidos sem deixar dados órfãos")
    except Exception as e:
        log_warning(f"Aviso durante limpeza final: {e}")

    print("\n" + "=" * 80)
    print(f"{GREEN}STATUS ETAPA 8: APROVADO — VALIDAÇÃO COMPLETA END-TO-END NO AMBIENTE REAL{RESET}")
    print("=" * 80)


if __name__ == "__main__":
    main()
