import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)

def test_file_upload_size_limit_exceeded():
    """Valida rejeição de arquivos que excedem o tamanho máximo permitido (50MB) com HTTP 413."""
    with patch("backend.app.routes.documents.get_supabase_admin") as mock_sb:
        mock_client = MagicMock()
        mock_sb.return_value = mock_client
        mock_client.table().select().eq().eq().execute.return_value.data = [{"id": "proj-uuid"}]

        # Cria payload simulado de 51 MB
        large_content = b"x" * (51 * 1024 * 1024)
        files = {"file": ("video_reuniao_pesado.mp4", large_content, "video/mp4")}

        response = client.post(
            "/projects/00000000-0000-0000-0000-000000000001/documents/upload",
            files=files,
            headers={"Authorization": "Bearer mock-test-token-00000000-0000-0000-0000-000000000001"}
        )

        assert response.status_code == 413
        assert "excede o limite máximo permitido" in response.json()["detail"]

def test_rate_limiter_blocks_abusive_requests():
    """Valida retorno de HTTP 429 quando limite de requisições por minuto é ultrapassado."""
    # Obter o middleware de rate limiting instalado no app
    rate_limiter = None
    for middleware in app.user_middleware:
        if "InMemoryRateLimiterMiddleware" in str(middleware.cls):
            pass

    # Fazer requisições rápidas usando um token específico até acionar o limite
    headers = {"Authorization": "Bearer token-stress-tester-123"}
    triggered_429 = False

    with patch("backend.app.routes.projects.get_supabase_admin") as mock_sb:
        mock_client = MagicMock()
        mock_sb.return_value = mock_client
        mock_client.table().select().order().limit().execute.return_value.data = []

        for _ in range(130):
            res = client.get("/projects", headers=headers)
            if res.status_code == 429:
                triggered_429 = True
                assert "Limite de requisições excedido" in res.json()["detail"]
                assert "Retry-After" in res.headers
                break

    assert triggered_429 is True
