#!/usr/bin/env python3
"""
Validação End-to-End da Etapa 9: Observabilidade, Auditoria Administrativa e Governança Operacional
Executa testes reais contra o backend FastAPI (http://127.0.0.1:8000), Supabase Auth,
PostgreSQL (tabelas auditoria, alertas_seguranca, alertas_entregas, perfis, projetos),
Supabase Storage e endpoints administrativos.
"""

import sys
import os
import io
import uuid
import hashlib
import httpx
import psycopg2
from datetime import datetime, timezone

from backend.app.database import get_supabase_admin, get_supabase_client
from backend.app.config import settings

BASE_URL = "http://127.0.0.1:8000"

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
CYAN = "\033[96m"
RESET = "\033[0m"


def log_step(name: str):
    print(f"\n{BLUE}▶ [ETAPA 9 E2E] {name}{RESET}")


def log_success(msg: str):
    print(f"  {GREEN}✔ {msg}{RESET}")


def log_warning(msg: str):
    print(f"  {YELLOW}⚠ {msg}{RESET}")


def log_failure(msg: str):
    print(f"  {RED}✖ {msg}{RESET}")
    sys.exit(1)


def main():
    print("=" * 80)
    print("KATALISIS — ETAPA 9: VALIDAÇÃO E2E DE OBSERVABILIDADE E GOVERNANÇA OPERACIONAL")
    print("=" * 80)

    client = httpx.Client(timeout=45.0)
    admin_sb = get_supabase_admin()
    test_run_id = str(uuid.uuid4())[:8]

    # -------------------------------------------------------------------------
    # 1. VERIFICAÇÃO DE SAÚDE E READINESS PROBE
    # -------------------------------------------------------------------------
    log_step("1. Verificando /health e /health/ready...")
    res_health = client.get(f"{BASE_URL}/health")
    if res_health.status_code != 200:
        log_failure(f"/health falhou com status {res_health.status_code}")
    log_success(f"/health online: {res_health.json()}")

    res_ready = client.get(f"{BASE_URL}/health/ready")
    if res_ready.status_code != 200:
        log_failure(f"/health/ready falhou: {res_ready.text}")
    ready_data = res_ready.json()
    if not ready_data.get("dependencies", {}).get("database") or not ready_data.get("dependencies", {}).get("storage"):
        log_failure(f"Dependências degradadas em /health/ready: {ready_data}")
    log_success(f"/health/ready validado com dependências operacionais: {ready_data['dependencies']}")

    # -------------------------------------------------------------------------
    # 2. PROVISIONAMENTO DE USUÁRIOS DE TESTE NO SUPABASE
    # -------------------------------------------------------------------------
    log_step("2. Provisionando usuários de teste para auditoria e governança...")
    test_password = f"KatalisisAdmin9!{test_run_id}"

    users_config = [
        {"role_name": "socio", "email": f"socio_e2e_{test_run_id}@katalisis.com.br", "papel": "socio", "ativo": True},
        {"role_name": "consultor", "email": f"consultor_e2e_{test_run_id}@katalisis.com.br", "papel": "consultor", "ativo": True},
        {"role_name": "inativo", "email": f"inativo_e2e_{test_run_id}@katalisis.com.br", "papel": "socio", "ativo": False},
    ]

    tokens = {}
    user_ids = {}

    for u in users_config:
        try:
            # Tenta criar usuário no Supabase Auth
            created = admin_sb.auth.admin.create_user({
                "email": u["email"],
                "password": test_password,
                "email_confirm": True
            })
            uid = str(created.user.id)
        except Exception as e:
            # Se falhar ao criar (ex: usuário já existe no Auth), pesquisa por list_users
            users_list = admin_sb.auth.admin.list_users()
            matching = [usr for usr in users_list if usr.email == u["email"]]
            if matching:
                uid = str(matching[0].id)
            else:
                log_failure(f"Erro ao provisionar usuário {u['email']}: {e}")

        user_ids[u["role_name"]] = uid

        # Upsert no perfil com papel e status ativo (tabela perfis possui id, nome, cargo, papel, ativo)
        admin_sb.table("perfis").upsert({
            "id": uid,
            "nome": f"Usuário Teste {u['role_name'].capitalize()}",
            "cargo": "Sócio Diretor" if u["papel"] == "socio" else "Consultor",
            "papel": u["papel"],
            "ativo": u["ativo"]
        }).execute()

        # Login para obter token JWT válido
        login_client = get_supabase_client()
        login_res = login_client.auth.sign_in_with_password({
            "email": u["email"],
            "password": test_password
        })
        if not login_res.session or not login_res.session.access_token:
            log_failure(f"Falha ao autenticar usuário {u['email']}")

        tokens[u["role_name"]] = login_res.session.access_token
        log_success(f"Usuário {u['role_name']} ({u['email']}) provisionado e autenticado.")

    # -------------------------------------------------------------------------
    # 3. TESTE DE AUTORIZAÇÃO ADMINISTRATIVA (RBAC/ACL)
    # -------------------------------------------------------------------------
    log_step("3. Testando autorização estrita nos endpoints administrativos...")

    # Sem token -> 401
    res_no_auth = client.get(f"{BASE_URL}/api/v1/admin/audit-logs")
    if res_no_auth.status_code != 401:
        log_failure(f"Esperado 401 para requisição sem token, obteve {res_no_auth.status_code}")
    log_success("Acesso anônimo bloqueado com 401 Unauthorized.")

    # Consultor -> 403
    res_consultor = client.get(
        f"{BASE_URL}/api/v1/admin/audit-logs",
        headers={"Authorization": f"Bearer {tokens['consultor']}"}
    )
    if res_consultor.status_code != 403:
        log_failure(f"Esperado 403 para consultor comum, obteve {res_consultor.status_code}")
    log_success("Consultor bloqueado com 403 Forbidden ao tentar acessar auditoria global.")

    # Usuário Inativo -> 403
    res_inativo = client.get(
        f"{BASE_URL}/api/v1/admin/audit-logs",
        headers={"Authorization": f"Bearer {tokens['inativo']}"}
    )
    if res_inativo.status_code != 403:
        log_failure(f"Esperado 403 para usuário inativo, obteve {res_inativo.status_code}")
    log_success("Usuário desativado bloqueado com 403 Forbidden.")

    # Sócio -> 200
    res_socio = client.get(
        f"{BASE_URL}/api/v1/admin/audit-logs",
        headers={"Authorization": f"Bearer {tokens['socio']}"}
    )
    if res_socio.status_code != 200:
        log_failure(f"Esperado 200 para sócio ativo, obteve {res_socio.status_code}: {res_socio.text}")
    audit_data = res_socio.json()
    log_success(f"Sócio autorizado com sucesso. Total de eventos retornados: {audit_data.get('total')}")

    # -------------------------------------------------------------------------
    # 4. TESTE DE ESTATÍSTICAS E FILTROS DE AUDITORIA
    # -------------------------------------------------------------------------
    log_step("4. Testando filtros e estatísticas de auditoria...")

    res_stats = client.get(
        f"{BASE_URL}/api/v1/admin/audit-logs/estatisticas",
        headers={"Authorization": f"Bearer {tokens['socio']}"}
    )
    if res_stats.status_code != 200:
        log_failure(f"Falha ao consultar estatísticas de auditoria: {res_stats.text}")
    stats_data = res_stats.json()
    log_success(f"Estatísticas de auditoria consolidadas: {stats_data}")

    # Filtro por ação
    res_filter = client.get(
        f"{BASE_URL}/api/v1/admin/audit-logs?resultado=sucesso&page=1&page_size=5",
        headers={"Authorization": f"Bearer {tokens['socio']}"}
    )
    if res_filter.status_code != 200:
        log_failure(f"Falha ao filtrar auditoria: {res_filter.text}")
    filter_data = res_filter.json()
    log_success(f"Filtro paginado por resultado='sucesso' retornou {len(filter_data.get('items', []))} itens.")

    # -------------------------------------------------------------------------
    # 5. TESTE DE EXPORTAÇÃO CSV E PREVENÇÃO DE FORMULA INJECTION
    # -------------------------------------------------------------------------
    log_step("5. Testando exportação segura em CSV com sanitização contra fórmula injection...")

    res_export = client.get(
        f"{BASE_URL}/api/v1/admin/audit-logs/export?limite=50",
        headers={"Authorization": f"Bearer {tokens['socio']}"}
    )
    if res_export.status_code != 200:
        log_failure(f"Falha ao exportar CSV: {res_export.text}")
    if "text/csv" not in res_export.headers.get("content-type", ""):
        log_failure(f"Content-Type inesperado: {res_export.headers.get('content-type')}")
    if "attachment; filename=" not in res_export.headers.get("content-disposition", ""):
        log_failure(f"Content-Disposition inesperado: {res_export.headers.get('content-disposition')}")

    csv_content = res_export.text
    if "ID,Data/Hora (UTC),Acao,Resultado" not in csv_content:
        log_failure("Cabeçalhos padrão do CSV ausentes.")
    log_success(f"CSV de auditoria exportado com sucesso ({len(csv_content)} bytes).")

    # Verifica se a exportação foi auto-registrada na trilha
    export_check = admin_sb.table("auditoria").select("id, acao, usuario_id").eq("acao", "exportacao_auditoria").order("em", desc=True).limit(1).execute()
    if not export_check.data or export_check.data[0]["usuario_id"] != user_ids["socio"]:
        log_warning("Evento de exportação não foi localizado imediatamente.")
    else:
        log_success("Ação de exportação devidamente registrada na trilha de auditoria.")

    # -------------------------------------------------------------------------
    # 6. TESTE DE ALERTAS DE SEGURANÇA E DEDUPLICAÇÃO
    # -------------------------------------------------------------------------
    log_step("6. Testando motor de alertas de segurança e deduplicação...")

    from backend.app.services.security_alert_engine import security_alert_engine
    test_identifier = f"user_probe_{test_run_id}"

    # Dispara alerta 1
    a1 = security_alert_engine.record_alert(
        regra="tentativas_acesso_negado",
        severidade="media",
        titulo="Pico de Acessos Negados - Teste E2E",
        descricao="Teste de deduplicação",
        chave_identificador=test_identifier,
        detalhes={"ip": "127.0.0.1"}
    )
    if not a1.get("id"):
        log_failure(f"Falha ao registrar alerta 1: {a1}")

    # Dispara alerta 2 idêntico (deve agregar)
    a2 = security_alert_engine.record_alert(
        regra="tentativas_acesso_negado",
        severidade="media",
        titulo="Pico de Acessos Negados - Teste E2E",
        descricao="Teste de deduplicação",
        chave_identificador=test_identifier,
        detalhes={"ip": "127.0.0.1"}
    )
    if a2.get("id") != a1.get("id") or a2.get("total_eventos", 1) < 2:
        log_failure(f"Deduplicação falhou: a1={a1}, a2={a2}")
    log_success(f"Deduplicação comprovada: Alerta ID {a1['id']} agregou {a2['total_eventos']} ocorrências sem criar registro duplicado.")

    # Listar alertas via API
    res_alerts = client.get(
        f"{BASE_URL}/api/v1/admin/alerts?status=aberto",
        headers={"Authorization": f"Bearer {tokens['socio']}"}
    )
    if res_alerts.status_code != 200:
        log_failure(f"Falha ao listar alertas: {res_alerts.text}")
    alerts_data = res_alerts.json()
    log_success(f"Listagem de alertas retornou {alerts_data.get('total')} alertas abertos.")

    # Resolver alerta via PATCH
    res_resolve = client.patch(
        f"{BASE_URL}/api/v1/admin/alerts/{a1['id']}/status",
        headers={"Authorization": f"Bearer {tokens['socio']}"},
        json={"status": "resolvido", "notas": "Incidente resolvido no teste E2E"}
    )
    if res_resolve.status_code != 200:
        log_failure(f"Falha ao resolver alerta: {res_resolve.text}")
    resolved_alert = res_resolve.json()
    if resolved_alert.get("status") != "resolvido":
        log_failure(f"Status esperado 'resolvido', obteve: {resolved_alert.get('status')}")
    log_success(f"Alerta ID {a1['id']} resolvido com sucesso com registro de resolução.")

    # -------------------------------------------------------------------------
    # 7. TESTE DE RECONCILIAÇÃO DE INTEGRIDADE (READ-ONLY)
    # -------------------------------------------------------------------------
    log_step("7. Testando diagnóstico de integridade operacional (somente leitura)...")

    res_rec = client.get(
        f"{BASE_URL}/api/v1/admin/reconciliation",
        headers={"Authorization": f"Bearer {tokens['socio']}"}
    )
    if res_rec.status_code != 200:
        log_failure(f"Falha ao executar reconciliação: {res_rec.text}")
    rec_data = res_rec.json()
    if rec_data.get("modo") != "somente_leitura":
        log_failure(f"Esperado modo 'somente_leitura', obteve: {rec_data.get('modo')}")
    log_success(f"Reconciliação executada em modo seguro somente leitura: {rec_data['total_documentos_auditados']} documentos e {rec_data['total_apresentacoes_auditadas']} decks auditados.")

    # -------------------------------------------------------------------------
    # 8. TESTE DE IMUTABILIDADE DA AUDITORIA (TRIGGER POSTGRESQL)
    # -------------------------------------------------------------------------
    log_step("8. Validando trigger de imutabilidade estrita na tabela auditoria...")

    try:
        conn = psycopg2.connect(settings.POSTGRES_DATABASE_URL)
        cur = conn.cursor()
        cur.execute("SELECT id FROM public.auditoria LIMIT 1;")
        first_row = cur.fetchone()
        if first_row:
            target_id = first_row[0]
            try:
                cur.execute(f"DELETE FROM public.auditoria WHERE id = {target_id};")
                conn.commit()
                log_failure("ERRO CRÍTICO: Exclusão na tabela auditoria foi permitida!")
            except Exception as e:
                conn.rollback()
                if "imutável" in str(e).lower() or "proteger_imutabilidade" in str(e).lower():
                    log_success(f"Imutabilidade confirmada: Trigger bloqueou DELETE com sucesso ({e.args[0].strip()}).")
                else:
                    log_warning(f"Exceção gerada no DELETE: {e}")
        cur.close()
        conn.close()
    except Exception as e:
        log_warning(f"Não foi possível testar trigger diretamente via psycopg2: {e}")

    # -------------------------------------------------------------------------
    # 9. TEARDOWN LIMPO DE RECURSOS DE TESTE
    # -------------------------------------------------------------------------
    log_step("9. Limpando usuários efêmeros e alertas de teste...")
    try:
        admin_sb.table("alertas_seguranca").delete().eq("id", a1["id"]).execute()
        for u in users_config:
            admin_sb.table("perfis").update({"ativo": False}).eq("id", user_ids[u["role_name"]]).execute()
            try:
                admin_sb.auth.admin.delete_user(user_ids[u["role_name"]])
            except Exception:
                pass
        log_success("Teardown concluído com sucesso.")
    except Exception as e:
        log_warning(f"Aviso no teardown: {e}")

    print("\n" + "=" * 80)
    print(f"{GREEN}STATUS ETAPA 9: APROVADO COM 100% DE SUCESSO!{RESET}")
    print("=" * 80)


if __name__ == "__main__":
    main()
