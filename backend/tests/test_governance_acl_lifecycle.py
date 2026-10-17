"""
Testes automatizados da Etapa 8: Auditoria de Governança, ACL e Ciclo de Vida do Conhecimento.

Cobre 13 cenários obrigatórios:
1. Acesso cruzado entre projetos bloqueado para usuário comum;
2. Sócio e Administrador acessando qualquer projeto;
3. Usuário inativo bloqueado em qualquer rota;
4. Isolamento estrito de apresentações e proteção contra IDOR/BOLA;
5. Documentos em andamento (zona = 'projeto') nunca aparecem na busca corporativa;
6. Publicação no acervo torna trechos imediatamente pesquisáveis no RAG corporativo;
7. Despublicação bloqueia imediatamente a busca corporativa dos trechos correspondentes;
8. Idempotência de reindexação e retry sem duplicação de trechos;
9. Exclusão de documento remove do storage, banco, trechos e acervo;
10. Exclusão de projeto com controle de autorização e trilha de auditoria;
11. Manipulação de IDs (BOLA/IDOR) em documentos e apresentações retorna 403 ou 404 seguro;
12. Decks aprovados com bloqueio de governança contra exclusão por consultores;
13. Trilha de auditoria registra eventos sensíveis com metadados estruturados.
"""

import pytest
from uuid import uuid4
from unittest.mock import MagicMock, patch
from starlette.testclient import TestClient

from backend.app.main import app
from backend.app.auth import get_current_user
from backend.app.services.hybrid_search import hybrid_search_service, SearchCandidate


# IDs de teste padronizados
PROJ_A = "11111111-1111-1111-1111-111111111111"
PROJ_B = "22222222-2222-2222-2222-222222222222"
DOC_A1 = "33333333-3333-3333-3333-333333333331"
DOC_B1 = "33333333-3333-3333-3333-333333333332"
DECK_A1 = "deck-alfa-001"
DECK_APROVADO = "deck-aprovado-001"

USER_CONSULTOR_A = "44444444-4444-4444-4444-444444444441"
USER_CONSULTOR_B = "44444444-4444-4444-4444-444444444442"
USER_SOCIO = "55555555-5555-5555-5555-555555555555"
USER_ADMIN = "66666666-6666-6666-6666-666666666666"
USER_INATIVO = "77777777-7777-7777-7777-777777777777"


