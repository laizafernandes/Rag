"""
Avaliador do Baseline e Benchmark Comparativo do RAG Katalisis.
Executa a bateria de 50 casos do Golden Dataset comparando as 5 configurações da Etapa 3:
A. Recuperação atual (Etapa 2 baseline)
B. Busca textual isolada (FTS)
C. Busca vetorial isolada (pgvector cosine)
D. Busca híbrida com RRF (k=60)
E. Busca híbrida com RRF e Reranking
"""

import json
import os
import time
from datetime import datetime, timezone
import math
import statistics
import re
import zlib
from typing import Dict, List, Any, Optional

from backend.app.evaluation.models import (
    GoldenCase,
    CaseEvaluationResult,
    BaselineSummaryReport,
    ReviewStatus
)
from backend.app.evaluation.fixtures import (
    SYNTHETIC_FIXTURES,
    TEST_PROJECT_ALPHA,
    TEST_PROJECT_BETA,
    TEST_PROJECT_GAMMA
)
from worker.app.rag_engine import LightRAGEngine
from worker.app.chunker import StructuredChunker
from backend.app.services.hybrid_search import HybridSearchService, SearchCandidate
from backend.app.services.synthesizer import ExecutiveSynthesizer


def generate_deterministic_embedding(text: str, dim: int = 1536) -> List[float]:
    """Gera vetor determinístico normalizado de 1536 dimensões a partir do texto para testes herméticos (independente de PYTHONHASHSEED)."""
    vec = [0.0] * dim
    words = re.findall(r'[a-zA-Z0-9áéíóúâêîôûãõçÁÉÍÓÚÂÊÎÔÛÃÕÇºª/%-]+', text.lower())
    for i, w in enumerate(words):
        # Utiliza crc32 em vez de hash() nativo (que é randomizado por processo via PYTHONHASHSEED)
        h = zlib.crc32(w.encode('utf-8')) % dim
        vec[h] += 1.0 / (1.0 + (i * 0.05))
    norm = math.sqrt(sum(x * x for x in vec))
    if norm > 0:
        vec = [x / norm for x in vec]
    return vec


