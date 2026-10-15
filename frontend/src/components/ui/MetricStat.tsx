import React from "react";

interface MetricStatProps {
  label: string;
  value: string | number;
  subtext?: string;
  badge?: string;
  className?: string;
}

export default function MetricStat({
  label,
  value,
  subtext,
  badge,
  className = "",
}: MetricStatProps) {
  return (
    <div className={`flex flex-col text-left md:text-right ${className}`}>
      <div className="flex items-center md:justify-end gap-1.5">
        <span className="text-[10px] font-bold uppercase tracking-wider text-text-muted">
          {label}
        </span>
        {badge && (
          <span className="text-[9px] font-bold px-1.5 py-0.5 rounded bg-tag-bg text-text-secondary border border-border/50">
            {badge}
          </span>
        )}
      </div>
      <div className="text-xl md:text-2xl font-bold text-text-primary tabular-nums tracking-tight mt-0.5">
        {value}
      </div>
      {subtext && (
        <span className="text-[11px] text-text-muted tabular-nums mt-0.5">
          {subtext}
        </span>
      )}
    </div>
  );
}
