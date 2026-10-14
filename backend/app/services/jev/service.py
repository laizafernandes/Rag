import logging
from typing import List, Dict, Any, Optional

from backend.app.config import settings
from backend.app.services.jev.types import (
    JEVError,
    JEVClassificationResult,
    SlideCategory,
    EvidenceStatus,
    RiskLevel,
)
from backend.app.services.jev.client import (
    JEVClientInterface,
    TypeSafeAIJEVClient,
    MockJEVClient,
)

logger = logging.getLogger("JEVClassificationService")

class JEVClassificationService:
    """
    Camada de serviço de alto nível para decisões estruturadas na metodologia Katalisis.
    Conecta o orquestrador ao motor JEV (TypeSafe AI) com isolamento,
    resiliência e validação de consistência.
    """

    def __init__(self, client: Optional[JEVClientInterface] = None):
        if client is not None:
            self.client = client
        elif settings.TYPESAFE_AI_API_KEY:
            self.client = TypeSafeAIJEVClient(
                api_key=settings.TYPESAFE_AI_API_KEY,
                base_url=settings.TYPESAFE_AI_BASE_URL,
                timeout_seconds=settings.TYPESAFE_AI_TIMEOUT_SECONDS,
                max_retries=settings.TYPESAFE_AI_MAX_RETRIES,
                model_name=settings.TYPESAFE_AI_MODEL,
            )
        else:
            logger.info("Chave TypeSafe AI não configurada. Inicializando JEV com MockClient determinístico.")
            self.client = MockJEVClient()

    async def classify_slide_type(
        self,
        text: str,
        candidate_categories: Optional[List[str]] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> Optional[JEVClassificationResult]:
        """
        Classifica a intenção estrutural de um slide da apresentação
        (ex: CONTEXT, DIAGNOSTIC, HYPOTHESIS_TREE, EVIDENCE_METRICS, etc.).
        """
        categories = candidate_categories or [c.value for c in SlideCategory]
        try:
            result = await self.client.classify(text, categories, context=context)
            if not result.is_valid or result.category not in categories:
                logger.warning(f"Classificação JEV retornou categoria inválida: {result.category}")
                return None
            return result
        except JEVError as je:
            logger.warning(f"JEV classificação de slide indisponível ou falhou ({type(je).__name__}): {je}. Prosseguindo com fallback.")
            return None
        except Exception as e:
            logger.error(f"Erro inesperado no serviço JEV ao classificar slide: {e}")
            return None

    async def classify_evidence_status(
        self,
        evidence_text: str,
        hypothesis_text: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> Optional[JEVClassificationResult]:
        """
        Avalia o grau de suporte evidencial de uma hipótese de consultoria:
        - VALIDATED: Evidência factual comprova a hipótese com dados quantitativos ou documentais.
        - REFUTED: Dados documentais contrariam expressamente a hipótese.
        - INCONCLUSIVE_INSUFFICIENT_DATA: Evidência preliminar sem suporte estatístico ou documental completo.
        - UNTESTED: Nenhuma evidência foi levantada ainda no acervo.
        """
        input_text = f"Hipótese a testar: {hypothesis_text}\nEvidências levantadas: {evidence_text}"
        categories = [s.value for s in EvidenceStatus]
        ctx = {"tipo_tarefa": "validacao_hipotese", **(context or {})}

        try:
            result = await self.client.classify(input_text, categories, context=ctx)
            if not result.is_valid or result.category not in categories:
                return None
            return result
        except JEVError as je:
            logger.warning(f"JEV validação de evidência indisponível ({type(je).__name__}): {je}")
            return None
        except Exception as e:
            logger.error(f"Erro inesperado no serviço JEV ao classificar evidência: {e}")
            return None

    async def classify_risk_severity(
        self,
        risk_description: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> Optional[JEVClassificationResult]:
        """Classifica a severidade de um risco ou gargalo identificado na operação."""
        categories = [r.value for r in RiskLevel]
        ctx = {"tipo_tarefa": "matriz_riscos", **(context or {})}

        try:
            result = await self.client.classify(risk_description, categories, context=ctx)
            if not result.is_valid or result.category not in categories:
                return None
            return result
        except JEVError as je:
            logger.warning(f"JEV classificação de risco indisponível ({type(je).__name__}): {je}")
            return None
        except Exception as e:
            logger.error(f"Erro inesperado no serviço JEV ao classificar risco: {e}")
            return None
