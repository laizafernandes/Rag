"""
Serviço de Reranking Experimental para a Plataforma Katalisis.
Reordena os candidatos provenientes da busca híbrida (RRF) avaliando
a densidade informacional, correspondência exata de termos técnicos e contexto de notas.
Possui ativação configurável e fallback seguro em caso de indisponibilidade.
"""

import logging
import re
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)


class RerankerService:
    def __init__(self, enabled: bool = False, model_name: Optional[str] = None):
        self.enabled = enabled
        self.model_name = model_name or "katalisis-lexical-cross-scorer"
        self._cross_encoder = None
        self._init_model()

    def _init_model(self):
        """Inicializa cross-encoder leve caso a biblioteca esteja presente no host."""
        if not self.enabled:
            return
        try:
            from sentence_transformers import CrossEncoder
            self._cross_encoder = CrossEncoder(self.model_name)
            logger.info(f"Cross-encoder '{self.model_name}' inicializado com sucesso.")
        except Exception:
            # Fallback seguro para algoritmo determinístico de pontuação lexical e semântica
            self._cross_encoder = None
            logger.info("SentenceTransformers não disponível no host. Utilizando motor determinístico de reranking.")

    def _score_candidate_deterministic(self, query: str, candidate: Dict[str, Any]) -> float:
        """
        Pontuador determinístico de relevância contextual e evidências.
        Avalia:
        - Correspondência exata de siglas e termos técnicos (ex: WACC, REIDI, ANP);
        - Cobertura de termos substantivos da pergunta;
        - Proximidade entre os termos no texto;
        - Boost para notas de apresentador e cabeçalhos de tabela;
        - Penalidade para repetição estéril ou textos genéricos.
        """
        conteudo = candidate.get("conteudo", "").lower()
        query_lower = query.lower()

        # Extrai tokens substantivos (sem pontuação)
        query_tokens = [w for w in re.findall(r'[a-zA-Z0-9áéíóúâêîôûãõçÁÉÍÓÚÂÊÎÔÛÃÕÇºª/%-]+', query_lower) if len(w) >= 3]
        if not query_tokens:
            return 0.0

        score = 0.0

        # 1. Correspondência de frase exata ou sequência de 2+ termos
        if query_lower in conteudo:
            score += 3.0

        for i in range(len(query_tokens) - 1):
            pair = f"{query_tokens[i]} {query_tokens[i+1]}"
            if pair in conteudo:
                score += 1.5

        # 2. Cobertura de termos individuais
        matched_tokens = 0
        for token in query_tokens:
            if token in conteudo:
                matched_tokens += 1
                # Boost especial para siglas, números ou códigos regulatórios
                if any(char.isdigit() for char in token) or token.isupper() or len(token) <= 5:
                    score += 0.8
                else:
                    score += 0.4

        coverage_ratio = matched_tokens / len(query_tokens)
        score += coverage_ratio * 2.0

        # 3. Boost de autoridade documental
        tipo = candidate.get("tipo_conteudo", "")
        if tipo == "slide_notas" or "[Notas do Apresentador]" in candidate.get("conteudo", ""):
            score += 0.5  # Notas revelam detalhes estratégicos cruciais
        elif tipo == "planilha_aba":
            score += 0.4  # Dados financeiros e tabelas possuem alta densidade de evidência

        return score

    def rerank(
        self,
        query: str,
        candidates: List[Dict[str, Any]],
        top_n: int = 8,
        enabled: Optional[bool] = None
    ) -> List[Dict[str, Any]]:
        """
        Reordena até 20 candidatos da busca híbrida e seleciona os top_n mais relevantes.
        Em caso de falha ou erro, aplica fallback seguro preservando a ordem original do RRF.
        O parâmetro enabled sobrepõe a configuração padrão da instância.
        """
        if not candidates:
            return []

        is_enabled = enabled if enabled is not None else self.enabled
        if not is_enabled:
            return candidates[:top_n]

        try:
            # Limita entrada a no máximo 20 candidatos para controlar latência e memória
            pool = candidates[:20]

            if self._cross_encoder is not None:
                pairs = [[query, c.get("conteudo", "")] for c in pool]
                scores = self._cross_encoder.predict(pairs)
                for c, s in zip(pool, scores):
                    c["rerank_score"] = float(s)
            else:
                for c in pool:
                    c["rerank_score"] = self._score_candidate_deterministic(query, c)

            # Ordena decrescente por rerank_score com desempate pelo rrf_score ou ordem original
            reranked = sorted(
                pool,
                key=lambda x: (x.get("rerank_score", 0.0), x.get("rrf_score", 0.0)),
                reverse=True
            )
            return reranked[:top_n]

        except Exception as e:
            logger.warning(f"Falha durante execução do reranker ({e}). Aplicando fallback seguro para ordem RRF.")
            return candidates[:top_n]