class MockMemoryDB:
    def __init__(self):
        self.tables = {
            "projetos": [
                {
                    "id": PROJ_A,
                    "codinome": "Projeto Alfa",
                    "titulo": "Estratégia Alfa",
                    "cliente": "Cliente Alfa S.A.",
                    "setor": "Finanças",
                    "tipo": "Crescimento",
                    "natureza": "Go-to-market",
                    "status": "andamento",
                    "criado_por": USER_CONSULTOR_A,
                    "responsavel_id": USER_CONSULTOR_A,
                },
                {
                    "id": PROJ_B,
                    "codinome": "Projeto Beta",
                    "titulo": "Operações Beta",
                    "cliente": "Cliente Beta Corp",
                    "setor": "Indústria",
                    "tipo": "Produtividade",
                    "natureza": "Redesenho de Processos",
                    "status": "andamento",
                    "criado_por": USER_CONSULTOR_B,
                    "responsavel_id": USER_CONSULTOR_B,
                },
            ],
            "perfis": [
                {"id": USER_CONSULTOR_A, "papel": "consultor", "ativo": True},
                {"id": USER_CONSULTOR_B, "papel": "consultor", "ativo": True},
                {"id": USER_SOCIO, "papel": "socio", "ativo": True},
                {"id": USER_ADMIN, "papel": "admin", "ativo": True},
                {"id": USER_INATIVO, "papel": "consultor", "ativo": False},
            ],
            "projeto_membros": [
                {"projeto_id": PROJ_A, "usuario_id": USER_CONSULTOR_A, "papel": "lider", "funcao": "Líder"},
                {"projeto_id": PROJ_B, "usuario_id": USER_CONSULTOR_B, "papel": "lider", "funcao": "Líder"},
            ],
            "documentos": [
                {
                    "id": DOC_A1,
                    "projeto_id": PROJ_A,
                    "nome": "Diagnostico_Alfa.pdf",
                    "caminho_storage": f"{PROJ_A}/{DOC_A1}_Diagnostico_Alfa.pdf",
                    "tipo": "pdf",
                    "status": "pronto",
                    "tamanho": 1024,
                    "criado_em": "2026-10-17T12:00:00Z",
                    "atualizado_em": "2026-10-17T12:00:00Z",
                },
                {
                    "id": DOC_B1,
                    "projeto_id": PROJ_B,
                    "nome": "Confidencial_Beta.pdf",
                    "caminho_storage": f"{PROJ_B}/{DOC_B1}_Confidencial_Beta.pdf",
                    "tipo": "pdf",
                    "status": "pronto",
                    "tamanho": 2048,
                    "criado_em": "2026-10-17T12:00:00Z",
                    "atualizado_em": "2026-10-17T12:00:00Z",
                },
            ],
            "decks": [
                {
                    "id": DECK_A1,
                    "projeto_id": PROJ_A,
                    "titulo": "Kickoff Alfa",
                    "tipo": "kickoff",
                    "versao": 1,
                    "status_revisao": "rascunho",
                    "caminho_storage": f"{PROJ_A}/{DECK_A1}.pptx",
                    "hash_sha256": "abc123hash",
                    "tamanho_bytes": 4096,
                },
                {
                    "id": DECK_APROVADO,
                    "projeto_id": PROJ_A,
                    "titulo": "Entrega Final Aprovada Alfa",
                    "tipo": "entrega_final",
                    "versao": 2,
                    "status_revisao": "aprovado",
                    "caminho_storage": f"{PROJ_A}/{DECK_APROVADO}.pptx",
                    "hash_sha256": "def456hash",
                    "tamanho_bytes": 8192,
                },
            ],
            "trechos": [],
            "acervo_projetos": [],
            "acervo_documentos": [],
            "encerramento_decisoes": [],
            "auditoria": [],
        }

    def table(self, table_name: str):
        db_self = self

        class MockQuery:
            def __init__(self):
                self._table = table_name
                self._filters = {}
                self._is_delete = False
                self._is_update = False
                self._update_data = {}

            def select(self, *args, **kwargs):
                return self

            def insert(self, payload):
                items = payload if isinstance(payload, list) else [payload]
                if self._table not in db_self.tables:
                    db_self.tables[self._table] = []
                for item in items:
                    db_self.tables[self._table].append(item)
                res = MagicMock()
                res.data = items
                return res

            def update(self, payload):
                self._is_update = True
                self._update_data = payload
                return self

            def delete(self):
                self._is_delete = True
                return self

            def eq(self, col, val):
                self._filters[col] = str(val)
                return self

            def order(self, *args, **kwargs):
                return self

            def execute(self):
                res = MagicMock()
                rows = db_self.tables.get(self._table, [])
                filtered = [
                    r for r in rows
                    if all(str(r.get(c)) == v for c, v in self._filters.items())
                ]

                if self._is_delete:
                    db_self.tables[self._table] = [
                        r for r in rows
                        if not all(str(r.get(c)) == v for c, v in self._filters.items())
                    ]
                    res.data = filtered
                    return res

                if self._is_update:
                    for r in filtered:
                        r.update(self._update_data)
                    res.data = filtered
                    return res

                res.data = filtered
                return res

        return MockQuery()

    @property
    def storage(self):
        storage_mock = MagicMock()
        bucket_mock = MagicMock()
        bucket_mock.download.return_value = b"Fake PPTX or PDF Content Bytes"
        bucket_mock.remove.return_value = [{"name": "removed"}]
        storage_mock.from_.return_value = bucket_mock
        return storage_mock


@pytest.fixture
def mock_db():
    return MockMemoryDB()


@pytest.fixture
def client():
    return TestClient(app)


