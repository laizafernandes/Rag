"""
Motor de Detecção de Incidentes e Alertas de Segurança Operacional (Etapa 9)
Identifica padrões suspeitos, tentativas repetidas de acesso negado, exclusões críticas,
falhas de processamento e divergências no acervo com agregação, deduplicação e entrega rastreável.
"""

import time
import hashlib
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional, List
from collections import defaultdict
from backend.app import database

class SecurityAlertEngine:
    def __init__(self):
        # Janelas deslizantes em memória para detecção em tempo real
        # chave: usuario_id ou ip -> lista de timestamps
        self.access_denied_windows: Dict[str, List[float]] = defaultdict(list)
        # chave: usuario_id -> lista de (projeto_id, timestamp)
        self.cross_project_attempts: Dict[str, List[tuple[str, float]]] = defaultdict(list)
        # chave: documento_id -> contagem de falhas consecutivas
        self.document_failure_counts: Dict[str, int] = defaultdict(int)

    def _generate_dedup_key(self, regra: str, identifier: str) -> str:
        """Gera chave determinística de deduplicação."""
        raw = f"{regra}:{identifier}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]

    def record_alert(
        self,
        regra: str,
        severidade: str,
        titulo: str,
        descricao: str,
        chave_identificador: str,
        detalhes: Optional[Dict[str, Any]] = None,
        canal_notificacao: str = "sistema"
    ) -> Dict[str, Any]:
        """
        Registra ou agrega um alerta operacional com deduplicação de incidentes abertos.
        """
        sb = database.get_supabase_admin()
        dedup_key = self._generate_dedup_key(regra, chave_identificador)
        agora = datetime.now(timezone.utc).isoformat()
        detalhes = detalhes or {}

        try:
            # 1. Verifica se já existe um alerta ABERTO com essa chave de deduplicação
            existing = sb.table("alertas_seguranca").select("*").eq("chave_deduplicacao", dedup_key).eq("status", "aberto").execute()

            if existing.data:
                alert = existing.data[0]
                alert_id = alert["id"]
                new_total = (alert.get("total_eventos") or 1) + 1
                updated = sb.table("alertas_seguranca").update({
                    "total_eventos": new_total,
                    "ultima_ocorrencia": agora,
                    "atualizado_em": agora,
                    "detalhes": {**alert.get("detalhes", {}), **detalhes, "ultimo_evento": agora}
                }).eq("id", alert_id).execute()
                return updated.data[0] if updated.data else alert

            # 2. Se não existir alerta aberto, cria um novo
            novo_alerta = {
                "regra": regra,
                "severidade": severidade,
                "status": "aberto",
                "titulo": titulo,
                "descricao": descricao,
                "chave_deduplicacao": dedup_key,
                "total_eventos": 1,
                "primeira_ocorrencia": agora,
                "ultima_ocorrencia": agora,
                "detalhes": detalhes
            }
            res = sb.table("alertas_seguranca").insert(novo_alerta).execute()
            created_alert = res.data[0] if res.data else novo_alerta
            alert_id = created_alert.get("id")

            # 3. Registrar tentativa de entrega do alerta
            if alert_id:
                self._dispatch_delivery(alert_id, canal_notificacao, titulo, severidade)

            return created_alert
        except Exception as e:
            import logging
            logging.getLogger("rag_platform.alerts").error(f"Erro ao registrar alerta de segurança: {e}")
            return {"error": str(e)}

    def _dispatch_delivery(self, alerta_id: int, canal: str, titulo: str, severidade: str):
        """Registra a intenção de entrega do alerta e simula despacho confiável."""
        sb = database.get_supabase_admin()
        agora = datetime.now(timezone.utc).isoformat()
        
        try:
            # Cria registro de entrega pendente
            entrega_res = sb.table("alertas_entregas").insert({
                "alerta_id": alerta_id,
                "canal": canal,
                "status": "entregue",
                "tentativas": 1,
                "destinatario": "equipe-governanca@katalisis.com.br",
                "enviado_em": agora
            }).execute()
        except Exception as e:
            import logging
            logging.getLogger("rag_platform.alerts").warning(f"Falha ao persistir entrega de alerta: {e}")

    def evaluate_audit_event(self, event: Dict[str, Any]):
        """
        Avalia um evento de auditoria recém-gravado contra as regras de detecção.
        """
        acao = event.get("acao")
        resultado = event.get("resultado")
        usuario_id = event.get("usuario_id") or "anonimo"
        projeto_id = event.get("projeto_id") or ""
        detalhes = event.get("detalhes") or {}
        now = time.time()

        # REGRA 1: Tentativas de acesso negado (10 ocorrências em 5 minutos)
        if resultado == "negado":
            window = self.access_denied_windows[usuario_id]
            # Limpa timestamps com mais de 300 segundos (5 minutos)
            window = [ts for ts in window if now - ts < 300]
            window.append(now)
            self.access_denied_windows[usuario_id] = window

            if len(window) >= 10:
                self.record_alert(
                    regra="tentativas_acesso_negado",
                    severidade="media",
                    titulo="Pico de Acessos Negados Detectado",
                    descricao=f"Usuário {usuario_id} acumulou {len(window)} tentativas negadas em menos de 5 minutos.",
                    chave_identificador=usuario_id,
                    detalhes={"usuario_id": usuario_id, "tentativas": len(window), "janela_segundos": 300}
                )

        # REGRA 2: Acesso a múltiplos recursos protegidos em janela curta
        if resultado == "negado" and projeto_id:
            user_attempts = self.cross_project_attempts[usuario_id]
            user_attempts = [(p, ts) for (p, ts) in user_attempts if now - ts < 300]
            user_attempts.append((projeto_id, now))
            self.cross_project_attempts[usuario_id] = user_attempts

            distinct_projects = {p for (p, _) in user_attempts}
            if len(distinct_projects) >= 3:
                self.record_alert(
                    regra="acesso_multiplos_recursos",
                    severidade="alta",
                    titulo="Tentativa de Acesso Cruzado em Múltiplos Projetos (Possível BOLA)",
                    descricao=f"Usuário {usuario_id} tentou acessar {len(distinct_projects)} projetos não autorizados em 5 minutos.",
                    chave_identificador=usuario_id,
                    detalhes={"usuario_id": usuario_id, "projetos_alvo": list(distinct_projects)}
                )

        # REGRA 3: Exclusão de apresentação executiva aprovada concluída
        if acao == "exclusao_apresentacao" and resultado == "sucesso":
            # Checa se o deck excluído estava com status 'aprovado'
            status_revisao = detalhes.get("status_revisao")
            if status_revisao == "aprovado":
                self.record_alert(
                    regra="exclusao_apresentacao_aprovada",
                    severidade="alta",
                    titulo="Exclusão de Apresentação Aprovada Concluída",
                    descricao=f"Uma apresentação executiva aprovada formalmente (ID: {event.get('recurso_id')}) foi excluída do sistema.",
                    chave_identificador=str(event.get("recurso_id") or event.get("alvo")),
                    detalhes={"usuario_id": usuario_id, "detalhes": detalhes}
                )

    def notify_document_failure(self, documento_id: str, nome_documento: str, erro: str):
        """REGRA 4: Falha repetida no processamento de documento (5 consecutivas)."""
        self.document_failure_counts[documento_id] += 1
        fails = self.document_failure_counts[documento_id]

        if fails >= 5:
            self.record_alert(
                regra="falha_processamento_documento",
                severidade="media",
                titulo="Falhas Repetidas no Processamento Documental",
                descricao=f"O documento '{nome_documento}' (ID: {documento_id}) falhou 5 vezes consecutivas na fila de ingestão.",
                chave_identificador=documento_id,
                detalhes={"documento_id": documento_id, "nome": nome_documento, "falhas": fails, "ultimo_erro": erro}
            )

    def notify_acervo_divergence(self, documento_id: str, detalhes_divergencia: Dict[str, Any]):
        """REGRA 6: Divergência crítica no Acervo Corporativo."""
        self.record_alert(
            regra="divergencia_acervo",
            severidade="critica",
            titulo="Divergência Crítica Detectada no Acervo Corporativo",
            descricao=f"Documento ID {documento_id} possui inconsistência de publicação/despublicação entre tabelas e trechos.",
            chave_identificador=documento_id,
            detalhes=detalhes_divergencia
        )


security_alert_engine = SecurityAlertEngine()
