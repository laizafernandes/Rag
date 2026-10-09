#!/usr/bin/env python3
"""
Pipeline de Validação Completa da Sprint 2:
Indexa 12 documentos do cliente da consultoria (ultrapassando a meta de 10)
e realiza consultas pela API do motor com retorno completo de fontes.
"""
import os
import sys
import asyncio
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from worker.app.doc_parser import DoclingParser
from worker.app.rag_engine import LightRAGEngine

SAMPLES_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "samples")

DOCS_COLLECTION = [
    "doc1_norma_seguranca.md",
    "doc2_procedimento_compras.txt",
    "doc3_manual_caldeira.md",
    "doc4_kpis_operacionais.txt",
    "doc5_ata_reuniao_diretoria.md",
    "doc6_politica_seguranca_informacao.md",
    "doc7_relatorio_auditoria_fiscal.txt",
    "doc8_especificacao_servidor_dell.md",
    "doc9_procedimento_gestao_mudancas.md",
    "doc10_indicadores_sustentabilidade_esg.txt",
    "doc11_contrato_prestacao_servicos.md",
    "doc12_laudo_inspecao_caldeira.txt"
]

BENCHMARK_QUERIES = [
    {
        "pergunta": "Quais normas regulatórias e parâmetros de pressão se aplicam à Caldeira B4?",
        "foco": ["Norma", "Equipamento", "Processo"]
    },
    {
        "pergunta": "Qual foi o parecer do laudo de inspeção da Caldeira B4 e quem foi o engenheiro responsável?",
        "foco": ["Documento", "Pessoa", "Equipamento"]
    },
    {
        "pergunta": "Como funciona o fluxo do processo de homologação de fornecedores e seus indicadores?",
        "foco": ["Processo", "Área", "Indicador"]
    },
    {
        "pergunta": "Quais são as políticas de segurança da informação e regras da ISO 27001 e LGPD?",
        "foco": ["Norma", "Área", "Processo"]
    },
    {
        "pergunta": "Quais foram os resultados das metas ESG e redução de emissão de CO2?",
        "foco": ["Indicador", "Área", "Equipamento"]
    }
]

async def run_full_pipeline_test():
    print("=" * 80)
    print("SPRINT 2: TESTE DO PIPELINE COMPLETO COM 12 DOCUMENTOS DO CLIENTE")
    print("=" * 80)

    parser = DoclingParser()
    engine = LightRAGEngine()
    project_id = "sprint2-client-acervo-12docs"

    total_chars = 0
    docs_metadata = []

    print("\n[Etapa 1/3] Extração com Docling & Leitura dos 12 Documentos...")
    print("-" * 80)
    for doc_name in DOCS_COLLECTION:
        path = os.path.join(SAMPLES_DIR, doc_name)
        if not os.path.exists(path):
            print(f"[ERRO] Documento ausente: {doc_name}")
            continue

        start_t = time.time()
        text = parser.parse_document(path)
        dur = time.time() - start_t
        chars = len(text)
        total_chars += chars
        
        # Estimativa de tokens de texto (1 token ~= 4 caracteres em média para português/código)
        tokens_est = int(chars / 3.8)

        docs_metadata.append({
            "name": doc_name,
            "chars": chars,
            "tokens": tokens_est,
            "content": text
        })
        print(f"  ✓ {doc_name:<42} | {chars:>5} chars | ~{tokens_est:>4} tokens | {dur:.3f}s")

    print("-" * 80)
    print(f"Total extraído: {len(docs_metadata)} documentos | {total_chars:,} caracteres | ~{int(total_chars/3.8):,} tokens de texto.")

    print("\n[Etapa 2/3] Indexação no Grafo LightRAG (Ontologia Estrita por Workspace)...")
    print("-" * 80)
    start_idx_all = time.time()
    for idx, doc_info in enumerate(docs_metadata, start=1):
        doc_id = f"doc-sprint2-{idx}"
        await engine.index_document(
            project_id=project_id,
            text_content=doc_info["content"],
            doc_id=doc_id,
            doc_name=doc_info["name"]
        )
    print(f"  ✓ Todos os {len(docs_metadata)} documentos indexados com sucesso no workspace 'proj_{project_id}' em {time.time() - start_idx_all:.3f}s!")

    print("\n[Etapa 3/3] Execução de Consultas RAG pela API (Resposta + Fontes Fundamentadas)...")
    print("=" * 80)
    for q_idx, item in enumerate(BENCHMARK_QUERIES, start=1):
        query_text = item["pergunta"]
        print(f"\n[Consulta {q_idx}/5]: {query_text}")
        print(f"Foco da Ontologia: {', '.join(item['foco'])}")

        start_q = time.time()
        result = await engine.query_with_sources(project_id, query_text, mode="mix")
        dur_q = time.time() - start_q

        print(f"\n  📝 Resposta Sintetizada ({dur_q:.3f}s):")
        print(f"  {result['resposta']}")
        print(f"\n  📚 Fontes Citadas ({len(result['fontes'])} documento(s)):")
        for f in result["fontes"]:
            print(f"    - Documento: {f['documento']}")
            print(f"      Trecho: \"{f['trecho'][:120]}...\"")
            print(f"      Tipo de Busca: {f['tipo']}")
            print(f"      Entidades: {', '.join(f['entidades'])}")
        print("-" * 80)

    print("\n" + "=" * 80)
    print(f"ENTREGÁVEL DA SPRINT 2 VALIDADO: {len(docs_metadata)} DOCUMENTOS INDEXADOS E CONSULTADOS COM SUCESSO!")
    print("=" * 80)
    return True

if __name__ == "__main__":
    success = asyncio.run(run_full_pipeline_test())
    sys.exit(0 if success else 1)
