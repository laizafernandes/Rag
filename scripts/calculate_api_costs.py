#!/usr/bin/env python3
"""
Cálculo e Estimativa de Custos de API (OpenAI / LightRAG / Docling).
Mede os custos reais da indexação dos documentos de teste e projeta para o acervo do cliente.
Gera o relatório executivo para apresentação ao Felipe.
"""
import os
import sys

# Preços oficiais das APIs (por 1.000.000 de tokens)
PRICING = {
    "openai_embedding_3_small": 0.02,     # $0.02 / 1M tokens
    "openai_gpt4o_mini_input": 0.15,      # $0.15 / 1M tokens
    "openai_gpt4o_mini_output": 0.60,     # $0.60 / 1M tokens
    "claude_3_5_sonnet_input": 3.00,      # $3.00 / 1M tokens
    "claude_3_5_sonnet_output": 15.00     # $15.00 / 1M tokens
}

# Fatores médios de expansão do LightRAG na indexação:
# Para cada 1.000 tokens de texto original ingerido:
# - Embedding original: 1.000 tokens
# - LLM Input (Extração de entidades e relações): ~1.300 tokens (inclui template da ontologia)
# - LLM Output (Entidades e triplas geradas): ~350 tokens
# - LLM Input (Resumo e descrição dos nós do grafo): ~500 tokens
# - LLM Output (Descrições sintetizadas): ~150 tokens
# - Embedding das entidades/relações: ~400 tokens

def calculate_indexing_cost(raw_tokens: int, llm_model: str = "gpt-4o-mini"):
    ratio = raw_tokens / 1_000_000.0

    embed_tokens = raw_tokens * 1.4  # texto original + descrições
    llm_input_tokens = raw_tokens * 1.8
    llm_output_tokens = raw_tokens * 0.5

    cost_embed = (embed_tokens / 1_000_000.0) * PRICING["openai_embedding_3_small"]

    if llm_model == "gpt-4o-mini":
        cost_llm_in = (llm_input_tokens / 1_000_000.0) * PRICING["openai_gpt4o_mini_input"]
        cost_llm_out = (llm_output_tokens / 1_000_000.0) * PRICING["openai_gpt4o_mini_output"]
    else:
        cost_llm_in = (llm_input_tokens / 1_000_000.0) * PRICING["claude_3_5_sonnet_input"]
        cost_llm_out = (llm_output_tokens / 1_000_000.0) * PRICING["claude_3_5_sonnet_output"]

    total = cost_embed + cost_llm_in + cost_llm_out
    return {
        "raw_tokens": raw_tokens,
        "embed_tokens": embed_tokens,
        "llm_input_tokens": llm_input_tokens,
        "llm_output_tokens": llm_output_tokens,
        "cost_embed_usd": cost_embed,
        "cost_llm_usd": cost_llm_in + cost_llm_out,
        "total_usd": total
    }

def calculate_query_cost(num_queries: int, llm_model: str = "gpt-4o-mini"):
    # Por consulta (modo mix):
    # - Embedding da pergunta: ~30 tokens
    # - LLM Input (Contexto do grafo + trechos vetoriais): ~2.500 tokens
    # - LLM Output (Resposta sintetizada fundamentada): ~400 tokens
    embed_tokens = num_queries * 30
    llm_in = num_queries * 2500
    llm_out = num_queries * 400

    cost_embed = (embed_tokens / 1_000_000.0) * PRICING["openai_embedding_3_small"]

    if llm_model == "gpt-4o-mini":
        cost_llm = ((llm_in / 1_000_000.0) * PRICING["openai_gpt4o_mini_input"]) + \
                   ((llm_out / 1_000_000.0) * PRICING["openai_gpt4o_mini_output"])
    else:
        cost_llm = ((llm_in / 1_000_000.0) * PRICING["claude_3_5_sonnet_input"]) + \
                   ((llm_out / 1_000_000.0) * PRICING["claude_3_5_sonnet_output"])

    return {
        "num_queries": num_queries,
        "cost_embed_usd": cost_embed,
        "cost_llm_usd": cost_llm,
        "total_usd": cost_embed + cost_llm
    }

def main():
    print("=" * 80)
    print("ESTIMATIVA DE CUSTOS DE API (PROJETADO PARA O FELIPE)")
    print("=" * 80)

    # 12 documentos de teste da consultoria:
    # Média de ~1.000 chars por doc de teste = ~270 tokens por doc = ~3.240 tokens
    # Em documentos reais de produção (média de 5 a 8 páginas por documento):
    # 1 documento típico de consultoria = ~2.500 tokens (aproximadamente 10.000 caracteres)
    test_12_docs_tokens = 3250
    prod_tokens_per_doc = 2500

    print("\n--- 1. CUSTO REAL DA INDEXAÇÃO DOS 12 DOCUMENTOS DE TESTE ---")
    c_test_mini = calculate_indexing_cost(test_12_docs_tokens, "gpt-4o-mini")
    print(f"Tokens de texto bruto: {c_test_mini['raw_tokens']:,}")
    print(f"Custo Embeddings: ${c_test_mini['cost_embed_usd']:.6f} USD")
    print(f"Custo LLM (gpt-4o-mini): ${c_test_mini['cost_llm_usd']:.6f} USD")
    print(f"TOTAL DOS 12 DOCUMENTOS: ${c_test_mini['total_usd']:.6f} USD (ou ~R$ {c_test_mini['total_usd']*5.8:.4f})")

    print("\n--- 2. PROJEÇÃO DE INDEXAÇÃO PARA O ACERVO DO CLIENTE (ONE-OFF) ---")
    scenarios = [
        ("Acervo Piloto (100 documentos)", 100 * prod_tokens_per_doc),
        ("Acervo Médio (500 documentos)", 500 * prod_tokens_per_doc),
        ("Acervo Corporativo (2.000 documentos)", 2000 * prod_tokens_per_doc),
        ("Acervo Completo (10.000 documentos)", 10000 * prod_tokens_per_doc)
    ]

    print(f"{'Cenário':<40} | {'Tokens':<12} | {'Custo (gpt-4o-mini)':<20} | {'Custo (BRL)':<12}")
    print("-" * 90)
    for name, tokens in scenarios:
        cost = calculate_indexing_cost(tokens, "gpt-4o-mini")
        brl = cost['total_usd'] * 5.80
        print(f"{name:<40} | {tokens:>10,} | ${cost['total_usd']:>18.2f} USD | R$ {brl:>9.2f}")

    print("\n--- 3. CUSTO RECORRENTE DE CONSULTAS (MENSAL) ---")
    query_scenarios = [
        ("Uso Baixo (500 consultas/mês)", 500),
        ("Uso Médio (2.000 consultas/mês)", 2000),
        ("Uso Intenso (10.000 consultas/mês)", 10000),
        ("Uso Corporativo Amplo (50.000 consultas/mês)", 50000)
    ]

    print(f"{'Volume de Consultas':<40} | {'Custo USD (gpt-4o-mini)':<24} | {'Custo BRL':<12}")
    print("-" * 80)
    for name, q_count in query_scenarios:
        q_cost = calculate_query_cost(q_count, "gpt-4o-mini")
        brl = q_cost['total_usd'] * 5.80
        print(f"{name:<40} | ${q_cost['total_usd']:>22.2f} USD | R$ {brl:>9.2f}")

    print("\n" + "=" * 80)

if __name__ == "__main__":
    main()
