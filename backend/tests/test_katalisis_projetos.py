"""
Testes de integração das rotas de projetos Katalisis e controle de acesso.
Garante:
1. Criação de projetos por gerentes/sócios (status 201).
2. Isolamento de acesso: membros têm acesso total, não-membros recebem 403.
3. Painel de projetos em andamento: não-membros veem 'Projeto Restrito' sem nome do cliente e sem título real.
"""
import pytest
from unittest.mock import MagicMock, patch
from uuid import uuid4
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.auth import get_current_user

@pytest.fixture
def client():
    return TestClient(app)

@pytest.fixture
def mock_supabase():
    with patch("backend.app.routes.katalisis_projetos.get_supabase_admin") as mock:
        client_mock = MagicMock()
        mock.return_value = client_mock
        yield client_mock

def test_painel_resumo(client, mock_supabase):
    app.dependency_overrides[get_current_user] = lambda: {
        "id": "00000000-0000-0000-0000-000000000001",
        "email": "marina@katalisis.com.br",
        "papel": "gerente"
    }
    # Mock contagens
    mock_supabase.table().select().eq().execute.return_value.count = 8
    mock_supabase.table().select().execute.return_value.count = 1042

    response = client.get("/api/v1/painel/resumo")
    assert response.status_code == 200
    data = response.json()
    assert "projetos_em_andamento" in data
    assert "acervo_projetos_total" in data
    assert "oportunidades_no_funil" in data

def test_painel_projetos_mascaramento_para_nao_membros(client, mock_supabase):
    user_id = "00000000-0000-0000-0000-000000000099"
    app.dependency_overrides[get_current_user] = lambda: {
        "id": user_id,
        "email": "visitante@katalisis.com.br",
        "papel": "consultor"
    }

    proj_id_1 = str(uuid4())
    proj_id_2 = str(uuid4())

    # Mock retorno da lista de projetos
    projs_mock = MagicMock()
    projs_mock.data = [
        {
            "id": proj_id_1,
            "codinome": "Projeto Alpha",
            "titulo": "Entrada no mercado de biometano",
            "cliente": "Distribuidora Sudeste",
            "setor": "Energia",
            "tipo": "Crescimento",
            "natureza": "Tamanho de Mercado"
        },
        {
            "id": proj_id_2,
            "codinome": "Projeto Beta",
            "titulo": "Pricing Dinâmico",
            "cliente": "Agro Global",
            "setor": "Agronegócio",
            "tipo": "Competitividade",
            "natureza": "Pricing"
        }
    ]

    # Mock perfil do visitante (consultor comum)
    perfil_mock = MagicMock()
    perfil_mock.data = [{"papel": "consultor"}]

    # Mock membros: visitante só é membro do proj_id_1
    membros_mock = MagicMock()
    membros_mock.data = [{"projeto_id": proj_id_1}]

    def table_router(table_name):
        t_mock = MagicMock()
        if table_name == "projetos":
            t_mock.select().eq().order().execute.return_value = projs_mock
        elif table_name == "perfis":
            t_mock.select().eq().execute.return_value = perfil_mock
        elif table_name == "projeto_membros":
            t_mock.select().eq().execute.return_value = membros_mock
        return t_mock

    mock_supabase.table.side_effect = table_router

    response = client.get("/api/v1/painel/projetos-andamento")
    assert response.status_code == 200
    projetos = response.json()
    assert len(projetos) == 2

    # proj_id_1 o usuário é membro: vê dados reais
    p1 = next(p for p in projetos if p["id"] == proj_id_1)
    assert p1["is_membro"] is True
    assert p1["codinome"] == "Projeto Alpha"
    assert p1["cliente"] == "Distribuidora Sudeste"

    # proj_id_2 o usuário NÃO é membro: vê mascarado
    p2 = next(p for p in projetos if p["id"] == proj_id_2)
    assert p2["is_membro"] is False
    assert p2["codinome"] == "Projeto Restrito"
    assert p2["cliente"] is None
    assert p2["titulo"] is None

