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
  { key: "oportunidade", label: "Oportunidade", cor: "bg-slate-100 text-slate-700" },
  { key: "elaboracao", label: "Elaboração", cor: "bg-[#E3EFF3] text-[#005268]" },
  { key: "enviada", label: "Enviada", cor: "bg-[#FBF0D9] text-[#8F5B00]" },
  { key: "negociacao", label: "Negociação", cor: "bg-[#FBECEE] text-[#C42D3F]" },
  { key: "ganha", label: "Ganha / Projeto", cor: "bg-[#E4F2EB] text-[#1F7A55]" },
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
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 border-b border-[#E4E4EC] pb-6">
        <div>
          <span className="text-[11px] font-black tracking-widest text-[#5F5E7C] uppercase">
            Comercial & Propostas
          </span>
          <h1 className="text-3xl font-light text-[#002735] tracking-tight mt-1">
            Funil de Propostas
          </h1>
          <p className="text-sm text-[#5F5E7C] mt-1">
            Gestão visual Kanban: da oportunidade à proposta no template oficial até a conversão em projeto ativo.
          </p>
        </div>

        <div className="flex items-center gap-4">
          <div className="text-right">
            <span className="text-[10px] font-black uppercase text-[#5F5E7C]">Total em Pipeline</span>
            <div className="text-xl font-semibold text-[#002735] num">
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
            <div key={key} className="bg-[#F6F6F9] rounded-2xl p-4 flex flex-col min-w-[240px]">
              <div className="flex items-center justify-between mb-2">
                <span className={`text-[11px] font-black uppercase tracking-wider px-2 py-0.5 rounded-full ${cor}`}>
                  {label}
                </span>
                <span className="text-xs font-bold text-slate-500">{cards.length}</span>
              </div>
              <div className="text-[11px] text-[#5F5E7C] mb-4 num font-medium">
                {subtotal.toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}
              </div>

              <div className="space-y-3 flex-1">
                {cards.map((op) => (
                  <div
                    key={op.id}
                    className="bg-white p-4 rounded-xl border border-[#E4E4EC] shadow-sm space-y-3 hover:border-[#005268] transition"
                  >
                    <div>
                      <div className="flex items-center justify-between">
                        <span className="text-[10px] font-black uppercase tracking-wider text-[#C42D3F]">
                          {op.tipo}
                        </span>
                        <span className="text-[10px] text-slate-400">{op.setor}</span>
                      </div>
                      <h4 className="text-sm font-semibold text-[#002735] mt-1 leading-snug">
                        {op.cliente}
                      </h4>
                      <p className="text-xs text-[#005268] font-medium">{op.titulo}</p>
                    </div>

                    <p className="text-xs text-[#5F5E7C] line-clamp-2 leading-relaxed">
                      {op.descricao}
                    </p>

                    <div className="pt-2 border-t border-slate-100 flex items-center justify-between text-xs">
                      <span className="font-semibold text-[#002735] num">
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
                            <span className="text-[10px] text-slate-400">Mover:</span>
                            <select
                              value={op.etapa}
                              onChange={(e) => handleMudarEtapa(op.id, e.target.value)}
                              className="text-xs border border-slate-200 rounded px-1.5 py-0.5 bg-slate-50 text-slate-700"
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
                            className="w-full text-[11px] font-bold uppercase tracking-wider py-1.5 px-2 rounded-lg bg-[#005268] text-white hover:bg-[#003d4d] transition flex items-center justify-center gap-1 shadow-sm"
                            title="Converte em projeto herdando cliente, escopo e equipe"
                          >
                            <Sparkles className="w-3 h-3 text-[#EA7F5E]" />
                            <span>{loadingId === op.id ? "Criando..." : "Criar Projeto"}</span>
                          </button>
                        </>
                      ) : (
                        <div className="flex items-center justify-between pt-1">
                          <span className="text-[11px] font-bold text-[#1F7A55] flex items-center gap-1">
                            <CheckCircle className="w-3.5 h-3.5" />
                            <span>Convertido</span>
                          </span>
                          {op.projeto_id && (
                            <Link
                              href={`/projects/${op.projeto_id}`}
                              className="text-[11px] font-bold text-[#005268] hover:underline flex items-center gap-0.5"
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
