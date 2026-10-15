"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  CheckCircle,
  FileCheck,
  ChevronRight,
  Sparkles,
} from "lucide-react";
import { api } from "@/lib/api";
import PageHeader from "@/components/ui/PageHeader";
import Tooltip from "@/components/ui/Tooltip";

interface Oportunidade {
  id: string;
  cliente: string;
  titulo: string;
  setor: string;
  tipo: string;
  natureza: string;
  descricao: string;
  valor_estimado: number;
  etapa: "oportunidade" | "elaboracao" | "enviada" | "negociacao" | "ganha" | "perdida";
  projeto_id?: string;
}

const ETAPAS = [
  { key: "oportunidade", label: "Oportunidade", cor: "bg-tag-bg text-text-secondary" },
  { key: "elaboracao", label: "Elaboração", cor: "bg-tag-bg text-brand-navy-700" },
  { key: "enviada", label: "Enviada", cor: "bg-tag-bg text-text-primary" },
  { key: "negociacao", label: "Negociação", cor: "bg-tag-bg text-brand-navy-700" },
  { key: "ganha", label: "Ganha / Projeto", cor: "bg-emerald-50 text-success border border-emerald-200/60" },
];

export default function FunilPage() {
  const [oportunidades, setOportunidades] = useState<Oportunidade[]>([
    {
      id: "op-1",
      cliente: "Grupo Votorantim",
      titulo: "Estratégia de Descarbonização e Novos Negócios",
      setor: "Energia & Indústria",
      tipo: "Crescimento",
      natureza: "Entrada em novo mercado",
      descricao: "Estudo outside-in para estruturação de tese de investimento em hidrogênio verde.",
      valor_estimado: 450000,
      etapa: "elaboracao",
    },
    {
      id: "op-2",
      cliente: "Raízen",
      titulo: "Otimização de Logística e Distribuição",
      setor: "Agronegócio & Combustíveis",
      tipo: "Produtividade",
      natureza: "Diagnóstico operacional",
      descricao: "Mapeamento de gargalos em terminais e revisão de malha de transporte multimodal.",
      valor_estimado: 320000,
      etapa: "enviada",
    },
    {
      id: "op-3",
      cliente: "Hospital Albert Einstein",
      titulo: "Dimensionamento de Mercado para Telessaúde B2B",
      setor: "Saúde",
      tipo: "Crescimento",
      natureza: "Tamanho de mercado",
      descricao: "Pesquisa primária com operadoras e dimensionamento de receita potencial.",
      valor_estimado: 280000,
      etapa: "negociacao",
    },
    {
      id: "op-4",
      cliente: "Banco Votorantim (BV)",
      titulo: "Modelo de Crédito Descarbonizado para PMEs",
      setor: "Serviços Financeiros",
      tipo: "Desenvolvimento",
      natureza: "Go-to-market",
      descricao: "Tese de produtos financeiros verdes para pequenas e médias empresas.",
      valor_estimado: 380000,
      etapa: "oportunidade",
    },
  ]);

  const [loadingId, setLoadingId] = useState<string | null>(null);

  useEffect(() => {
    api
      .get("/api/v1/oportunidades")
      .then((data) => {
        if (Array.isArray(data) && data.length > 0) setOportunidades(data);
      })
      .catch(() => {});
  }, []);

  const handleMudarEtapa = async (id: string, novaEtapa: string) => {
    try {
      await api.patch(`/api/v1/oportunidades/${id}`, { etapa: novaEtapa });
      setOportunidades((prev) =>
        prev.map((op) => (op.id === id ? { ...op, etapa: novaEtapa as any } : op))
      );
    } catch (err) {
      console.error("Erro ao mudar etapa:", err);
    }
  };

  const handleCriarProjeto = async (op: Oportunidade) => {
    setLoadingId(op.id);
    try {
      const res = await api.post(`/api/v1/oportunidades/${op.id}/criar-projeto`);
      if (res.projeto_id) {
        setOportunidades((prev) =>
          prev.map((item) =>
            item.id === op.id ? { ...item, etapa: "ganha", projeto_id: res.projeto_id } : item
          )
        );
        window.location.href = `/projects/${res.projeto_id}`;
      }
    } catch (err) {
      console.error("Erro ao criar projeto:", err);
    } finally {
      setLoadingId(null);
    }
  };

  const totalPipeline = oportunidades
    .filter((o) => o.etapa !== "perdida")
    .reduce((acc, curr) => acc + (curr.valor_estimado || 0), 0);

  return (
    <div className="space-y-6">
      {/* Cabeçalho Unificado com Design System */}
      <PageHeader
        eyebrow="Comercial & Propostas"
        title="Funil de Propostas"
        subtitle="Gestão visual Kanban: da oportunidade à proposta no template oficial até a conversão em projeto ativo."
        metric={{
          label: "Total em Pipeline",
          value: totalPipeline.toLocaleString("pt-BR", { style: "currency", currency: "BRL" }),
        }}
      />

      {/* Kanban Board com Scroll Horizontal e Margens Espelhadas */}
      <div className="overflow-x-auto pb-6 pt-1 -mx-4 sm:-mx-6 lg:-mx-8 px-4 sm:px-6 lg:px-8">
        <div className="flex items-start gap-4 min-w-max pb-2">
          {ETAPAS.map(({ key, label, cor }) => {
            const cards = oportunidades.filter((op) => op.etapa === key);
            const subtotal = cards.reduce((acc, c) => acc + (c.valor_estimado || 0), 0);

            return (
              <div
                key={key}
                className="w-[320px] min-w-[320px] max-w-[320px] flex-shrink-0 bg-[#F5F3EF] border border-border/80 rounded-2xl p-4 flex flex-col min-h-[620px]"
              >
                {/* Cabeçalho da Coluna Padronizado */}
                <div className="flex items-center justify-between gap-2">
                  <span className={`text-[11px] font-black uppercase tracking-wider px-2.5 py-1 rounded-full ${cor}`}>
                    {label}
                  </span>
                  <span className="text-xs font-bold text-text-secondary bg-surface px-2.5 py-0.5 rounded-full border border-border/60 tabular-nums">
                    {cards.length}
                  </span>
                </div>

                <div className="text-[11px] text-text-secondary mt-2 mb-3 tabular-nums font-semibold flex items-center justify-between">
                  <span className="text-text-muted font-normal uppercase text-[10px] tracking-wider">
                    Subtotal:
                  </span>
                  <span>{subtotal.toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}</span>
                </div>

                <div className="h-px bg-border/80 mb-3" />

                {/* Lista de Cards ou Estado Vazio Padronizado */}
                <div className="space-y-3 flex-1 flex flex-col">
                  {cards.length === 0 ? (
                    <div className="flex-1 flex flex-col items-center justify-center p-6 border-2 border-dashed border-border/80 rounded-xl text-center min-h-[220px]">
                      <div className="w-8 h-8 rounded-full bg-surface flex items-center justify-center text-text-muted mb-2 border border-border/50">
                        <FileCheck className="w-4 h-4 text-text-muted" />
                      </div>
                      <p className="text-xs font-medium text-text-muted">
                        {key === "ganha" ? "Nenhuma proposta ganha ainda" : "Nenhuma proposta nesta etapa"}
                      </p>
                    </div>
                  ) : (
                    cards.map((op) => (
                      <div
                        key={op.id}
                        className="bg-surface p-4 rounded-xl border border-border shadow-sm flex flex-col transition-all duration-150 hover:border-brand-navy-700 hover:shadow-md focus-within:border-brand-navy-700"
                      >
                        {/* Linha superior: Natureza (esq) e Setor (dir) */}
                        <div className="flex items-start justify-between gap-3 mb-2">
                          <span className="text-[10px] font-black uppercase tracking-wider px-2 py-0.5 rounded-full bg-tag-bg text-brand-navy-700 whitespace-nowrap flex-shrink-0">
                            {op.tipo}
                          </span>
                          <span className="text-[11px] text-text-secondary text-right line-clamp-2 leading-tight flex-1 min-w-0 font-medium">
                            {op.setor}
                          </span>
                        </div>

                        {/* Nome do Cliente */}
                        <h4 className="text-sm font-semibold text-text-primary leading-snug line-clamp-1">
                          {op.cliente}
                        </h4>

                        {/* Título da Proposta */}
                        <p className="text-xs text-brand-navy-700 font-medium line-clamp-2 min-h-[2.25rem] leading-snug mt-0.5">
                          {op.titulo}
                        </p>

                        {/* Descrição com altura uniforme */}
                        <p className="text-xs text-text-secondary line-clamp-2 min-h-[2.25rem] leading-relaxed mt-1.5">
                          {op.descricao}
                        </p>

                        {/* Valor Estimado */}
                        <div className="pt-2 mt-2 border-t border-border flex items-center justify-between text-xs">
                          <span className="text-[10px] uppercase font-bold text-text-muted tracking-wider">
                            Valor Estimado:
                          </span>
                          <span className="font-semibold text-text-primary tabular-nums">
                            {(op.valor_estimado || 0).toLocaleString("pt-BR", {
                              style: "currency",
                              currency: "BRL",
                            })}
                          </span>
                        </div>

                        {/* Bloco de Ações Ancorado na Base */}
                        <div className="mt-auto pt-3 border-t border-border/70 flex flex-col gap-2">
                          {key !== "ganha" ? (
                            <>
                              <div className="flex items-center gap-2 w-full">
                                <span className="text-[11px] text-text-secondary font-medium flex-shrink-0">
                                  Mover:
                                </span>
                                <select
                                  value={op.etapa}
                                  onChange={(e) => handleMudarEtapa(op.id, e.target.value)}
                                  className="flex-1 h-8 text-xs border border-border rounded-lg px-2 bg-surface text-text-primary focus:outline-none focus:border-brand-navy-700 focus:ring-1 focus:ring-brand-navy-700"
                                >
                                  <option value="oportunidade">Oportunidade</option>
                                  <option value="elaboracao">Elaboração</option>
                                  <option value="enviada">Enviada</option>
                                  <option value="negociacao">Negociação</option>
                                  <option value="ganha">Ganha</option>
                                </select>
                              </div>

                              <Tooltip content="Converte em projeto herdando cliente, escopo e equipe" className="w-full">
                                <button
                                  onClick={() => handleCriarProjeto(op)}
                                  disabled={loadingId === op.id}
                                  className="w-full h-8 text-[11px] font-bold uppercase tracking-wider rounded-lg bg-brand-navy text-white hover:bg-brand-navy-700 transition flex items-center justify-center gap-1.5 shadow-sm disabled:opacity-50"
                                >
                                  <Sparkles className="w-3.5 h-3.5 text-white/80" />
                                  <span>{loadingId === op.id ? "Criando..." : "Criar Projeto"}</span>
                                </button>
                              </Tooltip>
                            </>
                          ) : (
                            <div className="h-8 flex items-center justify-between px-1">
                              <span className="text-xs font-bold text-success flex items-center gap-1.5">
                                <CheckCircle className="w-4 h-4 text-success" />
                                <span>Convertido</span>
                              </span>
                              {op.projeto_id && (
                                <Link
                                  href={`/projects/${op.projeto_id}`}
                                  className="text-xs font-bold text-brand-navy-700 hover:text-brand-red transition flex items-center gap-1"
                                >
                                  <span>Abrir Workspace</span>
                                  <ChevronRight className="w-3.5 h-3.5" />
                                </Link>
                              )}
                            </div>
                          )}
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
