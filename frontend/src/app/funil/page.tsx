"use client";

import React, { useEffect, useState, useMemo } from "react";
import Link from "next/link";
import {
  Plus,
  Sparkles,
  CheckCircle,
  Clock,
  ExternalLink,
  FileText,
  User,
  DollarSign,
  Briefcase,
  History,
  AlertCircle,
  FileCheck,
  ChevronRight,
} from "lucide-react";
import { api } from "@/lib/api";
import PageHeader from "@/components/ui/PageHeader";
import MetricStat from "@/components/ui/MetricStat";
import Drawer from "@/components/ui/Drawer";
import StageHeader from "@/components/funil/StageHeader";
import ProposalCard, { Oportunidade } from "@/components/funil/ProposalCard";
import FunnelBar, { StageStat } from "@/components/funil/FunnelBar";

const ETAPAS = [
  { key: "oportunidade", label: "Oportunidade", prob: 0.1 },
  { key: "elaboracao", label: "Elaboração", prob: 0.3 },
  { key: "enviada", label: "Enviada", prob: 0.6 },
  { key: "negociacao", label: "Negociação", prob: 0.8 },
  { key: "ganha", label: "Ganha / Projeto", prob: 1.0 },
];

const SETORES_OPCOES = [
  "Energia & Indústria",
  "Agronegócio & Combustíveis",
  "Saúde & Farma",
  "Serviços Financeiros",
  "Tecnologia & Telecom",
  "Varejo & Bens de Consumo",
];

const TIPOS_OPCOES = ["Crescimento", "Produtividade", "Desenvolvimento"];

