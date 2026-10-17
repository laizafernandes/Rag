from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.app.config import settings
from backend.app.routes import projects, documents, query, api_keys, entities
from backend.app.mcp_server import mcp

from backend.app.middleware.structured_logging import StructuredLoggingMiddleware
from backend.app.middleware.rate_limiter import InMemoryRateLimiterMiddleware

app = FastAPI(
    title="Plataforma RAG com Ontologia - Backend",
    version="1.0.0",
    description="Backend FastAPI com Supabase, LightRAG e servidor FastMCP"
)

# Middleware de Logging Estruturado (JSON com correlation-id e latência)
app.add_middleware(StructuredLoggingMiddleware)

# Middleware de Rate Limiting (janela deslizante de 60s)
app.add_middleware(
    InMemoryRateLimiterMiddleware,
    max_requests=settings.RATE_LIMIT_PER_MINUTE,
    window_seconds=60
)

# Configuração de CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from backend.app.routes import (
    projects,
    documents,
    query,
    api_keys,
    entities,
    katalisis_projetos,
    oportunidades,
    encerramento,
    acervo,
    estudio,
    decks,
    admin_audit,
)
from fastapi.responses import JSONResponse

# Rotas legado e utilitários
app.include_router(query.router)
app.include_router(api_keys.router)
app.include_router(entities.router)

# Rotas oficiais da Plataforma Katalisis (disponíveis diretamente e via /api/v1)
for prefix in ["", "/api/v1"]:
    app.include_router(projects.router, prefix=prefix)
    app.include_router(documents.router, prefix=prefix)
    app.include_router(katalisis_projetos.router, prefix=prefix)
    app.include_router(oportunidades.router, prefix=prefix)
    app.include_router(encerramento.router, prefix=prefix)
    app.include_router(acervo.router, prefix=prefix)
    app.include_router(estudio.router, prefix=prefix)
    app.include_router(decks.router, prefix=prefix)
    app.include_router(admin_audit.router, prefix=prefix)

@app.get("/health", tags=["Sistema"])
def health_check():
    return {
        "status": "online",
        "service": "backend",
        "version": "1.0.0"
    }

@app.get("/health/ready", tags=["Sistema"])
def readiness_check():
    """
    Verificação aprofundada de prontidão operacional.
    Testa conectividade com PostgreSQL/Supabase e Storage sem expor credenciais.
    """
    from backend.app.database import get_supabase_admin
    sb = get_supabase_admin()
    checks = {
        "database": False,
        "storage": False
    }

    try:
        res = sb.table("perfis").select("id").limit(1).execute()
        checks["database"] = True
    except Exception:
        checks["database"] = False

    try:
        buckets = sb.storage.list_buckets()
        checks["storage"] = True
    except Exception:
        checks["storage"] = False

    all_ready = all(checks.values())
    status_code = 200 if all_ready else 503
    return JSONResponse(
        status_code=status_code,
        content={
            "status": "ready" if all_ready else "degraded",
            "service": "backend",
            "dependencies": checks,
            "version": "1.0.0"
        }
    )

# Montar o endpoint MCP Streamable HTTP se o FastMCP expuser app ASGI
try:
    if hasattr(mcp, "streamable_http_app"):
        app.mount("/mcp", mcp.streamable_http_app())
    elif hasattr(mcp, "asgi_app"):
        app.mount("/mcp", mcp.asgi_app())
except Exception as e:
    print(f"[Aviso] Montagem direta do MCP ASGI: {e}")

@app.get("/", tags=["Sistema"])
def root():
    return {
        "message": "API da Plataforma RAG com Ontologia operacional.",
        "docs": "/docs",
        "health": "/health",
        "mcp": "/mcp"
    }
