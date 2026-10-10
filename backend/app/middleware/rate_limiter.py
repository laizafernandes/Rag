import time
from collections import defaultdict
from starlette.middleware.base import BaseHTTPMiddleware
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from backend.app.config import settings

class InMemoryRateLimiterMiddleware(BaseHTTPMiddleware):
    """
    Middleware de limitação de requisições por janela deslizante de 60 segundos.
    Protege a plataforma contra abusos e DoS.
    """
    def __init__(self, app, max_requests: int = 120, window_seconds: int = 60):
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests_history: dict[str, list[float]] = defaultdict(list)

    def _get_client_identifier(self, request: Request) -> str:
        # Isola por hash do token completo ou por IP do cliente
        auth = request.headers.get("Authorization")
        if auth and auth.startswith("Bearer "):
            import hashlib
            return f"user_{hashlib.sha256(auth[7:].strip().encode('utf-8')).hexdigest()[:16]}"
        if request.client:
            return f"ip_{request.client.host}"
        return "unknown"

    async def dispatch(self, request: Request, call_next) -> Response:
        # Ignorar healthchecks e documentação OpenAPI
        if request.url.path in ["/health", "/docs", "/openapi.json", "/"]:
            return await call_next(request)

        client_id = self._get_client_identifier(request)
        now = time.time()
        window_start = now - self.window_seconds

        # Limpar requisições antigas
        history = [ts for ts in self.requests_history[client_id] if ts > window_start]
        self.requests_history[client_id] = history

        if len(history) >= self.max_requests:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Limite de requisições excedido. Aguarde antes de enviar novas solicitações.",
                    "limite_por_minuto": self.max_requests,
                    "retry_after_seconds": int(self.window_seconds - (now - history[0])),
                },
                headers={"Retry-After": str(self.window_seconds)}
            )

        # Registrar requisição atual
        self.requests_history[client_id].append(now)
        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(self.max_requests)
        response.headers["X-RateLimit-Remaining"] = str(max(0, self.max_requests - len(self.requests_history[client_id])))
        return response
