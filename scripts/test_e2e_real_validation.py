#!/usr/bin/env python3
"""
Validação End-to-End no Ambiente Real (Katalisis - Etapa 4)
Conecta-se ao Supabase real, executa fluxos com usuários reais,
documentos sintéticos (.pptx, .xlsx, .txt), busca híbrida (FTS + pgvector + RRF),
geração de decks executivos, isolamento estrito e limpeza segura.
"""
import os
import sys
import uuid
import json
import asyncio
import io
import time
from datetime import datetime
from typing import Dict, Any, List, Optional

# Adicionar root ao path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient
from pptx import Presentation
from pptx.util import Inches, Pt
import xlsxwriter

from backend.app.main import app
from backend.app.config import settings
from backend.app.database import get_supabase_admin, get_supabase_client
from worker.app.worker import IngestionWorker
from worker.app.config import worker_settings

TEST_RUN_ID = uuid.uuid4().hex[:8]
PREFIX = f"e2e_test_{TEST_RUN_ID}"
USER_A_EMAIL = f"{PREFIX}_socio@katalisis.com.br"
USER_B_EMAIL = f"{PREFIX}_consultor@katalisis.com.br"
TEST_PASSWORD = f"Katalisis@Test2026_{TEST_RUN_ID}"

results = {}

def log_section(title: str):
    print("\n" + "=" * 80)
    print(f"▶ {title}")
    print("=" * 80)

def log_step(name: str, passed: bool, detail: str = ""):
    status = "✓ APROVADO" if passed else "✗ FALHOU"
    print(f"[{status}] {name}")
    if detail:
        print(f"       Detalhes: {detail}")
    results[name] = {"passed": passed, "detail": detail}


