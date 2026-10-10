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
    <div className="space-y-8 py-6">
      {/* Top Banner */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 border-b border-[#E4E4EC] pb-6">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="text-[10px] font-black tracking-widest text-[#C42D3F] uppercase bg-[#FBECEE] px-2.5 py-0.5 rounded-full">
              MÉTODO OUTSIDE-IN
            </span>
            <span className="text-xs text-[#5F5E7C]">• Teste de Hipóteses & Evidências Diretas</span>
          </div>
          <h1 className="text-3xl font-light text-[#002735] tracking-tight mt-1">
            Painel da Firma
          </h1>
          <p className="text-sm text-[#5F5E7C] mt-1">
            Métricas agregadas da Katalisis, projetos em andamento e inteligência sobre mais de 1.000 projetos.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <Link
            href="/funil"
            className="px-4 py-2 rounded-full border border-[#CFCFDB] text-xs font-bold text-[#002735] hover:border-[#005268] transition flex items-center gap-2"
          >
            <KanbanSquare className="w-3.5 h-3.5 text-[#C42D3F]" />
            <span>Funil de Propostas</span>
          </Link>
          <Link
            href="/projects"
            className="px-5 py-2 rounded-full bg-[#C42D3F] hover:bg-[#A5252F] text-xs font-bold text-white uppercase tracking-wider transition shadow flex items-center gap-2"
          >
            <Plus className="w-4 h-4" />
            <span>Novo Projeto</span>
          </Link>
        </div>
      </div>

      {/* Métricas Agregadas */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="bg-white p-5 rounded-2xl border border-[#E4E4EC] shadow-sm">
          <span className="text-[10px] font-black uppercase tracking-wider text-[#5F5E7C]">
            Em Andamento
          </span>
          <div className="text-3xl font-normal text-[#002735] mt-2 num">
            {resumo.projetos_em_andamento}
          </div>
          <span className="text-xs text-[#005268] font-medium flex items-center gap-1 mt-1">
            <Building2 className="w-3.5 h-3.5" />
            {resumo.meus_projetos_count} na sua equipe
          </span>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-[#E4E4EC] shadow-sm">
          <span className="text-[10px] font-black uppercase tracking-wider text-[#5F5E7C]">
            Funil Comercial
          </span>
          <div className="text-3xl font-normal text-[#002735] mt-2 num">
            {resumo.oportunidades_no_funil}
          </div>
          <span className="text-xs text-[#EA7F5E] font-medium flex items-center gap-1 mt-1">
            <TrendingUp className="w-3.5 h-3.5" />
            R$ 4.2M em pipeline
          </span>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-[#E4E4EC] shadow-sm">
          <span className="text-[10px] font-black uppercase tracking-wider text-[#5F5E7C]">
            Acervo Histórico
          </span>
          <div className="text-3xl font-normal text-[#002735] mt-2 num">
            {resumo.acervo_projetos_total.toLocaleString("pt-BR")}
          </div>
          <span className="text-xs text-[#1F7A55] font-medium flex items-center gap-1 mt-1">
            <CheckCircle2 className="w-3.5 h-3.5" />
            100% Curado & Anonimizado
          </span>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-[#E4E4EC] shadow-sm">
          <span className="text-[10px] font-black uppercase tracking-wider text-[#5F5E7C]">
            Consultores Ativos
          </span>
          <div className="text-3xl font-normal text-[#002735] mt-2 num">
            {resumo.consultores_ativos}
          </div>
          <span className="text-xs text-[#8B8AAA] font-medium flex items-center gap-1 mt-1">
            <Users className="w-3.5 h-3.5" />
            São Paulo & Projetos Brasil
          </span>
        </div>
      </div>

      {/* Projetos em Andamento (com isolamento hermético) */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-xl font-normal text-[#002735]">Projetos Ativos da Firma</h2>
            <p className="text-xs text-[#5F5E7C]">
              Membros acessam a área de trabalho completa. Não membros visualizam metadados restritos.
            </p>
          </div>
          <Link
            href="/projects"
            className="text-xs font-bold text-[#C42D3F] hover:underline flex items-center gap-1"
          >
            <span>Ver Meus Projetos</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {projetos.map((proj) => (
            <div
              key={proj.id}
              className={`p-5 rounded-2xl border transition shadow-sm bg-white ${
                proj.is_membro
                  ? "border-[#E4E4EC] hover:border-[#005268]"
                  : "border-dashed border-slate-300 bg-slate-50/50"
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span
                      className={`text-xs font-bold uppercase tracking-wider px-2 py-0.5 rounded-full ${
                        proj.is_membro
                          ? "bg-[#E3EFF3] text-[#005268]"
                          : "bg-slate-200 text-slate-600"
                      }`}
                    >
                      {proj.codinome}
                    </span>
                    <span className="text-[11px] text-[#5F5E7C]">• {proj.setor}</span>
                  </div>

                  {proj.is_membro ? (
                    <div>
                      <h3 className="text-base font-semibold text-[#002735]">
                        {proj.titulo}
                      </h3>
                      <p className="text-xs text-[#005268] font-medium">{proj.cliente}</p>
                    </div>
                  ) : (
                    <div className="py-1">
                      <div className="inline-flex items-center gap-1.5 text-xs text-slate-500 font-medium">
                        <Lock className="w-3.5 h-3.5 text-slate-400" />
                        <span>Área de trabalho restrita aos membros da equipe</span>
                      </div>
                    </div>
                  )}
                </div>

                {proj.is_membro && (
                  <Link
                    href={`/projects/${proj.id}`}
                    className="p-2 rounded-full hover:bg-slate-100 text-[#005268] transition"
                    title="Abrir Área de Trabalho"
                  >
                    <ArrowRight className="w-4 h-4" />
                  </Link>
                )}
              </div>

              <div className="mt-4 pt-3 border-t border-[#E4E4EC] flex items-center justify-between text-xs text-[#5F5E7C]">
                <div>
                  <span className="font-semibold text-[#002735]">Líder:</span> {proj.lider_nome}
                </div>
                <div className="flex items-center gap-2">
                  <span>{proj.progresso}%</span>
                  <div className="w-16 h-2 rounded-full bg-slate-100 overflow-hidden">
                    <div
                      className="h-full bg-[#005268] rounded-full"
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
        <div className="bg-[#002735] text-white p-6 rounded-2xl shadow space-y-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-white/10 flex items-center justify-center text-[#EA7F5E]">
              <Search className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-lg font-normal text-white">Consulta ao Acervo Histórico</h3>
              <p className="text-xs text-slate-300">
                Mais de 1.000 projetos passados com fontes citadas slide a slide.
              </p>
            </div>
          </div>
          <p className="text-xs text-slate-300 leading-relaxed">
            Faça perguntas em linguagem natural sobre metodologias, benchmarks de mercado e estruturas de entregáveis aprovados em projetos anteriores.
          </p>
          <Link
            href="/acervo"
            className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-white bg-[#C42D3F] hover:bg-[#A5252F] px-4 py-2 rounded-full transition"
          >
            <span>Consultar Acervo</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        <div className="bg-white p-6 rounded-2xl border border-[#E4E4EC] shadow-sm space-y-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-[#E3EFF3] flex items-center justify-center text-[#005268]">
              <Network className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-lg font-normal text-[#002735]">Grafo de Projetos</h3>
              <p className="text-xs text-[#5F5E7C]">
                Matriz consolidada Setor × Natureza do Trabalho da Katalisis.
              </p>
            </div>
          </div>
          <p className="text-xs text-[#5F5E7C] leading-relaxed">
            Explore visualmente as interseções de atuação da firma entre setores (Energia, Agro, Varejo, Farma) e naturezas (Pricing, Tamanho de Mercado, Go-to-market).
          </p>
          <Link
            href="/grafo"
            className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#002735] border border-[#005268] hover:bg-[#E3EFF3] px-4 py-2 rounded-full transition"
          >
            <span>Explorar Matriz</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>
      </div>
    </div>
  );
}
