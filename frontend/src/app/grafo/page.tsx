"use client";

import { useEffect, useState } from "react";
import { Network, Layers, Sparkles, Building2, BookOpen, ArrowRight } from "lucide-react";
import { api } from "@/lib/api";

interface GrafoItem {
  setor: string;
  natureza: string;
  quantidade_projetos: number;
  exemplos_titulos: string[];
}

export default function GrafoPage() {
  const [itens, setItens] = useState<GrafoItem[]>([
    {
      setor: "Energia & Biocombustíveis",
      natureza: "Tamanho de Mercado & Regulação",
      quantidade_projetos: 48,
      exemplos_titulos: [
        "Expansão Biometano",
        "Geração Distribuída Solar",
        "Tese Hidrogênio Verde",
      ],
    },
    {
      setor: "Agronegócio",
      natureza: "Pricing & Gestão Comercial",
      quantidade_projetos: 64,
      exemplos_titulos: [
        "Política Comercial Grãos",
        "Revisão Tabela Insumos",
        "Rotas de Escoamento",
      ],
    },
    {
      setor: "Varejo & Bens de Consumo",
      natureza: "Diagnóstico & Malha Logística",
      quantidade_projetos: 72,
      exemplos_titulos: [
        "Reestruturação de Lojas",
        "Sortimento Regional",
        "Auditoria de Ruptura",
      ],
    },
    {
      setor: "Serviços Financeiros & Fintechs",
      natureza: "Competitividade & Canais B2B",
      quantidade_projetos: 39,
      exemplos_titulos: [
        "Crédito Estruturado",
        "Meios de Pagamento PMEs",
        "Cross-sell Digital",
      ],
    },
    {
      setor: "Saúde & Farma",
      natureza: "Go-to-Market & Novos Negócios",
      quantidade_projetos: 51,
      exemplos_titulos: [
        "Telessaúde B2B",
        "Lançamento Drogaria Especializada",
        "Planos de Saúde Corporativos",
      ],
    },
  ]);

  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api
      .get("/api/v1/acervo/grafo")
      .then((data) => {
        if (Array.isArray(data) && data.length > 0) setItens(data);
      })
      .catch(() => {});
  }, []);

  const totalProjetosMapeados = itens.reduce((acc, i) => acc + i.quantidade_projetos, 0);

  return (
    <div className="space-y-8 py-6">
      <div className="border-b border-[#E4E4EC] pb-6 flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <span className="text-[11px] font-black tracking-widest text-[#5F5E7C] uppercase">
            Topologia do Conhecimento da Firma
          </span>
          <h1 className="text-3xl font-light text-[#002735] tracking-tight mt-1">
            Grafo de Projetos: Matriz Setor × Natureza
          </h1>
          <p className="text-sm text-[#5F5E7C] mt-1">
            Visão consolidada das intersecções estratégicas da Katalisis em mais de 1.000 projetos históricos.
          </p>
        </div>

        <div className="bg-white px-4 py-2.5 rounded-2xl border border-[#E4E4EC] text-right shadow-sm">
          <span className="text-[10px] font-black uppercase text-[#5F5E7C]">Projetos Mapeados</span>
          <div className="text-2xl font-bold text-[#002735] num">{totalProjetosMapeados}</div>
        </div>
      </div>

      {/* Grid da Matriz de Conhecimento */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {itens.map((item, idx) => (
          <div
            key={idx}
            className="bg-white p-6 rounded-2xl border border-[#E4E4EC] shadow-sm hover:border-[#005268] transition space-y-4"
          >
            <div className="flex items-start justify-between">
              <div>
                <span className="text-[10px] font-black uppercase tracking-wider text-[#C42D3F]">
                  {item.setor}
                </span>
                <h3 className="text-base font-semibold text-[#002735] mt-1">
                  {item.natureza}
                </h3>
              </div>
              <span className="px-2.5 py-1 rounded-full bg-[#E3EFF3] text-[#005268] text-xs font-bold num">
                {item.quantidade_projetos} projs
              </span>
            </div>

            <div className="space-y-2 pt-2 border-t border-slate-100">
              <span className="text-[10px] font-black uppercase tracking-wider text-[#5F5E7C]">
                Exemplos de Atuação Histórica:
              </span>
              <ul className="space-y-1.5 text-xs text-slate-700">
                {item.exemplos_titulos.map((ex, i) => (
                  <li key={i} className="flex items-center gap-1.5">
                    <span className="w-1.5 h-1.5 rounded-full bg-[#EA7F5E]" />
                    <span>{ex}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