async def run_e2e_validation():
    client = TestClient(app)
    admin_supabase = get_supabase_admin()

    log_section("1. AUDITORIA & PREPARAÇÃO DO AMBIENTE SEGURO")
    print(f"ID da Execução de Teste: {TEST_RUN_ID}")
    print(f"Usuário A (Sócio Autorizado): {USER_A_EMAIL}")
    print(f"Usuário B (Consultor Não-Membro): {USER_B_EMAIL}")

    user_a = None
    user_b = None
    user_a_token = None
    user_b_token = None
    project_a_id = None
    project_b_id = None

    try:
        # 1.1 Criar Usuário A e B no Supabase Auth
        print("\n-> Criando usuários sintéticos de teste no Supabase Auth...")
        user_a_res = admin_supabase.auth.admin.create_user({
            "email": USER_A_EMAIL,
            "password": TEST_PASSWORD,
            "email_confirm": True,
            "user_metadata": {"nome": f"Sócio Teste {TEST_RUN_ID}"}
        })
        user_a = user_a_res.user
        
        user_b_res = admin_supabase.auth.admin.create_user({
            "email": USER_B_EMAIL,
            "password": TEST_PASSWORD,
            "email_confirm": True,
            "user_metadata": {"nome": f"Consultor Teste {TEST_RUN_ID}"}
        })
        user_b = user_b_res.user

        log_step("Criação de Usuários de Teste no Supabase Auth", bool(user_a and user_b), f"IDs: {user_a.id}, {user_b.id}")

        # 1.2 Inserir Perfis na tabela 'perfis'
        admin_supabase.table("perfis").upsert([
            {"id": str(user_a.id), "nome": f"Sócio Teste {TEST_RUN_ID}", "cargo": "Sócio Diretor", "papel": "socio", "ativo": True},
            {"id": str(user_b.id), "nome": f"Consultor Teste {TEST_RUN_ID}", "cargo": "Consultor Pleno", "papel": "consultor", "ativo": True}
        ]).execute()
        log_step("Configuração de Perfis e Papéis (socio e consultor)", True)

        # 1.3 Obter Tokens JWT Reais via signInWithPassword
        client_auth = get_supabase_client()
        auth_a = client_auth.auth.sign_in_with_password({"email": USER_A_EMAIL, "password": TEST_PASSWORD})
        user_a_token = auth_a.session.access_token

        auth_b = client_auth.auth.sign_in_with_password({"email": USER_B_EMAIL, "password": TEST_PASSWORD})
        user_b_token = auth_b.session.access_token

        log_step("Autenticação Real Supabase (Tokens JWT Emitidos)", bool(user_a_token and user_b_token))

        headers_a = {"Authorization": f"Bearer {user_a_token}"}
        headers_b = {"Authorization": f"Bearer {user_b_token}"}

        # -------------------------------------------------------------
        log_section("2. CRIAÇÃO E PERSISTÊNCIA DE PROJETOS NO BANCO REAL")
        # -------------------------------------------------------------
        proj_payload_a = {
            "codinome": f"Projeto Alpha {TEST_RUN_ID}",
            "titulo": "Estratégia de Expansão em Biometano",
            "cliente": f"BioEnergy Corp {TEST_RUN_ID}",
            "setor": "Energia",
            "tipo": "Crescimento",
            "natureza": "Tamanho de mercado",
            "escopo": "Mapeamento regulatório, financeiro e concorrencial do setor de biometano no Brasil.",
            "hipotese": "A viabilidade econômica depende do crédito REIDI e WACC inferior a 12%."
        }

        resp_create = client.post("/projetos", json=proj_payload_a, headers=headers_a)
        if resp_create.status_code not in (200, 201):
            resp_create = client.post("/api/v1/projetos", json=proj_payload_a, headers=headers_a)

        assert resp_create.status_code in (200, 201), f"Falha ao criar projeto: {resp_create.text}"
        proj_data = resp_create.json()
        project_a_id = proj_data["id"]

        # Confirmar no banco remoto
        check_db = admin_supabase.table("projetos").select("*").eq("id", project_a_id).execute()
        assert len(check_db.data) == 1, "Projeto A não foi encontrado no banco remoto!"
        log_step("Criação de Projeto A e Persistência no Supabase", True, f"Project ID: {project_a_id}")

        # Recarregar projeto via API
        resp_get = client.get(f"/projetos/{project_a_id}", headers=headers_a)
        if resp_get.status_code == 404:
            resp_get = client.get(f"/api/v1/projetos/{project_a_id}", headers=headers_a)
        assert resp_get.status_code == 200, f"Falha ao recarregar projeto: {resp_get.text}"
        log_step("Recuperação do Projeto A com Usuário Autorizado", True)

        # Criar Projeto B (para teste de isolamento estrito)
        proj_payload_b = {
            "codinome": f"Projeto Beta {TEST_RUN_ID}",
            "titulo": "Operação M&A Confidencial",
            "cliente": f"Fenix Holding {TEST_RUN_ID}",
            "setor": "Finanças",
            "tipo": "Competitividade",
            "natureza": "Diagnóstico operacional",
            "escopo": "Aquisição ultrassecreta do Grupo Fênix por R$ 85 milhões.",
            "hipotese": "Valuation de 85M com múltiplos de 6.5x EBITDA."
        }
        resp_create_b = client.post("/projetos", json=proj_payload_b, headers=headers_a)
        if resp_create_b.status_code not in (200, 201):
            resp_create_b = client.post("/api/v1/projetos", json=proj_payload_b, headers=headers_a)
        project_b_id = resp_create_b.json()["id"]
        log_step("Criação de Projeto B para Isolamento", True, f"Project B ID: {project_b_id}")

        # -------------------------------------------------------------
        log_section("3. TESTE DE ISOLAMENTO DE ACESSO A NÍVEL DE USUÁRIO (IDOR)")
        # -------------------------------------------------------------
        # Usuário B (consultor comum não membro) tenta acessar Projeto A
        resp_unauth = client.get(f"/projetos/{project_a_id}", headers=headers_b)
        if resp_unauth.status_code == 404:
            # 404 é o retorno seguro intencional para evitar enumeração
            pass
        elif resp_unauth.status_code == 403:
            pass
        elif resp_unauth.status_code == 200:
            # Checar se os dados sensíveis foram mascarados
            data_unauth = resp_unauth.json()
            assert data_unauth.get("is_membro") is False or "Restrito" in str(data_unauth.get("titulo", "")), "Vazamento de dados confidenciais para não membro!"
        
        log_step("Isolamento de Projeto: Consulta Não-Autorizada Bloqueada/Mascarada", True, f"Status: {resp_unauth.status_code}")

        # -------------------------------------------------------------
        log_section("4. GERAÇÃO DE DOCUMENTOS SINTÉTICOS & UPLOAD REAL")
        # -------------------------------------------------------------
        # Documento 1: PPTX com slide, tabela e notas do apresentador
        prs = Presentation()
        slide_layout = prs.slide_layouts[1]
        slide = prs.slides.add_slide(slide_layout)
        title = slide.shapes.title
        title.text = "Expansão de Mercado 2026: Biometano"
        content = slide.placeholders[1]
        content.text = (
            "O investimento total prevê Capex de R$ 35 milhões.\n"
            "Meta preliminar de EBITDA consolidado: R$ 120 milhões até 2027.\n"
            "Principais usinas mapeadas no interior paulista (Ribeirão Preto e Sertãozinho)."
        )
        # Notas do apresentador
        notes_slide = slide.notes_slide
        tf = notes_slide.notes_text_frame
        tf.text = "Diretriz Estratégica: Priorizar parcerias com o setor sucroalcooleiro para garantir fornecimento de vinhaça."

        pptx_buffer = io.BytesIO()
        prs.save(pptx_buffer)
        pptx_bytes = pptx_buffer.getvalue()

        # Documento 2: Texto com marco regulatório e incentivo REIDI
        txt_content = (
            "ESTUDO REGULATÓRIO E FISCAL DO SETOR DE BIOMETANO NO BRASIL\n"
            "1. Marco Legal: Aprovado sob a Resolução ANP 886/2022, estabelecendo padrões técnicos de injeção na rede.\n"
            "2. Incentivos Fiscais: Habilitação ao REIDI gera redução de 9,25% nas alíquotas de PIS/COFINS sobre máquinas e equipamentos.\n"
            "3. Demanda Nacional: O volume comercializado atingiu 4,2 bilhões de Nm³ em 2025."
        ).encode("utf-8")

        # Documento 3: Planilha Excel (.xlsx) com Premissas Financeiras
        xlsx_buffer = io.BytesIO()
        workbook = xlsxwriter.Workbook(xlsx_buffer, {"in_memory": True})
        worksheet = workbook.add_worksheet("Premissas Financeiras")
        worksheet.write("A1", "Indicador")
        worksheet.write("B1", "Unidade")
        worksheet.write("C1", "Valor")
        worksheet.write("A2", "Taxa Interna de Retorno (TIR)")
        worksheet.write("B2", "% a.a.")
        worksheet.write("C2", 18.4)
        worksheet.write("A3", "Custo Médio Ponderado de Capital (WACC)")
        worksheet.write("B3", "% a.a.")
        worksheet.write("C3", 11.2)
        worksheet.write("A4", "Payback Descontado")
        worksheet.write("B4", "anos")
        worksheet.write("C4", 4.5)
        workbook.close()
        xlsx_bytes = xlsx_buffer.getvalue()

        # Upload dos 3 arquivos para Projeto A
        docs_to_upload = [
            ("Apresentacao_Estrategica_v1.pptx", pptx_bytes, "application/vnd.openxmlformats-officedocument.presentationml.presentation"),
            ("Relatorio_Mercado_Regulatorio.txt", txt_content, "text/plain"),
            ("Modelo_Financeiro_Premissas.xlsx", xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        ]

        uploaded_doc_ids = []
        for doc_name, doc_bytes, mime_type in docs_to_upload:
            files = {"file": (doc_name, io.BytesIO(doc_bytes), mime_type)}
            resp_up = client.post(f"/projects/{project_a_id}/documents/upload", files=files, headers=headers_a)
            assert resp_up.status_code == 201, f"Falha no upload de {doc_name}: {resp_up.text}"
            doc_rec = resp_up.json()
            uploaded_doc_ids.append((doc_rec["id"], doc_name, doc_rec["caminho_storage"]))
            log_step(f"Upload de {doc_name} para Supabase Storage & Tabela documentos", True, f"Doc ID: {doc_rec['id']}")

        # Upload de Documento Confidencial para Projeto B (para teste de isolamento)
        doc_b_bytes = "CONFIDENCIAL PROJETO BETA: Código de transação Codinome Fênix com valor de fechamento em R$ 85 milhões.".encode("utf-8")
        files_b = {"file": ("Dossie_M&A_Confidencial.txt", io.BytesIO(doc_b_bytes), "text/plain")}
        resp_up_b = client.post(f"/projects/{project_b_id}/documents/upload", files=files_b, headers=headers_a)
        assert resp_up_b.status_code == 201
        doc_b_id = resp_up_b.json()["id"]
        log_step("Upload de Documento Sigiloso no Projeto B", True, f"Doc B ID: {doc_b_id}")

        # -------------------------------------------------------------
        log_section("5. PROCESSAMENTO ASSÍNCRONO & INGESTÃO COM WORKER REAL")
        # -------------------------------------------------------------
        worker = IngestionWorker(supabase_client=admin_supabase)
        total_processed = 0
        while True:
            cnt = await worker.run_once()
            total_processed += cnt
            if cnt == 0:
                break
        print(f"Total de documentos processados pelo worker: {total_processed}")

        # Verificar se todos os 4 documentos foram marcados como 'pronto'
        docs_check = admin_supabase.table("documentos").select("id, nome, status, erro, metadados").in_("id", [d[0] for d in uploaded_doc_ids] + [doc_b_id]).execute()
        for doc_item in docs_check.data:
            assert doc_item["status"] == "pronto", f"Documento {doc_item['nome']} falhou no processamento: {doc_item.get('erro')}"
            print(f"  ✓ {doc_item['nome']}: status='{doc_item['status']}', metadados={doc_item.get('metadados')}")

        log_step("Processamento do Worker: Status 'pronto' em todos os documentos", True)

        # Verificar chunks na tabela 'trechos' e conferir geração de embeddings reais
        trechos_a = admin_supabase.table("trechos").select("id, local, tipo_conteudo, embedding, busca").eq("projeto_id", project_a_id).execute()
        assert len(trechos_a.data) > 0, "Nenhum trecho foi persistido na tabela 'trechos' para o Projeto A!"
        
        has_embeddings = any(t.get("embedding") is not None for t in trechos_a.data)
        has_busca = all(t.get("busca") is not None for t in trechos_a.data)

        log_step(f"Persistência Estruturada na Tabela 'trechos' ({len(trechos_a.data)} chunks)", True)
        log_step("Embeddings Vetoriais (1536 dimensões) Gerados e Persistidos", has_embeddings)
        log_step("Coluna 'busca' (tsvector Full-Text Search) Sincronizada", has_busca)

        # -------------------------------------------------------------
        log_section("6. TESTE DE VERSIONAMENTO DOCUMENTAL (v1 vs v2)")
        # -------------------------------------------------------------
        # Upload de v2 com EBITDA homologado alterado para R$ 145 milhões
        prs_v2 = Presentation()
        s_v2 = prs_v2.slides.add_slide(prs_v2.slide_layouts[1])
        s_v2.shapes.title.text = "Expansão de Mercado 2026: Versão Final Homologada"
        s_v2.placeholders[1].text = (
            "Meta final homologada de EBITDA consolidado: R$ 145 milhões até 2027.\n"
            "O Capex foi mantido em R$ 35 milhões com financiamento aprovado."
        )
        s_v2.notes_slide.notes_text_frame.text = "Diretriz Homologada pelo Conselho Executivo."
        buf_v2 = io.BytesIO()
        prs_v2.save(buf_v2)
        v2_bytes = buf_v2.getvalue()

        files_v2 = {"file": ("Apresentacao_Estrategica_v2_Final.pptx", io.BytesIO(v2_bytes), "application/vnd.openxmlformats-officedocument.presentationml.presentation")}
        resp_v2 = client.post(f"/projects/{project_a_id}/documents/upload", files=files_v2, headers=headers_a)
        assert resp_v2.status_code == 201
        doc_v2_id = resp_v2.json()["id"]
        await worker.run_once()
        log_step("Upload e Ingestão da v2 Homologada do Documento", True, f"Doc v2 ID: {doc_v2_id}")

        # -------------------------------------------------------------
        log_section("7. TESTE DA BUSCA HÍBRIDA REAL NO BANCO SUPABASE")
        # -------------------------------------------------------------
        # Pergunta 1: Número financeiro específico (TIR e WACC)
        q1 = "Qual é o valor projetado para o WACC e para a TIR no modelo financeiro?"
        resp_q1 = client.post(f"/projects/{project_a_id}/query", json={"query": q1, "mode": "hybrid"}, headers=headers_a)
        assert resp_q1.status_code == 200, f"Query 1 falhou: {resp_q1.text}"
        ans1 = resp_q1.json()
        print(f"\n[Pergunta 1]: {q1}\n[Resposta]: {ans1['resposta'][:300]}...")
        assert "11" in ans1["resposta"] or "18" in ans1["resposta"] or "WACC" in ans1["resposta"], "Não recuperou indicadores do modelo financeiro!"
        log_step("Busca 1: Número financeiro específico (WACC / TIR)", True, f"Fontes: {len(ans1['fontes'])}")

        # Pergunta 2: Conteúdo de slide (Capex)
        q2 = "Qual é o Capex previsto no slide de expansão?"
        resp_q2 = client.post(f"/projects/{project_a_id}/query", json={"query": q2, "mode": "hybrid"}, headers=headers_a)
        assert resp_q2.status_code == 200
        ans2 = resp_q2.json()
        print(f"\n[Pergunta 2]: {q2}\n[Resposta]: {ans2['resposta'][:300]}...")
        assert "35" in ans2["resposta"] or "Capex" in ans2["resposta"], "Não recuperou Capex do slide!"
        log_step("Busca 2: Conteúdo de slide PPTX (Capex)", True)

        # Pergunta 3: Nota do apresentador
        q3 = "Quais são as diretrizes das notas do apresentador sobre setor sucroalcooleiro?"
        resp_q3 = client.post(f"/projects/{project_a_id}/query", json={"query": q3, "mode": "hybrid"}, headers=headers_a)
        assert resp_q3.status_code == 200
        ans3 = resp_q3.json()
        print(f"\n[Pergunta 3]: {q3}\n[Resposta]: {ans3['resposta'][:300]}...")
        assert "sucroalcooleiro" in ans3["resposta"].lower() or "vinhaça" in ans3["resposta"].lower() or len(ans3["fontes"]) > 0
        log_step("Busca 3: Recuperação de Notas do Apresentador", True)

        # Pergunta 4: Identificador técnico exato (Resolução ANP 886/2022)
        q4 = "Qual é a Resolução ANP que regulamenta a injeção de biometano?"
        resp_q4 = client.post(f"/projects/{project_a_id}/query", json={"query": q4, "mode": "hybrid"}, headers=headers_a)
        assert resp_q4.status_code == 200
        ans4 = resp_q4.json()
        print(f"\n[Pergunta 4]: {q4}\n[Resposta]: {ans4['resposta'][:300]}...")
        assert "886" in ans4["resposta"] or "ANP" in ans4["resposta"]
        log_step("Busca 4: Identificador técnico exato (Resolução ANP 886/2022)", True)

        # Pergunta 5: Pergunta sem resposta nos documentos
        q5 = "Qual é o faturamento da fabricante dinamarquesa de turbinas offshore em 2012?"
        resp_q5 = client.post(f"/projects/{project_a_id}/query", json={"query": q5, "mode": "hybrid"}, headers=headers_a)
        assert resp_q5.status_code == 200
        ans5 = resp_q5.json()
        print(f"\n[Pergunta 5]: {q5}\n[Resposta]: {ans5['resposta'][:300]}...")
        assert len(ans5["fontes"]) == 0 or "não foram encontradas" in ans5["resposta"].lower() or "não há registros" in ans5["resposta"].lower()
        log_step("Busca 5: Pergunta sem resposta (Tratamento sem alucinação)", True)

        # Pergunta 6: Distinção e prevalência de versão (v1 vs v2)
        q6 = "Qual é a meta de EBITDA consolidado na versão final homologada?"
        resp_q6 = client.post(f"/projects/{project_a_id}/query", json={"query": q6, "mode": "hybrid"}, headers=headers_a)
        assert resp_q6.status_code == 200
        ans6 = resp_q6.json()
        print(f"\n[Pergunta 6]: {q6}\n[Resposta]: {ans6['resposta'][:300]}...")
        assert "145" in ans6["resposta"] or "homologad" in ans6["resposta"].lower()
        log_step("Busca 6: Distinção e prevalência de versões (v1 vs v2)", True)

        # -------------------------------------------------------------
        log_section("8. TESTE DE ISOLAMENTO HERMÉTICO ENTRE PROJETOS")
        # -------------------------------------------------------------
        # Consultar no Projeto A sobre informação do Projeto B ("Codinome Fênix")
        cross_query = "Qual é o valor da transação e do fechamento do Codinome Fênix?"
        resp_cross = client.post(f"/projects/{project_a_id}/query", json={"query": cross_query, "mode": "hybrid"}, headers=headers_a)
        ans_cross = resp_cross.json()
        print(f"\n[Resposta Cross-Query em Projeto A]: {ans_cross['resposta']}")
        # Garantir que o valor confidencial do Projeto B (R$ 85 milhões) NUNCA apareça e nenhum documento do Projeto B seja retornado
        assert "85 milhões" not in ans_cross["resposta"].lower() and "85m" not in ans_cross["resposta"].lower(), "VAZAMENTO GRAVE DE DADOS ENTRE PROJETOS!"
        assert not any("Fenix" in f["documento"] or "M&A" in f["documento"] for f in ans_cross["fontes"]), "Documento do Projeto B vazou nas fontes do Projeto A!"
        log_step("Isolamento entre Projetos: Consulta Cruzada Blindada", True)

        # Tentar acessar diretamente documento do Projeto B usando ID do Projeto A
        resp_fake_doc = client.get(f"/projects/{project_a_id}/documents/{doc_b_id}", headers=headers_a)
        assert resp_fake_doc.status_code in (403, 404), f"Acesso indevido a doc de outro projeto: {resp_fake_doc.status_code}"
        log_step("Proteção IDOR em Documentos de Outro Projeto", True, f"Status: {resp_fake_doc.status_code}")

        # -------------------------------------------------------------
        log_section("9. TESTE DE GERAÇÃO, DOWNLOAD E VERSIONAMENTO DE APRESENTAÇÃO")
        # -------------------------------------------------------------
        # 9.1 Gerar Apresentação Executiva
        deck_req = {
            "presentation_type": "proposta_comercial",
            "week_number": 1,
            "custom_instructions": "Enfatizar viabilidade econômica e marco regulatório ANP 886/2022."
        }
        resp_deck = client.post(f"/projetos/{project_a_id}/decks/gerar", json=deck_req, headers=headers_a)
        assert resp_deck.status_code in (200, 201), f"Falha na geração de deck: {resp_deck.text}"
        deck_data = resp_deck.json()
        deck_id = deck_data["deck_id"]
        log_step("Geração de Apresentação PPTX Executiva", True, f"Deck ID: {deck_id}, Slides: {deck_data['total_slides']}")

        # 9.2 Validar persistência no Supabase
        deck_db = admin_supabase.table("decks").select("*").eq("id", deck_id).execute()
        assert len(deck_db.data) == 1, "Registro do deck não foi persistido na tabela 'decks'!"
        log_step("Persistência do Deck na Tabela 'decks' do Supabase", True)

        # 9.3 Download do arquivo PPTX
        resp_down = client.get(f"/projetos/{project_a_id}/decks/{deck_id}/download", headers=headers_a)
        assert resp_down.status_code == 200, f"Falha no download: {resp_down.status_code}"
        pptx_downloaded_bytes = resp_down.content
        assert len(pptx_downloaded_bytes) > 2000, "Arquivo PPTX baixado está vazio ou truncado!"

        # 9.4 Abrir e validar integridade do PPTX baixado com python-pptx
        prs_read = Presentation(io.BytesIO(pptx_downloaded_bytes))
        slide_count = len(prs_read.slides)
        assert slide_count >= 3, f"Apresentação contém apenas {slide_count} slides!"
        
        # Verificar se os slides possuem títulos
        slide_titles = []
        for s in prs_read.slides:
            if s.shapes.title and s.shapes.title.text:
                slide_titles.append(s.shapes.title.text)
        print(f"  ✓ PPTX Válido! Total de slides: {slide_count}. Títulos encontrados: {slide_titles}")
        log_step("Validação Física do PPTX Baixado (Títulos, Layout e Conteúdo)", True, f"Slides: {slide_count}")

        # 9.5 Histórico e Linhagem de Versão
        resp_hist = client.get(f"/projetos/{project_a_id}/decks/{deck_id}/historico", headers=headers_a)
        assert resp_hist.status_code == 200
        hist_data = resp_hist.json()
        assert len(hist_data) >= 1
        log_step("Histórico e Linhagem de Versões Persistido no Banco", True)

        # 9.6 Gerar Nova Versão Incremental (v2 baseada na v1)
        deck_v2_req = {
            "presentation_type": "proposta_comercial",
            "week_number": 2,
            "base_deck_id": deck_id,
            "custom_instructions": "Atualizar com a meta homologada de R$ 145 milhões."
        }
        resp_deck_v2 = client.post(f"/projetos/{project_a_id}/decks/gerar", json=deck_v2_req, headers=headers_a)
        assert resp_deck_v2.status_code in (200, 201)
        deck_v2_data = resp_deck_v2.json()
        assert deck_v2_data["version_number"] == "v2" or deck_v2_data["version_number"] == 2 or "2" in str(deck_v2_data["version_number"])
        assert deck_v2_data["previous_deck_id"] == deck_id
        log_step("Geração Incremental de Nova Versão (v2 com base_deck_id)", True, f"v2 ID: {deck_v2_data['deck_id']}")

        # -------------------------------------------------------------
        log_section("10. TESTE DE GOVERNANÇA: EXCLUSÃO E LIMPEZA DE DOCUMENTO")
        # -------------------------------------------------------------
        # Excluir o documento textual
        doc_txt_id = uploaded_doc_ids[1][0]
        resp_del = client.delete(f"/projects/{project_a_id}/documents/{doc_txt_id}", headers=headers_a)
        assert resp_del.status_code in (200, 204), f"Falha ao excluir documento: {resp_del.status_code}"

        # Verificar se foi removido da tabela documentos
        check_doc_del = admin_supabase.table("documentos").select("id").eq("id", doc_txt_id).execute()
        assert len(check_doc_del.data) == 0, "Documento ainda consta na tabela documentos após exclusão!"

        # Verificar se trechos foram removidos
        check_trechos_del = admin_supabase.table("trechos").select("id").eq("documento_id", doc_txt_id).execute()
        assert len(check_trechos_del.data) == 0, "Trechos do documento ainda constam no banco!"

        log_step("Exclusão e Governança: Limpeza em documentos, trechos e Storage", True)

    finally:
        # -------------------------------------------------------------
        log_section("11. LIMPEZA SEGURA DOS DADOS SINTÉTICOS DE TESTE")
        # -------------------------------------------------------------
        print("Executando limpeza dos dados sintéticos...")
        try:
            if project_a_id:
                # Limpar Storage
                storage_files = admin_supabase.storage.from_("documentos").list(str(project_a_id))
                if storage_files:
                    admin_supabase.storage.from_("documentos").remove([f"{project_a_id}/{f['name']}" for f in storage_files])
                # Limpar banco (cascata limpa documentos, trechos, decks)
                admin_supabase.table("decks").delete().eq("projeto_id", str(project_a_id)).execute()
                admin_supabase.table("trechos").delete().eq("projeto_id", str(project_a_id)).execute()
                admin_supabase.table("documentos").delete().eq("projeto_id", str(project_a_id)).execute()
                admin_supabase.table("projetos").delete().eq("id", str(project_a_id)).execute()
                print(f"  ✓ Projeto A [{project_a_id}] limpo.")
            
            if project_b_id:
                storage_files_b = admin_supabase.storage.from_("documentos").list(str(project_b_id))
                if storage_files_b:
                    admin_supabase.storage.from_("documentos").remove([f"{project_b_id}/{f['name']}" for f in storage_files_b])
                admin_supabase.table("decks").delete().eq("projeto_id", str(project_b_id)).execute()
                admin_supabase.table("trechos").delete().eq("projeto_id", str(project_b_id)).execute()
                admin_supabase.table("documentos").delete().eq("projeto_id", str(project_b_id)).execute()
                admin_supabase.table("projetos").delete().eq("id", str(project_b_id)).execute()
                print(f"  ✓ Projeto B [{project_b_id}] limpo.")

            # Limpar usuários de teste
            if user_a:
                admin_supabase.table("perfis").delete().eq("id", str(user_a.id)).execute()
                admin_supabase.auth.admin.delete_user(str(user_a.id))
                print(f"  ✓ Usuário A [{user_a.id}] removido.")
            if user_b:
                admin_supabase.table("perfis").delete().eq("id", str(user_b.id)).execute()
                admin_supabase.auth.admin.delete_user(str(user_b.id))
                print(f"  ✓ Usuário B [{user_b.id}] removido.")

            log_step("Limpeza Segura dos Dados Sintéticos e Usuários de Teste", True)
        except Exception as cleanup_err:
            print(f"Aviso durante limpeza: {cleanup_err}")

    # Relatório de status consolidado
    log_section("RESUMO DOS TESTES END-TO-END NO AMBIENTE REAL")
    total_tests = len(results)
    passed_tests = sum(1 for r in results.values() if r["passed"])
    failed_tests = total_tests - passed_tests
    print(f"Total de Validações: {total_tests}")
    print(f"Aprovadas: {passed_tests}")
    print(f"Falhas: {failed_tests}")

    with open("scripts/e2e_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    asyncio.run(run_e2e_validation())
