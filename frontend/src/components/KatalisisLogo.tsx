import React from "react";

interface KatalisisLogoProps {
  className?: string;
  size?: number;
  color?: string;
  showWordmark?: boolean;
  wordmarkColor?: string;
}

/**
 * Símbolo oficial da Katalisis: o 'k' icônico formado pelos 4 nódulos arredondados
 * e conector orgânico conforme identidade em https://katalisis.com.br/
 */
export function KatalisisSymbol({
  className = "",
  size = 28,
  color = "#C42D3F",
}: {
  className?: string;
  size?: number;
  color?: string;
}) {
  return (
    <svg
      viewBox="62 36 75 130"
      width={size}
      height={size * (130 / 75)}
      className={`inline-block flex-shrink-0 ${className}`}
      aria-hidden="true"
    >
      <g fill={color}>
        {/* Nódulo vertical superior esquerdo */}
        <rect x="70" y="40" width="28" height="54" rx="14" />
        {/* Nódulo vertical inferior esquerdo */}
        <rect x="70" y="100" width="28" height="62" rx="14" />
        {/* Nódulo vertical inferior direito */}
        <rect x="105" y="100" width="28" height="40" rx="14" />
        {/* Círculo superior direito */}
        <circle cx="119" cy="80" r="14" />
        {/* Conector orgânico em curva */}
        <path d="M105 79.8 C104.79 94.29 98.7 100.21 84.2 100 L98 114.2 C98.21 99.71 104.3 93.79 118.8 94 Z" />
      </g>
    </svg>
  );
}

export default function KatalisisLogo({
  className = "",
  size = 24,
  color = "#C42D3F",
  showWordmark = true,
  wordmarkColor = "text-white",
}: KatalisisLogoProps) {
  return (
    <div className={`flex items-center gap-2.5 ${className}`}>
      <KatalisisSymbol size={size} color={color} />
      {showWordmark && (
        <div className="flex flex-col leading-none">
          <span
            className={`font-bold tracking-tight text-lg lowercase ${wordmarkColor}`}
            style={{ fontFamily: "Montserrat, sans-serif", letterSpacing: "-0.02em" }}
          >
            katalisis
          </span>
        </div>
      )}
    </div>
  );
}
