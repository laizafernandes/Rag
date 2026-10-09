from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.app.config import settings
from backend.app.routes import projects, documents, query, api_keys, entities
from backend.app.mcp_server import mcp

app = FastAPI(
    title="Plataforma RAG com Ontologia - Backend",
    version="1.0.0",
    description="Backend FastAPI com Supabase, LightRAG e servidor FastMCP"
)

# Configuração de CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rotas de negócio
app.include_router(projects.router)
app.include_router(documents.router)
app.include_router(query.router)
app.include_router(api_keys.router)
app.include_router(entities.router)

@app.get("/health", tags=["Sistema"])
def health_check():
    return {
        "status": "online",
        "service": "backend",
        "version": "1.0.0"
    }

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