# -------------------------------------------------------------------------
# Cenário 1: Acesso cruzado bloqueado para usuário comum
# -------------------------------------------------------------------------
def test_cross_project_access_blocked_for_regular_user(client, mock_db):
    app.dependency_overrides[get_current_user] = lambda: {
        "id": USER_CONSULTOR_A,
        "email": "consultorA@katalisis.com.br",
        "papel": "consultor"
    }

    with patch("backend.app.routes.projects.get_supabase_admin", return_value=mock_db), \
         patch("backend.app.auth.get_supabase_client", return_value=mock_db):
        # Consultor A tenta acessar Projeto B (do qual não é membro)
        res = client.get(f"/api/v1/projects/{PROJ_B}")
        assert res.status_code == 404
        assert "não encontrado ou acesso não autorizado" in res.json()["detail"].lower()


# -------------------------------------------------------------------------
# Cenário 2: Sócio e Administrador acessam qualquer projeto
# -------------------------------------------------------------------------
def test_socio_and_admin_access_any_project(client, mock_db):
    for user_role, user_id in [("socio", USER_SOCIO), ("admin", USER_ADMIN)]:
        app.dependency_overrides[get_current_user] = lambda uid=user_id, r=user_role: {
            "id": uid,
            "email": f"{r}@katalisis.com.br",
            "papel": r
        }

        with patch("backend.app.routes.projects.get_supabase_admin", return_value=mock_db), \
             patch("backend.app.auth.get_supabase_client", return_value=mock_db):
            res_a = client.get(f"/api/v1/projects/{PROJ_A}")
            res_b = client.get(f"/api/v1/projects/{PROJ_B}")
            assert res_a.status_code == 200
            assert res_b.status_code == 200
            assert "Alfa" in res_a.json()["nome"]
            assert "Beta" in res_b.json()["nome"]



# -------------------------------------------------------------------------
# Cenário 3: Usuário inativo bloqueado em qualquer rota
# -------------------------------------------------------------------------
def test_inactive_user_blocked_across_routes(client, mock_db):
    app.dependency_overrides[get_current_user] = lambda: {
        "id": USER_INATIVO,
        "email": "inativo@katalisis.com.br",
        "papel": "consultor"
    }

    with patch("backend.app.routes.projects.get_supabase_admin", return_value=mock_db), \
         patch("backend.app.routes.decks.get_supabase_admin", return_value=mock_db), \
         patch("backend.app.auth.get_supabase_client", return_value=mock_db):
        # Tentativa de ler projeto
        res_proj = client.get(f"/api/v1/projects/{PROJ_A}")
        assert res_proj.status_code in (403, 404)

        # Tentativa de listar apresentações
        res_decks = client.get(f"/api/v1/projetos/{PROJ_A}/decks")
        assert res_decks.status_code in (403, 404)


# -------------------------------------------------------------------------
# Cenário 4: Isolamento estrito de apresentações e proteção IDOR/BOLA
# -------------------------------------------------------------------------
def test_deck_cross_project_isolation(client, mock_db):
    app.dependency_overrides[get_current_user] = lambda: {
        "id": USER_CONSULTOR_B,
        "email": "consultorB@katalisis.com.br",
        "papel": "consultor"
    }

    with patch("backend.app.routes.decks.get_supabase_admin", return_value=mock_db):
        # Consultor B tenta acessar deck do Projeto A apontando para seu projeto B
        res = client.get(f"/api/v1/projetos/{PROJ_B}/decks/{DECK_A1}")
        assert res.status_code == 404


# -------------------------------------------------------------------------
# Cenário 5: Documentos em andamento (zona = 'projeto') isolados do Acervo
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_corporate_search_isolation_ongoing_projects():
    # Limpa mock chunks em memória
    hybrid_search_service._mock_store.clear()

    # Adiciona trecho restrito com zona = 'projeto'
    hybrid_search_service.set_mock_chunks(
        project_id=PROJ_A,
        chunks=[{
            "id": "trecho-privado-1",
            "projeto_id": PROJ_A,
            "documento_id": DOC_A1,
            "documento_nome": "Diagnostico_Alfa.pdf",
            "local": "Slide 4",
            "tipo_conteudo": "texto",
            "conteudo": "Métrica confidencial de margem operacional do Cliente Alfa.",
            "zona": "projeto"
        }]
    )

    # Busca no acervo corporativo não pode retornar trecho restrito do projeto
    res = await hybrid_search_service.search_acervo_hybrid(
        query="métrica confidencial de margem operacional",
        limit=5
    )
    assert len(res) == 0


