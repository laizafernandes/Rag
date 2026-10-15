import React from "react";

interface PageHeaderMetric {
  label: string;
  value: string | number;
  subtext?: string;
}

interface PageHeaderProps {
  eyebrow: string;
  title: string;
  subtitle: string;
  metric?: PageHeaderMetric;
  actions?: React.ReactNode;
  rightContent?: React.ReactNode;
}

export default function PageHeader({
  eyebrow,
  title,
  subtitle,
  metric,
  actions,
  rightContent,
}: PageHeaderProps) {
  return (
    <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-4 border-b border-border pb-6 pt-1">
      <div className="space-y-1 max-w-2xl">
        <span className="text-[11px] font-black tracking-widest text-text-secondary uppercase">
          {eyebrow}
        </span>
        <h1 className="text-3xl font-light text-text-primary tracking-tight font-heading">
          {title}
        </h1>
        <p className="text-sm text-text-secondary leading-relaxed">
          {subtitle}
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-4 lg:self-start flex-shrink-0">
        {actions}

        {rightContent}

        {!rightContent && metric && (
          <div className="bg-surface px-5 py-3 rounded-2xl border border-border text-right shadow-sm min-w-[180px]">
            <span className="text-[10px] font-black uppercase tracking-wider text-text-secondary block">
              {metric.label}
            </span>
            <div className="text-2xl font-bold text-text-primary tabular-nums mt-0.5">
              {metric.value}
            </div>
            {metric.subtext && (
              <span className="text-[11px] text-text-muted mt-0.5 block">
                {metric.subtext}
              </span>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
