import time
import json
import logging
import uuid
from starlette.middleware.base import BaseHTTPMiddleware
from fastapi import Request, Response

logger = logging.getLogger("rag_platform.access")
logger.setLevel(logging.INFO)

# Configurar handler padrão se não houver
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter("%(message)s")
    handler.setFormatter(formatter)
    logger.addHandler(handler)

class StructuredLoggingMiddleware(BaseHTTPMiddleware):
    """
    Middleware que captura cada requisição HTTP e emite um log estruturado em JSON
    contendo correlation_id, método, caminho, código de status, duração em milissegundos e IP.
    """
    async def dispatch(self, request: Request, call_next) -> Response:
        # Pular logs estruturados para endpoints de healthcheck para evitar ruído
        if request.url.path in ["/health", "/"]:
            return await call_next(request)

        correlation_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
        start_time = time.time()

        try:
            response = await call_next(request)
            duration_ms = round((time.time() - start_time) * 1000, 2)

            log_entry = {
                "event": "http_request",
                "correlation_id": correlation_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
                "client_ip": request.client.host if request.client else "unknown",
            }

            if response.status_code >= 400:
                logger.warning(json.dumps(log_entry))
            else:
                logger.info(json.dumps(log_entry))

            response.headers["X-Correlation-ID"] = correlation_id
            return response

        except Exception as exc:
            duration_ms = round((time.time() - start_time) * 1000, 2)
            log_entry = {
                "event": "http_request_error",
                "correlation_id": correlation_id,
                "method": request.method,
                "path": request.url.path,
                "duration_ms": duration_ms,
                "client_ip": request.client.host if request.client else "unknown",
                "error": str(exc),
                "error_type": type(exc).__name__,
            }
            logger.error(json.dumps(log_entry))
            raise exc
