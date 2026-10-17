"""
Rotas Administrativas de Auditoria, Alertas de Segurança e Governança Operacional (Etapa 9)
Acesso estritamente restrito a administradores e sócios da firma (require_admin_or_socio).
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status, Response
from fastapi.responses import PlainTextResponse
from typing import Dict, Any, Optional, List
from datetime import datetime

from backend.app.auth import require_admin_or_socio
from backend.app.services.audit_service import audit_service
from backend.app.services.reconciliation_service import reconciliation_service
from backend.app import database
from backend.app.schemas.admin_audit import (
    AuditListResponse,
    AuditStatisticsResponse,
    UpdateAlertStatusRequest,
)

router = APIRouter(prefix="/admin", tags=["Administração & Auditoria"])


@router.get("/audit-logs", response_model=AuditListResponse)
async def list_audit_logs(
    acao: Optional[str] = Query(None, description="Filtrar por ação"),
    usuario_id: Optional[str] = Query(None, description="Filtrar por ID do usuário"),
    projeto_id: Optional[str] = Query(None, description="Filtrar por ID do projeto"),
    resultado: Optional[str] = Query(None, description="Filtrar por resultado: sucesso, negado, falha"),
    tipo_recurso: Optional[str] = Query(None, description="Filtrar por tipo de recurso: documento, apresentacao, projeto"),
    data_inicio: Optional[str] = Query(None, description="Data início ISO 8601"),
    data_fim: Optional[str] = Query(None, description="Data fim ISO 8601"),
    termo: Optional[str] = Query(None, description="Busca textual em alvo"),
    page: int = Query(1, ge=1, description="Número da página"),
    page_size: int = Query(20, ge=1, le=100, description="Registros por página"),
    ordenacao: str = Query("desc", description="Ordenação temporal: asc ou desc"),
    current_admin: Dict[str, Any] = Depends(require_admin_or_socio)
):
    """
    Lista registros da trilha de auditoria com paginação estável e filtros combinados.
    Protegido contra varreduras ilimitadas e restrito a administradores e sócios.
    """
    return audit_service.query_logs(
        acao=acao,
        usuario_id=usuario_id,
        projeto_id=projeto_id,
        resultado=resultado,
        tipo_recurso=tipo_recurso,
        data_inicio=data_inicio,
        data_fim=data_fim,
        termo_busca=termo,
        page=page,
        page_size=page_size,
        ordenacao=ordenacao
    )


@router.get("/audit-logs/estatisticas", response_model=AuditStatisticsResponse)
async def get_audit_statistics(
    current_admin: Dict[str, Any] = Depends(require_admin_or_socio)
):
    """
    Retorna métricas consolidadas da trilha de auditoria para o dashboard executivo.
    """
    return audit_service.get_statistics()


@router.get("/audit-logs/export")
async def export_audit_logs(
    acao: Optional[str] = Query(None),
    usuario_id: Optional[str] = Query(None),
    projeto_id: Optional[str] = Query(None),
    resultado: Optional[str] = Query(None),
    data_inicio: Optional[str] = Query(None),
    data_fim: Optional[str] = Query(None),
    limite: int = Query(1000, ge=1, le=5000),
    current_admin: Dict[str, Any] = Depends(require_admin_or_socio)
):
    """
    Exporta a trilha de auditoria em CSV sanitizado contra fórmula injection.
    Gera cabeçalhos de download e registra a própria exportação na trilha.
    """
    solicitante_id = current_admin["id"]
    csv_content = audit_service.export_csv(
        acao=acao,
        usuario_id=usuario_id,
        projeto_id=projeto_id,
        resultado=resultado,
        data_inicio=data_inicio,
        data_fim=data_fim,
        limite=limite,
        solicitante_id=solicitante_id
    )

    filename = f"auditoria_katalisis_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv"
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        }
    )


@router.get("/audit-logs/{event_id}")
async def get_audit_log_detail(
    event_id: int,
    current_admin: Dict[str, Any] = Depends(require_admin_or_socio)
):
    """
    Retorna detalhes completos de um evento específico de auditoria.
    """
    event = audit_service.get_event_by_id(event_id)
    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evento de auditoria não encontrado."
        )
    return event


@router.get("/alerts")
async def list_security_alerts(
    status_alerta: Optional[str] = Query(None, alias="status"),
    severidade: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_admin: Dict[str, Any] = Depends(require_admin_or_socio)
):
    """
    Lista alertas operacionais de segurança gerados pelo motor de detecção.
    """
    sb = database.get_supabase_admin()
    offset = (page - 1) * page_size
    query = sb.table("alertas_seguranca").select("*, alertas_entregas(*)", count="exact")

    if status_alerta:
        query = query.eq("status", status_alerta)
    if severidade:
        query = query.eq("severidade", severidade)

    query = query.order("ultima_ocorrencia", desc=True).range(offset, offset + page_size - 1)
    res = query.execute()

    total = res.count if res.count is not None else len(res.data or [])
    total_pages = (total + page_size - 1) // page_size if total > 0 else 1

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "items": res.data or []
    }


@router.patch("/alerts/{alert_id}/status")
async def update_alert_status(
    alert_id: int,
    payload: UpdateAlertStatusRequest,
    current_admin: Dict[str, Any] = Depends(require_admin_or_socio)
):
    """
    Atualiza o estado de um alerta operacional ('reconhecido', 'resolvido', 'descartado').
    Registra quem efetuou a alteração e o timestamp.
    """
    if payload.status not in ("aberto", "reconhecido", "resolvido", "descartado"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Status inválido. Use 'reconhecido', 'resolvido' ou 'descartado'."
        )

    sb = database.get_supabase_admin()
    agora = datetime.utcnow().isoformat()
    user_id = current_admin["id"]

    update_data: Dict[str, Any] = {
        "status": payload.status,
        "atualizado_em": agora
    }

    if payload.status in ("resolvido", "descartado"):
        update_data["resolvido_por"] = user_id
        update_data["resolvido_em"] = agora

    res = sb.table("alertas_seguranca").update(update_data).eq("id", alert_id).execute()
    if not res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alerta de segurança não encontrado."
        )

    # Registrar evento de auditoria da alteração de status do alerta
    try:
        audit_service.record_event(
            acao="resolucao_alerta",
            alvo=f"alerta_{alert_id}",
            usuario_id=user_id,
            tipo_recurso="alerta_seguranca",
            recurso_id=str(alert_id),
            resultado="sucesso",
            detalhes={"novo_status": payload.status, "notas": payload.notas}
        )
    except Exception:
        pass

    return res.data[0]


@router.get("/reconciliation")
async def get_reconciliation_report(
    projeto_id: Optional[str] = Query(None, description="Filtrar por projeto específico"),
    current_admin: Dict[str, Any] = Depends(require_admin_or_socio)
):
    """
    Executa o diagnóstico de integridade operacional em MODO SOMENTE LEITURA.
    Detecta discrepâncias entre Storage, Banco de dados, Chunks e Acervo Corporativo.
    """
    return reconciliation_service.run_diagnostic(projeto_id=projeto_id)