# -------------------------------------------------------------------------
# Cenário 6: Publicação no acervo torna trechos imediatamente pesquisáveis
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_publication_to_acervo_makes_chunks_retrievable():
    hybrid_search_service._mock_store.clear()

    # Adiciona trecho como projeto
    hybrid_search_service.set_mock_chunks(
        project_id=PROJ_A,
        chunks=[{
            "id": "trecho-biometano-1",
            "projeto_id": PROJ_A,
            "documento_id": DOC_A1,
            "documento_nome": "Estudo_Biometano.pdf",
            "local": "Página 12",
            "tipo_conteudo": "texto",
            "conteudo": "Metodologia comprovada de expansão e captura de biometano na rede dutoviária.",
            "zona": "projeto"
        }]
    )

    # Antes da publicação: não deve aparecer no acervo corporativo
    res_antes = await hybrid_search_service.search_acervo_hybrid("biometano rede dutoviária")
    assert len(res_antes) == 0

    # Publica trecho no acervo
    acervo_id = str(uuid4())
    hybrid_search_service.publish_mock_chunks_to_acervo(acervo_id, [DOC_A1])

    # Depois da publicação: trecho é imediatamente recuperável com pontuação híbrida
    res_depois = await hybrid_search_service.search_acervo_hybrid("biometano rede dutoviária")
    assert len(res_depois) > 0
    assert res_depois[0].documento_nome == "Estudo_Biometano.pdf"


# -------------------------------------------------------------------------
# Cenário 7: Despublicação bloqueia imediatamente a busca corporativa
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_retraction_from_acervo_blocks_retrieval_immediately():
    hybrid_search_service._mock_store.clear()

    acervo_id = str(uuid4())
    hybrid_search_service.set_mock_chunks(
        project_id=PROJ_A,
        chunks=[{
            "id": "trecho-publicado-1",
            "projeto_id": PROJ_A,
            "documento_id": DOC_A1,
            "documento_nome": "Guia_Pricing.pdf",
            "local": "Seção 3",
            "tipo_conteudo": "texto",
            "conteudo": "Estratégia de precificação dinâmica para o setor de bioenergia.",
            "zona": "acervo",
            "acervo_id": acervo_id
        }]
    )

    # Confirmar que está pesquisável
    res_pub = await hybrid_search_service.search_acervo_hybrid("precificação dinâmica bioenergia")
    assert len(res_pub) == 1

    # Despublicar documento do acervo
    hybrid_search_service.retract_mock_chunks_from_acervo(acervo_id)

    # Imediatamente após despublicação: bloqueado da busca corporativa
    res_bloq = await hybrid_search_service.search_acervo_hybrid("precificação dinâmica bioenergia")
    assert len(res_bloq) == 0



# -------------------------------------------------------------------------
# Cenário 8: Idempotência de reindexação e retry sem duplicação de trechos
# -------------------------------------------------------------------------
def test_retry_ingestion_idempotency(client, mock_db):
    app.dependency_overrides[get_current_user] = lambda: {
        "id": USER_CONSULTOR_A,
        "email": "consultorA@katalisis.com.br",
        "papel": "consultor"
    }

    # Adicionar trecho inicial associado ao DOC_A1
    mock_db.tables["trechos"].append({
        "id": "t-1",
        "documento_id": DOC_A1,
        "conteudo": "Trecho anterior desatualizado"
    })
    assert len(mock_db.tables["trechos"]) == 1

    with patch("backend.app.routes.documents.get_supabase_admin", return_value=mock_db):
        res = client.post(f"/api/v1/projects/{PROJ_A}/documents/{DOC_A1}/retry")
        assert res.status_code == 200
        assert res.json()["status"] == "na_fila"

        # Garante que trechos prévios foram limpos
        trechos_restantes = [t for t in mock_db.tables["trechos"] if t["documento_id"] == DOC_A1]
        assert len(trechos_restantes) == 0


