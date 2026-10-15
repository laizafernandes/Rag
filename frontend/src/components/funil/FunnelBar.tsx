"use client";

import React from "react";
import { ChevronRight } from "lucide-react";

export interface StageStat {
  key: string;
  label: string;
  count: number;
  total: number;
}

interface FunnelBarProps {
  stages: StageStat[];
  activeStage: string | null;
  onSelectStage: (stageKey: string) => void;
}

export default function FunnelBar({
  stages,
  activeStage,
  onSelectStage,
}: FunnelBarProps) {
  return (
    <div className="bg-surface border border-border rounded-2xl p-2 shadow-sm">
      <div className="flex flex-col md:flex-row items-stretch md:items-center gap-1.5 md:gap-1 overflow-x-auto">
        {stages.map((stage, idx) => {
          const isGanha = stage.key === "ganha";
          const isSelected = activeStage === stage.key;
          const nextStage = stages[idx + 1];

          // Taxa de conversão para a próxima etapa
          let taxaConversao: number | null = null;
          if (nextStage) {
            taxaConversao =
              stage.count > 0
                ? Math.min(100, Math.round((nextStage.count / stage.count) * 100))
                : 0;
          }

          return (
            <React.Fragment key={stage.key}>
              {/* Segmento da Etapa */}
              <button
                type="button"
                onClick={() => onSelectStage(stage.key)}
                className={`flex-1 min-w-[170px] p-2.5 rounded-xl text-left transition-all duration-150 relative border focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-navy-700 ${
                  isSelected
                    ? isGanha
                      ? "bg-emerald-50/80 border-success shadow-xs ring-2 ring-success/30"
                      : "bg-[#F5F3EF] border-brand-navy-700 shadow-xs ring-2 ring-brand-navy-700/20"
                    : isGanha
                    ? "bg-emerald-50/40 border-emerald-200/70 hover:bg-emerald-50/70 text-text-primary"
                    : "bg-surface border-border/70 hover:bg-[#FAF9F7] hover:border-border"
                }`}
                title={`Clique para realçar a coluna ${stage.label}`}
              >
                {/* Linha superior: Nome da etapa + Quantidade */}
                <div className="flex items-center justify-between gap-1 mb-1">
                  <span
                    className={`text-[10px] font-black uppercase tracking-wider truncate ${
                      isGanha ? "text-success" : "text-text-secondary"
                    }`}
                  >
                    {stage.label}
                  </span>
                  <span
                    className={`text-[11px] font-bold px-1.5 py-0.2 rounded-full tabular-nums ${
                      isGanha
                        ? "bg-emerald-100 text-success font-black"
                        : "bg-tag-bg text-text-primary"
                    }`}
                  >
                    {stage.count}
                  </span>
                </div>

                {/* Linha inferior: Valor total */}
                <div className="flex items-center justify-between">
                  <span
                    className={`text-xs font-bold tabular-nums tracking-tight ${
                      isGanha ? "text-success" : "text-text-primary"
                    }`}
                  >
                    {stage.total.toLocaleString("pt-BR", {
                      style: "currency",
                      currency: "BRL",
                    })}
                  </span>

                  {isSelected && (
                    <span className="text-[9px] font-bold uppercase tracking-wider text-brand-navy-700 bg-white px-1.5 py-0.5 rounded border border-border shadow-2xs">
                      Ativo
                    </span>
                  )}
                </div>
              </button>

              {/* Indicador de Conversão entre Etapas (Desktop) */}
              {nextStage && (
                <div className="hidden lg:flex items-center justify-center px-1 flex-shrink-0">
                  <div
                    className="flex items-center gap-0.5 px-2 py-1 rounded-full bg-tag-bg/80 border border-border/60 text-[10px] font-bold text-text-secondary tabular-nums shadow-2xs"
                    title={`Conversão de ${stage.label} para ${nextStage.label}`}
                  >
                    <span>→</span>
                    <span>{taxaConversao !== null ? `${taxaConversao}%` : "—"}</span>
                  </div>
                </div>
              )}
            </React.Fragment>
          );
        })}
      </div>
    </div>
  );
}
