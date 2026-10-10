"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  KanbanSquare,
  Plus,
  ArrowRight,
  TrendingUp,
  Building2,
  Calendar,
  CheckCircle,
  FileCheck,
  ChevronRight,
  Sparkles,
} from "lucide-react";
import { api } from "@/lib/api";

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
  { key: "ganha", label: "Ganha / Projeto", cor: "bg-tag-bg text-success" },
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
    <div className="space-y-6 py-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 border-b border-border pb-6">
        <div>
          <span className="text-[11px] font-black tracking-widest text-text-secondary uppercase">
            Comercial & Propostas
          </span>
          <h1 className="text-3xl font-light text-text-primary tracking-tight mt-1">
            Funil de Propostas
          </h1>
          <p className="text-sm text-text-secondary mt-1">
            Gestão visual Kanban: da oportunidade à proposta no template oficial até a conversão em projeto ativo.
          </p>
        </div>

        <div className="flex items-center gap-4">
          <div className="text-right">
            <span className="text-[10px] font-black uppercase text-text-secondary">Total em Pipeline</span>
            <div className="text-xl font-semibold text-text-primary tabular-nums">
              {totalPipeline.toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}
            </div>
          </div>
        </div>
      </div>

      {/* Kanban Board */}
      <div className="grid grid-cols-1 md:grid-cols-5 gap-4 overflow-x-auto pb-4">
        {ETAPAS.map(({ key, label, cor }) => {
          const cards = oportunidades.filter((op) => op.etapa === key);
          const subtotal = cards.reduce((acc, c) => acc + (c.valor_estimado || 0), 0);

          return (
            <div key={key} className="bg-tag-bg rounded-2xl p-4 flex flex-col min-w-[240px]">
              <div className="flex items-center justify-between mb-2">
                <span className={`text-[11px] font-black uppercase tracking-wider px-2 py-0.5 rounded-full ${cor}`}>
                  {label}
                </span>
                <span className="text-xs font-bold text-text-secondary tabular-nums">{cards.length}</span>
              </div>
              <div className="text-[11px] text-text-secondary mb-4 tabular-nums font-medium">
                {subtotal.toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}
              </div>

              <div className="space-y-3 flex-1">
                {cards.map((op) => (
                  <div
                    key={op.id}
                    className="bg-surface p-4 rounded-xl border border-border shadow-sm space-y-3 hover:border-brand-navy-700 transition"
                  >
                    <div>
                      <div className="flex items-center justify-between">
                        <span className="text-[10px] font-black uppercase tracking-wider text-brand-navy-700">
                          {op.tipo}
                        </span>
                        <span className="text-[10px] text-text-muted">{op.setor}</span>
                      </div>
                      <h4 className="text-sm font-semibold text-text-primary mt-1 leading-snug">
                        {op.cliente}
                      </h4>
                      <p className="text-xs text-brand-navy-700 font-medium">{op.titulo}</p>
                    </div>

                    <p className="text-xs text-text-secondary line-clamp-2 leading-relaxed">
                      {op.descricao}
                    </p>

                    <div className="pt-2 border-t border-border flex items-center justify-between text-xs">
                      <span className="font-semibold text-text-primary tabular-nums">
                        {(op.valor_estimado || 0).toLocaleString("pt-BR", {
                          style: "currency",
                          currency: "BRL",
                        })}
                      </span>
                    </div>

                    {/* Ações por etapa */}
                    <div className="pt-1 flex flex-col gap-1.5">
                      {key !== "ganha" ? (
                        <>
                          <div className="flex items-center gap-1">
                            <span className="text-[10px] text-text-secondary">Mover:</span>
                            <select
                              value={op.etapa}
                              onChange={(e) => handleMudarEtapa(op.id, e.target.value)}
                              className="text-xs border border-border rounded px-1.5 py-0.5 bg-surface text-text-primary"
                            >
                              <option value="oportunidade">Oportunidade</option>
                              <option value="elaboracao">Elaboração</option>
                              <option value="enviada">Enviada</option>
                              <option value="negociacao">Negociação</option>
                              <option value="ganha">Ganha</option>
                            </select>
                          </div>

                          <button
                            onClick={() => handleCriarProjeto(op)}
                            disabled={loadingId === op.id}
                            className="w-full text-[11px] font-bold uppercase tracking-wider py-1.5 px-2 rounded-lg bg-brand-navy text-white hover:bg-brand-navy-700 transition flex items-center justify-center gap-1 shadow-sm"
                            title="Converte em projeto herdando cliente, escopo e equipe"
                          >
                            <Sparkles className="w-3 h-3 text-white/80" />
                            <span>{loadingId === op.id ? "Criando..." : "Criar Projeto"}</span>
                          </button>
                        </>
                      ) : (
                        <div className="flex items-center justify-between pt-1">
                          <span className="text-[11px] font-bold text-success flex items-center gap-1">
                            <CheckCircle className="w-3.5 h-3.5 text-success" />
                            <span>Convertido</span>
                          </span>
                          {op.projeto_id && (
                            <Link
                              href={`/projects/${op.projeto_id}`}
                              className="text-[11px] font-bold text-brand-navy-700 hover:underline flex items-center gap-0.5"
                            >
                              <span>Abrir</span>
                              <ChevronRight className="w-3 h-3" />
                            </Link>
                          )}
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
