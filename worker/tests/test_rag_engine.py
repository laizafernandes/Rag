import pytest
from worker.app.rag_engine import LightRAGEngine

@pytest.mark.asyncio
async def test_load_ontology_entities():
    engine = LightRAGEngine()
    expected = ["Cliente", "Setor", "Tema", "Natureza", "Método", "Entregável", "Recomendação", "Indicador", "Concorrente"]
    for entity in expected:
        assert entity in engine.entity_types

@pytest.mark.asyncio
async def test_workspace_isolation():
    engine = LightRAGEngine()
    proj1 = "11111111-0000-0000-0000-000000000001"
    proj2 = "22222222-0000-0000-0000-000000000002"

    rag1 = engine.get_or_create_rag(proj1)
    rag2 = engine.get_or_create_rag(proj2)

    assert rag1 != rag2
    assert rag1.workspace != rag2.workspace
    assert "11111111_0000_0000_0000_000000000001" in rag1.workspace
    assert "22222222_0000_0000_0000_000000000002" in rag2.workspace

@pytest.mark.asyncio
async def test_indexing_and_querying():
    engine = LightRAGEngine()
    proj_id = "test-proj-rag-1"
    doc_text = "O engenheiro Carlos Souza (Pessoa) da Engenharia (Área) opera a Caldeira B4 (Equipamento)."

    await engine.index_document(proj_id, doc_text)
    response = await engine.query(proj_id, "Quem opera a Caldeira B4?", mode="mix")

    assert response is not None
    assert "proj_test_proj_rag_1" in response or "Workspace" in response
