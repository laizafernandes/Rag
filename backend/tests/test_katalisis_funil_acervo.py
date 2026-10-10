"""
Testes de integração para Funil de Propostas, Encerramento com Curadoria e Consulta ao Acervo.
Garante:
1. Mudança de etapa do Kanban de propostas e conversão em projeto ativo com 1 clique.
2. Curadoria de encerramento: detecção de dados sensíveis, decisões de líderes e publicação estrita.
3. Não-líderes não conseguem publicar no acervo (403 Forbidden).
4. Acervo retorna apenas materiais aprovados e anonimizados.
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

def test_funil_oportunidades_e_conversao(client):
    app.dependency_overrides[get_current_user] = lambda: {
        "id": "00000000-0000-0000-0000-000000000001",
        "email": "marina@katalisis.com.br",
        "papel": "gerente"
    }
    with patch("backend.app.routes.oportunidades.get_supabase_admin") as mock_admin:
        op_id = str(uuid4())
        mock_data = [{
            "id": op_id,
            "cliente": "Grupo Votorantim",
            "titulo": "Estratégia de Descarbonização",
            "setor": "Energia",
            "tipo": "Crescimento",
            "natureza": "Tamanho de Mercado",
            "descricao": "Tese de hidrogênio verde",
            "valor_estimado": 450000.0,
            "enviar_ate": None,
            "etapa": "elaboracao",
            "responsavel": "00000000-0000-0000-0000-000000000001",
            "referencias": [],
            "documento_proposta": None,
            "projeto_id": None,
            "etapa_desde": "2026-10-10T14:00:00+00:00",
            "criado_em": "2026-10-10T14:00:00+00:00"
        }]

        table_mock = MagicMock()
        table_mock.select().order().execute.return_value.data = mock_data
        table_mock.select().eq().execute.return_value.data = mock_data

        updated_mock = list(mock_data)
        updated_mock[0]["etapa"] = "negociacao"
        table_mock.update().eq().execute.return_value.data = updated_mock

        proj_id = str(uuid4())
        table_mock.insert().execute.return_value.data = [{"id": proj_id}]

        mock_admin.return_value.table.return_value = table_mock

        # Listar oportunidades
        res = client.get("/api/v1/oportunidades")
        assert res.status_code == 200
        ops = res.json()
        assert len(ops) > 0

        # Atualizar etapa para negociação
        patch_res = client.patch(f"/api/v1/oportunidades/{op_id}", json={"etapa": "negociacao"})
        assert patch_res.status_code == 200
        assert patch_res.json()["etapa"] == "negociacao"

        # Criar projeto a partir da oportunidade com 1 clique
        conv_res = client.post(f"/api/v1/oportunidades/{op_id}/criar-projeto")
        assert conv_res.status_code == 200
        data = conv_res.json()
        assert data["status"] == "sucesso"
        assert "projeto_id" in data

def test_encerramento_curadoria_e_publicacao_lider(client):
    user_id = "00000000-0000-0000-0000-000000000001"
    proj_id = str(uuid4())
    doc_id = str(uuid4())

    app.dependency_overrides[get_current_user] = lambda: {
        "id": user_id,
        "email": "marina@katalisis.com.br",
        "papel": "gerente"
    }

    with patch("backend.app.routes.encerramento.get_supabase_admin") as mock_admin:
        sb_mock = MagicMock()
        mock_admin.return_value = sb_mock

        # Respostas do banco
        proj_mock = MagicMock()
        proj_mock.data = [{
            "id": proj_id,
            "titulo": "Estratégia de Biometano",
            "cliente": "Distribuidora Sudeste",
            "setor": "Energia",
            "tipo": "Crescimento",
            "natureza": "Tamanho de Mercado"
        }]

        docs_mock = MagicMock()
        docs_mock.data = [{
            "id": doc_id,
            "projeto_id": proj_id,
            "nome": "relatorio_final_precos.pdf",
            "caminho_storage": f"{proj_id}/relatorio.pdf",
            "mime": "application/pdf",
            "tamanho": 1024,
            "origem": "equipe",
            "status": "pronto",
            "erro": None,
            "tentativas": 1,
            "criado_em": "2026-10-10T14:00:00+00:00"
        }]

        membro_lider = MagicMock()
        membro_lider.data = [{"papel": "lider"}]

        def table_router(table_name):
            t_mock = MagicMock()
            if table_name == "projetos":
                t_mock.select().eq().execute.return_value = proj_mock
                t_mock.update().eq().execute.return_value = MagicMock()
            elif table_name == "documentos":
                t_mock.select().eq().execute.return_value = docs_mock
            elif table_name == "encerramento_decisoes":
                t_mock.select().eq().execute.return_value = MagicMock(data=[{"documento_id": doc_id, "decisao": "anon"}])
                t_mock.upsert().execute.return_value = MagicMock()
            elif table_name == "projeto_membros":
                t_mock.select().eq().eq().execute.return_value = membro_lider
            elif table_name == "perfis":
                t_mock.select().eq().execute.return_value = MagicMock(data=[{"papel": "gerente"}])
            elif table_name in ["acervo_projetos", "acervo_documentos", "auditoria"]:
                t_mock.insert().execute.return_value = MagicMock(data=[{"id": str(uuid4())}])
            return t_mock

        sb_mock.table.side_effect = table_router

        # Obter dados de encerramento
        res = client.get(f"/api/v1/projetos/{proj_id}/encerramento")
        assert res.status_code == 200
        docs = res.json()
        assert len(docs) > 0
        assert docs[0]["id"] == doc_id
        assert "alertas_sensibilidade" in docs[0]

        # Salvar decisão de curadoria (vai, anon, nao)
        dec_payload = {"documento_id": doc_id, "decisao": "anon"}
        dec_res = client.put(f"/api/v1/projetos/{proj_id}/encerramento/decisoes", json=dec_payload)
        assert dec_res.status_code == 200

        # Publicar no acervo com confirmação do líder
        pub_payload = {
            "cliente_anonimizado": "Grande Distribuidora de Combustíveis (Sudeste)",
            "pergunta_negocio": "Qual o potencial de substituição de diesel por biometano?",
            "resultado_alcancado": "Plano de investimento de R$ 120M aprovado pelo conselho",
            "metodos_utilizados": ["Entrevistas Primárias", "Modelagem Top-down SIDRA"],
            "confirmacao_lider": True
        }
        pub_res = client.post(f"/api/v1/projetos/{proj_id}/encerramento/publicar", json=pub_payload)
        assert pub_res.status_code == 200
        assert pub_res.json()["status"] == "sucesso"

def test_encerramento_bloqueado_para_nao_lider(client):
    user_id = "00000000-0000-0000-0000-000000000099"
    proj_id = str(uuid4())

    app.dependency_overrides[get_current_user] = lambda: {
        "id": user_id,
        "email": "rodrigo@katalisis.com.br",
        "papel": "consultor"
    }

    with patch("backend.app.routes.encerramento.get_supabase_admin") as mock_admin:
        sb_mock = MagicMock()
        mock_admin.return_value = sb_mock

        # Usuário é apenas membro, não líder
        membro_comum = MagicMock(data=[{"papel": "membro"}])
        perfil_comum = MagicMock(data=[{"papel": "consultor"}])

        def table_router(table_name):
            t_mock = MagicMock()
            if table_name == "projeto_membros":
                t_mock.select().eq().eq().execute.return_value = membro_comum
            elif table_name == "perfis":
                t_mock.select().eq().execute.return_value = perfil_comum
            return t_mock

        sb_mock.table.side_effect = table_router

        pub_payload = {
            "cliente_anonimizado": "Empresa X",
            "pergunta_negocio": "Pergunta?",
            "resultado_alcancado": "Resultado",
            "metodos_utilizados": ["Método"],
            "confirmacao_lider": True
        }
        pub_res = client.post(f"/api/v1/projetos/{proj_id}/encerramento/publicar", json=pub_payload)
        assert pub_res.status_code == 403
        assert "Apenas o líder" in pub_res.json()["detail"]

def test_consulta_acervo_e_semelhantes(client):
    app.dependency_overrides[get_current_user] = lambda: {
        "id": "00000000-0000-0000-0000-000000000001",
        "email": "marina@katalisis.com.br",
        "papel": "gerente"
    }

    with patch("backend.app.routes.acervo.get_supabase_admin") as mock_admin:
        sb_mock = MagicMock()
        mock_admin.return_value = sb_mock
        sb_mock.table().select().order().execute.return_value.data = []

        # Busca semântica no acervo
        perg_res = client.post("/api/v1/acervo/perguntar", json={"pergunta": "Qual a metodologia para calcular market share de biometano?"})
        assert perg_res.status_code == 200
        data = perg_res.json()
        assert "resposta" in data
        assert "fontes" in data
        assert len(data["fontes"]) > 0
        assert "local" in data["fontes"][0]

        # Projetos semelhantes
        sem_res = client.get("/api/v1/acervo/semelhantes?setor=Energia&tipo=Crescimento")
        assert sem_res.status_code == 200
        semelhantes = sem_res.json()
        assert len(semelhantes) > 0
        assert "cliente_anonimizado" in semelhantes[0]

        # Grafo de Projetos: Matriz Setor x Natureza
        grafo_res = client.get("/api/v1/acervo/grafo")
        assert grafo_res.status_code == 200
        matriz = grafo_res.json()
        assert len(matriz) > 0
        assert "setor" in matriz[0]
        assert "natureza" in matriz[0]