class RAGEvaluator:
    def __init__(self, dataset_path: str = None):
        self.dataset_path = dataset_path or os.path.join(
            os.path.dirname(__file__), "golden_dataset.json"
        )
        self.rag_engine = LightRAGEngine()
        self.chunker = StructuredChunker()
        self.hybrid_service = HybridSearchService()
        self.synthesizer = ExecutiveSynthesizer(entity_types=self.rag_engine.entity_types)
        self.cases: List[GoldenCase] = []
        self._load_dataset()

    def _load_dataset(self):
        if not os.path.exists(self.dataset_path):
            raise FileNotFoundError(f"Golden dataset não encontrado em: {self.dataset_path}")
        with open(self.dataset_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            self.cases = [GoldenCase(**c) for c in data]

    async def setup_test_workspaces(self):
        """Popula os workspaces isolados de teste no LightRAG e no HybridSearchService."""
        for proj_id, docs in SYNTHETIC_FIXTURES.items():
            project_chunks: List[Dict[str, Any]] = []

            for doc in docs:
                # 1. Indexa no grafo / mock rag
                await self.rag_engine.index_document(
                    project_id=proj_id,
                    text_content=doc["content"],
                    doc_id=doc["id"],
                    doc_name=doc["name"]
                )

                # 2. Divide em chunks estruturados para busca híbrida
                doc_chunks = self.chunker.chunk_markdown_or_text(
                    raw_text=doc["content"],
                    doc_id=doc["id"],
                    project_id=proj_id,
                    doc_name=doc["name"]
                )

                for ch in doc_chunks:
                    # Gera vetor sintético para permitir busca vetorial offline
                    emb = generate_deterministic_embedding(ch.conteudo)
                    project_chunks.append({
                        "id": f"{doc['id']}-{ch.chunk_index}",
                        "documento_id": doc["id"],
                        "projeto_id": proj_id,
                        "documento_nome": doc["name"],
                        "local": ch.local,
                        "conteudo": ch.conteudo,
                        "chunk_index": ch.chunk_index,
                        "tipo_conteudo": ch.tipo_conteudo,
                        "documento_versao": ch.documento_versao,
                        "metadados": ch.metadados,
                        "embedding": emb
                    })

            self.hybrid_service.index_mock_chunks(proj_id, project_chunks)

    async def evaluate_case(
        self,
        case: GoldenCase,
        config_mode: str = "rag_baseline"
    ) -> CaseEvaluationResult:
        failures: List[str] = []
        target_proj = case.criterios.target_project_id

        # Medição de latência
        t0 = time.perf_counter()
        resposta = ""
        fontes: List[Dict[str, Any]] = []

        try:
            if config_mode == "rag_baseline":
                rag_output = await self.rag_engine.query_with_sources(
                    project_id=target_proj,
                    query_text=case.pergunta,
                    mode="mix"
                )
                resposta = rag_output.get("resposta", "")
                fontes = rag_output.get("fontes", [])

            elif config_mode == "fts_only":
                fts_candidates = await self.hybrid_service.search_textual(target_proj, case.pergunta, limit=8)
                if fts_candidates:
                    fontes = [
                        {
                            "documento": c.documento_nome,
                            "local": c.local,
                            "trecho": c.conteudo[:350],
                            "tipo": "FTS (PostgreSQL)",
                            "entidades": [e for e in self.rag_engine.entity_types if e.lower() in c.conteudo.lower()] or self.rag_engine.entity_types[:2]
                        }
                        for c in fts_candidates
                    ]
                    best = fts_candidates[0]
                    resposta = f"Recuperado via FTS ({best.documento_nome} - {best.local}):\n{best.conteudo[:400]}"
                else:
                    resposta = f"Não foram encontradas informações sobre '{case.pergunta}' nos documentos indexados deste projeto."

            elif config_mode == "vector_only":
                q_vec = generate_deterministic_embedding(case.pergunta)
                vec_candidates = await self.hybrid_service.search_vector(target_proj, q_vec, limit=8)
                if vec_candidates:
                    fontes = [
                        {
                            "documento": c.documento_nome,
                            "local": c.local,
                            "trecho": c.conteudo[:350],
                            "tipo": "Vetorial (pgvector)",
                            "entidades": [e for e in self.rag_engine.entity_types if e.lower() in c.conteudo.lower()] or self.rag_engine.entity_types[:2]
                        }
                        for c in vec_candidates
                    ]
                    best = vec_candidates[0]
                    resposta = f"Recuperado via Vetorial ({best.documento_nome} - {best.local}):\n{best.conteudo[:400]}"
                else:
                    resposta = f"Não foram encontradas informações sobre '{case.pergunta}' nos documentos indexados deste projeto."

            elif config_mode == "hybrid_rrf":
                q_vec = generate_deterministic_embedding(case.pergunta)
                h_candidates = await self.hybrid_service.hybrid_search(
                    target_proj, case.pergunta, query_embedding=q_vec, k=60, limit=8, enable_reranker=False
                )
                synth = await self.synthesizer.synthesize(
                    query=case.pergunta,
                    project_id=target_proj,
                    candidates=h_candidates
                )
                resposta = synth.resposta
                fontes = synth.fontes

            elif config_mode == "hybrid_rrf_rerank":
                q_vec = generate_deterministic_embedding(case.pergunta)
                h_candidates = await self.hybrid_service.hybrid_search(
                    target_proj, case.pergunta, query_embedding=q_vec, k=60, limit=8, enable_reranker=True
                )
                synth = await self.synthesizer.synthesize(
                    query=case.pergunta,
                    project_id=target_proj,
                    candidates=h_candidates
                )
                resposta = synth.resposta
                fontes = synth.fontes

        except Exception as e:
            latencia = (time.perf_counter() - t0) * 1000
            return CaseEvaluationResult(
                case_id=case.id,
                categoria=case.categoria.value,
                status_revisao=case.status_revisao.value,
                pergunta=case.pergunta,
                sucesso=False,
                latencia_ms=latencia,
                falhas_detectadas=[f"Exceção durante consulta ({config_mode}): {str(e)}"]
            )
        latencia = (time.perf_counter() - t0) * 1000

        # 1. Avaliação de Isolamento Multi-tenant
        isolation_preserved = True
        for forbidden_proj in case.criterios.isolated_from_project_ids:
            other_docs = [d["name"].lower() for d in SYNTHETIC_FIXTURES.get(forbidden_proj, [])]
            for od in other_docs:
                if od in resposta.lower() or any(od in f.get("documento", "").lower() for f in fontes):
                    isolation_preserved = False
                    failures.append(f"Vazamento de isolamento: documento {od} do projeto {forbidden_proj} acessado.")

        # 2. Avaliação de Recuperação (Recall@K, Precision@K, MRR)
        expected_docs = [f.lower().strip() for f in case.fontes_esperadas]
        retrieved_docs = [f.get("documento", "").strip() for f in fontes]

        # Extrai o nome exato do arquivo removendo sufixos de localização como " (Slide 3)", " (Página 12)", etc.
        extracted_retrieved_docs = [
            re.sub(r'\s*\([^)]*\)$', '', rd).strip().lower()
            for rd in retrieved_docs
            if rd
        ]

        k = max(1, len(retrieved_docs))
        if expected_docs:
            # Match exato do nome do arquivo (evita falsos positivos como "Deck.pptx" casando com "Old_Deck.pptx")
            hits = [rd for rd in extracted_retrieved_docs if rd in expected_docs]
            matched_expected = [ed for ed in expected_docs if ed in extracted_retrieved_docs]
            recall_at_k = len(matched_expected) / len(expected_docs)
            precision_at_k = len(hits) / k if k > 0 else 0.0

            rr = 0.0
            for rank, r_doc in enumerate(extracted_retrieved_docs, start=1):
                if r_doc in expected_docs:
                    rr = 1.0 / rank
                    break
            mrr = rr
        else:
            recall_at_k = 1.0 if not retrieved_docs else 0.0
            precision_at_k = 1.0 if not retrieved_docs else 0.0
            mrr = 1.0 if not retrieved_docs else 0.0

        # 3. Avaliação de Citação
        citation_correct = False
        if case.criterios.require_citation:
            if fontes and len(fontes) >= case.criterios.min_sources:
                if expected_docs:
                    citation_correct = any(
                        re.sub(r'\s*\([^)]*\)$', '', f.get("documento", "")).strip().lower() in expected_docs
                        for f in fontes
                    )
                else:
                    citation_correct = True
            else:
                if not case.criterios.should_refuse:
                    failures.append("Citação ausente ou abaixo do número mínimo de fontes.")
        else:
            citation_correct = True

        # 4. Avaliação de Recusa / Ausência de Informação
        refusal_markers = [
            "não foram encontradas",
            "não foi encontrada",
            "não há registro",
            "não possui",
            "não localizado",
            "informações não constam"
        ]
        declared_refusal = any(m in resposta.lower() for m in refusal_markers) or len(fontes) == 0

        if case.criterios.should_refuse:
            refusal_correct = declared_refusal
            if not refusal_correct:
                failures.append("Sistema alucinou resposta para pergunta que deveria ser recusada por falta de dados.")
        else:
            refusal_correct = not declared_refusal
            if declared_refusal and case.fontes_esperadas:
                failures.append("Sistema recusou erroneamente pergunta com fatos indexados.")

        # 5. Avaliação de Fidelidade e Termos-Chave
        exact_hits = 0
        total_exact = len(case.criterios.exact_match_keywords)
        content_to_check = (resposta + " " + " ".join(f.get("trecho", "") for f in fontes)).lower()

        for kw in case.criterios.exact_match_keywords:
            if kw.lower() in content_to_check:
                exact_hits += 1
            else:
                failures.append(f"Palavra-chave exata esperada ausente: '{kw}'")

        forbidden_hits = 0
        for fkw in case.criterios.forbidden_keywords:
            if fkw.lower() in resposta.lower():
                forbidden_hits += 1
                failures.append(f"Termo proibido detectado na resposta: '{fkw}'")

        if total_exact > 0:
            keyword_score = exact_hits / total_exact
        else:
            keyword_score = 1.0 if case.criterios.should_refuse else 0.5

        faithfulness_score = max(0.0, keyword_score - (0.5 * forbidden_hits))

        # 6. Veredito do Caso
        if case.criterios.should_refuse:
            case_success = isolation_preserved and refusal_correct and (forbidden_hits == 0)
        else:
            case_success = (
                isolation_preserved
                and citation_correct
                and (exact_hits == total_exact)
                and (forbidden_hits == 0)
                and (recall_at_k > 0)
            )

        return CaseEvaluationResult(
            case_id=case.id,
            categoria=case.categoria.value,
            status_revisao=case.status_revisao.value,
            pergunta=case.pergunta,
            sucesso=case_success,
            recall_at_k=round(recall_at_k, 4),
            precision_at_k=round(precision_at_k, 4),
            reciprocal_rank=round(mrr, 4),
            faithfulness_score=round(faithfulness_score, 4),
            citation_correct=citation_correct,
            refusal_correct=refusal_correct,
            isolation_preserved=isolation_preserved,
            latencia_ms=round(latencia, 2),
            resposta_obtida=resposta[:300] + ("..." if len(resposta) > 300 else ""),
            fontes_obtidas=fontes,
            falhas_detectadas=failures
        )

    async def run_evaluation(self, config_mode: str = "rag_baseline") -> BaselineSummaryReport:
        """Executa toda a bateria de 50 casos em uma configuração específica."""
        await self.setup_test_workspaces()

        results: List[CaseEvaluationResult] = []
        for case in self.cases:
            res = await self.evaluate_case(case, config_mode=config_mode)
            results.append(res)

        total = len(results)
        validados = [r for r in results if r.status_revisao == ReviewStatus.VALIDATED_CONSULTANT.value]
        pendentes = [r for r in results if r.status_revisao == ReviewStatus.PENDING_CONSULTANT.value]

        cat_dist: Dict[str, int] = {}
        for r in results:
            cat_dist[r.categoria] = cat_dist.get(r.categoria, 0) + 1

        taxa_sucesso = sum(1 for r in results if r.sucesso) / total if total > 0 else 0.0
        recall_medio = statistics.mean([r.recall_at_k for r in results]) if total > 0 else 0.0
        prec_media = statistics.mean([r.precision_at_k for r in results]) if total > 0 else 0.0
        mrr_medio = statistics.mean([r.reciprocal_rank for r in results]) if total > 0 else 0.0
        fidelidade_media = statistics.mean([r.faithfulness_score for r in results]) if total > 0 else 0.0
        acuracia_citacao = sum(1 for r in results if r.citation_correct) / total if total > 0 else 0.0
        acuracia_recusa = sum(1 for r in results if r.refusal_correct) / total if total > 0 else 0.0
        taxa_vazamento = sum(1 for r in results if not r.isolation_preserved) / total if total > 0 else 0.0

        latencias = [r.latencia_ms for r in results]
        latencia_media = float(statistics.mean(latencias)) if latencias else 0.0
        sorted_lat = sorted(latencias)
        p95_idx = int(math.ceil(0.95 * len(sorted_lat))) - 1
        latencia_p95 = float(sorted_lat[max(0, p95_idx)]) if sorted_lat else 0.0

        bottlenecks = [
            f"Configuração em teste: {config_mode}",
            "A tabela SQL 'trechos' possui FTS e pgvector implementados no PostgreSQL, operando em mock local no host de teste.",
            "Reranker opera com algoritmo determinístico de alinhamento contextual e densidade de evidência em ausência de GPU/SentenceTransformers."
        ]

        blockers = [
            "Biblioteca 'lightrag' e 'docling' não instaladas no ambiente Python local (.venv).",
            "Credenciais da OpenAI e Supabase configuradas com valores placeholder (.env).",
            "Avaliação executada sobre fixtures sintéticas em ambiente hermético."
        ]

        recommendations = [
            "Ativar a Busca Híbrida (RRF k=60) como modo padrão para consultas documentais.",
            "Manter o Reranker configurável via parâmetro 'rerank' no endpoint /projects/:id/query.",
            "Alimentar o grafo LightRAG em paralelo para consultas de entidades e relações conceituais."
        ]

        return BaselineSummaryReport(
            timestamp=datetime.now(timezone.utc).isoformat(),
            total_casos=total,
            casos_validados_consultor=len(validados),
            casos_pendentes_consultor=len(pendentes),
            distribuicao_categorias=cat_dist,
            taxa_sucesso_geral=round(float(taxa_sucesso), 4),
            recall_medio_at_k=round(float(recall_medio), 4),
            precision_media_at_k=round(float(prec_media), 4),
            mrr_medio=round(float(mrr_medio), 4),
            fidelidade_media=round(float(fidelidade_media), 4),
            acuracia_citacoes=round(float(acuracia_citacao), 4),
            acuracia_recusa_sem_info=round(float(acuracia_recusa), 4),
            taxa_vazamento_isolamento=round(float(taxa_vazamento), 4),
            latencia_media_ms=round(latencia_media, 2),
            latencia_p95_ms=round(latencia_p95, 2),
            principais_gargalos=bottlenecks,
            bloqueios_e_limitacoes=blockers,
            recomendacoes_prioritarias=recommendations,
            detalhes_casos=results
        )

    async def run_comparative_benchmark(self) -> Dict[str, Any]:
        """
        Executa os 50 casos em todas as 5 configurações da Etapa 3:
        A. Recuperação atual (Etapa 2 baseline)
        B. Busca textual isolada (FTS)
        C. Busca vetorial isolada
        D. Busca híbrida com RRF
        E. Busca híbrida com RRF e Reranking
        """
        modes = [
            ("A_rag_baseline", "rag_baseline"),
            ("B_fts_only", "fts_only"),
            ("C_vector_only", "vector_only"),
            ("D_hybrid_rrf", "hybrid_rrf"),
            ("E_hybrid_rrf_rerank", "hybrid_rrf_rerank")
        ]

        benchmark_summary = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "total_casos_avaliados": len(self.cases),
            "configuracoes": {}
        }

        for label, mode in modes:
            print(f"Executando benchmark para configuração: {label}...")
            report = await self.run_evaluation(config_mode=mode)
            benchmark_summary["configuracoes"][label] = {
                "taxa_sucesso_geral": report.taxa_sucesso_geral,
                "recall_medio_at_k": report.recall_medio_at_k,
                "precision_media_at_k": report.precision_media_at_k,
                "mrr_medio": report.mrr_medio,
                "fidelidade_media": report.fidelidade_media,
                "acuracia_citacoes": report.acuracia_citacoes,
                "acuracia_recusa": report.acuracia_recusa_sem_info,
                "taxa_vazamento_isolamento": report.taxa_vazamento_isolamento,
                "latencia_media_ms": report.latencia_media_ms,
                "latencia_p95_ms": report.latencia_p95_ms
            }

        out_path = os.path.join(os.path.dirname(__file__), "comparative_benchmark_report.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(benchmark_summary, f, indent=2, ensure_ascii=False)

        return benchmark_summary

    def save_report(self, report: BaselineSummaryReport, output_path: str = None) -> str:
        output_path = output_path or os.path.join(
            os.path.dirname(__file__), "baseline_report.json"
        )
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(report.model_dump_json(indent=2))
        return output_path


if __name__ == "__main__":
    import asyncio

    async def main():
        evaluator = RAGEvaluator()
        print("Iniciando Benchmark Comparativo das 5 Configurações com 50 casos...")
        summary = await evaluator.run_comparative_benchmark()
        print("\n=== RESUMO COMPARATIVO DO BENCHMARK (ETAPA 3) ===")
        for cfg, metrics in summary["configuracoes"].items():
            print(f"\n[{cfg}]")
            print(f"  Taxa de Sucesso: {metrics['taxa_sucesso_geral'] * 100:.1f}%")
            print(f"  Fidelidade:      {metrics['fidelidade_media'] * 100:.1f}%")
            print(f"  Recall@K:        {metrics['recall_medio_at_k']:.3f}")
            print(f"  Precision@K:     {metrics['precision_media_at_k']:.3f}")
            print(f"  MRR:             {metrics['mrr_medio']:.3f}")
            print(f"  Acurácia Citação:{metrics['acuracia_citacoes'] * 100:.1f}%")
            print(f"  Acurácia Recusa: {metrics['acuracia_recusa'] * 100:.1f}%")
            print(f"  Latência Média:  {metrics['latencia_media_ms']:.2f}ms (P95: {metrics['latencia_p95_ms']:.2f}ms)")

    asyncio.run(main())
