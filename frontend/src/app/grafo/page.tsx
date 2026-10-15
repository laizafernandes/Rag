"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import PageHeader from "@/components/ui/PageHeader";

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
    <div className="space-y-6">
      {/* Cabeçalho Unificado com Design System e Alinhamento Preciso */}
      <PageHeader
        eyebrow="Topologia do Conhecimento da Firma"
        title="Grafo de Projetos: Matriz Setor × Natureza"
        subtitle={`Visão consolidada das intersecções estratégicas da Katalisis em ${totalProjetosMapeados} projetos mapeados.`}
        metric={{
          label: "Projetos Mapeados",
          value: totalProjetosMapeados,
          subtext: "Matriz Estratégica",
        }}
      />

      {/* Grid da Matriz de Conhecimento */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 pt-1">
        {itens.map((item, idx) => (
          <div
            key={idx}
            className="h-full flex flex-col justify-between bg-surface p-6 rounded-2xl border border-border shadow-sm hover:border-brand-navy-700 hover:shadow-md transition-all duration-150"
          >
            {/* Bloco Superior: Setor, Natureza e Badge de Contagem */}
            <div className="flex items-start justify-between gap-3">
              <div className="flex-1 min-w-0">
                <span className="text-[10px] font-black uppercase tracking-wider text-brand-navy-700 block">
                  {item.setor}
                </span>
                {/* Altura mínima de 3rem (2 linhas) para alinhar horizontalmente a divisória com os cards vizinhos */}
                <h3 className="text-base font-semibold text-text-primary mt-1 min-h-[3rem] line-clamp-2 leading-snug">
                  {item.natureza}
                </h3>
              </div>

              {/* Badge de contagem em 1 linha só, flex-shrink-0 e sem quebra */}
              <span className="whitespace-nowrap flex-shrink-0 px-3 py-1 rounded-full bg-tag-bg text-brand-navy-700 text-xs font-bold tabular-nums border border-border/40">
                {item.quantidade_projetos} projs
              </span>
            </div>

            {/* Bloco Inferior: Divisória e Lista de Exemplos Ancorados */}
            <div className="mt-auto pt-4 border-t border-border space-y-2.5">
              <span className="text-[10px] font-black uppercase tracking-wider text-text-secondary block">
                Exemplos de Atuação Histórica:
              </span>
              <ul className="space-y-2 text-xs text-text-secondary">
                {item.exemplos_titulos.map((ex, i) => (
                  <li key={i} className="flex items-center gap-2">
                    <span className="w-1.5 h-1.5 rounded-full bg-brand-navy-700 flex-shrink-0" />
                    <span className="text-text-primary font-medium line-clamp-1">{ex}</span>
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
