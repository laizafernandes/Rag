"use client";

import React, { useState, useEffect } from "react";
import Sidebar from "./Sidebar";

import { usePathname } from "next/navigation";

interface AppShellProps {
  children: React.ReactNode;
}

export default function AppShell({ children }: AppShellProps) {
  const pathname = usePathname();

  // Estado de recolhimento da sidebar com hidratação segura
  const [isCollapsed, setIsCollapsed] = useState(false);
  const [isMobileOpen, setIsMobileOpen] = useState(false);
  const [isHydrated, setIsHydrated] = useState(false);

  useEffect(() => {
    try {
      const stored = localStorage.getItem("katalisis_sidebar_collapsed");
      if (stored !== null) {
        setIsCollapsed(stored === "true");
      }
      // Registrar última rota navegada para que a página /offline saiba onde voltar
      if (pathname && pathname !== "/offline") {
        sessionStorage.setItem("katalisis_last_route", pathname);
      }
    } catch {
      // Ignora erro de acesso a storage
    }
    setIsHydrated(true);
  }, [pathname]);

  // ISOLAMENTO ESTREITO DA PÁGINA OFFLINE (Ajuste 2):
  // Se for /offline, não renderiza Sidebar, rodapé nem chamadas de autenticação
  if (pathname === "/offline") {
    return <main className="min-h-screen bg-background">{children}</main>;
  }

  return (
    <div className="min-h-screen bg-background text-text-primary flex flex-col font-sans">
      {/* Sidebar Lateral (Desktop e Mobile) */}
      <Sidebar
        isCollapsed={isCollapsed}
        setIsCollapsed={setIsCollapsed}
        isMobileOpen={isMobileOpen}
        setIsMobileOpen={setIsMobileOpen}
      />

      {/* Conteúdo Principal com compensação dinâmica da Sidebar */}
      <div
        className={`flex-1 flex flex-col transition-[padding] duration-300 ease-in-out pt-14 lg:pt-0 ${
          isCollapsed ? "lg:pl-[72px]" : "lg:pl-64"
        }`}
      >
        <main className="flex-1 w-full max-w-[1600px] mx-auto px-4 sm:px-6 lg:px-8 py-6 lg:py-8">
          {children}
        </main>

        {/* Rodapé Corporativo Sutil */}
        <footer className="border-t border-border py-4 px-6 text-center text-[11px] text-text-secondary bg-surface/50">
          <div className="max-w-[1600px] mx-auto flex flex-col sm:flex-row items-center justify-between gap-2">
            <span>
              Katalisis Inteligência Estratégica • Método Outside-in
            </span>
            <span className="text-text-muted">
              Plataforma Corporativa Privada • Todos os direitos reservados
            </span>
          </div>
        </footer>
      </div>
    </div>
  );
}
