"use client";

import React, { useEffect } from "react";
import { X } from "lucide-react";

interface DrawerProps {
  isOpen: boolean;
  onClose: () => void;
  title: string;
  eyebrow?: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
  widthClass?: string;
}

export default function Drawer({
  isOpen,
  onClose,
  title,
  eyebrow,
  children,
  footer,
  widthClass = "max-w-xl",
}: DrawerProps) {
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && isOpen) {
        onClose();
      }
    };
    if (isOpen) {
      document.body.style.overflow = "hidden";
      window.addEventListener("keydown", handleKeyDown);
    } else {
      document.body.style.overflow = "";
    }
    return () => {
      document.body.style.overflow = "";
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end"
      role="dialog"
      aria-modal="true"
      aria-label={title}
    >
      {/* Backdrop com desfoque */}
      <div
        className="fixed inset-0 bg-brand-navy/50 backdrop-blur-sm transition-opacity"
        onClick={onClose}
        aria-hidden="true"
      />

      {/* Painel do Drawer */}
      <div
        className={`relative w-full ${widthClass} bg-surface h-full shadow-2xl flex flex-col z-10 border-l border-border transform transition-transform duration-300 ease-in-out`}
      >
        {/* Cabeçalho do Drawer */}
        <div className="px-6 py-5 border-b border-border flex items-start justify-between bg-surface/90 backdrop-blur-sm sticky top-0 z-10">
          <div>
            {eyebrow && (
              <span className="text-[10px] font-black uppercase tracking-wider text-text-muted block mb-1">
                {eyebrow}
              </span>
            )}
            <h2 className="text-lg font-bold text-text-primary tracking-tight font-heading">
              {title}
            </h2>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-text-muted hover:text-text-primary hover:bg-tag-bg transition focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-navy-700"
            aria-label="Fechar painel de detalhes"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Conteúdo rolável */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {children}
        </div>

        {/* Rodapé opcional fixo */}
        {footer && (
          <div className="px-6 py-4 border-t border-border bg-[#FAF9F7] sticky bottom-0">
            {footer}
          </div>
        )}
      </div>
    </div>
  );
}
