import pytest
from backend.app.main import app
from backend.app.auth import get_current_user

@pytest.fixture(autouse=True)
def override_get_current_user():
    """
    Override padrão de autenticação para a suíte de testes do FastAPI.
    Injeta o usuário autenticado de teste sem precisar de backdoors no código de produção.
    """
    app.dependency_overrides[get_current_user] = lambda: {
        "id": "00000000-0000-0000-0000-000000000001",
        "email": "consultor@katalisis.com.br",
        "role": "authenticated",
        "user_metadata": {"nome": "Marina Costa", "cargo": "Gerente de Projetos"},
        "token": "mock-test-token-00000000-0000-0000-0000-000000000001"
    }
    yield
    app.dependency_overrides.pop(get_current_user, None)
