#!/usr/bin/env python3
"""
Script de Homologação: Execução do Golden Dataset contra o Ambiente Real (Supabase + OpenAI).
NÃO EXECUTAR LOCALMENTE SEM AS CREDENCIAIS DE STAGING CONFIGURADAS NO AMBIENTE.

Uso:
  export OPENAI_API_KEY="sk-..."
  export SUPABASE_URL="https://xxx.supabase.co"
  export SUPABASE_SERVICE_ROLE_KEY="eyJh..."
  python scripts/eval_golden_real.py
"""

import os
import sys
import json
import time
import httpx
from typing import List, Dict, Any

from backend.app.config import settings
from backend.app.evaluation.models import GoldenCase, CaseEvaluationResult, GoldenDatasetReport
from backend.app.services.hybrid_search import HybridSearchService
from backend.app.services.synthesizer import ExecutiveSynthesizer


def check_staging_credentials():
    """Valida se as credenciais reais do ambiente foram fornecidas."""
    api_key = os.getenv("OPENAI_API_KEY", settings.OPENAI_API_KEY)
    supabase_url = os.getenv("SUPABASE_URL", settings.SUPABASE_URL)
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", settings.SUPABASE_SERVICE_ROLE_KEY)

    if not api_key or "placeholder" in api_key or not api_key.startswith("sk-"):
        print("❌ ERRO DE CONFIGURAÇÃO: OPENAI_API_KEY real não informada.")
        print("Este script foi projetado para homologação contra a API real da OpenAI.")
        sys.exit(1)

    if not supabase_url or "localhost" in supabase_url or "placeholder" in supabase_url:
        print("❌ ERRO DE CONFIGURAÇÃO: SUPABASE_URL de staging não configurada.")
        sys.exit(1)

    if not service_key or "placeholder" in service_key:
        print("❌ ERRO DE CONFIGURAÇÃO: SUPABASE_SERVICE_ROLE_KEY de staging não configurada.")
        sys.exit(1)

    print("✅ Credenciais de Staging verificadas com sucesso.")


async def generate_real_embedding(text: str, api_key: str) -> List[float]:
    """Gera embedding vetorial real utilizando a API text-embedding-3-small da OpenAI."""
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            "https://api.openai.com/v1/embeddings",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": "text-embedding-3-small",
                "input": text[:8000]
            }
        )
        resp.raise_for_status()
        data = resp.json()
        return data["data"][0]["embedding"]


async def run_real_evaluation():
    """Executa a avaliação dos 50 casos do Golden Dataset contra o banco real."""
    check_staging_credentials()

    dataset_path = os.path.join(
        os.path.dirname(__file__), "..", "backend", "app", "evaluation", "golden_dataset.json"
    )
    if not os.path.exists(dataset_path):
        print(f"❌ Arquivo de dataset não encontrado em: {dataset_path}")
        sys.exit(1)

    with open(dataset_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    cases = [GoldenCase(**c) for c in data.get("casos", [])]
    print(f"Iniciando avaliação real de {len(cases)} casos contra Staging...")

    hybrid_service = HybridSearchService()
    synthesizer = ExecutiveSynthesizer()

    results: List[CaseEvaluationResult] = []

    for idx, case in enumerate(cases, start=1):
        t0 = time.perf_counter()
        target_proj = case.criterios.target_project_id

        # 1. Gera embedding real para busca vetorial
        query_vec = await generate_real_embedding(case.pergunta, synthesizer.api_key)

        # 2. Executa busca híbrida chamando a função RPC real no Supabase
        candidates = await hybrid_service.hybrid_search(
            project_id=target_proj,
            query=case.pergunta,
            query_embedding=query_vec,
            k=60,
            limit=8
        )

        # 3. Executa síntese com LLM real
        synth_res = await synthesizer.synthesize(
            query=case.pergunta,
            project_id=target_proj,
            candidates=candidates
        )

        latencia = (time.perf_counter() - t0) * 1000

        # Avaliação de recusa
        refused = (
            "não foram encontradas" in synth_res.resposta.lower()
            or len(synth_res.fontes) == 0
        )
        if case.criterios.should_refuse:
            sucesso = refused
        else:
            sucesso = not refused and len(synth_res.fontes) >= case.criterios.min_sources

        results.append(
            CaseEvaluationResult(
                case_id=case.id,
                categoria=case.categoria.value,
                status_revisao=case.status_revisao.value,
                pergunta=case.pergunta,
                sucesso=sucesso,
                latencia_ms=latencia,
                fontes_utilizadas=synth_res.fontes
            )
        )
        print(f"[{idx}/{len(cases)}] Caso {case.id}: {'✅ Sucesso' if sucesso else '❌ Falha'} ({latencia:.0f}ms)")

    taxa_sucesso = sum(1 for r in results if r.sucesso) / len(results)
    latencia_media = sum(r.latencia_ms for r in results) / len(results)

    print("\n=== RESULTADO DA HOMOLOGAÇÃO EM AMBIENTE REAL ===")
    print(f"Total de casos: {len(results)}")
    print(f"Taxa de Sucesso Geral: {taxa_sucesso * 100:.1f}%")
    print(f"Latência Média: {latencia_media:.1f}ms")


if __name__ == "__main__":
    import asyncio
    asyncio.run(run_real_evaluation())
