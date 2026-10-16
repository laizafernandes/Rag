"""
Testes unitários para a regra centralizada de autorização de projetos:
verify_project_membership.
Cobre: membro, não membro, sócio, admin, criador (com/sem membro) e projeto inexistente.
Garante retorno HTTP 404 sem vazamento de metadados.
"""

import pytest
from fastapi import HTTPException
from unittest.mock import MagicMock
from backend.app.auth import verify_project_membership


class MockQueryBuilder:
    def __init__(self, data=None):
        self._data = data if data is not None else []
        self._filters = {}

    def select(self, *args, **kwargs):
        return self

    def eq(self, column, value):
        self._filters[column] = str(value)
        return self

    def execute(self):
        res = MagicMock()
        filtered = self._data
        for col, val in self._filters.items():
            filtered = [row for row in filtered if str(row.get(col)) == val]
        res.data = filtered
        return res


class MockSupabaseClient:
    def __init__(self, projetos=None, projeto_membros=None, perfis=None):
        self.projetos = projetos or []
        self.projeto_membros = projeto_membros or []
        self.perfis = perfis or []

    def table(self, table_name: str):
        if table_name == "projetos":
            return MockQueryBuilder(self.projetos)
        elif table_name == "projeto_membros":
            return MockQueryBuilder(self.projeto_membros)
        elif table_name == "perfis":
            return MockQueryBuilder(self.perfis)
        return MockQueryBuilder([])


PROJ_ID = "11111111-1111-1111-1111-111111111111"
USER_CREATOR = "22222222-2222-2222-2222-222222222222"
USER_MEMBER = "33333333-3333-3333-3333-333333333333"
USER_NON_MEMBER = "44444444-4444-4444-4444-444444444444"
USER_SOCIO = "55555555-5555-5555-5555-555555555555"
USER_ADMIN = "66666666-6666-6666-6666-666666666666"


USER_INACTIVE_MEMBER = "77777777-7777-7777-7777-777777777777"
USER_INACTIVE_SOCIO = "88888888-8888-8888-8888-888888888888"


@pytest.fixture
def base_supabase():
    return MockSupabaseClient(
        projetos=[
            {"id": PROJ_ID, "criado_por": USER_CREATOR, "responsavel_id": USER_CREATOR}
        ],
        projeto_membros=[
            {"projeto_id": PROJ_ID, "usuario_id": USER_CREATOR, "papel": "lider"},
            {"projeto_id": PROJ_ID, "usuario_id": USER_MEMBER, "papel": "membro"},
            {"projeto_id": PROJ_ID, "usuario_id": USER_INACTIVE_MEMBER, "papel": "membro"}
        ],
        perfis=[
            {"id": USER_CREATOR, "papel": "consultor", "ativo": True},
            {"id": USER_MEMBER, "papel": "consultor", "ativo": True},
            {"id": USER_NON_MEMBER, "papel": "consultor", "ativo": True},
            {"id": USER_SOCIO, "papel": "socio", "ativo": True},
            {"id": USER_ADMIN, "papel": "admin", "ativo": True},
            {"id": USER_INACTIVE_MEMBER, "papel": "consultor", "ativo": False},
            {"id": USER_INACTIVE_SOCIO, "papel": "socio", "ativo": False},
        ]
    )


def test_membership_active_member(base_supabase):
    """Membro alocado em projeto_membros tem acesso autorizado."""
    proj = verify_project_membership(base_supabase, PROJ_ID, USER_MEMBER)
    assert proj is not None
    assert proj["id"] == PROJ_ID


def test_membership_creator_as_leader(base_supabase):
    """Criador do projeto que é líder em projeto_membros tem acesso autorizado."""
    proj = verify_project_membership(base_supabase, PROJ_ID, USER_CREATOR)
    assert proj is not None
    assert proj["id"] == PROJ_ID


def test_membership_non_member_receives_404(base_supabase):
    """Usuário não membro e não sócio/admin recebe 404 (nunca 403, para não revelar existência)."""
    with pytest.raises(HTTPException) as exc_info:
        verify_project_membership(base_supabase, PROJ_ID, USER_NON_MEMBER)
    assert exc_info.value.status_code == 404
    assert "Projeto não encontrado ou acesso não autorizado" in exc_info.value.detail


def test_membership_partner_socio_has_access(base_supabase):
    """Sócio da firma tem acesso concedido a qualquer projeto, mesmo fora de projeto_membros."""
    proj = verify_project_membership(base_supabase, PROJ_ID, USER_SOCIO)
    assert proj is not None
    assert proj["id"] == PROJ_ID


def test_membership_admin_has_access(base_supabase):
    """Administrador da firma tem acesso concedido a qualquer projeto."""
    proj = verify_project_membership(base_supabase, PROJ_ID, USER_ADMIN)
    assert proj is not None
    assert proj["id"] == PROJ_ID


def test_membership_removed_creator_without_role_denied(base_supabase):
    """
    Garante que não há atalho por criado_por:
    Se o criador for removido de projeto_membros e for consultor comum, ele perde o acesso com 404.
    """
    # Remove o criador da tabela projeto_membros
    base_supabase.projeto_membros = [
        m for m in base_supabase.projeto_membros if m["usuario_id"] != USER_CREATOR
    ]
    with pytest.raises(HTTPException) as exc_info:
        verify_project_membership(base_supabase, PROJ_ID, USER_CREATOR)
    assert exc_info.value.status_code == 404


def test_membership_nonexistent_project(base_supabase):
    """Projeto que não existe no banco retorna 404 idêntico."""
    with pytest.raises(HTTPException) as exc_info:
        verify_project_membership(base_supabase, "00000000-0000-0000-0000-000000000000", USER_MEMBER)
    assert exc_info.value.status_code == 404


def test_membership_inactive_member_receives_404(base_supabase):
    """Membro cadastrado na equipe com perfil inativo (ativo=False) recebe 404."""
    with pytest.raises(HTTPException) as exc_info:
        verify_project_membership(base_supabase, PROJ_ID, USER_INACTIVE_MEMBER)
    assert exc_info.value.status_code == 404


def test_membership_inactive_socio_receives_404(base_supabase):
    """Sócio com perfil inativo (ativo=False) perde o privilégio amplo e recebe 404."""
    with pytest.raises(HTTPException) as exc_info:
        verify_project_membership(base_supabase, PROJ_ID, USER_INACTIVE_SOCIO)
    assert exc_info.value.status_code == 404

