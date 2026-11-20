"""
Camada de segurança, autorização e auditoria operacional para o servidor MCP da Katalisis.
Reutiliza a validação oficial de API Keys (hash SHA-256, expiração, privilégio dinâmico)
e integra cada chamada MCP à trilha de auditoria imutável (AuditService) sem jamais expor credenciais.
"""

import logging
from typing import Any, Callable, Dict, Optional, Tuple
from backend.app.services.audit_service import audit_service

logger = logging.getLogger("rag_platform.mcp")

ApiKeyValidator = Callable[[str, Optional[str]], Tuple[bool, str, Optional[Dict[str, Any]]]]


def _default_validator(api_key: str, project_id: Optional[str] = None) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """Carrega dinamicamente o validador oficial para manter fonte única de verdade."""
    from backend.app.mcp_server import _validar_api_key
    return _validar_api_key(api_key, project_id=project_id)


def record_mcp_audit_event(
    tool_name: str,
    resultado: str,
    project_id: Optional[str] = None,
    key_data: Optional[Dict[str, Any]] = None,
    tipo_recurso: str = "mcp_tool",
    recurso_id: Optional[str] = None,
    detalhes: Optional[Dict[str, Any]] = None,
) -> None:
    """
    Registra a execução ou bloqueio de ferramenta MCP na tabela de auditoria.
    Opera de forma resiliente: falhas de persistência em ambientes offline/mock
    são logadas sem interromper o atendimento legítimo da ferramenta.
    Nunca recebe nem persiste a API Key em texto puro.
    """
    safe_details: Dict[str, Any] = {
        "origem": "mcp",
        "ferramenta": tool_name,
    }
    if key_data:
        if key_data.get("id"):
            safe_details["api_key_id"] = str(key_data["id"])
    if detalhes:
        for k, v in detalhes.items():
            if "key" in str(k).lower() or "token" in str(k).lower() or "secret" in str(k).lower():
                continue
            safe_details[k] = v

    usuario_id = str(key_data["criado_por"]) if key_data and key_data.get("criado_por") else None
    effective_project_id = project_id or (str(key_data["projeto_id"]) if key_data and key_data.get("projeto_id") else None)

    logger.info(
        "MCP tool event",
        extra={
            "mcp_tool": tool_name,
            "resultado": resultado,
            "projeto_id": effective_project_id,
            "api_key_id": safe_details.get("api_key_id"),
        },
    )

    try:
        audit_service.record_event(
            acao=f"mcp.{tool_name}",
            alvo=f"mcp://{tool_name}" + (f"/{effective_project_id}" if effective_project_id else ""),
            usuario_id=usuario_id,
            projeto_id=effective_project_id,
            tipo_recurso=tipo_recurso,
            recurso_id=recurso_id or effective_project_id,
            resultado=resultado,
            detalhes=safe_details,
        )
    except Exception as exc:
        logger.warning(f"Falha não-bloqueante ao gravar auditoria MCP ({tool_name}): {exc}")


def authorize_mcp_call(
    tool_name: str,
    api_key: str,
    project_id: Optional[str] = None,
    validator: Optional[ApiKeyValidator] = None,
    tipo_recurso: str = "mcp_tool",
    recurso_id: Optional[str] = None,
) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """
    Valida a API Key e registra automaticamente tentativas negadas na trilha de auditoria.
    """
    validate_fn = validator or _default_validator
    ok, msg, key_data = validate_fn(api_key, project_id)
    if not ok:
        record_mcp_audit_event(
            tool_name=tool_name,
            resultado="negado",
            project_id=project_id,
            key_data=key_data,
            tipo_recurso=tipo_recurso,
            recurso_id=recurso_id,
            detalhes={"motivo": msg},
        )
        return False, msg, None

    return True, "OK", key_data
