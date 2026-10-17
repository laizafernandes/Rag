"""
Script de Inspeção Estritamente Read-Only para Auditoria da Etapa 10
Consulta catálogo PostgreSQL e Supabase sem alterar nenhum dado.
"""
import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()

db_url = os.environ.get("POSTGRES_DATABASE_URL")
if not db_url:
    print("ERRO: POSTGRES_DATABASE_URL não configurada.")
    exit(1)

conn = psycopg2.connect(db_url)
cur = conn.cursor()

print("=" * 80)
print("1. TABELAS PÚBLICAS E STATUS DE RLS (relrowsecurity)")
print("=" * 80)
cur.execute("""
    SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity
    FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relkind = 'r'
    ORDER BY c.relname;
""")
tables = cur.fetchall()
for t, rls, force in tables:
    print(f"Tabela: {t:<30} | RLS Ativo: {str(rls):<5} | Force RLS: {str(force)}")

print("\n" + "=" * 80)
print("2. POLÍTICAS DE RLS (pg_policies)")
print("=" * 80)
cur.execute("""
    SELECT tablename, policyname, permissive, roles, cmd, qual, with_check
    FROM pg_policies
    WHERE schemaname = 'public'
    ORDER BY tablename, policyname;
""")
policies = cur.fetchall()
for tab, pol, perm, roles, cmd, qual, with_check in policies:
    print(f"[{tab}] {pol} ({cmd}) Roles: {roles} Permissive: {perm}")
    if qual:
        print(f"   USING: {qual[:120]}...")
    if with_check:
        print(f"   WITH CHECK: {with_check[:120]}...")

print("\n" + "=" * 80)
print("3. TRIGGERS DE SEGURANÇA E IMUTABILIDADE")
print("=" * 80)
cur.execute("""
    SELECT event_object_table, trigger_name, event_manipulation, action_statement, action_timing
    FROM information_schema.triggers
    WHERE trigger_schema = 'public'
    ORDER BY event_object_table, trigger_name;
""")
triggers = cur.fetchall()
for tbl, trg, ev, act, tim in triggers:
    print(f"Tabela: {tbl:<25} | Trigger: {trg:<30} | Evento: {tim} {ev}")

print("\n" + "=" * 80)
print("4. CONTAGEM DE LINHAS POR TABELA")
print("=" * 80)
for t, _, _ in tables:
    cur.execute(f'SELECT count(*) FROM public."{t}";')
    cnt = cur.fetchone()[0]
    print(f"Tabela: {t:<30} | Registros: {cnt}")

print("\n" + "=" * 80)
print("5. FUNÇÕES RPC DE BUSCA E SEGURANÇA")
print("=" * 80)
cur.execute("""
    SELECT routine_name, routine_type, security_type
    FROM information_schema.routines
    WHERE routine_schema = 'public' AND routine_name LIKE 'match_%'
    ORDER BY routine_name;
""")
rpcs = cur.fetchall()
for r, t, s in rpcs:
    print(f"RPC: {r:<35} | Tipo: {t:<10} | Security: {s}")

cur.close()
conn.close()
print("\n[OK] Inspeção read-only do banco concluída com sucesso.")
