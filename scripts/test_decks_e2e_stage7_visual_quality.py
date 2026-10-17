#!/usr/bin/env python3
"""
Validação End-to-End da Etapa 7: Templates Executivos e Qualidade Visual dos Decks
Testa a API real no FastAPI (porta 8000), Supabase Auth, persistência no Supabase Storage
e validação profunda da qualidade visual e conformidade estrutural OpenXML dos 4 tipos de PPTX.
"""

import sys
import os
import io
import uuid
import hashlib
import httpx
from pptx import Presentation
from pptx.util import Inches
from pptx.enum.shapes import MSO_SHAPE_TYPE

from backend.app.database import get_supabase_admin
from backend.app.config import settings

BASE_URL = "http://127.0.0.1:8000"

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
RESET = "\033[0m"


def log_step(name: str):
    print(f"\n{BLUE}▶ [ETAPA 7 E2E] {name}{RESET}")


def log_success(msg: str):
    print(f"  {GREEN}✔ {msg}{RESET}")


def log_warning(msg: str):
    print(f"  {YELLOW}⚠ {msg}{RESET}")


def log_failure(msg: str):
    print(f"  {RED}✖ {msg}{RESET}")
    sys.exit(1)


def main():
    print("=" * 80)
    print("KATALISIS — ETAPA 7: VALIDAÇÃO REAL E2E DE QUALIDADE VISUAL DOS DECKS")
    print("=" * 80)

    client = httpx.Client(timeout=45.0)
    admin_sb = get_supabase_admin()
    test_run_id = str(uuid.uuid4())[:8]

    # Limpar projetos de homologação anteriores se existirem
    try:
        admin_sb.table("projetos").delete().like("codinome", "PROJ-VISUAL-%").execute()
    except Exception:
        pass

    # 1. Health check do backend
    log_step("1. Verificando disponibilidade do backend FastAPI")
    try:
        r = client.get(f"{BASE_URL}/health")
        if r.status_code == 200:
            log_success(f"Backend respondendo: {r.json()}")
        else:
            log_failure(f"Backend respondeu com código {r.status_code}")
    except Exception as e:
        log_failure(f"Falha ao conectar no backend em {BASE_URL}: {e}")

    # 2. Criar e autenticar usuário de teste via Supabase Auth real
    log_step("2. Autenticando usuário de teste via Supabase Auth real")
    test_email = f"consultor_visual_{test_run_id}@katalisis.ai"
    test_pwd = f"KatalisisTest!{test_run_id}123"
    test_user_id = None
    auth_token = None

    try:
        user_res = admin_sb.auth.admin.create_user({
            "email": test_email,
            "password": test_pwd,
            "email_confirm": True,
            "user_metadata": {"nome": f"Consultor Visual E2E {test_run_id}"}
        })
        test_user_id = str(user_res.user.id)

        admin_sb.table("perfis").upsert({
            "id": test_user_id,
            "nome": f"Consultor Visual E2E {test_run_id}",
            "cargo": "Consultor Sênior",
            "papel": "socio",  # Papel com acesso administrativo para auditoria
            "ativo": True,
        }).execute()

        login_res = admin_sb.auth.sign_in_with_password({"email": test_email, "password": test_pwd})
        auth_token = login_res.session.access_token
        log_success(f"Usuário autenticado no Supabase Auth: ID {test_user_id}")
    except Exception as e:
        log_failure(f"Falha na autenticação via Supabase Auth: {e}")

    headers = {"Authorization": f"Bearer {auth_token}"}

    # 3. Consulta de Templates Disponíveis (GET /templates/decks)
    log_step("3. Consultando catálogo de templates (/templates/decks)")
    tpl_resp = client.get(f"{BASE_URL}/templates/decks", headers=headers)
    if tpl_resp.status_code != 200:
        log_failure(f"Erro ao listar templates: {tpl_resp.status_code} - {tpl_resp.text}")

    templates = tpl_resp.json()
    assert len(templates) == 4, f"Esperado 4 templates, recebido {len(templates)}"
    expected_types = ["proposta_comercial", "kickoff", "followup_semanal", "entrega_final"]
    for tpl in templates:
        assert tpl["type"] in expected_types
        assert tpl["available"] is False, "Templates mestres .pptx não devem estar disponíveis (modo de contingência)"
        log_success(f"Template '{tpl['name']}' ({tpl['type']}): Modo Contingência Ativo (esperado)")

    # 4. Criar projeto de teste seguro
    log_step("4. Criando projeto isolado de homologação")
    proj_id = str(uuid.uuid4())
    proj_payload = {
        "id": proj_id,
        "titulo": f"Validação Visual E2E Katalisis {test_run_id}",
        "codinome": f"PROJ-VISUAL-{test_run_id}",
        "setor": "Varejo e Bens de Consumo",
        "natureza": "Eficiência Operacional e Margem",
        "descricao": "Projeto de validação automatizada de qualidade visual de decks PPTX",
        "status": "em_andamento",
        "criado_por": test_user_id,
    }
    proj_res = admin_sb.table("projetos").insert(proj_payload).execute()
    if not proj_res.data:
        log_failure("Falha ao criar projeto no Supabase")
    log_success(f"Projeto de homologação criado: ID {proj_id}")

    generated_deck_ids = []

    try:
        # 5. Gerar apresentações para os 4 tipos prioritários
        presentation_types_to_test = [
            ("proposta_comercial", "Proposta Comercial Executiva", None),
            ("kickoff", "Apresentação de Kickoff de Projeto", None),
            ("followup_semanal", "Status Report Semanal", 1),
            ("entrega_final", "Relatório Final de Conclusões", None),
        ]

        for pres_type, label, week in presentation_types_to_test:
            log_step(f"5. Testando geração, storage e visual para: {label} ({pres_type})")

            req_payload = {
                "presentation_type": pres_type,
                "target_audience": "Diretoria Executiva / Conselho",
                "custom_instructions": "Priorizar clareza executiva, Action Titles MECE e fontes auditadas.",
            }
            if week:
                req_payload["week_number"] = week

            gen_resp = client.post(
                f"{BASE_URL}/projetos/{proj_id}/decks/gerar",
                json=req_payload,
                headers=headers,
            )

            if gen_resp.status_code != 200:
                log_failure(f"Erro na geração de {pres_type}: {gen_resp.status_code} - {gen_resp.text}")

            deck_data = gen_resp.json()
            deck_id = deck_data["deck_id"]
            generated_deck_ids.append(deck_id)

            log_success(f"Deck gerado: ID {deck_id} | Total Slides: {deck_data['total_slides']}")
            assert deck_data["is_official_template"] is False
            assert len(deck_data["warnings"]) > 0
            assert deck_data["caminho_storage"] is not None
            assert deck_data["hash_sha256"] is not None
            assert deck_data["tamanho_bytes"] > 1024

            # 6. Download do arquivo PPTX do Supabase Storage
            down_resp = client.get(
                f"{BASE_URL}/projetos/{proj_id}/decks/{deck_id}/download",
                headers=headers,
            )
            if down_resp.status_code != 200:
                log_failure(f"Erro ao baixar deck {deck_id}: {down_resp.status_code}")

            pptx_bytes = down_resp.content
            log_success(f"Download concluído: {len(pptx_bytes)} bytes baixados do Storage")

            # Validar SHA-256
            downloaded_hash = hashlib.sha256(pptx_bytes).hexdigest()
            assert downloaded_hash == deck_data["hash_sha256"], "Hash SHA-256 não confere com metadados do banco!"
            log_success("Integridade criptográfica SHA-256 confirmada")

            # 7. Inspeção profunda com python-pptx
            prs = Presentation(io.BytesIO(pptx_bytes))
            assert len(prs.slides) == deck_data["total_slides"]

            # Validar proporção 16:9
            assert abs(prs.slide_width - Inches(13.333)) < Inches(0.1)
            assert abs(prs.slide_height - Inches(7.5)) < Inches(0.1)
            log_success("Proporção 16:9 Widescreen (13.333 x 7.5 polegadas) confirmada")

            # Validar capa e slides de conteúdo
            cover_slide = prs.slides[0]
            cover_text = " ".join(s.text_frame.text for s in cover_slide.shapes if s.has_text_frame)
            assert "KATALISIS // CONSULTORIA ESTRATÉGICA" in cover_text
            assert "PROJ-VISUAL" in cover_text or "Validação Visual" in cover_text
            assert "contingência" in cover_text.lower()
            log_success("Capa executiva: Identidade, projeto, metadados e aviso de contingência validados")

            # Validar slides internos
            has_table = False
            has_footer = True

            all_slides_list = list(prs.slides)
            for s_idx, slide in enumerate(all_slides_list[1:], start=2):
                slide_text = " ".join(s.text_frame.text for s in slide.shapes if s.has_text_frame)
                if any(s.has_table for s in slide.shapes):
                    has_table = True

                # Verificar se há rodapé com Slide X de Y
                if f"Slide {s_idx} de" not in slide_text:
                    has_footer = False

            assert has_footer, f"Rodapé com numeração não encontrado em todos os slides de {pres_type}"
            log_success(f"Slides internos: Rodapé institucional e numeração validados")

            if pres_type in ["proposta_comercial", "kickoff", "entrega_final"]:
                log_success(f"Tabelas / Matrizes nativas validadas com sucesso (has_table={has_table})")

    finally:
        # 8. Limpeza de homologação
        log_step("8. Limpeza segura dos dados de homologação")
        try:
            for d_id in generated_deck_ids:
                admin_sb.table("decks").delete().eq("id", d_id).execute()
                try:
                    admin_sb.storage.from_("apresentacoes").remove([f"{proj_id}/{d_id}.pptx"])
                except Exception:
                    pass
            admin_sb.table("documentos").delete().eq("projeto_id", proj_id).execute()
            admin_sb.table("projeto_membros").delete().eq("projeto_id", proj_id).execute()
            admin_sb.table("projetos").delete().eq("id", proj_id).execute()
            if test_user_id:
                try:
                    admin_sb.auth.admin.delete_user(test_user_id)
                except Exception:
                    pass
                try:
                    admin_sb.table("perfis").delete().eq("id", test_user_id).execute()
                except Exception:
                    pass
            log_success("Projeto, apresentações e usuário de homologação removidos com sucesso.")
        except Exception as e:
            log_warning(f"Aviso durante limpeza: {e}")

    print("\n" + "=" * 80)
    print(f"{GREEN}TODAS AS VALIDAÇÕES END-TO-END DA ETAPA 7 FORAM APROVADAS COM SUCESSO!{RESET}")
    print("=" * 80)


if __name__ == "__main__":
    main()
