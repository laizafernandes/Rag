import pytest
from unittest.mock import patch, MagicMock
from backend.app.database import get_supabase_client, get_supabase_admin
from backend.app.config import settings

def test_get_supabase_client_uses_anon_key_and_not_service_role():
    """Garante que o cliente do usuário use SUPABASE_ANON_KEY como base e NUNCA a service_role."""
    with patch("backend.app.database.create_client") as mock_create:
        mock_instance = MagicMock()
        mock_create.return_value = mock_instance

        token = "test-user-jwt"
        client = get_supabase_client(access_token=token)

        # 1. Deve chamar create_client com SUPABASE_URL e SUPABASE_ANON_KEY
        mock_create.assert_called_once_with(settings.SUPABASE_URL, settings.SUPABASE_ANON_KEY)

        # 2. Não pode usar a SUPABASE_SERVICE_ROLE_KEY
        called_url, called_key = mock_create.call_args[0]
        assert called_key != settings.SUPABASE_SERVICE_ROLE_KEY, "FALHA: Cliente do usuário foi instanciado com service_role_key!"
        assert called_key == settings.SUPABASE_ANON_KEY

        # 3. Deve aplicar o JWT do usuário no cabeçalho PostgREST
        mock_instance.postgrest.auth.assert_called_once_with(token)

def test_get_supabase_admin_uses_service_role():
    """Garante que o cliente administrativo do backend use SUPABASE_SERVICE_ROLE_KEY."""
    with patch("backend.app.database.create_client") as mock_create:
        get_supabase_admin()
        mock_create.assert_called_once_with(settings.SUPABASE_URL, settings.SUPABASE_SERVICE_ROLE_KEY)
