#!/usr/bin/env python3
"""
Script de teste de aceitação: Validação da extração de documentos com Docling.
Executa a leitura dos 5 documentos do cliente e exibe métricas de extração.
"""
import os
import sys
import time

# Adicionar raiz do repositório ao sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from worker.app.doc_parser import DoclingParser

SAMPLES_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "samples")

DOCS_TO_TEST = [
    "doc1_norma_seguranca.md",
    "doc2_procedimento_compras.txt",
    "doc3_manual_caldeira.md",
    "doc4_kpis_operacionais.txt",
    "doc5_ata_reuniao_diretoria.md"
]

def run_docling_tests():
    print("=" * 70)
    print("TESTE DE ACEITAÇÃO: Extração de Documentos (Docling / Pipeline)")
    print("=" * 70)

    parser = DoclingParser()
    results = []

    for doc_name in DOCS_TO_TEST:
        doc_path = os.path.join(SAMPLES_DIR, doc_name)
        if not os.path.exists(doc_path):
            print(f"[ERRO] Documento não encontrado: {doc_path}")
            continue

        print(f"\n[Processando] Documento: {doc_name}...")
        start_time = time.time()
        try:
            extracted_text = parser.parse_document(doc_path)
            elapsed = time.time() - start_time
            char_count = len(extracted_text)
            first_preview = extracted_text.strip().split("\n")[0][:60]

            print(f"  ✓ Sucesso em {elapsed:.3f}s | Caracteres extraídos: {char_count}")
            print(f"  ✓ Prévia: \"{first_preview}...\"")

            results.append({
                "doc": doc_name,
                "status": "OK",
                "chars": char_count,
                "time": elapsed
            })
        except Exception as e:
            print(f"  ✗ Falha ao processar {doc_name}: {e}")
            results.append({
                "doc": doc_name,
                "status": f"FALHA: {e}",
                "chars": 0,
                "time": 0
            })

    print("\n" + "=" * 70)
    print("RESUMO DA VALIDAÇÃO DOS 5 DOCUMENTOS:")
    print("=" * 70)
    print(f"{'Documento':<35} | {'Status':<10} | {'Caracteres':<12} | {'Tempo (s)':<10}")
    print("-" * 70)
    for r in results:
        print(f"{r['doc']:<35} | {r['status']:<10} | {r['chars']:<12} | {r['time']:<10.3f}")

    total_sucesso = sum(1 for r in results if r["status"] == "OK")
    print(f"\nResultado Final: {total_sucesso}/{len(DOCS_TO_TEST)} documentos lidos com êxito.")
    return total_sucesso == len(DOCS_TO_TEST)

if __name__ == "__main__":
    success = run_docling_tests()
    sys.exit(0 if success else 1)
