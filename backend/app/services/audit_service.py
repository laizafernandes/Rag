"""
Serviço Centralizado de Auditoria e Rastreabilidade Administrativa (Etapa 9)
Padroniza persistência, imutabilidade, sanitização contra vazamento de credenciais,
consultas filtradas com paginação e exportação segura em CSV.
"""

import io
import csv
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List
from backend.app import database

# Chaves proibidas em metadados para evitar vazamento de credenciais e segredos
SENSITIVE_KEYS = {
    "token", "access_token", "refresh_token", "password", "senha", 
    "secret", "api_key", "authorization", "bearer", "private_key",
    "jwt", "encryption_key"
}


def sanitize_audit_metadata(metadata: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Remove recursivamente quaisquer chaves sensíveis dos metadados de auditoria.
    Garante conformidade com LGPD e previne vazamento de credenciais na trilha.
    """
    if not metadata or not isinstance(metadata, dict):
        return {}
    
    clean: Dict[str, Any] = {}
    for k, v in metadata.items():
        k_lower = str(k).lower().strip()
        if any(sens in k_lower for sens in SENSITIVE_KEYS):
            clean[k] = "[REDACTED]"
        elif isinstance(v, dict):
            clean[k] = sanitize_audit_metadata(v)
        elif isinstance(v, (str, int, float, bool)) or v is None:
            clean[k] = v
        elif isinstance(v, list):
            clean[k] = [
                sanitize_audit_metadata(item) if isinstance(item, dict) else item
                for item in v
            ]
        else:
            clean[k] = str(v)
    return clean


def sanitize_csv_cell(value: Any) -> str:
    """
    Higieniza células para prevenir ataques de CSV Formula Injection (CWE-1236).
    Se o valor começar com =, +, -, @, tab ou cr, prefixa com apóstrofo (').
    """
    if value is None:
        return ""
    s = str(value)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{s}"
    return s


class AuditService:
    def __init__(self):
        pass

    def record_event(
        self,
        acao: str,
        alvo: str,
        usuario_id: Optional[str] = None,
        projeto_id: Optional[str] = None,
        tipo_recurso: Optional[str] = None,
        recurso_id: Optional[str] = None,
        resultado: str = "sucesso",
        request_id: Optional[str] = None,
        detalhes: Optional[Dict[str, Any]] = None,
        supabase_client = None
    ) -> Dict[str, Any]:
        """
        Grava um evento estruturado e sanitizado na tabela de auditoria.
        Dispara avaliação de regras de segurança quando aplicável.
        """
        sb = supabase_client or database.get_supabase_admin()
        clean_detalhes = sanitize_audit_metadata(detalhes)

        # Se houver projeto_id ou documento_id em detalhes e os argumentos forem None, propaga
        if not projeto_id and "projeto_id" in clean_detalhes:
            projeto_id = str(clean_detalhes["projeto_id"])
        if not recurso_id:
            if "documento_id" in clean_detalhes:
                recurso_id = str(clean_detalhes["documento_id"])
                tipo_recurso = tipo_recurso or "documento"
            elif "deck_id" in clean_detalhes:
                recurso_id = str(clean_detalhes["deck_id"])
                tipo_recurso = tipo_recurso or "apresentacao"

        payload = {
            "usuario_id": usuario_id,
            "acao": acao,
            "alvo": alvo,
            "projeto_id": projeto_id,
            "tipo_recurso": tipo_recurso,
            "recurso_id": recurso_id,
            "resultado": resultado,
            "request_id": request_id,
            "detalhes": clean_detalhes,
        }

        try:
            res = sb.table("auditoria").insert(payload).execute()
            inserted = res.data[0] if res.data else payload

            # Disparo assíncrono/reativo do motor de alertas se o resultado for 'negado' ou ação crítica
            try:
                from backend.app.services.security_alert_engine import security_alert_engine
                security_alert_engine.evaluate_audit_event(inserted)
            except Exception:
                # Falha no motor de alerta nunca deve anular ou falhar o registro de auditoria
                pass

            return inserted
        except Exception as e:
            # Em conformidade com o critério: registrar falhas de persistência de forma visível
            import logging
            logging.getLogger("rag_platform.audit").error(f"FALHA CRÍTICA AO GRAVAR AUDITORIA: {e}")
            raise e

    def query_logs(
        self,
        acao: Optional[str] = None,
        usuario_id: Optional[str] = None,
        projeto_id: Optional[str] = None,
        resultado: Optional[str] = None,
        tipo_recurso: Optional[str] = None,
        data_inicio: Optional[str] = None,
        data_fim: Optional[str] = None,
        termo_busca: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
        ordenacao: str = "desc"
    ) -> Dict[str, Any]:
        """
        Consulta paginada e filtrada de eventos de auditoria com ordenação estável.
        """
        sb = database.get_supabase_admin()
        page = max(1, page)
        page_size = max(1, min(page_size, 100))
        offset = (page - 1) * page_size

        query = sb.table("auditoria").select("*, perfis(id, nome, cargo, papel)", count="exact")

        if acao:
            query = query.eq("acao", acao)
        if usuario_id:
            query = query.eq("usuario_id", usuario_id)
        if projeto_id:
            query = query.eq("projeto_id", projeto_id)
        if resultado:
            query = query.eq("resultado", resultado)
        if tipo_recurso:
            query = query.eq("tipo_recurso", tipo_recurso)
        if data_inicio:
            query = query.gte("em", data_inicio)
        if data_fim:
            query = query.lte("em", data_fim)
        if termo_busca:
            query = query.ilike("alvo", f"%{termo_busca}%")

        order_desc = (ordenacao.lower() == "desc")
        query = query.order("em", desc=order_desc).order("id", desc=order_desc)
        query = query.range(offset, offset + page_size - 1)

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

    def get_event_by_id(self, event_id: int) -> Optional[Dict[str, Any]]:
        """Busca detalhe de um evento de auditoria pelo ID."""
        sb = database.get_supabase_admin()
        res = sb.table("auditoria").select("*, perfis(id, nome, cargo, papel)").eq("id", event_id).execute()
        return res.data[0] if res.data else None

    def export_csv(
        self,
        acao: Optional[str] = None,
        usuario_id: Optional[str] = None,
        projeto_id: Optional[str] = None,
        resultado: Optional[str] = None,
        data_inicio: Optional[str] = None,
        data_fim: Optional[str] = None,
        limite: int = 1000,
        solicitante_id: Optional[str] = None
    ) -> str:
        """
        Exporta trilha de auditoria em CSV sanitizado contra fórmula injection.
        Registra a própria ação de exportação na trilha.
        """
        sb = database.get_supabase_admin()
        limite = max(1, min(limite, 5000))

        query = sb.table("auditoria").select("*, perfis(nome, cargo, papel)").order("em", desc=True).limit(limite)

        if acao:
            query = query.eq("acao", acao)
        if usuario_id:
            query = query.eq("usuario_id", usuario_id)
        if projeto_id:
            query = query.eq("projeto_id", projeto_id)
        if resultado:
            query = query.eq("resultado", resultado)
        if data_inicio:
            query = query.gte("em", data_inicio)
        if data_fim:
            query = query.lte("em", data_fim)

        res = query.execute()
        records = res.data or []

        output = io.StringIO()
        writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)

        # Cabeçalho do CSV
        writer.writerow([
            "ID", "Data/Hora (UTC)", "Acao", "Resultado", "Alvo", 
            "Usuario_ID", "Usuario_Nome", "Usuario_Email", 
            "Projeto_ID", "Tipo_Recurso", "Recurso_ID", "Request_ID", "Detalhes"
        ])

        for r in records:
            perfil = r.get("perfis") or {}
            nome_usuario = perfil.get("nome", "")
            email_usuario = perfil.get("email", "")

            writer.writerow([
                sanitize_csv_cell(r.get("id")),
                sanitize_csv_cell(r.get("em")),
                sanitize_csv_cell(r.get("acao")),
                sanitize_csv_cell(r.get("resultado")),
                sanitize_csv_cell(r.get("alvo")),
                sanitize_csv_cell(r.get("usuario_id")),
                sanitize_csv_cell(nome_usuario),
                sanitize_csv_cell(email_usuario),
                sanitize_csv_cell(r.get("projeto_id")),
                sanitize_csv_cell(r.get("tipo_recurso")),
                sanitize_csv_cell(r.get("recurso_id")),
                sanitize_csv_cell(r.get("request_id")),
                sanitize_csv_cell(str(r.get("detalhes") or {}))
            ])

        # Auto-registro da exportação
        try:
            self.record_event(
                acao="exportacao_auditoria",
                alvo="arquivo_csv_auditoria",
                usuario_id=solicitante_id,
                projeto_id=projeto_id,
                tipo_recurso="relatorio_auditoria",
                resultado="sucesso",
                detalhes={"total_registros_exportados": len(records), "limite": limite}
            )
        except Exception:
            pass

        return output.getvalue()

    def get_statistics(self) -> Dict[str, Any]:
        """Calcula agregações e métricas para o dashboard executivo."""
        sb = database.get_supabase_admin()
        
        # Obter todos os registros recentes para cálculo de métricas
        res = sb.table("auditoria").select("id, acao, resultado, em, tipo_recurso").order("em", desc=True).limit(5000).execute()
        records = res.data or []

        total_eventos = len(records)
        total_sucessos = sum(1 for r in records if r.get("resultado") == "sucesso")
        total_negados = sum(1 for r in records if r.get("resultado") == "negado")
        total_falhas = sum(1 for r in records if r.get("resultado") == "falha")
        total_downloads = sum(1 for r in records if r.get("acao") == "download_documento")

        eventos_por_acao: Dict[str, int] = {}
        for r in records:
            acao = r.get("acao") or "desconhecido"
            eventos_por_acao[acao] = eventos_por_acao.get(acao, 0) + 1

        # Eventos nas últimas 24 horas
        agora = datetime.now(timezone.utc)
        eventos_24h = 0
        for r in records:
            em_str = r.get("em")
            if em_str:
                try:
                    dt = datetime.fromisoformat(em_str.replace("Z", "+00:00"))
                    if (agora - dt).total_seconds() <= 86400:
                        eventos_24h += 1
                except Exception:
                    pass

        return {
            "total_eventos": total_eventos,
            "total_sucessos": total_sucessos,
            "total_negados": total_negados,
            "total_falhas": total_falhas,
            "total_downloads": total_downloads,
            "eventos_ultimas_24h": eventos_24h,
            "eventos_por_acao": eventos_por_acao
        }


audit_service = AuditService()
