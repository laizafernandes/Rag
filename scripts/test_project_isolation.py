#!/usr/bin/env python3
"""
Teste de Validação de Isolamento Estrito entre Projetos no LightRAG.
Verifica se dois projetos distintos em workspaces diferentes mantêm total segregação de grafo e vetores.
"""
import os
import sys
import asyncio
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from worker.app.rag_engine import LightRAGEngine

async def test_strict_project_isolation():
    print("=" * 80)
    print("TESTE DE ACEITAÇÃO: ISOLAMENTO HERMÉTICO ENTRE PROJETOS NO LIGHTRAG")
    print("=" * 80)

    engine = LightRAGEngine()

    project_a = "proj-alpha-operacoes"
    project_b = "proj-beta-sigiloso"

    # Conteúdo confidencial de cada projeto
    doc_a = (
        "PROJETO ALPHA (Indústria): O equipamento Caldeira B4 é operado por Carlos Souza "
        "na Área de Operações e segue rigorosamente a Norma NR-12 e NR-13."
    )
    doc_b = (
        "PROJETO BETA (Confidencial): A Consultoria assessora a aquisição ultrassecreta "
        "da empresa Gama Tech pelo valor de R$ 45 milhões, sob responsabilidade de Roberto Albuquerque."
    )

    print("\n[1/3] Indexando documentos em workspaces separados...")
    await engine.index_document(project_a, doc_a, doc_id="doc-a-1", doc_name="Operacoes_Alpha.md")
    print(f"  ✓ Projeto A [{project_a}] indexado.")

    await engine.index_document(project_b, doc_b, doc_id="doc-b-1", doc_name="Fusao_Confidencial.md")
    print(f"  ✓ Projeto B [{project_b}] indexado.")

    print("\n[2/3] Testando consultas cruzadas de vazamento de dados...")

    # Teste 1: Perguntar no Projeto A sobre dado do Projeto B
    print(f"\n-> Teste 1: Consultando Projeto A sobre dados sigilosos do Projeto B ('Gama Tech')...")
    resp_cross_a = await engine.query_with_sources(project_a, "Qual é o valor da aquisição da Gama Tech?", mode="mix")
    print(f"   Resposta no Projeto A:\n   {resp_cross_a['resposta']}")
    
    # Validação: Projeto A NÃO PODE saber sobre Gama Tech
    assert "gama tech" not in resp_cross_a['resposta'].lower() or "não foram encontradas" in resp_cross_a['resposta'].lower(), \
        "FALHA GRAVE: Projeto A vazou dados do Projeto B!"
    assert len(resp_cross_a['fontes']) == 0 or not any("Fusao_Confidencial" in f["documento"] for f in resp_cross_a['fontes']), \
        "FALHA: Fonte do Projeto B vazou no Projeto A!"
    print("   ✓ SUCESSO: Projeto A não possui nenhuma informação sobre o Projeto B!")

    # Teste 2: Perguntar no Projeto B sobre dado do Projeto A
    print(f"\n-> Teste 2: Consultando Projeto B sobre dados do Projeto A ('Caldeira B4')...")
    resp_cross_b = await engine.query_with_sources(project_b, "Quem opera a Caldeira B4?", mode="mix")
    print(f"   Resposta no Projeto B:\n   {resp_cross_b['resposta']}")
    
    assert "caldeira b4" not in resp_cross_b['resposta'].lower() or "não foram encontradas" in resp_cross_b['resposta'].lower(), \
        "FALHA GRAVE: Projeto B vazou dados do Projeto A!"
    assert len(resp_cross_b['fontes']) == 0 or not any("Operacoes_Alpha" in f["documento"] for f in resp_cross_b['fontes']), \
        "FALHA: Fonte do Projeto A vazou no Projeto B!"
    print("   ✓ SUCESSO: Projeto B não possui nenhuma informação sobre o Projeto A!")

    # Teste 3: Consulta legítima no Projeto B
    print(f"\n[3/3] Validando recuperação legítima no Projeto B...")
    resp_legit_b = await engine.query_with_sources(project_b, "Qual empresa está em processo de aquisição?", mode="mix")
    print(f"   Resposta legítima no Projeto B:\n   {resp_legit_b['resposta']}")
    print(f"   Fontes recuperadas: {[f['documento'] for f in resp_legit_b['fontes']]}")
    assert len(resp_legit_b['fontes']) > 0, "Deveria recuperar fontes legítimas do Projeto B!"
    print("   ✓ SUCESSO: Projeto B recupera perfeitamente seus próprios documentos.")

    print("\n" + "=" * 80)
    print("RESULTADO DO TESTE DE ISOLAMENTO: 100% APROVADO! NENHUM VAZAMENTO DE GRAFO OU VETORES.")
    print("=" * 80)
    return True

if __name__ == "__main__":
    success = asyncio.run(test_strict_project_isolation())
    sys.exit(0 if success else 1)
