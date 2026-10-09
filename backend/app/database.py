from supabase import create_client, Client
from backend.app.config import settings

def get_supabase_admin() -> Client:
    """Retorna cliente Supabase com service_role para operações de backend seguras."""
    return create_client(settings.SUPABASE_URL, settings.SUPABASE_SERVICE_ROLE_KEY)

def get_supabase_client(access_token: str | None = None) -> Client:
    """Retorna cliente Supabase com chave anon, opcionalmente com token de autenticação."""
    client = create_client(settings.SUPABASE_URL, settings.SUPABASE_ANON_KEY)
    if access_token:
        client.postgrest.auth(access_token)
    return client
