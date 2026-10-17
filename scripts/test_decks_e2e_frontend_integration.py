#!/usr/bin/env python3
"""
KATALISIS — ETAPA 6: TESTE END-TO-END DE INTEGRAÇÃO DA INTERFACE E VALIDAÇÃO REAL
Valida todos os fluxos reais integrados: Next.js, FastAPI Backend, Supabase Auth e Supabase Storage.
"""

import os
import io
import hashlib
import uuid
import httpx
from pptx import Presentation
from dotenv import load_dotenv

from backend.app.database import get_supabase_admin
from backend.app.config import settings

load_dotenv()

BASE_URL_API = "http://127.0.0.1:8000"
BASE_URL_FRONTEND = "http://127.0.0.1:3000"

def log_test(step: str, passed: bool, detail: str = ""):
    status_str = "[PASSOU]" if passed else "[FALHOU]"
    print(f"{status_str} {step}")
    if detail:
        print(f"       -> {detail}")
    if not passed:
        raise AssertionError(f"Teste falhou em: {step} - {detail}")


def main():
    print("=" * 80)
    print("KATALISIS — ETAPA 6: VALIDAÇÃO END-TO-END REAL (INTERFACE + BACKEND + STORAGE)")
    print("=" * 80)

    admin_sb = get_supabase_admin()
    test_run_id = str(uuid.uuid4())[:8]
    print(f"\n[Fase 1] Inicializando ambiente sintético e isolado (ID: {test_run_id})...")

    # 1. Criar dois usuários reais no Supabase Auth: Consultor Autorizado e Consultor Externo (Não Autorizado)
    email_auth = f"consultor_auth_{test_run_id}@katalisis.ai"
    email_unauth = f"consultor_unauth_{test_run_id}@katalisis.ai"
    pwd = f"KatalisisTest!{test_run_id}123"

    user_auth_res = admin_sb.auth.admin.create_user({
        "email": email_auth,
        "password": pwd,
        "email_confirm": True,
        "user_metadata": {"nome": f"Consultor Autorizado {test_run_id}"}
    })
    user_auth_id = str(user_auth_res.user.id)

    user_unauth_res = admin_sb.auth.admin.create_user({
        "email": email_unauth,
        "password": pwd,
        "email_confirm": True,
        "user_metadata": {"nome": f"Consultor Externo {test_run_id}"}
    })
    user_unauth_id = str(user_unauth_res.user.id)

    # Inserir perfis
    admin_sb.table("perfis").upsert([
        {"id": user_auth_id, "nome": f"Consultor Autorizado {test_run_id}", "cargo": "Consultor Líder", "papel": "consultor", "ativo": True},
        {"id": user_unauth_id, "nome": f"Consultor Externo {test_run_id}", "cargo": "Consultor Pleno", "papel": "consultor", "ativo": True},
    ]).execute()

    # 2. Criar Projeto de Teste
    proj_id = str(uuid.uuid4())
    admin_sb.table("projetos").insert({
        "id": proj_id,
        "codinome": f"PROJ_E2E_{test_run_id}",
        "titulo": f"Projeto Teste Interface E2E {test_run_id}",
        "cliente": "Cliente Teste E2E",
        "setor": "Financeiro",
        "natureza": "Eficiência Operacional",
        "criado_por": user_auth_id
    }).execute()

    # Garantir membro formal
    admin_sb.table("projeto_membros").upsert({
        "projeto_id": proj_id,
        "usuario_id": user_auth_id,
        "papel": "lider",
        "funcao": "Consultor Líder"
    }).execute()

    # Obter JWT real fazendo login
    login_auth = admin_sb.auth.sign_in_with_password({"email": email_auth, "password": pwd})
    token_auth = login_auth.session.access_token

    login_unauth = admin_sb.auth.sign_in_with_password({"email": email_unauth, "password": pwd})
    token_unauth = login_unauth.session.access_token

    log_test("Criação de usuários sintéticos e autenticação JWT real", True, f"User Auth: {user_auth_id}")

    try:
        # Cenário 1: Usuário autorizado lista os decks de um projeto (inicialmente vazio)
        print("\n--- Cenário 1: Listagem de decks por usuário autorizado ---")
        with httpx.Client(base_url=BASE_URL_API) as client:
            res = client.get(f"/projetos/{proj_id}/decks", headers={"Authorization": f"Bearer {token_auth}"})
            log_test("Usuário autorizado lista decks com sucesso (HTTP 200)", res.status_code == 200, f"Status: {res.status_code} | Body: {res.text}")
            assert res.json() == []

        # Cenário 2: Usuário não autorizado não acessa a listagem
        print("\n--- Cenário 2: Bloqueio de usuário não autorizado na listagem ---")
        with httpx.Client(base_url=BASE_URL_API) as client:
            res_unauth = client.get(f"/projetos/{proj_id}/decks", headers={"Authorization": f"Bearer {token_unauth}"})
            log_test("Usuário não autorizado é bloqueado (HTTP 403)", res_unauth.status_code == 403, f"Detail: {res_unauth.json().get('detail')}")

        # Cenário 3: Gerar um deck pela interface/API e validar estrutura de retorno
        print("\n--- Cenário 3: Geração de deck executivo com metadados e persistência ---")
        with httpx.Client(base_url=BASE_URL_API, timeout=30.0) as client:
            gen_payload = {
                "presentation_type": "followup_semanal",
                "week_number": 1,
                "target_audience": "Diretoria Executiva / Conselho",
                "custom_instructions": "Enfatizar metas da primeira semana e redução de custos."
            }
            gen_res = client.post(
                f"/projetos/{proj_id}/decks/gerar",
                headers={"Authorization": f"Bearer {token_auth}", "Content-Type": "application/json"},
                json=gen_payload
            )
            log_test("Geração de deck executivo concluída (HTTP 200)", gen_res.status_code == 200)
            deck_data = gen_res.json()
            deck_id = deck_data["deck_id"]
            storage_path = deck_data["caminho_storage"]
            hash_sha256 = deck_data["hash_sha256"]
            total_slides = deck_data["total_slides"]

            log_test(
                "Metadados de nuvem e storyline executiva gerados",
                bool(storage_path and hash_sha256 and total_slides > 0),
                f"ID: {deck_id} | Path: {storage_path} | Slides: {total_slides} | SHA-256: {hash_sha256[:16]}..."
            )

        # Cenário 4: Baixar um deck e validar que o arquivo é um PPTX íntegro
        print("\n--- Cenário 4: Download autenticado com integridade estrutural e SHA-256 ---")
        with httpx.Client(base_url=BASE_URL_API) as client:
            dl_res = client.get(
                f"/projetos/{proj_id}/decks/{deck_id}/download",
                headers={"Authorization": f"Bearer {token_auth}"}
            )
            log_test("Download autenticado bem-sucedido (HTTP 200)", dl_res.status_code == 200)
            log_test("Header Content-Disposition com filename correto", "attachment; filename=" in dl_res.headers.get("Content-Disposition", ""))
            log_test("Header X-Deck-SHA256 coincide com o metadado", dl_res.headers.get("X-Deck-SHA256") == hash_sha256)

            downloaded_bytes = dl_res.content
            calc_hash = hashlib.sha256(downloaded_bytes).hexdigest()
            log_test("Checksum SHA-256 dos bytes baixados idêntico ao esperado", calc_hash == hash_sha256)

            # Validar que abre com python-pptx
            prs = Presentation(io.BytesIO(downloaded_bytes))
            log_test("Arquivo PPTX íntegro e validado pelo python-pptx", len(prs.slides) == total_slides, f"{len(prs.slides)} slides confirmados no arquivo")

        # Cenário 5: Navegar pelo histórico de versões (v1)
        print("\n--- Cenário 5: Consulta ao histórico e linhagem de versões ---")
        with httpx.Client(base_url=BASE_URL_API) as client:
            hist_res = client.get(
                f"/projetos/{proj_id}/decks/{deck_id}/historico",
                headers={"Authorization": f"Bearer {token_auth}"}
            )
            log_test("Histórico de versões recuperado (HTTP 200)", hist_res.status_code == 200)
            history = hist_res.json()
            log_test("Linhagem de versões estruturada", len(history) == 1 and history[0]["version_number"] == 1)

        # Cenário 6: Bloquear exclusão por usuário sem permissão
        print("\n--- Cenário 6: Bloqueio de exclusão por usuário não autorizado ---")
        with httpx.Client(base_url=BASE_URL_API) as client:
            del_unauth = client.delete(
                f"/projetos/{proj_id}/decks/{deck_id}",
                headers={"Authorization": f"Bearer {token_unauth}"}
            )
            log_test("Exclusão não autorizada bloqueada (HTTP 403)", del_unauth.status_code == 403)

        # Cenário 7: Confirmar que o frontend/cliente NÃO acessa o arquivo via URL pública direta
        print("\n--- Cenário 7: Verificação de privacidade do bucket Supabase Storage ---")
        # Tentar acesso anônimo direto à URL pública do storage
        supabase_url = os.getenv("NEXT_PUBLIC_SUPABASE_URL", "http://localhost:54321")
        public_url = f"{supabase_url}/storage/v1/object/public/apresentacoes/{storage_path}"
        with httpx.Client() as client:
            anon_res = client.get(public_url)
            log_test(
                "Bucket 'apresentacoes' rejeita acesso público anônimo direto",
                anon_res.status_code in (400, 403, 404),
                f"HTTP Code recebido: {anon_res.status_code} (acesso anônimo negado conforme esperado)"
            )

        # Cenário 8: Tratar erros HTTP e expiração de sessão sem quebrar
        print("\n--- Cenário 8: Tratamento de sessão expirada / não autenticada ---")
        with httpx.Client(base_url=BASE_URL_API) as client:
            exp_res = client.get(f"/projetos/{proj_id}/decks", headers={"Authorization": "Bearer token-invalido-expirado"})
            log_test("Token inválido rejeitado com HTTP 401", exp_res.status_code == 401)

        # Cenário 9: Excluir um deck autorizado e validar limpeza no storage e no banco
        print("\n--- Cenário 9: Exclusão autorizada e limpeza no Supabase Storage ---")
        with httpx.Client(base_url=BASE_URL_API) as client:
            del_res = client.delete(
                f"/projetos/{proj_id}/decks/{deck_id}",
                headers={"Authorization": f"Bearer {token_auth}"}
            )
            log_test("Exclusão de deck pelo líder autorizada (HTTP 200)", del_res.status_code == 200)

            # Confirmar que a listagem ficou vazia
            list_after = client.get(f"/projetos/{proj_id}/decks", headers={"Authorization": f"Bearer {token_auth}"}).json()
            log_test("Listagem de decks atualizada após exclusão (0 decks)", len(list_after) == 0)

            # Confirmar que o arquivo foi deletado do bucket
            remote_files = admin_sb.storage.from_("apresentacoes").list(path=proj_id)
            filenames = [f["name"] for f in remote_files] if remote_files else []
            log_test("Objeto removido do Supabase Storage remoto (sem órfãos)", f"{deck_id}.pptx" not in filenames)

        # Cenário 10: Rota do frontend Next.js ativa e compilando páginas
        print("\n--- Cenário 10: Validação de rotas no Next.js (port 3000) ---")
        with httpx.Client(base_url=BASE_URL_FRONTEND, timeout=10.0) as client:
            fe_res = client.get(f"/projects/{proj_id}")
            log_test("Página de detalhes e decks do projeto acessível no frontend (HTTP 200)", fe_res.status_code == 200)

            fe_decks_res = client.get(f"/projects/{proj_id}/decks")
            log_test("Rota direta /projects/[id]/decks acessível no frontend (HTTP 200)", fe_decks_res.status_code == 200)

    finally:
        # Limpeza hermética de dados sintéticos
        print("\n[Limpeza Hermética] Removendo fixtures sintéticos...")
        try:
            admin_sb.table("projeto_membros").delete().eq("projeto_id", proj_id).execute()
            admin_sb.table("projetos").delete().eq("id", proj_id).execute()
            admin_sb.table("perfis").delete().in_("id", [user_auth_id, user_unauth_id]).execute()
            admin_sb.auth.admin.delete_user(user_auth_id)
            admin_sb.auth.admin.delete_user(user_unauth_id)
            print("  ✓ Fixtures e usuários removidos com sucesso.")
        except Exception as e:
            print(f"  Aviso na limpeza: {e}")

    print("\n" + "=" * 80)
    print("ETAPA 6: TODOS OS 10 CENÁRIOS E2E VALIDADOS COM 100% DE SUCESSO!")
    print("=" * 80)

if __name__ == "__main__":
    main()
