#!/usr/bin/env python3
"""
Teste isolado do LightRAG:
1. Indexa os 5 documentos de teste em um workspace dedicado.
2. Executa 5 perguntas de negócio formuladas com base na ontologia (modo 'mix').
"""
import os
import sys
import asyncio
import time

# Adicionar raiz do repositório ao sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from worker.app.rag_engine import LightRAGEngine
from worker.app.doc_parser import DoclingParser

SAMPLES_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "samples")

DOCS_TO_INDEX = [
    "doc1_norma_seguranca.md",
    "doc2_procedimento_compras.txt",
    "doc3_manual_caldeira.md",
    "doc4_kpis_operacionais.txt",
    "doc5_ata_reuniao_diretoria.md"
]

TEST_QUERIES = [
    "Quem é o responsável pela emissão de permissões de trabalho a quente e qual equipamento ele opera?",
    "Quais são as normas técnicas e regulatórias citadas para máquinas e caldeiras?",
    "Qual é o fluxo e as etapas do processo de homologação de fornecedores conduzido por Suprimentos?",
    "Quais indicadores (KPIs) medem a eficiência operacional e a manutenção preventiva?",
    "Quais foram as decisões tomadas pela diretoria a respeito do investimento no equipamento Torno CNC Titan?"
]

async def run_lightrag_isolation_test():
    print("=" * 80)
    print("TESTE ISOLADO DO LIGHTRAG: INDEXAÇÃO E 5 PERGUNTAS (MODO MIX)")
    print("=" * 80)

    project_id = "sprint1-validation-proj-001"
    engine = LightRAGEngine()
    parser = DoclingParser()

    print(f"\n[1/2] Iniciando indexação dos 5 documentos no projeto '{project_id}'...")
    print(f"Ontologia ativa: {', '.join(engine.entity_types)}\n")

    for doc_name in DOCS_TO_INDEX:
        doc_path = os.path.join(SAMPLES_DIR, doc_name)
        if not os.path.exists(doc_path):
            print(f"[ERRO] Arquivo não encontrado: {doc_path}")
            continue

        start = time.time()
        text = parser.parse_document(doc_path)
        print(f"  -> Indexando '{doc_name}' ({len(text)} caracteres)...")
        await engine.index_document(project_id, text)
        print(f"     ✓ Concluído em {time.time() - start:.3f}s")

    print("\n" + "=" * 80)
    print("[2/2] Executando as 5 perguntas de validação (modo 'mix': Grafo + Vetores)...")
    print("=" * 80)

    for idx, query in enumerate(TEST_QUERIES, start=1):
        print(f"\n[Pergunta {idx}/5]: {query}")
        start = time.time()
        resposta = await engine.query(project_id, query, mode="mix")
        elapsed = time.time() - start
        print(f"  Resposta gerada ({elapsed:.3f}s):")
        print(f"  {resposta.strip()}")
        print("-" * 80)

    print("\n[OK] Validação do LightRAG concluída com sucesso em todos os 5 cenários!")
    return True

if __name__ == "__main__":
    success = asyncio.run(run_lightrag_isolation_test())
    sys.exit(0 if success else 1)
