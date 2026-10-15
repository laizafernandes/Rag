import React from "react";

interface StageHeaderProps {
  etapaKey: string;
  label: string;
  count: number;
  total: number;
  isGanha?: boolean;
}

export default function StageHeader({
  etapaKey,
  label,
  count,
  total,
  isGanha = false,
}: StageHeaderProps) {
  return (
    <div className="flex items-center justify-between gap-2 pb-2.5 mb-3 border-b border-border/70 select-none">
      {/* Esquerda: Nome da etapa (sem pill) + Contador numérico */}
      <div className="flex items-center gap-2 min-w-0">
        <h3
          className={`text-xs font-bold uppercase tracking-wider truncate ${
            isGanha ? "text-success" : "text-text-primary"
          }`}
        >
          {label}
        </h3>
        <span
          className={`text-[11px] font-bold px-2 py-0.5 rounded-full tabular-nums border ${
            isGanha
              ? "bg-emerald-100/70 text-success border-emerald-300/80"
              : "bg-surface text-text-secondary border-border/80"
          }`}
          title={`${count} proposta(s)`}
        >
          {count}
        </span>
      </div>

      {/* Direita: Valor total da etapa sem rótulo 'SUBTOTAL:' */}
      <span
        className={`text-xs font-bold tabular-nums whitespace-nowrap ${
          isGanha ? "text-success" : "text-text-primary font-semibold"
        }`}
        title={`Valor total em ${label}`}
      >
        {total.toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}
      </span>
    </div>
  );
}
