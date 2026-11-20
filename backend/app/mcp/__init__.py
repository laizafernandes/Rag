"""
Pacote modular de extensões MCP (Model Context Protocol) da Plataforma Katalisis.

Organiza de forma desacoplada:
- schemas.py: Validação rigorosa de entradas/saídas com Pydantic v2.
- security.py: Autenticação via API Key (reutilizando regras oficiais) + trilha de auditoria.
- tools_projetos.py: Briefing executivo de projeto e busca híbrida + síntese executiva.
- tools_acervo.py: Busca no Acervo Corporativo (zona='acervo') e recomendação de casos semelhantes.
- tools_decks.py: Listagem e inspeção estruturada de apresentações executivas versionadas.
- resources.py: Resources (ontologia, templates) e Prompts guiados oficiais do protocolo MCP.
- registry.py: Registro idempotente na instância FastMCP principal.
"""

from backend.app.mcp.registry import register_katalisis_mcp_extensions

__all__ = ["register_katalisis_mcp_extensions"]
