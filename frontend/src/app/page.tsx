"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  FolderKanban,
  KanbanSquare,
  Search,
  Network,
  Plus,
  ArrowRight,
  Lock,
  CheckCircle2,
  TrendingUp,
  Building2,
  FileText,
  Users,
} from "lucide-react";
import { api } from "@/lib/api";

interface PainelResumo {
  projetos_em_andamento: number;
  acervo_projetos_total: number;
  oportunidades_no_funil: number;
  meus_projetos_count: number;
  consultores_ativos: number;
}

interface ProjetoCard {
  id: string;
  codinome: string;
  titulo?: string;
  cliente?: string;
  setor: string;
  tipo: string;
  natureza: string;
  lider_nome: string;
  progresso: number;
  is_membro: boolean;
}

export default function PainelPage() {
  const [resumo, setResumo] = useState<PainelResumo>({
    projetos_em_andamento: 8,
    acervo_projetos_total: 1042,
    oportunidades_no_funil: 14,
    meus_projetos_count: 3,
    consultores_ativos: 32,
  });

  const [projetos, setProjetos] = useState<ProjetoCard[]>([
    {
      id: "p1",
      codinome: "Projeto Alpha",
      titulo: "Entrada no mercado de biometano",
      cliente: "Grande Distribuidora de Combustíveis",
      setor: "Energia & Infra",
      tipo: "Crescimento",
      natureza: "Tamanho de Mercado",
      lider_nome: "Marina Costa",
      progresso: 65,
      is_membro: true,
    },
    {
      id: "p2",
      codinome: "Projeto Beta",
      titulo: "Revisão de modelo comercial e pricing",
      cliente: "Multinacional Agroindustrial",
      setor: "Agronegócio",
      tipo: "Competitividade",
      natureza: "Pricing & Elasticidade",
      lider_nome: "Carlos Eduardo",
      progresso: 40,
      is_membro: true,
    },
    {
      id: "p3",
      codinome: "Projeto Restrito",
      setor: "Varejo & Farma",
      tipo: "Produtividade",
      natureza: "Eficiência Operacional",
      lider_nome: "Rodrigo Mendonça",
      progresso: 80,
      is_membro: false,
    },
    {
      id: "p4",
      codinome: "Projeto Restrito",
      setor: "Serviços Financeiros",
      tipo: "Desenvolvimento",
      natureza: "Go-to-market B2B",
      lider_nome: "Luciana Prado",
      progresso: 25,
      is_membro: false,
    },
  ]);

  const [loading, setLoading] = useState(false);

  useEffect(() => {
    async function loadData() {
      try {
        const [resumoData, projsData] = await Promise.all([
          api.get("/api/v1/painel/resumo").catch(() => null),
          api.get("/api/v1/painel/projetos-andamento").catch(() => null),
        ]);
        if (resumoData) setResumo(resumoData);
        if (projsData && Array.isArray(projsData)) setProjetos(projsData);
      } catch (err) {
        console.error("Usando dados base do painel:", err);
      }
    }
    loadData();
  }, []);

  return (
    <div className="space-y-8 pb-8">
      {/* Top Banner */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 border-b border-border pb-6">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="text-[10px] font-black tracking-widest text-brand-navy-700 uppercase bg-tag-bg px-2.5 py-0.5 rounded-full">
              MÉTODO OUTSIDE-IN
            </span>
            <span className="text-xs text-text-secondary">• Teste de Hipóteses & Evidências Diretas</span>
          </div>
          <h1 className="text-3xl font-light text-text-primary tracking-tight mt-1">
            Painel da Firma
          </h1>
          <p className="text-sm text-text-secondary mt-1">
            Métricas agregadas da Katalisis, projetos em andamento e inteligência sobre mais de 1.000 projetos.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <Link
            href="/funil"
            className="px-4 py-2 rounded-full border border-border text-xs font-bold text-text-primary hover:border-brand-navy-700 transition flex items-center gap-2"
          >
            <KanbanSquare className="w-3.5 h-3.5 text-text-secondary" />
            <span>Funil de Propostas</span>
          </Link>
          <Link
            href="/projects"
            className="px-5 py-2 rounded-full bg-brand-red hover:bg-brand-red-hover text-xs font-bold text-white uppercase tracking-wider transition shadow flex items-center gap-2"
          >
            <Plus className="w-4 h-4" />
            <span>Novo Projeto</span>
          </Link>
        </div>
      </div>

      {/* Métricas Agregadas */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="bg-surface p-5 rounded-2xl border border-border shadow-sm">
          <span className="text-[10px] font-black uppercase tracking-wider text-text-secondary">
            Em Andamento
          </span>
          <div className="text-3xl font-normal text-text-primary mt-2 tabular-nums">
            {resumo.projetos_em_andamento}
          </div>
          <span className="text-xs text-text-secondary font-medium flex items-center gap-1 mt-1">
            <Building2 className="w-3.5 h-3.5 text-text-secondary" />
            {resumo.meus_projetos_count} na sua equipe
          </span>
        </div>

        <div className="bg-surface p-5 rounded-2xl border border-border shadow-sm">
          <span className="text-[10px] font-black uppercase tracking-wider text-text-secondary">
            Funil Comercial
          </span>
          <div className="text-3xl font-normal text-text-primary mt-2 tabular-nums">
            {resumo.oportunidades_no_funil}
          </div>
          <span className="text-xs text-text-secondary font-medium flex items-center gap-1 mt-1">
            <TrendingUp className="w-3.5 h-3.5 text-text-secondary" />
            R$ 4.2M em pipeline
          </span>
        </div>

        <div className="bg-surface p-5 rounded-2xl border border-border shadow-sm">
          <span className="text-[10px] font-black uppercase tracking-wider text-text-secondary">
            Acervo Histórico
          </span>
          <div className="text-3xl font-normal text-text-primary mt-2 tabular-nums">
            {resumo.acervo_projetos_total.toLocaleString("pt-BR")}
          </div>
          <span className="text-xs text-text-secondary font-medium flex items-center gap-1 mt-1">
            <CheckCircle2 className="w-3.5 h-3.5 text-text-secondary" />
            100% Curado & Anonimizado
          </span>
        </div>

        <div className="bg-surface p-5 rounded-2xl border border-border shadow-sm">
          <span className="text-[10px] font-black uppercase tracking-wider text-text-secondary">
            Consultores Ativos
          </span>
          <div className="text-3xl font-normal text-text-primary mt-2 tabular-nums">
            {resumo.consultores_ativos}
          </div>
          <span className="text-xs text-text-secondary font-medium flex items-center gap-1 mt-1">
            <Users className="w-3.5 h-3.5 text-text-secondary" />
            São Paulo & Projetos Brasil
          </span>
        </div>
      </div>

      {/* Projetos em Andamento (com isolamento hermético) */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-xl font-normal text-text-primary">Projetos Ativos da Firma</h2>
            <p className="text-xs text-text-secondary">
              Membros acessam a área de trabalho completa. Não membros visualizam metadados restritos.
            </p>
          </div>
          <Link
            href="/projects"
            className="text-xs font-bold text-brand-navy-700 hover:underline flex items-center gap-1"
          >
            <span>Ver Meus Projetos</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {projetos.map((proj) => (
            <div
              key={proj.id}
              className={`p-5 rounded-2xl border transition shadow-sm bg-surface ${
                proj.is_membro
                  ? "border-border hover:border-brand-navy-700"
                  : "border-dashed border-border bg-surface"
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span
                      className={`text-xs font-bold uppercase tracking-wider px-2 py-0.5 rounded-full ${
                        proj.is_membro
                          ? "bg-tag-bg text-brand-navy-700"
                          : "bg-tag-bg text-text-muted"
                      }`}
                    >
                      {proj.codinome}
                    </span>
                    <span className="text-[11px] text-text-secondary">• {proj.setor}</span>
                  </div>

                  {proj.is_membro ? (
                    <div>
                      <h3 className="text-base font-semibold text-text-primary">
                        {proj.titulo}
                      </h3>
                      <p className="text-xs text-brand-navy-700 font-medium">{proj.cliente}</p>
                    </div>
                  ) : (
                    <div className="py-1">
                      <div className="inline-flex items-center gap-1.5 text-xs text-text-muted font-medium">
                        <Lock className="w-3.5 h-3.5 text-text-muted" />
                        <span>Área de trabalho restrita aos membros da equipe</span>
                      </div>
                    </div>
                  )}
                </div>

                {proj.is_membro && (
                  <Link
                    href={`/projects/${proj.id}`}
                    className="p-2 rounded-full hover:bg-tag-bg text-brand-navy-700 transition"
                    title="Abrir Área de Trabalho"
                  >
                    <ArrowRight className="w-4 h-4" />
                  </Link>
                )}
              </div>

              <div className="mt-4 pt-3 border-t border-border flex items-center justify-between text-xs text-text-secondary">
                <div>
                  <span className="font-semibold text-text-primary">Líder:</span> {proj.lider_nome}
                </div>
                <div className="flex items-center gap-2">
                  <span className="tabular-nums">{proj.progresso}%</span>
                  <div className="w-16 h-2 rounded-full bg-border overflow-hidden">
                    <div
                      className="h-full bg-brand-navy-700 rounded-full"
                      style={{ width: `${proj.progresso}%` }}
                    />
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Inteligência & Acervo Atalhos */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6 pt-4">
        <div className="bg-brand-navy text-white p-6 rounded-2xl shadow space-y-4 border border-border">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-white/10 flex items-center justify-center text-white/80">
              <Search className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-lg font-normal text-white">Consulta ao Acervo Histórico</h3>
              <p className="text-xs text-white/70">
                Mais de 1.000 projetos passados com fontes citadas slide a slide.
              </p>
            </div>
          </div>
          <p className="text-xs text-white/70 leading-relaxed">
            Faça perguntas em linguagem natural sobre metodologias, benchmarks de mercado e estruturas de entregáveis aprovados em projetos anteriores.
          </p>
          <Link
            href="/acervo"
            className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-white bg-brand-navy-700 hover:bg-white/10 px-4 py-2 rounded-full transition"
          >
            <span>Consultar Acervo</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        <div className="bg-surface p-6 rounded-2xl border border-border shadow-sm space-y-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-tag-bg flex items-center justify-center text-brand-navy-700">
              <Network className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-lg font-normal text-text-primary">Grafo de Projetos</h3>
              <p className="text-xs text-text-secondary">
                Matriz consolidada Setor × Natureza do Trabalho da Katalisis.
              </p>
            </div>
          </div>
          <p className="text-xs text-text-secondary leading-relaxed">
            Explore visualmente as interseções de atuação da firma entre setores (Energia, Agro, Varejo, Farma) e naturezas (Pricing, Tamanho de Mercado, Go-to-market).
          </p>
          <Link
            href="/grafo"
            className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-text-primary border border-border hover:bg-tag-bg px-4 py-2 rounded-full transition"
          >
            <span>Explorar Matriz</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>
      </div>
    </div>
  );
}