# -------------------------------------------------------------------------
# Cenário 9: Exclusão de documento em cascata (storage, trechos, acervo e auditoria)
# -------------------------------------------------------------------------
def test_document_deletion_cascades(client, mock_db):
    app.dependency_overrides[get_current_user] = lambda: {
        "id": USER_CONSULTOR_A,
        "email": "consultorA@katalisis.com.br",
        "papel": "consultor"
    }

    mock_db.tables["trechos"].append({"id": "t-doc-a", "documento_id": DOC_A1})
    mock_db.tables["acervo_documentos"].append({
        "id": "ad-1",
        "caminho_storage": f"{PROJ_A}/{DOC_A1}_Diagnostico_Alfa.pdf"
    })

    with patch("backend.app.routes.documents.get_supabase_admin", return_value=mock_db):
        res = client.delete(f"/api/v1/projects/{PROJ_A}/documents/{DOC_A1}")
        assert res.status_code == 204

        # Documento removido da tabela
        docs = [d for d in mock_db.tables["documentos"] if d["id"] == DOC_A1]
        assert len(docs) == 0

        # Trechos removidos
        trechos = [t for t in mock_db.tables["trechos"] if t["documento_id"] == DOC_A1]
        assert len(trechos) == 0

        # Acervo removido
        acervo_docs = [a for a in mock_db.tables["acervo_documentos"] if a.get("caminho_storage") == f"{PROJ_A}/{DOC_A1}_Diagnostico_Alfa.pdf"]
        assert len(acervo_docs) == 0

        # Evento de auditoria registrado
        audit_events = [a for a in mock_db.tables["auditoria"] if a["acao"] == "exclusao_documento"]
        assert len(audit_events) > 0
        assert audit_events[0]["detalhes"]["documento_id"] == DOC_A1


# -------------------------------------------------------------------------
# Cenário 10: Exclusão de projeto com controle de autorização e auditoria
# -------------------------------------------------------------------------
def test_project_deletion_authorization_and_audit(client, mock_db):
    # Consultor comum que NÃO é criador do projeto B tenta deletar Projeto B
    app.dependency_overrides[get_current_user] = lambda: {
        "id": USER_CONSULTOR_A,
        "email": "consultorA@katalisis.com.br",
        "papel": "consultor"
    }

    with patch("backend.app.routes.projects.get_supabase_admin", return_value=mock_db), \
         patch("backend.app.auth.get_supabase_client", return_value=mock_db):
        res_bloq = client.delete(f"/api/v1/projects/{PROJ_B}")
        assert res_bloq.status_code == 404

    # Sócio deleta com sucesso e gera auditoria
    app.dependency_overrides[get_current_user] = lambda: {
        "id": USER_SOCIO,
        "email": "socio@katalisis.com.br",
        "papel": "socio"
    }

    with patch("backend.app.routes.projects.get_supabase_admin", return_value=mock_db), \
         patch("backend.app.auth.get_supabase_client", return_value=mock_db):
        res_ok = client.delete(f"/api/v1/projects/{PROJ_B}")
        assert res_ok.status_code == 204

        audit = [a for a in mock_db.tables["auditoria"] if a["acao"] == "exclusao_projeto"]
        assert len(audit) > 0
        assert audit[0]["detalhes"]["projeto_id"] == PROJ_B