def test_criar_e_obter_projeto(client, mock_supabase):
    user_id = "00000000-0000-0000-0000-000000000001"
    app.dependency_overrides[get_current_user] = lambda: {
        "id": user_id,
        "email": "socio@katalisis.com.br",
        "papel": "socio"
    }
    proj_id = str(uuid4())
    novo_proj_db = {
        "id": proj_id,
        "codinome": "Projeto Teste Delta",
        "titulo": "Expansão de Varejo Farma",
        "cliente": "Rede Drogarias Brasil",
        "setor": "Varejo & Saúde",
        "tipo": "Crescimento",
        "natureza": "Tamanho de Mercado",
        "escopo": "Mapear potencial de expansão no Nordeste",
        "hipotese": "Crescimento sustentável via lojas de conveniência",
        "perguntas": ["Qual o market share atual?", "Quais os canais prioritários?"],
        "inicio": None,
        "fim": None,
        "status": "andamento",
        "criado_por": user_id,
        "criado_em": "2026-10-10T14:00:00+00:00"
    }

    insert_mock = MagicMock()
    insert_mock.data = [novo_proj_db]
    select_mock = MagicMock()
    select_mock.data = [novo_proj_db]

    perfil_socio = MagicMock()
    perfil_socio.data = [{"papel": "socio"}]

    def table_router(table_name):
        t_mock = MagicMock()
        if table_name == "projetos":
            t_mock.insert().execute.return_value = insert_mock
            t_mock.select().eq().execute.return_value = select_mock
        elif table_name == "perfis":
            t_mock.select().eq().execute.return_value = perfil_socio
        elif table_name == "projeto_membros":
            t_mock.insert().execute.return_value = MagicMock()
            t_mock.select().eq().execute.return_value = MagicMock(data=[])
        return t_mock

    mock_supabase.table.side_effect = table_router

    payload = {
        "codinome": "Projeto Teste Delta",
        "titulo": "Expansão de Varejo Farma",
        "cliente": "Rede Drogarias Brasil",
        "setor": "Varejo & Saúde",
        "tipo": "Crescimento",
        "natureza": "Tamanho de Mercado",
        "escopo": "Mapear potencial de expansão no Nordeste",
        "hipotese": "Crescimento sustentável via lojas de conveniência",
        "perguntas": ["Qual o market share atual?", "Quais os canais prioritários?"]
    }
    create_res = client.post("/api/v1/projetos", json=payload)
    assert create_res.status_code == 201
    proj_data = create_res.json()
    assert proj_data["codinome"] == "Projeto Teste Delta"

    # Sócio consegue ler
    get_res = client.get(f"/api/v1/projetos/{proj_id}")
    assert get_res.status_code == 200
    assert get_res.json()["cliente"] == "Rede Drogarias Brasil"

def test_acesso_bloqueado_para_nao_membro(client, mock_supabase):
    user_id = "00000000-0000-0000-0000-000000000099"
    target_proj_id = str(uuid4())

    app.dependency_overrides[get_current_user] = lambda: {
        "id": user_id,
        "email": "estranho@katalisis.com.br",
        "papel": "consultor"
    }

    # Perfil: consultor comum
    perfil_mock = MagicMock()
    perfil_mock.data = [{"papel": "consultor"}]

    # Membro: não pertence ao projeto
    membro_vazio = MagicMock()
    membro_vazio.data = []

    def table_router(table_name):
        t_mock = MagicMock()
        if table_name == "perfis":
            t_mock.select().eq().execute.return_value = perfil_mock
        elif table_name == "projeto_membros":
            t_mock.select().eq().eq().execute.return_value = membro_vazio
        return t_mock

    mock_supabase.table.side_effect = table_router

    res = client.get(f"/api/v1/projetos/{target_proj_id}")
    assert res.status_code == 403
    assert "Acesso restrito" in res.json()["detail"]
