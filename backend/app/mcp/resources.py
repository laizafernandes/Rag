"""
Resources e Prompts oficiais do Model Context Protocol (MCP) para a Plataforma Katalisis.
Expõe metadados públicos/estáticos da metodologia da consultoria (ontologia oficial e catálogo
de templates de decks) e templates de prompt guiados para assistentes de IA.
Nenhum dado confidencial de clientes é exposto em resources estáticos.
"""

import json
import os
import yaml

from backend.app.schemas.deck import PresentationType
from backend.app.services.deck_renderer import TEMPLATE_FILENAMES


def get_ontologia_resource() -> str:
    """
    Lê a ontologia oficial da Katalisis diretamente de worker/app/prompts/ontology.yaml,
    garantindo fonte única de verdade entre o Worker de Ingestão e o servidor MCP.
    """
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    ontology_path = os.path.join(repo_root, "worker", "app", "prompts", "ontology.yaml")
    try:
        with open(ontology_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        return json.dumps(data, ensure_ascii=False, indent=2)
    except Exception:
        fallback = {
            "entity_types": [
                {"name": name}
                for name in [
                    "Cliente", "Setor", "Tema", "Natureza", "Método",
                    "Entregável", "Recomendação", "Indicador", "Concorrente",
                ]
            ],
            "note": "Fallback estático da ontologia oficial Katalisis.",
        }
        return json.dumps(fallback, ensure_ascii=False, indent=2)


def get_templates_decks_resource() -> str:
    """
    Retorna o catálogo estruturado dos 4 modelos oficiais de apresentação executiva da Katalisis.
    """
    catalogo = [
        {
            "type": PresentationType.PROPOSTA_COMERCIAL.value,
            "name": "Proposta Comercial",
            "template_filename": TEMPLATE_FILENAMES[PresentationType.PROPOSTA_COMERCIAL],
            "expected_sections": ["Capa", "Contexto & Desafio", "Escopo Proposto", "Metodologia", "Equipe & Próximos Passos"],
        },
        {
            "type": PresentationType.KICKOFF.value,
            "name": "Apresentação de Kickoff",
            "template_filename": TEMPLATE_FILENAMES[PresentationType.KICKOFF],
            "expected_sections": ["Capa", "Objetivos & Metas", "Árvore de Hipóteses", "Governança Semanal", "Plano da Semana 1"],
        },
        {
            "type": PresentationType.FOLLOWUP_SEMANAL.value,
            "name": "Follow-up Semanal (Status Report)",
            "template_filename": TEMPLATE_FILENAMES[PresentationType.FOLLOWUP_SEMANAL],
            "expected_sections": ["Capa", "Progresso & Entregas", "Evidências Auditadas", "Riscos & Bloqueios", "Metas da Próxima Semana"],
        },
        {
            "type": PresentationType.ENTREGA_FINAL.value,
            "name": "Entrega Final (Relatório Executivo)",
            "template_filename": TEMPLATE_FILENAMES[PresentationType.ENTREGA_FINAL],
            "expected_sections": ["Capa", "Conclusões Executivas", "Hipóteses Validadas", "Recomendações Estratégicas", "Roadmap de Transição"],
        },
    ]
    return json.dumps({"templates": catalogo}, ensure_ascii=False, indent=2)


def build_briefing_executivo_prompt(project_id: str) -> str:
    """
    Template de prompt MCP para síntese executiva no padrão BLUF da Katalisis.
    """
    pid = (project_id or "").strip() or "<PROJECT_ID>"
    return (
        f"Você é um consultor sênior da Katalisis preparando um briefing executivo para o projeto '{pid}'.\n"
        "Execute o seguinte fluxo utilizando as ferramentas MCP disponíveis:\n"
        f"1. Chame `obter_briefing_projeto(project_id='{pid}', api_key=...)` para entender escopo, hipótese central e maturidade.\n"
        f"2. Chame `busca_hibrida_executiva(project_id='{pid}', pergunta=..., api_key=...)` para validar cada pergunta-chave com evidências auditadas.\n"
        f"3. Chame `listar_decks_projeto(project_id='{pid}', api_key=...)` para verificar a versão mais recente de apresentações.\n"
        "Estruture sua resposta final no padrão BLUF (Bottom Line Up Front), destacando: "
        "(a) Conclusão Executiva, (b) Evidências e KPIs com citação literal da fonte, (c) Lacunas ou conflitos de versão e (d) Próximos passos."
    )


def build_benchmarking_acervo_prompt(setor: str, desafio: str) -> str:
    """
    Template de prompt MCP para cruzamento de um desafio estratégico com o Acervo Corporativo anonimizado.
    """
    setor_limpo = (setor or "").strip() or "Geral"
    desafio_limpo = (desafio or "").strip() or "Diagnóstico estratégico"
    return (
        f"Realize um benchmarking institucional no Acervo Corporativo da Katalisis para o setor '{setor_limpo}' "
        f"focado no desafio: '{desafio_limpo}'.\n"
        "Siga rigorosamente as etapas:\n"
        f"1. Chame `recomendar_projetos_semelhantes(api_key=..., setor='{setor_limpo}')` para identificar casos de referência anonimizados.\n"
        f"2. Chame `buscar_acervo_firma(pergunta='{desafio_limpo}', api_key=..., setor='{setor_limpo}')` para recuperar trechos aprovados (zona='acervo').\n"
        "3. Sintetize: metodologias comprovadas, benchmarks quantitativos, riscos recorrentes e recomendações aplicáveis, "
        "mantendo estritamente a anonimização de clientes."
    )
