"use client";

import { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import {
  Shield,
  FileText,
  AlertTriangle,
  RefreshCw,
  Download,
  Search,
  Filter,
  CheckCircle2,
  XCircle,
  Clock,
  Layers,
  ChevronLeft,
  ChevronRight,
  Eye,
  X,
  Lock,
  ArrowRight,
  Database,
  SlidersHorizontal,
  BellRing
} from "lucide-react";
import { supabase } from "@/lib/supabase";
import {
  fetchAuditLogs,
  fetchAuditStatistics,
  exportAuditLogsCsv,
  fetchSecurityAlerts,
  updateAlertStatus,
  fetchReconciliationReport
} from "@/lib/api";
import PageHeader from "@/components/ui/PageHeader";

type TabType = "auditoria" | "alertas" | "reconciliacao";

export default function AdminAuditoriaPage() {
  const [activeTab, setActiveTab] = useState<TabType>("auditoria");
  const [userRole, setUserRole] = useState<string | null>(null);
  const [loadingAuth, setLoadingAuth] = useState(true);

  // Estatísticas
  const [stats, setStats] = useState<any>(null);
  const [loadingStats, setLoadingStats] = useState(false);

  // Trilha de Auditoria
  const [logs, setLogs] = useState<any[]>([]);
  const [totalLogs, setTotalLogs] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize] = useState(15);
  const [totalPages, setTotalPages] = useState(1);
  const [loadingLogs, setLoadingLogs] = useState(false);
  const [selectedEvent, setSelectedEvent] = useState<any | null>(null);

  // Filtros de Auditoria
  const [filtroAcao, setFiltroAcao] = useState("");
  const [filtroResultado, setFiltroResultado] = useState("");
  const [filtroTipoRecurso, setFiltroTipoRecurso] = useState("");
  const [filtroTermo, setFiltroTermo] = useState("");

  // Alertas de Segurança
  const [alerts, setAlerts] = useState<any[]>([]);
  const [totalAlerts, setTotalAlerts] = useState(0);
  const [alertPage, setAlertPage] = useState(1);
  const [loadingAlerts, setLoadingAlerts] = useState(false);
  const [filtroStatusAlerta, setFiltroStatusAlerta] = useState("");
  const [filtroSeveridadeAlerta, setFiltroSeveridadeAlerta] = useState("");

  // Reconciliação
  const [reconciliation, setReconciliation] = useState<any>(null);
  const [loadingReconciliation, setLoadingReconciliation] = useState(false);

  // Feedback e Erros
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [exportingCsv, setExportingCsv] = useState(false);

  // Verificar Papel do Usuário
  useEffect(() => {
    async function checkRole() {
      try {
        const { data: { user } } = await supabase.auth.getUser();
        if (!user) {
          setUserRole(null);
          setLoadingAuth(false);
          return;
        }
        const { data: perfil } = await (supabase as any)
          .from("perfis")
          .select("papel, ativo")
          .eq("id", user.id)
          .single();

        if (perfil && perfil.ativo !== false) {
          setUserRole(perfil.papel);
        } else {
          setUserRole("inativo");
        }
      } catch (err) {
        setUserRole(null);
      } finally {
        setLoadingAuth(false);
      }
    }
    checkRole();
  }, []);

  const isAdminOrSocio = userRole === "socio" || userRole === "admin";

  // Carregar Estatísticas
  const loadStats = useCallback(async () => {
    if (!isAdminOrSocio) return;
    setLoadingStats(true);
    try {
      const data = await fetchAuditStatistics();
      setStats(data);
    } catch (err: any) {
      console.error(err);
    } finally {
      setLoadingStats(false);
    }
  }, [isAdminOrSocio]);

  // Carregar Trilha de Auditoria
  const loadLogs = useCallback(async () => {
    if (!isAdminOrSocio) return;
    setLoadingLogs(true);
    setErrorMsg(null);
    try {
      const params: Record<string, any> = {
        page,
        page_size: pageSize,
        acao: filtroAcao || undefined,
        resultado: filtroResultado || undefined,
        tipo_recurso: filtroTipoRecurso || undefined,
        termo: filtroTermo || undefined,
        ordenacao: "desc",
      };
      const res = await fetchAuditLogs(params);
      setLogs(res.items || []);
      setTotalLogs(res.total || 0);
      setTotalPages(res.total_pages || 1);
    } catch (err: any) {
      setErrorMsg(err.message || "Erro ao carregar trilha de auditoria.");
    } finally {
      setLoadingLogs(false);
    }
  }, [isAdminOrSocio, page, pageSize, filtroAcao, filtroResultado, filtroTipoRecurso, filtroTermo]);

  // Carregar Alertas
  const loadAlerts = useCallback(async () => {
    if (!isAdminOrSocio) return;
    setLoadingAlerts(true);
    try {
      const params: Record<string, any> = {
        page: alertPage,
        page_size: 15,
        status: filtroStatusAlerta || undefined,
        severidade: filtroSeveridadeAlerta || undefined,
      };
      const res = await fetchSecurityAlerts(params);
      setAlerts(res.items || []);
      setTotalAlerts(res.total || 0);
    } catch (err: any) {
      console.error(err);
    } finally {
      setLoadingAlerts(false);
    }
  }, [isAdminOrSocio, alertPage, filtroStatusAlerta, filtroSeveridadeAlerta]);

  // Carregar Reconciliação
  const runReconciliation = async () => {
    if (!isAdminOrSocio) return;
    setLoadingReconciliation(true);
    try {
      const res = await fetchReconciliationReport();
      setReconciliation(res);
    } catch (err: any) {
      alert(`Falha ao executar diagnóstico: ${err.message}`);
    } finally {
      setLoadingReconciliation(false);
    }
  };

  useEffect(() => {
    if (isAdminOrSocio) {
      loadStats();
      if (activeTab === "auditoria") loadLogs();
      if (activeTab === "alertas") loadAlerts();
      if (activeTab === "reconciliacao" && !reconciliation) runReconciliation();
    }
  }, [isAdminOrSocio, activeTab, loadStats, loadLogs, loadAlerts]);

  // Exportar CSV
  const handleExportCsv = async () => {
    setExportingCsv(true);
    try {
      const blob = await exportAuditLogsCsv({
        acao: filtroAcao || undefined,
        resultado: filtroResultado || undefined,
        limite: 2000,
      });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `auditoria_katalisis_${new Date().toISOString().slice(0, 10)}.csv`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err: any) {
      alert(`Erro na exportação: ${err.message}`);
    } finally {
      setExportingCsv(false);
    }
  };

  // Alterar Status do Alerta
  const handleUpdateAlertStatus = async (alertId: number, newStatus: string) => {
    try {
      await updateAlertStatus(alertId, newStatus);
      await loadAlerts();
      await loadStats();
    } catch (err: any) {
      alert(`Erro ao atualizar alerta: ${err.message}`);
    }
  };

  // Limpar Filtros
  const handleClearFilters = () => {
    setFiltroAcao("");
    setFiltroResultado("");
    setFiltroTipoRecurso("");
    setFiltroTermo("");
    setPage(1);
  };

  if (loadingAuth) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <RefreshCw className="w-6 h-6 animate-spin text-brand-navy-700" />
      </div>
    );
  }

  // Barreira Visual de Autorização (Reforçada pelo Backend)
  if (!isAdminOrSocio) {
    return (
      <div className="max-w-xl mx-auto my-16 bg-surface p-8 rounded-2xl border border-border shadow-sm text-center space-y-4">
        <div className="w-12 h-12 rounded-full bg-red-100 text-red-600 flex items-center justify-center mx-auto">
          <Lock className="w-6 h-6" />
        </div>
        <h2 className="text-xl font-bold text-text-primary">Acesso Restrito à Liderança</h2>
        <p className="text-sm text-text-secondary">
          A visualização da trilha de auditoria global, alertas operacionais e reconciliação do acervo é reservada exclusivamente aos sócios e administradores da firma.
        </p>
        <div className="pt-4">
          <Link
            href="/projects"
            className="inline-flex items-center space-x-2 px-5 py-2.5 bg-brand-navy text-white text-sm font-semibold rounded-lg hover:bg-brand-navy-700 transition"
          >
            <ArrowRight className="w-4 h-4" />
            <span>Voltar para Meus Projetos</span>
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Cabeçalho */}
      <PageHeader
        eyebrow="Governança & Rastreabilidade"
        title="Auditoria & Governança Operacional"
        subtitle="Rastreabilidade contínua de eventos sensíveis, monitoramento de segurança e integridade do Acervo."
        actions={
          <button
            onClick={handleExportCsv}
            disabled={exportingCsv}
            className="inline-flex items-center space-x-2 px-4 py-2 bg-surface hover:bg-tag-bg text-text-primary border border-border text-xs font-semibold rounded-lg shadow-sm transition disabled:opacity-50"
          >
            <Download className="w-4 h-4 text-brand-navy-700" />
            <span>{exportingCsv ? "Gerando CSV..." : "Exportar Auditoria (CSV)"}</span>
          </button>
        }
      />

      {/* Cards de Métricas Consolidadas */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="bg-surface p-5 rounded-xl border border-border shadow-sm">
          <div className="flex items-center justify-between text-text-muted mb-2">
            <span className="text-xs font-semibold uppercase tracking-wider">Total de Eventos</span>
            <FileText className="w-4 h-4 text-brand-navy-700" />
          </div>
          <div className="text-2xl font-bold text-text-primary">
            {stats ? stats.total_eventos : "--"}
          </div>
          <p className="text-[11px] text-text-secondary mt-1">Trilha imutável registrada</p>
        </div>

        <div className="bg-surface p-5 rounded-xl border border-border shadow-sm">
          <div className="flex items-center justify-between text-text-muted mb-2">
            <span className="text-xs font-semibold uppercase tracking-wider">Acessos Negados</span>
            <XCircle className="w-4 h-4 text-brand-red" />
          </div>
          <div className="text-2xl font-bold text-brand-red">
            {stats ? stats.total_negados : "--"}
          </div>
          <p className="text-[11px] text-text-secondary mt-1">Bloqueios de autorização</p>
        </div>

        <div className="bg-surface p-5 rounded-xl border border-border shadow-sm">
          <div className="flex items-center justify-between text-text-muted mb-2">
            <span className="text-xs font-semibold uppercase tracking-wider">Downloads Auditados</span>
            <Download className="w-4 h-4 text-blue-600" />
          </div>
          <div className="text-2xl font-bold text-text-primary">
            {stats ? stats.total_downloads : "--"}
          </div>
          <p className="text-[11px] text-text-secondary mt-1">Arquivos confidenciais baixados</p>
        </div>

        <div className="bg-surface p-5 rounded-xl border border-border shadow-sm">
          <div className="flex items-center justify-between text-text-muted mb-2">
            <span className="text-xs font-semibold uppercase tracking-wider">Alertas Abertos</span>
            <BellRing className="w-4 h-4 text-amber-500" />
          </div>
          <div className="text-2xl font-bold text-amber-600">
            {totalAlerts}
          </div>
          <p className="text-[11px] text-text-secondary mt-1">Incidentes operacionais pendentes</p>
        </div>
      </div>

      {/* Navegação por Abas */}
      <div className="flex items-center space-x-2 border-b border-border">
        <button
          onClick={() => setActiveTab("auditoria")}
          className={`flex items-center space-x-2 px-4 py-2.5 text-xs font-semibold rounded-t-lg transition border-b-2 -mb-[2px] ${
            activeTab === "auditoria"
              ? "border-brand-navy-700 text-brand-navy-700 bg-tag-bg"
              : "border-transparent text-text-secondary hover:text-text-primary hover:bg-tag-bg/50"
          }`}
        >
          <FileText className="w-4 h-4" />
          <span>Trilha de Auditoria</span>
          <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-brand-navy-700 text-white ml-1">
            {totalLogs}
          </span>
        </button>

        <button
          onClick={() => setActiveTab("alertas")}
          className={`flex items-center space-x-2 px-4 py-2.5 text-xs font-semibold rounded-t-lg transition border-b-2 -mb-[2px] ${
            activeTab === "alertas"
              ? "border-brand-navy-700 text-brand-navy-700 bg-tag-bg"
              : "border-transparent text-text-secondary hover:text-text-primary hover:bg-tag-bg/50"
          }`}
        >
          <AlertTriangle className="w-4 h-4 text-amber-500" />
          <span>Alertas de Segurança</span>
          {totalAlerts > 0 && (
            <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-amber-500 text-white ml-1">
              {totalAlerts}
            </span>
          )}
        </button>

        <button
          onClick={() => setActiveTab("reconciliacao")}
          className={`flex items-center space-x-2 px-4 py-2.5 text-xs font-semibold rounded-t-lg transition border-b-2 -mb-[2px] ${
            activeTab === "reconciliacao"
              ? "border-brand-navy-700 text-brand-navy-700 bg-tag-bg"
              : "border-transparent text-text-secondary hover:text-text-primary hover:bg-tag-bg/50"
          }`}
        >
          <Database className="w-4 h-4 text-blue-600" />
          <span>Reconciliação & Integridade</span>
        </button>
      </div>

      {/* ABA 1: TRILHA DE AUDITORIA */}
      {activeTab === "auditoria" && (
        <div className="space-y-4">
          {/* Barra de Filtros */}
          <div className="bg-surface p-4 rounded-xl border border-border shadow-sm grid grid-cols-1 md:grid-cols-5 gap-3">
            <div>
              <label className="text-[11px] font-semibold text-text-secondary block mb-1">Ação</label>
              <select
                value={filtroAcao}
                onChange={(e) => { setFiltroAcao(e.target.value); setPage(1); }}
                className="w-full text-xs px-3 py-2 bg-surface border border-border rounded-lg text-text-primary focus:outline-none focus:ring-1 focus:ring-brand-navy-700"
              >
                <option value="">Todas as Ações</option>
                <option value="download_documento">Download de Documento</option>
                <option value="exclusao_documento">Exclusão de Documento</option>
                <option value="exclusao_apresentacao">Exclusão de Apresentação</option>
                <option value="criacao_apresentacao">Criação de Apresentação</option>
                <option value="revisao_apresentacao">Revisão de Apresentação</option>
                <option value="publicacao_acervo">Publicação no Acervo</option>
                <option value="despublicacao_acervo">Despublicação do Acervo</option>
                <option value="exclusao_projeto">Exclusão de Projeto</option>
                <option value="exportacao_auditoria">Exportação de Auditoria</option>
              </select>
            </div>

            <div>
              <label className="text-[11px] font-semibold text-text-secondary block mb-1">Resultado</label>
              <select
                value={filtroResultado}
                onChange={(e) => { setFiltroResultado(e.target.value); setPage(1); }}
                className="w-full text-xs px-3 py-2 bg-surface border border-border rounded-lg text-text-primary focus:outline-none focus:ring-1 focus:ring-brand-navy-700"
              >
                <option value="">Todos os Resultados</option>
                <option value="sucesso">Sucesso</option>
                <option value="negado">Negado (403/404)</option>
                <option value="falha">Falha Operacional</option>
              </select>
            </div>

            <div>
              <label className="text-[11px] font-semibold text-text-secondary block mb-1">Tipo de Recurso</label>
              <select
                value={filtroTipoRecurso}
                onChange={(e) => { setFiltroTipoRecurso(e.target.value); setPage(1); }}
                className="w-full text-xs px-3 py-2 bg-surface border border-border rounded-lg text-text-primary focus:outline-none focus:ring-1 focus:ring-brand-navy-700"
              >
                <option value="">Todos os Recursos</option>
                <option value="documento">Documento</option>
                <option value="apresentacao">Apresentação</option>
                <option value="projeto">Projeto</option>
              </select>
            </div>

            <div>
              <label className="text-[11px] font-semibold text-text-secondary block mb-1">Busca por Alvo</label>
              <input
                type="text"
                placeholder="Ex: documento_id, nome..."
                value={filtroTermo}
                onChange={(e) => { setFiltroTermo(e.target.value); setPage(1); }}
                className="w-full text-xs px-3 py-2 bg-surface border border-border rounded-lg text-text-primary focus:outline-none focus:ring-1 focus:ring-brand-navy-700"
              />
            </div>

            <div className="flex items-end">
              <button
                onClick={handleClearFilters}
                className="w-full text-xs px-3 py-2 border border-border text-text-secondary hover:text-text-primary hover:bg-tag-bg rounded-lg transition"
              >
                Limpar Filtros
              </button>
            </div>
          </div>

          {/* Tabela de Eventos */}
          <div className="bg-surface rounded-xl border border-border shadow-sm overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs text-text-secondary">
                <thead className="bg-tag-bg text-[11px] font-semibold uppercase text-text-muted border-b border-border">
                  <tr>
                    <th className="px-4 py-3">Data/Hora (UTC)</th>
                    <th className="px-4 py-3">Ação</th>
                    <th className="px-4 py-3">Resultado</th>
                    <th className="px-4 py-3">Ator</th>
                    <th className="px-4 py-3">Alvo / Recurso</th>
                    <th className="px-4 py-3 text-right">Ação</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {loadingLogs ? (
                    <tr>
                      <td colSpan={6} className="px-4 py-8 text-center text-text-muted">
                        <RefreshCw className="w-5 h-5 animate-spin mx-auto mb-2 text-brand-navy-700" />
                        Carregando trilha de auditoria...
                      </td>
                    </tr>
                  ) : logs.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="px-4 py-8 text-center text-text-muted">
                        Nenhum evento registrado com os filtros selecionados.
                      </td>
                    </tr>
                  ) : (
                    logs.map((log) => {
                      const perfil = log.perfis || {};
                      const isSucesso = log.resultado === "sucesso";
                      const isNegado = log.resultado === "negado";

                      return (
                        <tr key={log.id} className="hover:bg-tag-bg/40 transition">
                          <td className="px-4 py-3 whitespace-nowrap text-text-primary font-mono text-[11px]">
                            {new Date(log.em).toLocaleString("pt-BR")}
                          </td>
                          <td className="px-4 py-3 font-semibold text-text-primary">
                            <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-tag-bg border border-border">
                              {log.acao}
                            </span>
                          </td>
                          <td className="px-4 py-3">
                            <span
                              className={`inline-flex items-center space-x-1 px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider ${
                                isSucesso
                                  ? "bg-green-100 text-green-700"
                                  : isNegado
                                  ? "bg-red-100 text-red-700"
                                  : "bg-amber-100 text-amber-700"
                              }`}
                            >
                              {isSucesso ? (
                                <CheckCircle2 className="w-3 h-3" />
                              ) : (
                                <XCircle className="w-3 h-3" />
                              )}
                              <span>{log.resultado || "sucesso"}</span>
                            </span>
                          </td>
                          <td className="px-4 py-3">
                            <div className="font-medium text-text-primary">
                              {perfil.nome || log.usuario_id || "Sistema"}
                            </div>
                            {perfil.email && (
                              <div className="text-[10px] text-text-muted">{perfil.email}</div>
                            )}
                          </td>
                          <td className="px-4 py-3 font-mono text-[11px] truncate max-w-[200px]" title={log.alvo}>
                            {log.alvo}
                          </td>
                          <td className="px-4 py-3 text-right">
                            <button
                              onClick={() => setSelectedEvent(log)}
                              className="px-2.5 py-1 text-[11px] font-semibold text-brand-navy-700 hover:bg-brand-navy-700 hover:text-white rounded border border-border transition inline-flex items-center space-x-1"
                            >
                              <Eye className="w-3 h-3" />
                              <span>Detalhes</span>
                            </button>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>

            {/* Paginação */}
            <div className="px-4 py-3 border-t border-border bg-tag-bg/20 flex items-center justify-between text-xs">
              <span className="text-text-muted">
                Página <strong className="text-text-primary">{page}</strong> de <strong className="text-text-primary">{totalPages}</strong> ({totalLogs} eventos)
              </span>
              <div className="flex items-center space-x-2">
                <button
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="px-3 py-1 border border-border rounded text-text-secondary hover:bg-tag-bg disabled:opacity-40 transition"
                >
                  <ChevronLeft className="w-4 h-4" />
                </button>
                <button
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  className="px-3 py-1 border border-border rounded text-text-secondary hover:bg-tag-bg disabled:opacity-40 transition"
                >
                  <ChevronRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ABA 2: ALERTAS DE SEGURANÇA */}
      {activeTab === "alertas" && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <p className="text-xs text-text-secondary">
              Alertas consolidados com deduplicação de eventos, detecção de padrões de risco e rastreabilidade de entrega.
            </p>
            <button
              onClick={loadAlerts}
              className="text-xs px-3 py-1.5 border border-border rounded-lg text-text-secondary hover:bg-tag-bg transition flex items-center space-x-1"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              <span>Atualizar</span>
            </button>
          </div>

          <div className="space-y-3">
            {loadingAlerts ? (
              <div className="p-8 text-center text-text-muted">Carregando incidentes...</div>
            ) : alerts.length === 0 ? (
              <div className="bg-surface p-8 rounded-xl border border-border text-center text-text-muted">
                <CheckCircle2 className="w-8 h-8 text-green-600 mx-auto mb-2" />
                <h4 className="font-semibold text-text-primary">Nenhum Alerta Operacional Aberto</h4>
                <p className="text-xs mt-1">Todos os sistemas e acessos operam dentro dos padrões nominais de segurança.</p>
              </div>
            ) : (
              alerts.map((alerta) => {
                const isCritica = alerta.severidade === "critica";
                const isAlta = alerta.severidade === "alta";
                const isAberto = alerta.status === "aberto";

                return (
                  <div
                    key={alerta.id}
                    className="bg-surface p-5 rounded-xl border border-border shadow-sm space-y-3"
                  >
                    <div className="flex items-start justify-between">
                      <div className="space-y-1">
                        <div className="flex items-center space-x-2">
                          <span
                            className={`px-2 py-0.5 rounded text-[10px] font-black uppercase tracking-wider ${
                              isCritica
                                ? "bg-red-600 text-white"
                                : isAlta
                                ? "bg-orange-500 text-white"
                                : "bg-amber-100 text-amber-800"
                            }`}
                          >
                            {alerta.severidade}
                          </span>
                          <span className="text-xs font-mono text-text-muted">
                            Regra: {alerta.regra}
                          </span>
                          <span className="text-xs bg-tag-bg px-2 py-0.5 rounded border border-border text-text-secondary font-mono">
                            {alerta.total_eventos} ocorrência(s) agregada(s)
                          </span>
                        </div>
                        <h4 className="text-sm font-bold text-text-primary">{alerta.titulo}</h4>
                        <p className="text-xs text-text-secondary">{alerta.descricao}</p>
                      </div>

                      <div className="flex items-center space-x-2">
                        {isAberto ? (
                          <>
                            <button
                              onClick={() => handleUpdateAlertStatus(alerta.id, "reconhecido")}
                              className="px-3 py-1.5 text-xs font-semibold bg-tag-bg hover:bg-tag-bg/80 text-text-primary border border-border rounded-lg transition"
                            >
                              Reconhecer
                            </button>
                            <button
                              onClick={() => handleUpdateAlertStatus(alerta.id, "resolvido")}
                              className="px-3 py-1.5 text-xs font-semibold bg-green-600 hover:bg-green-700 text-white rounded-lg transition"
                            >
                              Resolver
                            </button>
                          </>
                        ) : (
                          <span className="px-3 py-1 text-xs font-semibold rounded-lg bg-tag-bg text-text-muted border border-border uppercase">
                            Status: {alerta.status}
                          </span>
                        )}
                      </div>
                    </div>

                    <div className="pt-2 border-t border-border/50 text-[11px] text-text-muted flex items-center justify-between">
                      <span>
                        Primeira ocorrência: {new Date(alerta.primeira_ocorrencia).toLocaleString("pt-BR")}
                      </span>
                      <span>
                        Última ocorrência: {new Date(alerta.ultima_ocorrencia).toLocaleString("pt-BR")}
                      </span>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>
      )}

      {/* ABA 3: RECONCILIAÇÃO & INTEGRIDADE */}
      {activeTab === "reconciliacao" && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <p className="text-xs text-text-secondary">
              Diagnóstico cruzado entre registros no PostgreSQL, arquivos no Supabase Storage, chunks na tabela trechos e o Acervo Corporativo.
            </p>
            <button
              onClick={runReconciliation}
              disabled={loadingReconciliation}
              className="text-xs px-4 py-2 bg-brand-navy hover:bg-brand-navy-700 text-white font-semibold rounded-lg transition flex items-center space-x-2 shadow-sm disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loadingReconciliation ? "animate-spin" : ""}`} />
              <span>{loadingReconciliation ? "Auditando..." : "Executar Diagnóstico (Somente Leitura)"}</span>
            </button>
          </div>

          {reconciliation && (
            <div className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="bg-surface p-4 rounded-xl border border-border">
                  <span className="text-[11px] font-semibold text-text-muted uppercase">Documentos Auditados</span>
                  <div className="text-xl font-bold text-text-primary mt-1">
                    {reconciliation.total_documentos_auditados}
                  </div>
                </div>
                <div className="bg-surface p-4 rounded-xl border border-border">
                  <span className="text-[11px] font-semibold text-text-muted uppercase">Decks Auditados</span>
                  <div className="text-xl font-bold text-text-primary mt-1">
                    {reconciliation.total_apresentacoes_auditadas}
                  </div>
                </div>
                <div className="bg-surface p-4 rounded-xl border border-border">
                  <span className="text-[11px] font-semibold text-text-muted uppercase">Divergências Detectadas</span>
                  <div className={`text-xl font-bold mt-1 ${
                    reconciliation.total_divergencias === 0 ? "text-green-600" : "text-brand-red"
                  }`}>
                    {reconciliation.total_divergencias}
                  </div>
                </div>
              </div>

              {reconciliation.total_divergencias === 0 ? (
                <div className="bg-green-50 border border-green-200 text-green-900 p-6 rounded-xl text-center space-y-1">
                  <CheckCircle2 className="w-8 h-8 text-green-600 mx-auto" />
                  <h4 className="font-bold text-sm">Integridade 100% Validada</h4>
                  <p className="text-xs text-green-700">
                    Nenhum arquivo órfão, trecho despublicado visível no Acervo ou inconsistência de Storage foi encontrada.
                  </p>
                </div>
              ) : (
                <div className="bg-surface rounded-xl border border-border overflow-hidden">
                  <div className="p-4 bg-tag-bg border-b border-border text-xs font-bold text-text-primary">
                    Divergências Operacionais Mapeadas
                  </div>
                  <div className="divide-y divide-border">
                    {reconciliation.divergencias.map((div: any, idx: number) => (
                      <div key={idx} className="p-4 space-y-1 text-xs">
                        <div className="flex items-center space-x-2">
                          <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase bg-red-100 text-red-700">
                            {div.tipo}
                          </span>
                          <span className="text-text-muted font-mono">{div.recurso} (ID: {div.recurso_id})</span>
                        </div>
                        <p className="text-text-primary">{div.descricao}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Drawer de Detalhes do Evento de Auditoria */}
      {selectedEvent && (
        <div className="fixed inset-0 z-50 bg-black/40 flex justify-end animate-in fade-in">
          <div className="w-full max-w-lg bg-surface h-full shadow-2xl p-6 overflow-y-auto space-y-6 flex flex-col justify-between">
            <div className="space-y-4">
              <div className="flex items-center justify-between border-b border-border pb-3">
                <div className="flex items-center space-x-2">
                  <Shield className="w-5 h-5 text-brand-navy-700" />
                  <h3 className="font-bold text-text-primary text-sm">
                    Registro de Auditoria #{selectedEvent.id}
                  </h3>
                </div>
                <button
                  onClick={() => setSelectedEvent(null)}
                  className="p-1 rounded-lg text-text-muted hover:text-text-primary hover:bg-tag-bg transition"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>

              <div className="space-y-3 text-xs">
                <div>
                  <span className="text-text-muted font-semibold block">Ação Normalizada</span>
                  <span className="font-mono bg-tag-bg px-2 py-0.5 rounded border border-border text-text-primary">
                    {selectedEvent.acao}
                  </span>
                </div>

                <div>
                  <span className="text-text-muted font-semibold block">Resultado</span>
                  <span className="font-bold text-text-primary uppercase">{selectedEvent.resultado}</span>
                </div>

                <div>
                  <span className="text-text-muted font-semibold block">Timestamp (UTC)</span>
                  <span className="font-mono text-text-primary">{selectedEvent.em}</span>
                </div>

                <div>
                  <span className="text-text-muted font-semibold block">Alvo do Evento</span>
                  <span className="font-mono text-text-primary">{selectedEvent.alvo}</span>
                </div>

                {selectedEvent.projeto_id && (
                  <div>
                    <span className="text-text-muted font-semibold block">Projeto ID</span>
                    <span className="font-mono text-text-primary">{selectedEvent.projeto_id}</span>
                  </div>
                )}

                {selectedEvent.request_id && (
                  <div>
                    <span className="text-text-muted font-semibold block">Correlation / Request ID</span>
                    <span className="font-mono text-text-primary">{selectedEvent.request_id}</span>
                  </div>
                )}

                <div>
                  <span className="text-text-muted font-semibold block mb-1">Metadados e Contexto Sanitizado</span>
                  <pre className="p-3 bg-tag-bg rounded-lg border border-border font-mono text-[11px] overflow-x-auto text-text-primary">
                    {JSON.stringify(selectedEvent.detalhes || {}, null, 2)}
                  </pre>
                </div>
              </div>
            </div>

            <div className="pt-4 border-t border-border">
              <button
                onClick={() => setSelectedEvent(null)}
                className="w-full py-2 bg-surface hover:bg-tag-bg border border-border text-text-primary text-xs font-semibold rounded-lg transition"
              >
                Fechar Detalhes
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
