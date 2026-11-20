"""
Registro central e idempotente das extensões MCP da Plataforma Katalisis na instância FastMCP.
Garante acoplamento mínimo com backend/app/mcp_server.py e preservação integral das 5 ferramentas legadas.
"""

from typing import Optional
from fastmcp import FastMCP

from backend.app.mcp.security import ApiKeyValidator
from backend.app.mcp import tools_projetos, tools_acervo, tools_decks, resources


def register_katalisis_mcp_extensions(
    mcp_instance: FastMCP,
    validar_api_key: Optional[ApiKeyValidator] = None,
) -> None:
    """
    Registra de forma idempotente as novas ferramentas de domínio Katalisis,
    além dos resources e prompts oficiais do protocolo MCP.
    """
    if getattr(mcp_instance, "_katalisis_extensions_registered", False):
        return

    # --- 1. Ferramentas de Inteligência de Projetos ---
    @mcp_instance.tool()
    def obter_briefing_projeto(project_id: str, api_key: str) -> str:
        """
        Retorna o briefing executivo completo de um projeto autorizado (codinome, setor,
        escopo, hipótese central, perguntas-chave e resumo de documentos e decks).
        """
        return tools_projetos.obter_briefing_projeto(
            project_id=project_id,
            api_key=api_key,
            validator=validar_api_key,
        )

    @mcp_instance.tool()
    async def busca_hibrida_executiva(
        project_id: str,
        pergunta: str,
        api_key: str,
        limite: int = 8,
        usar_reranker: bool = False,
    ) -> str:
        """
        Executa busca híbrida (PostgreSQL FTS + pgvector RRF + Reranker opcional)
        com síntese executiva Katalisis (BLUF, reconciliação de versões e fontes auditadas).
        """
        return await tools_projetos.busca_hibrida_executiva(
            project_id=project_id,
            pergunta=pergunta,
            api_key=api_key,
            limite=limite,
            usar_reranker=usar_reranker,
            validator=validar_api_key,
        )

    # --- 2. Ferramentas do Acervo Corporativo (Memória Institucional Anonimizada) ---
    @mcp_instance.tool()
    async def buscar_acervo_firma(
        pergunta: str,
        api_key: str,
        setor: str = "",
        limite: int = 6,
    ) -> str:
        """
        Consulta o Acervo Corporativo da Katalisis (exclusivamente zona='acervo', documentos
        aprovados e anonimizados). Nunca expõe documentos privados de projetos em andamento.
        """
        return await tools_acervo.buscar_acervo_firma(
            pergunta=pergunta,
            api_key=api_key,
            setor=setor,
            limite=limite,
            validator=validar_api_key,
        )

    @mcp_instance.tool()
    def recomendar_projetos_semelhantes(
        api_key: str,
        setor: str = "",
        tipo: str = "",
        natureza: str = "",
        limite: int = 5,
    ) -> str:
        """
        Recomenda fichas anonimizadas de projetos passados do Acervo da Firma
        ranqueadas por aderência de setor, tipo e natureza.
        """
        return tools_acervo.recomendar_projetos_semelhantes(
            api_key=api_key,
            setor=setor,
            tipo=tipo,
            natureza=natureza,
            limite=limite,
            validator=validar_api_key,
        )

    # --- 3. Ferramentas de Governança de Apresentações Executivas (Decks) ---
    @mcp_instance.tool()
    def listar_decks_projeto(project_id: str, api_key: str) -> str:
        """
        Lista as apresentações executivas (decks PPTX) versionadas de um projeto autorizado,
        incluindo versão, semana, status de revisão humana e contagem de slides.
        """
        return tools_decks.listar_decks_projeto(
            project_id=project_id,
            api_key=api_key,
            validator=validar_api_key,
        )

    @mcp_instance.tool()
    def inspecionar_deck(project_id: str, deck_id: str, api_key: str) -> str:
        """
        Inspeciona o roteiro estruturado slide-a-slide (Action Titles, mensagens-chave,
        evidências, takeaways, alertas e status de revisão) de um deck do projeto.
        """
        return tools_decks.inspecionar_deck(
            project_id=project_id,
            deck_id=deck_id,
            api_key=api_key,
            validator=validar_api_key,
        )

    # --- 4. MCP Resources (Metadados Públicos da Metodologia Katalisis) ---
    @mcp_instance.resource("katalisis://ontologia")
    def recurso_ontologia() -> str:
        """Ontologia oficial de 9 entidades estratégicas da Katalisis (ontology.yaml)."""
        return resources.get_ontologia_resource()

    @mcp_instance.resource("katalisis://templates-decks")
    def recurso_templates_decks() -> str:
        """Catálogo oficial dos 4 modelos de apresentação executiva da Katalisis."""
        return resources.get_templates_decks_resource()

    # --- 5. MCP Prompts (Fluxos Guiados de Consultoria) ---
    @mcp_instance.prompt()
    def briefing_executivo_projeto(project_id: str) -> str:
        """Fluxo guiado para gerar um briefing executivo BLUF de um projeto com evidências."""
        return resources.build_briefing_executivo_prompt(project_id)

    @mcp_instance.prompt()
    def benchmarking_com_acervo(setor: str, desafio: str) -> str:
        """Fluxo guiado para benchmarking estratégico usando o Acervo Corporativo anonimizado."""
        return resources.build_benchmarking_acervo_prompt(setor, desafio)

    setattr(mcp_instance, "_katalisis_extensions_registered", True)