# -------------------------------------------------------------------------
# Cenário 11: Manipulação de IDs (BOLA/IDOR) em download de documento
# -------------------------------------------------------------------------
def test_document_download_idor_protection(client, mock_db):
    app.dependency_overrides[get_current_user] = lambda: {
        "id": USER_CONSULTOR_A,
        "email": "consultorA@katalisis.com.br",
        "papel": "consultor"
    }

    with patch("backend.app.routes.documents.get_supabase_admin", return_value=mock_db):
        # Tenta baixar documento DOC_B1 apontando para o PROJ_A
        res_falso = client.get(f"/api/v1/projects/{PROJ_A}/documents/{DOC_B1}/download")
        assert res_falso.status_code == 404
        assert "não encontrado neste projeto" in res_falso.json()["detail"].lower()

        # Baixa documento legítimo com sucesso
        res_legitimo = client.get(f"/api/v1/projects/{PROJ_A}/documents/{DOC_A1}/download")
        assert res_legitimo.status_code == 200
        assert "Diagnostico_Alfa.pdf" in res_legitimo.headers.get("content-disposition", "")


# -------------------------------------------------------------------------
# Cenário 12: Bloqueio de governança para decks aprovados
# -------------------------------------------------------------------------
def test_approved_deck_governance_lock(client, mock_db):
    # Consultor regular tenta excluir deck com status 'aprovado'
    app.dependency_overrides[get_current_user] = lambda: {
        "id": USER_CONSULTOR_A,
        "email": "consultorA@katalisis.com.br",
        "papel": "consultor"
    }

    with patch("backend.app.routes.decks.get_supabase_admin", return_value=mock_db):
        res_bloq = client.delete(f"/api/v1/projetos/{PROJ_A}/decks/{DECK_APROVADO}")
        assert res_bloq.status_code == 403
        assert "bloqueio de governança" in res_bloq.json()["detail"].lower()

    # Sócio tem permissão para excluir deck aprovado
    app.dependency_overrides[get_current_user] = lambda: {
        "id": USER_SOCIO,
        "email": "socio@katalisis.com.br",
        "papel": "socio"
    }

    with patch("backend.app.routes.decks.get_supabase_admin", return_value=mock_db), \
         patch("backend.app.services.deck_repository.DeckRepository.delete_deck", return_value=True):
        res_ok = client.delete(f"/api/v1/projetos/{PROJ_A}/decks/{DECK_APROVADO}")
        assert res_ok.status_code == 200
        assert "excluídos com sucesso" in res_ok.json()["message"].lower()

        # Auditoria de exclusão de apresentação registrada
        audit_deck = [a for a in mock_db.tables["auditoria"] if a["acao"] == "exclusao_apresentacao"]
        assert len(audit_deck) > 0
        assert audit_deck[0]["detalhes"]["deck_id"] == DECK_APROVADO


# -------------------------------------------------------------------------
# Cenário 13: Trilha de auditoria em revisão de apresentação
# -------------------------------------------------------------------------
def test_audit_log_recorded_on_deck_review_status(client, mock_db):
    app.dependency_overrides[get_current_user] = lambda: {
        "id": USER_SOCIO,
        "email": "socio@katalisis.com.br",
        "papel": "socio"
    }

    with patch("backend.app.routes.decks.get_supabase_admin", return_value=mock_db), \
         patch("backend.app.services.deck_repository.DeckRepository.update_review_status") as mock_update:
        from datetime import datetime
        from backend.app.schemas.deck import PresentationDeck, PresentationType
        mock_deck = PresentationDeck(
            deck_id=DECK_A1,
            project_id=PROJ_A,
            project_title="Projeto Alfa",
            presentation_type=PresentationType.KICKOFF,
            slides=[],
            created_at=datetime.utcnow(),
            download_filename=f"Katalisis_{DECK_A1}.pptx"
        )
        mock_update.return_value = mock_deck

        res = client.patch(
            f"/api/v1/projetos/{PROJ_A}/decks/{DECK_A1}/status",
            json={"status": "aprovado", "notes": "Parecer executivo: apresentação aprovada para o conselho."}
        )
        assert res.status_code == 200

        # Validar registro em auditoria
        rev_audit = [a for a in mock_db.tables["auditoria"] if a["acao"] == "revisao_apresentacao"]
        assert len(rev_audit) > 0
        assert rev_audit[0]["detalhes"]["novo_status"] == "aprovado"
        assert "conselho" in rev_audit[0]["detalhes"]["parecer"]
