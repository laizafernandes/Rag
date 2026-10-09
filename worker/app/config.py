from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional
import os

class WorkerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Supabase
    SUPABASE_URL: str = "http://localhost:54321"
    SUPABASE_SERVICE_ROLE_KEY: str = "service-role-key-placeholder"
    STORAGE_BUCKET_NAME: str = "documentos"

    # PostgreSQL (LightRAG storages)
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

    # Worker Settings
    WORKER_POLL_INTERVAL_SECONDS: int = 3
    WORKER_BATCH_SIZE: int = 2
    WORKING_DIR: str = "./storage"

worker_settings = WorkerSettings()
