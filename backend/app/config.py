from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Supabase
    SUPABASE_URL: str = "http://localhost:54321"
    SUPABASE_ANON_KEY: str = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJyb2xlIjoiYW5vbiIsImlhdCI6MTYwMDAwMDAwMH0.placeholder"
    SUPABASE_SERVICE_ROLE_KEY: str = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJyb2xlIjoic2VydmljZV9yb2xlIiwiaWF0IjoxNjAwMDAwMDAwfQ.placeholder"
    STORAGE_BUCKET_NAME: str = "documentos"
    DECKS_STORAGE_BUCKET_NAME: str = "apresentacoes"

    # PostgreSQL (Direct connection for LightRAG storages)
    POSTGRES_DATABASE_URL: Optional[str] = None
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_DB: str = "postgres"

    # Neo4j AuraDB
    NEO4J_URI: str = "neo4j+s://your-instance.databases.neo4j.io"
    NEO4J_USERNAME: str = "neo4j"
    NEO4J_PASSWORD: str = "your-password"

    # LLM & Embeddings
    OPENAI_API_KEY: Optional[str] = "placeholder-key"
    ANTHROPIC_API_KEY: Optional[str] = None
    LLM_MODEL: str = "gpt-4o-mini"
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    EMBEDDING_DIM: int = 1536

    # Server Network
    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8000
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    # Ingestion Worker
    WORKER_POLL_INTERVAL_SECONDS: int = 3
    WORKER_BATCH_SIZE: int = 2

    # Segurança & Resiliência
    ENVIRONMENT: str = "development"
    MAX_UPLOAD_SIZE_MB: int = 50
    RATE_LIMIT_PER_MINUTE: int = 120

    # JEV (TypeSafe AI) - Camada de Decisão Estruturada e Classificação
    TYPESAFE_AI_API_KEY: Optional[str] = None
    TYPESAFE_AI_BASE_URL: str = "https://api.typesafe.ai/v1"
    TYPESAFE_AI_TIMEOUT_SECONDS: float = 8.0
    TYPESAFE_AI_MAX_RETRIES: int = 2
    TYPESAFE_AI_MODEL: str = "typesafe-classifier-v1"

    # Apresentações Executivas (PPTX) & Templates Katalisis
    TEMPLATES_DIR: str = "templates/decks"
    DECKS_OUTPUT_DIR: str = "storage/decks"
    MAX_DECK_SLIDES: int = 30

    @property
    def MAX_UPLOAD_SIZE_BYTES(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

settings = Settings()

