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
      // Registrar última rota navegada validando formato estrito (Ajuste 4)
      if (
        pathname &&
        pathname !== "/offline" &&
        pathname.startsWith("/") &&
        !pathname.startsWith("//")
      ) {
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
    return (
      <main className="min-h-[100dvh] bg-background pt-[env(safe-area-inset-top)] pb-[env(safe-area-inset-bottom)] pl-[env(safe-area-inset-left)] pr-[env(safe-area-inset-right)]">
        {children}
      </main>
    );
  }

  return (
    <div className="min-h-[100dvh] bg-background text-text-primary flex flex-col font-sans">
      {/* Sidebar Lateral (Desktop e Mobile) */}
      <Sidebar
        isCollapsed={isCollapsed}
        setIsCollapsed={setIsCollapsed}
        isMobileOpen={isMobileOpen}
        setIsMobileOpen={setIsMobileOpen}
      />

      {/* Conteúdo Principal com compensação dinâmica da Sidebar (sem Safe Area duplicada no topo) */}
      <div
        className={`flex-1 flex flex-col transition-[padding] duration-300 ease-in-out ${
          isCollapsed ? "lg:pl-[72px]" : "lg:pl-64"
        }`}
      >
        <main className="flex-1 w-full max-w-[1600px] mx-auto px-4 sm:px-6 lg:px-8 py-6 lg:py-8 pl-[max(1rem,env(safe-area-inset-left))] pr-[max(1rem,env(safe-area-inset-right))]">
          {children}
        </main>

        {/* Rodapé Corporativo: ponto único de ancoragem do Safe Area inferior no fluxo principal */}
        <footer className="border-t border-border py-4 px-6 pb-[max(1rem,env(safe-area-inset-bottom))] pl-[max(1.5rem,env(safe-area-inset-left))] pr-[max(1.5rem,env(safe-area-inset-right))] text-center text-[11px] text-text-secondary bg-surface/50">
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
