"use client";

import React, { useState } from "react";

interface TooltipProps {
  content: string;
  children: React.ReactNode;
  position?: "top" | "bottom";
  className?: string;
}

export default function Tooltip({
  content,
  children,
  position = "top",
  className = "",
}: TooltipProps) {
  const [isVisible, setIsVisible] = useState(false);

  return (
    <div
      className={`relative inline-flex ${className}`}
      onMouseEnter={() => setIsVisible(true)}
      onMouseLeave={() => setIsVisible(false)}
      onFocus={() => setIsVisible(true)}
      onBlur={() => setIsVisible(false)}
    >
      {children}
      {isVisible && (
        <div
          role="tooltip"
          className={`absolute z-30 pointer-events-none transition-all duration-150 whitespace-normal text-center w-max max-w-[220px] px-2.5 py-1.5 rounded-lg text-[11px] font-medium leading-tight shadow-xl bg-brand-navy-700 text-white border border-white/10 ${
            position === "top"
              ? "bottom-full mb-2 left-1/2 -translate-x-1/2"
              : "top-full mt-2 left-1/2 -translate-x-1/2"
          }`}
        >
          {content}
          {/* Seta discreta apontando para o botão */}
          <div
            className={`absolute left-1/2 -translate-x-1/2 w-0 h-0 border-4 border-transparent ${
              position === "top"
                ? "top-full border-t-brand-navy-700"
                : "bottom-full border-b-brand-navy-700"
            }`}
          />
        </div>
      )}
    </div>
  );
}
