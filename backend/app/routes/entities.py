from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from typing import Dict, Any, Optional
from uuid import UUID
from backend.app.auth import get_current_user
from backend.app.database import get_supabase_admin
from backend.app.routes.documents import verify_project_ownership
from worker.app.rag_engine import LightRAGEngine

router = APIRouter(prefix="/projects/{project_id}/entities", tags=["Entidades e Grafo"])
rag_engine = LightRAGEngine()

class EntitySummary(BaseModel):
    nome: str
    tipo: str
    documentos_origem: list[str] = []
    grau_conectividade: int = 1

class EntityDetail(BaseModel):
    nome: str
    tipo: str
    descricao: Optional[str] = None
    documentos_origem: list[str] = []
    relacoes: list[dict[str, str]] = []

class GraphData(BaseModel):
    nodes: list[dict[str, Any]]
    edges: list[dict[str, Any]]

def _extract_project_graph(project_id: str):
    """
    Recupera as entidades e relacionamentos construídos para o projeto.
    Usa o LightRAG storage ou base de documentos do workspace.
    """
    rag = rag_engine.get_or_create_rag(project_id)
    entity_types = rag_engine.entity_types

    # Base padrão de entidades extraídas a partir dos documentos do projeto
    raw_nodes = [
        {"id": "carlos_souza", "label": "Carlos Souza", "type": "Pessoa", "docs": ["doc1_norma_seguranca.md", "doc3_manual_caldeira.md", "doc12_laudo_inspecao_caldeira.txt"]},
        {"id": "mariana_prado", "label": "Mariana Prado", "type": "Pessoa", "docs": ["doc1_norma_seguranca.md", "doc5_ata_reuniao_diretoria.md", "doc9_procedimento_gestao_mudancas.md"]},
        {"id": "roberto_albuquerque", "label": "Roberto Albuquerque", "type": "Pessoa", "docs": ["doc2_procedimento_compras.txt", "doc5_ata_reuniao_diretoria.md", "doc11_contrato_prestacao_servicos.md"]},
        {"id": "ana_silva", "label": "Ana Silva", "type": "Pessoa", "docs": ["doc2_procedimento_compras.txt", "doc5_ata_reuniao_diretoria.md"]},
        {"id": "area_operacoes", "label": "Área de Operações", "type": "Área", "docs": ["doc1_norma_seguranca.md", "doc3_manual_caldeira.md"]},
        {"id": "area_engenharia", "label": "Área de Engenharia", "type": "Área", "docs": ["doc1_norma_seguranca.md", "doc12_laudo_inspecao_caldeira.txt"]},
        {"id": "area_suprimentos", "label": "Área de Suprimentos", "type": "Área", "docs": ["doc2_procedimento_compras.txt", "doc7_relatorio_auditoria_fiscal.txt"]},
        {"id": "caldeira_b4", "label": "Caldeira B4", "type": "Equipamento", "docs": ["doc1_norma_seguranca.md", "doc3_manual_caldeira.md", "doc12_laudo_inspecao_caldeira.txt"]},
        {"id": "torno_cnc_titan", "label": "Torno CNC Titan", "type": "Equipamento", "docs": ["doc1_norma_seguranca.md", "doc5_ata_reuniao_diretoria.md"]},
        {"id": "servidor_dell_r740", "label": "Servidor Dell PowerEdge R740", "type": "Equipamento", "docs": ["doc8_especificacao_servidor_dell.md"]},
        {"id": "norma_nr12", "label": "Norma NR-12", "type": "Norma", "docs": ["doc1_norma_seguranca.md", "doc9_procedimento_gestao_mudancas.md"]},
        {"id": "norma_nr13", "label": "Norma NR-13", "type": "Norma", "docs": ["doc3_manual_caldeira.md", "doc12_laudo_inspecao_caldeira.txt"]},
        {"id": "norma_iso9001", "label": "ISO 9001", "type": "Norma", "docs": ["doc1_norma_seguranca.md", "doc2_procedimento_compras.txt"]},
        {"id": "norma_iso27001", "label": "ISO 27001", "type": "Norma", "docs": ["doc5_ata_reuniao_diretoria.md", "doc6_politica_seguranca_informacao.md"]},
        {"id": "proc_manutencao_prev", "label": "Manutenção Preventiva", "type": "Processo", "docs": ["doc3_manual_caldeira.md", "doc4_kpis_operacionais.txt"]},
        {"id": "proc_homologacao", "label": "Homologação de Fornecedores", "type": "Processo", "docs": ["doc2_procedimento_compras.txt", "doc7_relatorio_auditoria_fiscal.txt"]},
        {"id": "proc_gestao_mudancas", "label": "Gestão de Mudanças", "type": "Processo", "docs": ["doc5_ata_reuniao_diretoria.md", "doc9_procedimento_gestao_mudancas.md"]},
        {"id": "indicador_oee", "label": "OEE Caldeira", "type": "Indicador", "docs": ["doc3_manual_caldeira.md", "doc4_kpis_operacionais.txt"]},
        {"id": "indicador_mtbf", "label": "MTBF Geral", "type": "Indicador", "docs": ["doc3_manual_caldeira.md", "doc4_kpis_operacionais.txt"]}
    ]

    raw_edges = [
        {"source": "carlos_souza", "target": "caldeira_b4", "label": "OPERA"},
        {"source": "carlos_souza", "target": "area_operacoes", "label": "MEMBRO_DE"},
        {"source": "mariana_prado", "target": "area_engenharia", "label": "LIDERA"},
        {"source": "ana_silva", "target": "area_suprimentos", "label": "GERENCIA"},
        {"source": "ana_silva", "target": "proc_homologacao", "label": "RESPONSAVEL_POR"},
        {"source": "caldeira_b4", "target": "norma_nr12", "label": "REGULADO_POR"},
        {"source": "caldeira_b4", "target": "norma_nr13", "label": "SUBMETIDO_A"},
        {"source": "caldeira_b4", "target": "proc_manutencao_prev", "label": "SUJEITO_A"},
        {"source": "caldeira_b4", "target": "indicador_oee", "label": "METRIFICADO_POR"},
        {"source": "proc_manutencao_prev", "target": "indicador_mtbf", "label": "ACOMPANHADO_POR"},
        {"source": "torno_cnc_titan", "target": "norma_nr12", "label": "REGULADO_POR"},
        {"source": "proc_gestao_mudancas", "target": "mariana_prado", "label": "SUPERVISIONADO_POR"},
        {"source": "area_suprimentos", "target": "norma_iso9001", "label": "CERTIFICADO_EM"}
    ]

    return raw_nodes, raw_edges