export default function FunilPage() {
  const [oportunidades, setOportunidades] = useState<Oportunidade[]>([
    {
      id: "op-1",
      cliente: "Grupo Votorantim",
      titulo: "Estratégia de Descarbonização e Novos Negócios",
      setor: "Energia & Indústria",
      tipo: "Crescimento",
      natureza: "Entrada em novo mercado",
      descricao:
        "Estudo outside-in para estruturação de tese de investimento em hidrogênio verde, avaliação de sinergias operacionais com plantas existentes e dimensionamento de mercado internacional.",
      valor_estimado: 450000,
      etapa: "elaboracao",
      responsavel_nome: "Marina Costa",
      dias_etapa: 6,
      etapa_desde: "2026-10-09T10:00:00Z",
    },
    {
      id: "op-2",
      cliente: "Raízen",
      titulo: "Otimização de Logística e Distribuição Multimodal",
      setor: "Agronegócio & Combustíveis",
      tipo: "Produtividade",
      natureza: "Diagnóstico operacional",
      descricao:
        "Mapeamento de gargalos em terminais de transbordo e revisão de malha de transporte multimodal para redução de lead time e custos de frete ferroviário.",
      valor_estimado: 320000,
      etapa: "enviada",
      responsavel_nome: "Lucas Mendes",
      dias_etapa: 14,
      etapa_desde: "2026-10-01T10:00:00Z",
    },
    {
      id: "op-3",
      cliente: "Hospital Albert Einstein",
      titulo: "Dimensionamento de Mercado para Telessaúde B2B",
      setor: "Saúde & Farma",
      tipo: "Crescimento",
      natureza: "Tamanho de mercado",
      descricao:
        "Pesquisa primária com 45 operadoras de planos de saúde e dimensionamento de receita potencial para modelo de assinatura corporativa de telemedicina preventiva.",
      valor_estimado: 280000,
      etapa: "negociacao",
      responsavel_nome: "Camila Rocha",
      dias_etapa: 8,
      etapa_desde: "2026-10-07T10:00:00Z",
    },
    {
      id: "op-4",
      cliente: "Banco Votorantim (BV)",
      titulo: "Modelo de Crédito Descarbonizado para PMEs",
      setor: "Serviços Financeiros",
      tipo: "Desenvolvimento",
      natureza: "Go-to-market",
      descricao:
        "Tese de produtos financeiros verdes e modelagem de risco ESG para captação de clientes do segmento de energia solar distribuída.",
      valor_estimado: 380000,
      etapa: "oportunidade",
      responsavel_nome: "Rodrigo Sanches",
      dias_etapa: 3,
      etapa_desde: "2026-10-12T10:00:00Z",
    },
  ]);

  // Estados de UI e Controle
  const [selectedOp, setSelectedOp] = useState<Oportunidade | null>(null);
  const [activeStageFilter, setActiveStageFilter] = useState<string | null>(null);
  const [dragOverStage, setDragOverStage] = useState<string | null>(null);
  const [confirmModalOp, setConfirmModalOp] = useState<Oportunidade | null>(null);
  const [isNovaOpModalOpen, setIsNovaOpModalOpen] = useState(false);
  const [loadingId, setLoadingId] = useState<string | null>(null);

  // Formulário de Nova Oportunidade
  const [novoCliente, setNovoCliente] = useState("");
  const [novoTitulo, setNovoTitulo] = useState("");
  const [novoSetor, setNovoSetor] = useState(SETORES_OPCOES[0]);
  const [novoTipo, setNovoTipo] = useState(TIPOS_OPCOES[0]);
  const [novoValor, setNovoValor] = useState("250000");
  const [novaDescricao, setNovaDescricao] = useState("");
  const [novaEtapa, setNovaEtapa] = useState<"oportunidade" | "elaboracao" | "enviada" | "negociacao">("oportunidade");

  // Carregar dados reais da API caso disponíveis
  useEffect(() => {
    api
      .get("/api/v1/oportunidades")
      .then((data) => {
        if (Array.isArray(data) && data.length > 0) {
          setOportunidades(data);
        }
      })
      .catch(() => {});
  }, []);

  // 1. Métricas do Cabeçalho
  const totalPipeline = useMemo(() => {
    return oportunidades
      .filter((o) => o.etapa !== "perdida")
      .reduce((acc, curr) => acc + (curr.valor_estimado || 0), 0);
  }, [oportunidades]);

  const pipelinePonderado = useMemo(() => {
    return oportunidades
      .filter((o) => o.etapa !== "perdida")
      .reduce((acc, curr) => {
        const stageConfig = ETAPAS.find((e) => e.key === curr.etapa);
        const prob = stageConfig ? stageConfig.prob : 0.2;
        return acc + (curr.valor_estimado || 0) * prob;
      }, 0);
  }, [oportunidades]);

  const propostasAtivas = useMemo(() => {
    return oportunidades.filter((o) => o.etapa !== "perdida" && o.etapa !== "ganha").length;
  }, [oportunidades]);

  // 2. Dados das Etapas para a Faixa do Funil
  const stageStats: StageStat[] = useMemo(() => {
    return ETAPAS.map(({ key, label }) => {
      const cards = oportunidades.filter((op) => op.etapa === key);
      const total = cards.reduce((acc, c) => acc + (c.valor_estimado || 0), 0);
      return {
        key,
        label,
        count: cards.length,
        total,
      };
    });
  }, [oportunidades]);

  // Mover etapa otimista
  const handleMudarEtapa = async (id: string, novaEtapa: string) => {
    if (novaEtapa === "ganha") {
      const op = oportunidades.find((o) => o.id === id);
      if (op) {
        setConfirmModalOp(op);
        return;
      }
    }

    setOportunidades((prev) =>
      prev.map((op) => (op.id === id ? { ...op, etapa: novaEtapa as any, dias_etapa: 0 } : op))
    );

    try {
      await api.patch(`/api/v1/oportunidades/${id}`, { etapa: novaEtapa });
    } catch (err) {
      console.error("Erro ao atualizar etapa:", err);
    }
  };

  // Drag and drop handlers
  const handleDropOnEtapa = (opId: string, targetEtapa: string) => {
    const op = oportunidades.find((o) => o.id === opId);
    if (!op || op.etapa === targetEtapa) return;

    if (targetEtapa === "ganha") {
      setConfirmModalOp(op);
    } else {
      handleMudarEtapa(opId, targetEtapa);
    }
  };

  // Criar Projeto (Conversão)
  const handleConfirmarCriarProjeto = async (op: Oportunidade) => {
    setLoadingId(op.id);
    try {
      const res = await api.post(`/api/v1/oportunidades/${op.id}/criar-projeto`);
      const projId = res?.projeto_id || `proj-${Date.now()}`;
      setOportunidades((prev) =>
        prev.map((item) =>
          item.id === op.id ? { ...item, etapa: "ganha", projeto_id: projId } : item
        )
      );
      setConfirmModalOp(null);
      if (selectedOp?.id === op.id) {
        setSelectedOp((prev) => (prev ? { ...prev, etapa: "ganha", projeto_id: projId } : null));
      }
      window.location.href = `/projects/${projId}`;
    } catch (err) {
      console.error("Erro ao converter em projeto:", err);
      // Fallback otimista no protótipo
      const fallbackId = `proj-${Date.now()}`;
      setOportunidades((prev) =>
        prev.map((item) =>
          item.id === op.id ? { ...item, etapa: "ganha", projeto_id: fallbackId } : item
        )
      );
      setConfirmModalOp(null);
    } finally {
      setLoadingId(null);
    }
  };

  // Submeter Nova Oportunidade
  const handleCriarNovaOportunidade = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!novoCliente || !novoTitulo) return;

    const nova: Oportunidade = {
      id: `op-${Date.now()}`,
      cliente: novoCliente,
      titulo: novoTitulo,
      setor: novoSetor,
      tipo: novoTipo,
      descricao: novaDescricao || "Oportunidade identificada em prospecção comercial.",
      valor_estimado: parseFloat(novoValor) || 200000,
      etapa: novaEtapa,
      responsavel_nome: "Marina Costa",
      dias_etapa: 1,
      etapa_desde: new Date().toISOString(),
    };

    setOportunidades((prev) => [nova, ...prev]);
    setIsNovaOpModalOpen(false);
    setNovoCliente("");
    setNovoTitulo("");
    setNovaDescricao("");

    try {
      await api.post("/api/v1/oportunidades", {
        cliente: nova.cliente,
        titulo: nova.titulo,
        setor: nova.setor,
        tipo: nova.tipo,
        natureza: nova.tipo,
        descricao: nova.descricao,
        valor_estimado: nova.valor_estimado,
        etapa: nova.etapa,
      });
    } catch (err) {
      console.error("Erro ao registrar oportunidade no backend:", err);
    }
  };

  return (
    <div className="space-y-6">
      {/* 1. CABEÇALHO UNIFICADO COM MÉTRICAS COMPACTAS E BOTÃO PRIMÁRIO */}
      <PageHeader
        eyebrow="Comercial & Propostas"
        title="Funil de Propostas"
        subtitle="Gestão visual do pipeline comercial: da prospecção e proposta adaptável até a conversão em projeto ativo."
        rightContent={
          <div className="flex flex-wrap items-center gap-6">
            {/* 3 Métricas Compactas Lado a Lado (sem caixa pesada) */}
            <div className="flex items-center gap-6 divide-x divide-border/60">
              <MetricStat
                label="Total em pipeline"
                value={totalPipeline.toLocaleString("pt-BR", {
                  style: "currency",
                  currency: "BRL",
                  maximumFractionDigits: 0,
                })}
              />
              <div className="pl-6">
                <MetricStat
                  label="Pipeline ponderado"
                  badge="Probabilidade"
                  value={pipelinePonderado.toLocaleString("pt-BR", {
                    style: "currency",
                    currency: "BRL",
                    maximumFractionDigits: 0,
                  })}
                />
              </div>
              <div className="pl-6">
                <MetricStat
                  label="Propostas ativas"
                  value={propostasAtivas}
                  subtext="Em negociação/envio"
                />
              </div>
            </div>

            {/* Botão Primário "+ Nova oportunidade" */}
            <button
              type="button"
              onClick={() => setIsNovaOpModalOpen(true)}
              className="h-10 px-4 rounded-xl bg-brand-red text-white hover:bg-brand-red-hover transition font-semibold text-xs flex items-center gap-2 shadow-sm focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-red/70 flex-shrink-0"
            >
              <Plus className="w-4 h-4" />
              <span>Nova oportunidade</span>
            </button>
          </div>
        }
      />

      {/* 2. FAIXA DO FUNIL HORIZONTAL COM ETAPAS CONECTADAS E CONVERSÃO */}
      <FunnelBar
        stages={stageStats}
        activeStage={activeStageFilter}
        onSelectStage={(key) => {
          setActiveStageFilter(activeStageFilter === key ? null : key);
        }}
      />

      {/* 3. KANBAN COMPACTO (5 COLUNAS EM GRID A PARTIR DE 1280PX) */}
      <div className="w-full">
        <div className="flex xl:grid xl:grid-cols-5 gap-4 overflow-x-auto xl:overflow-x-visible pb-4 pt-1 snap-x snap-mandatory -mx-4 sm:-mx-6 px-4 sm:px-6 xl:mx-0 xl:px-0">
          {ETAPAS.map(({ key, label }) => {
            const isGanha = key === "ganha";
            const cards = oportunidades.filter((op) => op.etapa === key);
            const total = cards.reduce((acc, c) => acc + (c.valor_estimado || 0), 0);
            const isFiltered = activeStageFilter === key;
            const isDragOver = dragOverStage === key;

            return (
              <div
                key={key}
                onDragOver={(e) => {
                  e.preventDefault();
                  e.dataTransfer.dropEffect = "move";
                  if (dragOverStage !== key) setDragOverStage(key);
                }}
                onDragLeave={(e) => {
                  if (!e.currentTarget.contains(e.relatedTarget as Node)) {
                    setDragOverStage(null);
                  }
                }}
                onDrop={(e) => {
                  e.preventDefault();
                  const opId = e.dataTransfer.getData("text/plain");
                  if (opId) handleDropOnEtapa(opId, key);
                  setDragOverStage(null);
                }}
                className={`w-[280px] sm:w-[300px] xl:w-full flex-shrink-0 xl:flex-shrink snap-start rounded-2xl p-3.5 flex flex-col min-h-[380px] h-fit transition-all duration-150 ${
                  isGanha
                    ? "bg-[#F3F8F5] border border-emerald-200/80"
                    : "bg-[#F5F3EF] border border-border/80"
                } ${
                  isFiltered
                    ? "ring-2 ring-brand-navy-700 shadow-md"
                    : ""
                } ${
                  isDragOver
                    ? "border-brand-red ring-2 ring-brand-red/30 bg-brand-red/[0.02]"
                    : ""
                }`}
              >
                {/* Cabeçalho da coluna em uma linha */}
                <StageHeader
                  etapaKey={key}
                  label={label}
                  count={cards.length}
                  total={total}
                  isGanha={isGanha}
                />

                {/* Área de Cards e Dropzone */}
                <div className="space-y-3 flex-1 flex flex-col">
                  {/* Visual Drop Placeholder quando arrastando para esta coluna */}
                  {isDragOver && (
                    <div className="border-2 border-dashed border-brand-red/60 bg-brand-red/5 rounded-xl p-4 flex items-center justify-center text-center transition-all animate-pulse">
                      <span className="text-xs font-bold text-brand-red">
                        Soltar proposta em {label}
                      </span>
                    </div>
                  )}

                  {/* Estado Vazio Padronizado */}
                  {cards.length === 0 && !isDragOver ? (
                    <div className="flex-1 flex flex-col items-center justify-center p-6 border-2 border-dashed border-border/70 rounded-xl text-center min-h-[220px]">
                      <div className="w-8 h-8 rounded-full bg-surface flex items-center justify-center text-text-muted mb-2 border border-border/50">
                        <FileCheck className="w-4 h-4 text-text-muted" />
                      </div>
                      <p className="text-xs font-semibold text-text-secondary">
                        {isGanha ? "Nenhuma proposta ganha ainda" : "Arraste uma proposta para cá"}
                      </p>
                      <p className="text-[11px] text-text-muted mt-0.5">
                        {isGanha ? "Arraste propostas aceitas para cá" : "ou mova pelo menu da proposta"}
                      </p>
                    </div>
                  ) : (
                    cards.map((op) => (
                      <ProposalCard
                        key={op.id}
                        op={op}
                        onSelect={(clickedOp) => setSelectedOp(clickedOp)}
                        onMoveEtapa={(opId, novaEtapa) => handleMudarEtapa(opId, novaEtapa)}
                        onCriarProjeto={
                          key === "negociacao"
                            ? (targetOp) => setConfirmModalOp(targetOp)
                            : undefined
                        }
                        onArchive={(opId) => handleMudarEtapa(opId, "perdida")}
                      />
                    ))
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* 6. DRAWER DE DETALHES COMPLETO DA PROPOSTA */}
      <Drawer
        isOpen={!!selectedOp}
        onClose={() => setSelectedOp(null)}
        eyebrow="Detalhes da Oportunidade"
        title={selectedOp?.cliente || "Proposta Comercial"}
        footer={
          <div className="flex items-center justify-between gap-3">
            <button
              type="button"
              onClick={() => setSelectedOp(null)}
              className="px-4 py-2 text-xs font-semibold text-text-secondary hover:text-text-primary rounded-xl hover:bg-tag-bg transition"
            >
              Fechar
            </button>

            {selectedOp && selectedOp.etapa !== "ganha" && (
              <button
                type="button"
                onClick={() => {
                  const target = selectedOp;
                  setSelectedOp(null);
                  setConfirmModalOp(target);
                }}
                disabled={loadingId === selectedOp.id}
                className="px-4 py-2 text-xs font-bold uppercase tracking-wider rounded-xl bg-brand-navy text-white hover:bg-brand-navy-700 transition flex items-center gap-2 shadow-sm"
              >
                <Sparkles className="w-3.5 h-3.5 text-white/90" />
                <span>Converter em Projeto</span>
              </button>
            )}

            {selectedOp && selectedOp.etapa === "ganha" && selectedOp.projeto_id && (
              <Link
                href={`/projects/${selectedOp.projeto_id}`}
                className="px-4 py-2 text-xs font-bold uppercase tracking-wider rounded-xl bg-success text-white hover:bg-emerald-700 transition flex items-center gap-2 shadow-sm"
              >
                <span>Abrir Workspace</span>
                <ExternalLink className="w-3.5 h-3.5" />
              </Link>
            )}
          </div>
        }
      >
        {selectedOp && (
          <div className="space-y-6 text-sm">
            {/* Bloco 1: Título e Identificação de Escopo */}
            <div>
              <div className="flex items-center gap-2 mb-2">
                <span className="text-[10px] font-black uppercase tracking-wider px-2 py-0.5 rounded-full bg-tag-bg text-brand-navy-700">
                  {selectedOp.tipo}
                </span>
                <span className="text-xs font-medium text-text-muted">
                  {selectedOp.setor}
                </span>
              </div>
              <h3 className="text-base font-bold text-text-primary leading-snug">
                {selectedOp.titulo}
              </h3>
            </div>

            {/* Bloco 2: Cards Rápidos de Informação */}
            <div className="grid grid-cols-2 gap-3">
              <div className="p-3 bg-[#FAF9F7] rounded-xl border border-border">
                <span className="text-[10px] font-bold uppercase tracking-wider text-text-muted block">
                  Valor Estimado
                </span>
                <span className="text-lg font-bold text-text-primary tabular-nums">
                  {(selectedOp.valor_estimado || 0).toLocaleString("pt-BR", {
                    style: "currency",
                    currency: "BRL",
                  })}
                </span>
              </div>

              <div className="p-3 bg-[#FAF9F7] rounded-xl border border-border">
                <span className="text-[10px] font-bold uppercase tracking-wider text-text-muted block">
                  Etapa Atual
                </span>
                <span className="text-sm font-bold text-brand-navy-700 capitalize">
                  {ETAPAS.find((e) => e.key === selectedOp.etapa)?.label || selectedOp.etapa}
                </span>
              </div>
            </div>

            {/* Bloco 3: Responsável */}
            <div className="p-3.5 bg-surface rounded-xl border border-border flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-full bg-brand-navy-700 text-white flex items-center justify-center text-xs font-bold">
                  {(selectedOp.responsavel_nome || "MC")
                    .split(" ")
                    .map((n) => n[0])
                    .slice(0, 2)
                    .join("")}
                </div>
                <div>
                  <span className="text-[10px] font-bold uppercase tracking-wider text-text-muted block">
                    Líder Responsável
                  </span>
                  <span className="text-xs font-semibold text-text-primary">
                    {selectedOp.responsavel_nome || "Marina Costa"}
                  </span>
                </div>
              </div>
              <span className="text-xs text-text-muted flex items-center gap-1 font-medium">
                <Clock className="w-3.5 h-3.5" />
                <span>{selectedOp.dias_etapa || 8} dias nesta etapa</span>
              </span>
            </div>

            {/* Bloco 4: Descrição Completa e Tese */}
            <div>
              <h4 className="text-xs font-bold uppercase tracking-wider text-text-muted mb-2 flex items-center gap-1.5">
                <FileText className="w-3.5 h-3.5" />
                <span>Descrição & Tese Outside-In</span>
              </h4>
              <p className="text-xs text-text-secondary leading-relaxed bg-[#FAF9F7] p-4 rounded-xl border border-border/80">
                {selectedOp.descricao || "Nenhuma descrição detalhada informada."}
              </p>
            </div>

            {/* Bloco 5: Template Oficial Katalisis */}
            <div className="p-4 rounded-xl border border-brand-navy-700/20 bg-brand-navy/[0.02]">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h4 className="text-xs font-bold text-brand-navy-700 flex items-center gap-1.5">
                    <Sparkles className="w-3.5 h-3.5 text-brand-red" />
                    <span>Template Oficial de Proposta Comercial</span>
                  </h4>
                  <p className="text-[11px] text-text-secondary mt-1">
                    Slides adaptáveis gerados no padrão Katalisis com estrutura executiva e evidências setoriais.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    alert("A proposta está vinculada ao template adaptável de Proposta Comercial.");
                  }}
                  className="px-3 py-1.5 text-[11px] font-bold text-brand-navy-700 hover:text-brand-red bg-surface border border-border rounded-lg shadow-2xs transition flex items-center gap-1 flex-shrink-0"
                >
                  <span>Abrir Template</span>
                  <ExternalLink className="w-3 h-3" />
                </button>
              </div>
            </div>

            {/* Bloco 6: Histórico de Mudanças de Etapa */}
            <div>
              <h4 className="text-xs font-bold uppercase tracking-wider text-text-muted mb-3 flex items-center gap-1.5">
                <History className="w-3.5 h-3.5" />
                <span>Histórico de Etapas</span>
              </h4>
              <div className="space-y-3 relative before:absolute before:left-3 before:top-2 before:bottom-2 before:w-px before:bg-border">
                <div className="flex items-start gap-3 relative pl-6">
                  <div className="w-2 h-2 rounded-full bg-brand-red absolute left-2 top-1.5" />
                  <div>
                    <span className="text-xs font-bold text-text-primary block">
                      Entrada em {ETAPAS.find((e) => e.key === selectedOp.etapa)?.label}
                    </span>
                    <span className="text-[10px] text-text-muted">Há {selectedOp.dias_etapa || 6} dias</span>
                  </div>
                </div>
                <div className="flex items-start gap-3 relative pl-6">
                  <div className="w-2 h-2 rounded-full bg-border absolute left-2 top-1.5" />
                  <div>
                    <span className="text-xs font-medium text-text-secondary block">
                      Oportunidade criada no acervo comercial
                    </span>
                    <span className="text-[10px] text-text-muted">Há 20 dias</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}
      </Drawer>

      {/* 5. MODAL DE CONFIRMAÇÃO: CONVERSÃO EM PROJETO (Requirement 5a) */}
      {confirmModalOp && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="fixed inset-0 bg-brand-navy/60 backdrop-blur-sm"
            onClick={() => setConfirmModalOp(null)}
            aria-hidden="true"
          />
          <div className="relative bg-surface rounded-2xl max-w-md w-full p-6 shadow-2xl border border-border z-10 animate-in fade-in zoom-in-95 duration-150">
            <div className="w-10 h-10 rounded-full bg-emerald-50 border border-emerald-200 text-success flex items-center justify-center mb-4">
              <Sparkles className="w-5 h-5" />
            </div>

            <h3 className="text-lg font-bold text-text-primary font-heading">
              Converter em projeto ativo?
            </h3>
            <p className="text-xs text-text-secondary mt-1.5 leading-relaxed">
              Converter em projeto? Cliente, escopo e equipe serão herdados automaticamente para o novo workspace.
            </p>

            <div className="p-3 bg-[#FAF9F7] rounded-xl border border-border mt-4 text-xs space-y-1">
              <div className="font-semibold text-text-primary">{confirmModalOp.cliente}</div>
              <div className="text-text-muted line-clamp-1">{confirmModalOp.titulo}</div>
              <div className="font-bold text-brand-navy-700 tabular-nums pt-1">
                {(confirmModalOp.valor_estimado || 0).toLocaleString("pt-BR", {
                  style: "currency",
                  currency: "BRL",
                })}
              </div>
            </div>

            <div className="mt-6 flex items-center justify-end gap-3">
              <button
                type="button"
                onClick={() => setConfirmModalOp(null)}
                className="px-4 py-2 text-xs font-semibold text-text-secondary hover:text-text-primary rounded-xl transition"
              >
                Cancelar
              </button>
              <button
                type="button"
                onClick={() => handleConfirmarCriarProjeto(confirmModalOp)}
                disabled={loadingId === confirmModalOp.id}
                className="px-4 py-2 text-xs font-bold uppercase tracking-wider rounded-xl bg-success text-white hover:bg-emerald-700 transition flex items-center gap-1.5 shadow-sm disabled:opacity-50"
              >
                <CheckCircle className="w-4 h-4" />
                <span>{loadingId === confirmModalOp.id ? "Convertendo..." : "Confirmar e Criar Projeto"}</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: + NOVA OPORTUNIDADE */}
      {isNovaOpModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="fixed inset-0 bg-brand-navy/60 backdrop-blur-sm"
            onClick={() => setIsNovaOpModalOpen(false)}
            aria-hidden="true"
          />
          <div className="relative bg-surface rounded-2xl max-w-lg w-full p-6 shadow-2xl border border-border z-10 animate-in fade-in zoom-in-95 duration-150">
            <div className="flex items-center justify-between pb-3 border-b border-border">
              <h3 className="text-base font-bold text-text-primary font-heading">
                Nova Oportunidade Comercial
              </h3>
              <button
                type="button"
                onClick={() => setIsNovaOpModalOpen(false)}
                className="text-text-muted hover:text-text-primary text-xs"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleCriarNovaOportunidade} className="mt-4 space-y-4">
              <div>
                <label className="text-[11px] font-bold uppercase tracking-wider text-text-muted block mb-1">
                  Cliente *
                </label>
                <input
                  type="text"
                  required
                  placeholder="Ex: Petrobras, Itaú, Suzano"
                  value={novoCliente}
                  onChange={(e) => setNovoCliente(e.target.value)}
                  className="w-full h-9 px-3 text-xs border border-border rounded-xl bg-surface text-text-primary focus:outline-none focus:border-brand-navy-700 focus:ring-1 focus:ring-brand-navy-700"
                />
              </div>

              <div>
                <label className="text-[11px] font-bold uppercase tracking-wider text-text-muted block mb-1">
                  Título da Proposta / Tese *
                </label>
                <input
                  type="text"
                  required
                  placeholder="Ex: Tese de Eficiência Operacional e Entrada em Novos Mercados"
                  value={novoTitulo}
                  onChange={(e) => setNovoTitulo(e.target.value)}
                  className="w-full h-9 px-3 text-xs border border-border rounded-xl bg-surface text-text-primary focus:outline-none focus:border-brand-navy-700 focus:ring-1 focus:ring-brand-navy-700"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-[11px] font-bold uppercase tracking-wider text-text-muted block mb-1">
                    Setor
                  </label>
                  <select
                    value={novoSetor}
                    onChange={(e) => setNovoSetor(e.target.value)}
                    className="w-full h-9 px-2 text-xs border border-border rounded-xl bg-surface text-text-primary focus:outline-none focus:border-brand-navy-700"
                  >
                    {SETORES_OPCOES.map((s) => (
                      <option key={s} value={s}>
                        {s}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="text-[11px] font-bold uppercase tracking-wider text-text-muted block mb-1">
                    Tipo de Projeto
                  </label>
                  <select
                    value={novoTipo}
                    onChange={(e) => setNovoTipo(e.target.value)}
                    className="w-full h-9 px-2 text-xs border border-border rounded-xl bg-surface text-text-primary focus:outline-none focus:border-brand-navy-700"
                  >
                    {TIPOS_OPCOES.map((t) => (
                      <option key={t} value={t}>
                        {t}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-[11px] font-bold uppercase tracking-wider text-text-muted block mb-1">
                    Valor Estimado (R$)
                  </label>
                  <input
                    type="number"
                    value={novoValor}
                    onChange={(e) => setNovoValor(e.target.value)}
                    className="w-full h-9 px-3 text-xs border border-border rounded-xl bg-surface text-text-primary focus:outline-none focus:border-brand-navy-700"
                  />
                </div>

                <div>
                  <label className="text-[11px] font-bold uppercase tracking-wider text-text-muted block mb-1">
                    Etapa Inicial
                  </label>
                  <select
                    value={novaEtapa}
                    onChange={(e) => setNovaEtapa(e.target.value as any)}
                    className="w-full h-9 px-2 text-xs border border-border rounded-xl bg-surface text-text-primary focus:outline-none focus:border-brand-navy-700"
                  >
                    <option value="oportunidade">Oportunidade</option>
                    <option value="elaboracao">Elaboração</option>
                    <option value="enviada">Enviada</option>
                    <option value="negociacao">Negociação</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="text-[11px] font-bold uppercase tracking-wider text-text-muted block mb-1">
                  Descrição do Desafio / Escopo
                </label>
                <textarea
                  rows={3}
                  placeholder="Contexto do cliente, hipóteses iniciais e metas esperadas..."
                  value={novaDescricao}
                  onChange={(e) => setNovaDescricao(e.target.value)}
                  className="w-full p-2.5 text-xs border border-border rounded-xl bg-surface text-text-primary focus:outline-none focus:border-brand-navy-700"
                />
              </div>

              <div className="pt-3 border-t border-border flex items-center justify-end gap-3">
                <button
                  type="button"
                  onClick={() => setIsNovaOpModalOpen(false)}
                  className="px-4 py-2 text-xs font-semibold text-text-secondary hover:text-text-primary rounded-xl transition"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 text-xs font-bold uppercase tracking-wider rounded-xl bg-brand-navy text-white hover:bg-brand-navy-700 transition shadow-sm"
                >
                  Registrar Oportunidade
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
