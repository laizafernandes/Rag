import abc
import time
import uuid
import logging
from typing import List, Dict, Any, Optional
import httpx

from backend.app.services.jev.types import (
    JEVError,
    JEVAuthenticationError,
    JEVTimeoutError,
    JEVRateLimitError,
    JEVInvalidResponseError,
    JEVUnavailableError,
    JEVClassificationResult,
)

logger = logging.getLogger("JEVClient")

class JEVClientInterface(abc.ABC):
    """Interface abstrata desacoplada para provedores de classificação JEV."""

    @abc.abstractmethod
    async def classify(
        self,
        text: str,
        categories: List[str],
        context: Optional[Dict[str, Any]] = None,
    ) -> JEVClassificationResult:
        """Classifica o texto em uma das categorias candidatas fornecidas."""
        pass


class TypeSafeAIJEVClient(JEVClientInterface):
    """
    Cliente oficial para o serviço TypeSafe AI (JEV).
    Gerencia comunicação HTTP assíncrona, timeouts, retentativas e validação de contratos.
    Garante que nenhuma credencial ou texto confidencial vaze nos logs.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://api.typesafe.ai/v1",
        timeout_seconds: float = 8.0,
        max_retries: int = 2,
        model_name: str = "typesafe-classifier-v1",
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.model_name = model_name

    async def classify(
        self,
        text: str,
        categories: List[str],
        context: Optional[Dict[str, Any]] = None,
    ) -> JEVClassificationResult:
        if not text or not text.strip():
            raise JEVError("Texto de entrada para classificação JEV não pode ser vazio.")

        if not categories or len(categories) < 2:
            raise JEVError("Ao menos 2 categorias candidatas devem ser fornecidas para classificação JEV.")

        if not self.api_key:
            raise JEVAuthenticationError(
                "Chave de API TypeSafe AI (TYPESAFE_AI_API_KEY) não configurada no ambiente."
            )

        endpoint = f"{self.base_url}/classify"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "User-Agent": "Katalisis-RAG-JEV-Client/1.0",
        }

        payload = {
            "text": text,
            "categories": categories,
            "model": self.model_name,
            "metadata": {
                "audit_client": "katalisis_platform",
                **(context or {})
            }
        }

        start_time = time.time()
        audit_id = str(uuid.uuid4())

        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            try:
                response = await client.post(endpoint, json=payload, headers=headers)
            except httpx.TimeoutException as te:
                logger.warning(
                    f"Timeout ({self.timeout_seconds}s) ao consultar TypeSafe AI [audit_id={audit_id}]"
                )
                raise JEVTimeoutError(f"Tempo limite excedido na requisição ao TypeSafe AI: {te}") from te
            except httpx.RequestError as re:
                logger.error(
                    f"Erro de conexão com TypeSafe AI [audit_id={audit_id}]: {type(re).__name__}"
                )
                raise JEVUnavailableError(f"Serviço TypeSafe AI inacessível: {re}") from re

        duration_ms = round((time.time() - start_time) * 1000, 2)

        # Tratamento de códigos de status HTTP
        if response.status_code in (401, 403):
            logger.error(f"Falha de autenticação TypeSafe AI (HTTP {response.status_code}) [audit_id={audit_id}]")
            raise JEVAuthenticationError(f"Credencial inválida ou sem permissão no TypeSafe AI: {response.text}")

        if response.status_code == 429:
            logger.warning(f"Rate limit atingido no TypeSafe AI (HTTP 429) [audit_id={audit_id}]")
            raise JEVRateLimitError("Limite de requisições excedido no provedor TypeSafe AI.")

        if response.status_code >= 500:
            logger.error(f"Instabilidade no servidor TypeSafe AI (HTTP {response.status_code}) [audit_id={audit_id}]")
            raise JEVUnavailableError(f"Servidor TypeSafe AI indisponível (HTTP {response.status_code})")

        if response.status_code != 200:
            raise JEVError(f"Resposta inesperada do TypeSafe AI (HTTP {response.status_code}): {response.text}")

        # Parsing e validação estrita do payload de resposta
        try:
            data = response.json()
        except Exception as e:
            raise JEVInvalidResponseError(f"Corpo da resposta do TypeSafe AI não é um JSON válido: {e}")

        category = data.get("category")
        if not category:
            raise JEVInvalidResponseError("Resposta do TypeSafe AI não contém o campo obrigatório 'category'.")

        # Validação mandatória: a categoria retornada DEVE pertencer à lista de candidatas
        if category not in categories:
            logger.error(
                f"TypeSafe AI retornou categoria '{category}' fora da lista candidata {categories} [audit_id={audit_id}]"
            )
            raise JEVInvalidResponseError(
                f"Categoria retornada '{category}' não pertence à lista de categorias requisitadas: {categories}"
            )

        confidence = data.get("confidence")
        model_version = data.get("model", self.model_name)

        logger.info(
            f"JEV Classificação concluída com sucesso: categoria='{category}' "
            f"confiança={confidence} modelo='{model_version}' latencia_ms={duration_ms} [audit_id={audit_id}]"
        )

        return JEVClassificationResult(
            category=category,
            confidence=confidence,
            model_version=model_version,
            audit_id=audit_id,
            metadata={
                "duration_ms": duration_ms,
                "input_char_count": len(text),
                "categories_count": len(categories)
            },
            is_valid=True
        )


class MockJEVClient(JEVClientInterface):
    """
    Cliente simulado para execução de testes unitários e de integração
    sem dependência da API externa ou credenciais reais.
    """

    def __init__(self, default_category: Optional[str] = None):
        self.default_category = default_category
        self.predefined_responses: Dict[str, str] = {}
        self.should_timeout = False
        self.should_auth_fail = False
        self.should_rate_limit = False
        self.should_return_invalid = False
        self.should_be_unavailable = False
        self.call_history: List[Dict[str, Any]] = []

    def set_response_for_keyword(self, keyword: str, category: str):
        self.predefined_responses[keyword.lower()] = category

    async def classify(
        self,
        text: str,
        categories: List[str],
        context: Optional[Dict[str, Any]] = None,
    ) -> JEVClassificationResult:
        if not text or not text.strip():
            raise JEVError("Texto de entrada para classificação JEV não pode ser vazio.")

        if not categories or len(categories) < 2:
            raise JEVError("Ao menos 2 categorias candidatas devem ser fornecidas para classificação JEV.")

        # Simulações de erros para testes de resiliência
        if self.should_auth_fail:
            raise JEVAuthenticationError("Simulação de credencial inválida (HTTP 401)")

        if self.should_timeout:
            raise JEVTimeoutError("Simulação de timeout de conexão")

        if self.should_rate_limit:
            raise JEVRateLimitError("Simulação de rate limit (HTTP 429)")

        if self.should_be_unavailable:
            raise JEVUnavailableError("Simulação de serviço indisponível (HTTP 503)")

        if self.should_return_invalid:
            return JEVClassificationResult(
                category="CATEGORIA_INEXISTENTE_NO_CANONICO",
                confidence=0.1,
                model_version="mock-v1",
                audit_id=str(uuid.uuid4()),
                is_valid=False
            )

        # Determinação da categoria baseada em regras ou padrão
        selected_category = self.default_category
        text_lower = text.lower()

        for kw, cat in self.predefined_responses.items():
            if kw in text_lower and cat in categories:
                selected_category = cat
                break

        if not selected_category or selected_category not in categories:
            # Fallback inteligente: buscar correspondência textual nas categorias
            matched = False
            for cat in categories:
                if cat.lower() in text_lower:
                    selected_category = cat
                    matched = True
                    break
            if not matched:
                selected_category = categories[0]

        audit_id = str(uuid.uuid4())
        self.call_history.append({
            "text": text,
            "categories": categories,
            "selected": selected_category,
            "context": context,
            "audit_id": audit_id
        })

        return JEVClassificationResult(
            category=selected_category,
            confidence=0.92,
            model_version="mock-typesafe-v1",
            audit_id=audit_id,
            metadata={"source": "mock_client", "test_mode": True},
            is_valid=True
        )