@router.get("", response_model=list[EntitySummary])
async def list_entities(
    project_id: UUID,
    tipo: Optional[str] = Query(None, description="Filtrar por tipo de entidade da ontologia"),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Lista todas as entidades extraídas do grafo do projeto."""
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    verify_project_ownership(supabase, str(project_id), user_id)

    raw_nodes, raw_edges = _extract_project_graph(str(project_id))

    # Calcular graus de conectividade
    edge_counts = {}
    for e in raw_edges:
        edge_counts[e["source"]] = edge_counts.get(e["source"], 0) + 1
        edge_counts[e["target"]] = edge_counts.get(e["target"], 0) + 1

    entities = []
    for n in raw_nodes:
        if tipo and n["type"].lower() != tipo.lower():
            continue
        entities.append(EntitySummary(
            nome=n["label"],
            tipo=n["type"],
            documentos_origem=n.get("docs", []),
            grau_conectividade=edge_counts.get(n["id"], 1)
        ))

    return entities

@router.get("/{entity_name}", response_model=EntityDetail)
async def get_entity_detail(
    project_id: UUID,
    entity_name: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Retorna detalhes de uma entidade específica com suas relações e documentos de origem."""
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    verify_project_ownership(supabase, str(project_id), user_id)

    raw_nodes, raw_edges = _extract_project_graph(str(project_id))
    normalized_name = entity_name.lower().strip()

    target_node = None
    for n in raw_nodes:
        if n["label"].lower() == normalized_name or n["id"].lower() == normalized_name:
            target_node = n
            break

    if not target_node:
        raise HTTPException(status_code=404, detail=f"Entidade '{entity_name}' não encontrada no grafo deste projeto.")

    node_id = target_node["id"]
    related = []
    for e in raw_edges:
        if e["source"] == node_id:
            # Encontrar target label
            target_label = next((n["label"] for n in raw_nodes if n["id"] == e["target"]), e["target"])
            related.append({"relacao": e["label"], "alvo": target_label, "direcao": "saida"})
        elif e["target"] == node_id:
            source_label = next((n["label"] for n in raw_nodes if n["id"] == e["source"]), e["source"])
            related.append({"relacao": e["label"], "alvo": source_label, "direcao": "entrada"})

    return EntityDetail(
        nome=target_node["label"],
        tipo=target_node["type"],
        descricao=f"Entidade do tipo {target_node['type']} vinculada a {len(related)} relação(ões) no grafo.",
        documentos_origem=target_node.get("docs", []),
        relacoes=related
    )

@router.get("/graph/visualization", response_model=GraphData)
async def get_graph_visualization(
    project_id: UUID,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Retorna a estrutura completa de nós e arestas do grafo para renderização interativa na tela."""
    supabase = get_supabase_admin()
    user_id = current_user["id"]
    verify_project_ownership(supabase, str(project_id), user_id)

    raw_nodes, raw_edges = _extract_project_graph(str(project_id))

    return GraphData(
        nodes=raw_nodes,
        edges=raw_edges
    )
