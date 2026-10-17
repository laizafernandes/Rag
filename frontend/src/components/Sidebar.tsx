"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { supabase } from "@/lib/supabase";
import {
  LayoutDashboard,
  FolderKanban,
  KanbanSquare,
  Search,
  Network,
  LogOut,
  LogIn,
  ChevronLeft,
  ChevronRight,
  Menu,
  X,
  Shield,
  User,
  Download,
} from "lucide-react";
import { isAppInstalled, detectInstallTarget } from "@/lib/pwa";
import KatalisisLogo, { KatalisisSymbol } from "./KatalisisLogo";

interface SidebarProps {
  isCollapsed: boolean;
  setIsCollapsed: (collapsed: boolean) => void;
  isMobileOpen: boolean;
  setIsMobileOpen: (open: boolean) => void;
}

export default function Sidebar({
  isCollapsed,
  setIsCollapsed,
  isMobileOpen,
  setIsMobileOpen,
}: SidebarProps) {
  const pathname = usePathname();
  const [userEmail, setUserEmail] = useState<string | null>(null);
  const [isInstalled, setIsInstalled] = useState(false);
  const [canInstall, setCanInstall] = useState(false);

  useEffect(() => {
    if (typeof window !== "undefined") {
      const checkStatus = () => {
        const installed = isAppInstalled();
        setIsInstalled(installed);
        const target = detectInstallTarget();
        setCanInstall(!installed && target !== "unsupported");
      };
      checkStatus();

      const handleInstalled = (e: any) => {
        if (e.detail?.installed) {
          setIsInstalled(true);
          setCanInstall(false);
        }
      };
      const handleCanInstall = () => {
        if (!isAppInstalled()) {
          setCanInstall(true);
        }
      };

      window.addEventListener("katalisis:app-installed-status", handleInstalled);
      window.addEventListener("katalisis:can-install", handleCanInstall);
      return () => {
        window.removeEventListener("katalisis:app-installed-status", handleInstalled);
        window.removeEventListener("katalisis:can-install", handleCanInstall);
      };
    }
  }, []);

  useEffect(() => {
    supabase.auth.getUser().then(({ data }) => {
      setUserEmail(data.user?.email || null);
    });

    const { data: authListener } = supabase.auth.onAuthStateChange(
      (_event, session) => {
        setUserEmail(session?.user?.email || null);
      }
    );

    return () => {
      authListener.subscription.unsubscribe();
    };
  }, []);

  // Fechar drawer no mobile ao mudar de rota
  useEffect(() => {
    setIsMobileOpen(false);
  }, [pathname, setIsMobileOpen]);

  // Fechar drawer mobile ao pressionar tecla ESC
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && isMobileOpen) {
        setIsMobileOpen(false);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isMobileOpen, setIsMobileOpen]);

  const handleLogout = async () => {
    await supabase.auth.signOut();
    window.location.href = "/login";
  };

  const toggleCollapsed = () => {
    const nextState = !isCollapsed;
    setIsCollapsed(nextState);
    try {
      localStorage.setItem("katalisis_sidebar_collapsed", String(nextState));
    } catch {
      // Ignora erro caso localStorage esteja desabilitado
    }
  };

  const navLinks = [
    {
      href: "/",
      label: "Painel",
      icon: LayoutDashboard,
      isActive: pathname === "/",
    },
    {
      href: "/projects",
      label: "Meus Projetos",
      icon: FolderKanban,
      isActive: pathname === "/projects" || pathname.startsWith("/projects/"),
    },
    {
      href: "/funil",
      label: "Funil de Propostas",
      icon: KanbanSquare,
      isActive: pathname === "/funil" || pathname.startsWith("/funil/"),
    },
    {
      href: "/acervo",
      label: "Consultar Acervo",
      icon: Search,
      isActive: pathname === "/acervo" || pathname.startsWith("/acervo/"),
    },
    {
      href: "/grafo",
      label: "Grafo de Projetos",
      icon: Network,
      isActive: pathname === "/grafo" || pathname.startsWith("/grafo/"),
    },
    {
      href: "/admin/auditoria",
      label: "Auditoria & Governança",
      icon: Shield,
      isActive: pathname.startsWith("/admin"),
    },
  ];

  const userInitial = userEmail ? userEmail.charAt(0).toUpperCase() : "U";

  return (
    <>
      {/* =================================================================== */}
      <header className="lg:hidden sticky top-0 z-40 w-full h-[calc(3.5rem+env(safe-area-inset-top))] pt-[env(safe-area-inset-top)] pl-[max(1rem,env(safe-area-inset-left))] pr-[max(1rem,env(safe-area-inset-right))] bg-brand-navy border-b border-border/20 flex items-center justify-between shadow-sm">
        <div className="flex items-center gap-3">
          <button
            onClick={() => setIsMobileOpen(true)}
            className="p-2 rounded-lg text-white/80 hover:text-white hover:bg-white/10 transition focus:outline-none focus:ring-2 focus:ring-brand-red/50"
            aria-label="Abrir menu de navegação"
          >
            <Menu className="w-5 h-5" />
          </button>
          <Link href="/" className="flex items-center gap-2">
            <KatalisisSymbol size={20} color="#B5343C" />
            <span className="font-bold text-white text-base tracking-tight lowercase font-heading">
              katalisis
            </span>
          </Link>
        </div>

        <div className="flex items-center gap-2">
          <span className="text-[9px] font-black uppercase tracking-widest bg-white/10 text-white/90 px-2 py-0.5 rounded-full border border-white/10">
            OUTSIDE-IN
          </span>
          {userEmail ? (
            <div
              className="w-7 h-7 rounded-full bg-brand-red text-white flex items-center justify-center text-xs font-bold shadow-sm"
              title={userEmail}
            >
              {userInitial}
            </div>
          ) : (
            <Link
              href="/login"
              className="text-xs text-white/90 hover:text-white font-semibold px-2.5 py-1 rounded-full border border-white/20 hover:bg-white/10 transition"
            >
              Entrar
            </Link>
          )}
        </div>
      </header>

      {/* =================================================================== */}
      {/* 2. DRAWER MOBILE OVERLAY & PAINEL LATERAL                          */}
      {/* =================================================================== */}
      {isMobileOpen && (
        <div className="lg:hidden fixed inset-0 z-50 flex">
          {/* Backdrop escurecido */}
          <div
            className="fixed inset-0 bg-black/60 backdrop-blur-sm transition-opacity"
            onClick={() => setIsMobileOpen(false)}
            aria-hidden="true"
          />

          {/* Drawer Lateral com Safe Area */}
          <div className="relative w-72 max-w-[85vw] bg-brand-navy text-white h-full shadow-2xl flex flex-col z-50 border-r border-border/20 pt-[env(safe-area-inset-top)] pb-[max(1rem,env(safe-area-inset-bottom))] pl-[env(safe-area-inset-left)]">
            {/* Cabeçalho do Drawer */}
            <div className="h-16 px-5 flex items-center justify-between border-b border-white/10">
              <Link
                href="/"
                className="flex items-center gap-2.5"
                onClick={() => setIsMobileOpen(false)}
              >
                <KatalisisLogo
                  size={22}
                  color="#B5343C"
                  showWordmark={true}
                  wordmarkColor="text-white text-lg"
                />
              </Link>
              <button
                onClick={() => setIsMobileOpen(false)}
                className="p-1.5 rounded-lg text-white/70 hover:text-white hover:bg-white/10 transition"
                aria-label="Fechar menu"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Identificação de Método */}
            <div className="px-5 py-3 border-b border-white/5 bg-white/[0.02]">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-black uppercase tracking-widest text-white/80 bg-white/10 px-2 py-0.5 rounded-full">
                  MÉTODO OUTSIDE-IN
                </span>
                <span className="text-[10px] text-white/50">v1.2</span>
              </div>
            </div>

            {/* Links de Navegação Mobile */}
            <nav className="flex-1 px-3 py-4 space-y-1.5 overflow-y-auto">
              {navLinks.map(({ href, label, icon: Icon, isActive }) => (
                <Link
                  key={href}
                  href={href}
                  onClick={() => setIsMobileOpen(false)}
                  className={`relative flex items-center gap-3 pl-4 pr-3.5 py-3 rounded-xl text-xs font-semibold transition outline-none focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-red/80 focus-visible:ring-offset-2 focus-visible:ring-offset-brand-navy ${
                    isActive
                      ? "bg-white/[0.08] text-white shadow-sm"
                      : "text-white/75 hover:text-white hover:bg-white/10"
                  }`}
                >
                  {isActive && (
                    <span className="absolute left-0 top-2 bottom-2 w-[3px] bg-brand-red rounded-r-full" />
                  )}
                  <Icon
                    className={`w-4 h-4 flex-shrink-0 ${
                      isActive ? "text-brand-red" : "text-white/70"
                    }`}
                  />
                  <span>{label}</span>
                </Link>
              ))}
            </nav>

            {/* Rodapé / Sessão Mobile */}
            <div className="p-4 border-t border-white/10 bg-white/[0.02] space-y-3">
              {!isInstalled && canInstall && (
                <button
                  type="button"
                  onClick={() => {
                    setIsMobileOpen(false);
                    window.dispatchEvent(new CustomEvent("katalisis:request-install"));
                  }}
                  className="w-full flex items-center justify-between px-3.5 py-2.5 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 text-xs font-semibold text-white/90 transition"
                  title="Instalar aplicativo"
                >
                  <div className="flex items-center gap-2.5">
                    <Download className="w-4 h-4 text-brand-red" />
                    <span>Instalar aplicativo</span>
                  </div>
                  <span className="text-[9px] uppercase font-bold text-white/50 bg-white/10 px-1.5 py-0.5 rounded">
                    App
                  </span>
                </button>
              )}

              {userEmail ? (
                <div className="space-y-3">
                  <div className="flex items-center gap-3">
                    <div className="w-8 h-8 rounded-full bg-brand-red text-white flex items-center justify-center font-bold text-xs flex-shrink-0">
                      {userInitial}
                    </div>
                    <div className="overflow-hidden">
                      <p className="text-xs font-semibold text-white truncate" title={userEmail}>
                        {userEmail}
                      </p>
                      <p className="text-[10px] text-white/60">Consultor Katalisis</p>
                    </div>
                  </div>
                  <button
                    onClick={handleLogout}
                    className="w-full flex items-center justify-center gap-2 py-2 px-3 text-xs font-semibold rounded-lg bg-white/10 hover:bg-white/15 text-white/90 hover:text-white transition"
                  >
                    <LogOut className="w-3.5 h-3.5" />
                    <span>Encerrar Sessão</span>
                  </button>
                </div>
              ) : (
                <Link
                  href="/login"
                  onClick={() => setIsMobileOpen(false)}
                  className="w-full flex items-center justify-center gap-2 py-2.5 px-3 rounded-xl bg-brand-navy-700 hover:bg-white/10 border border-white/20 text-white text-xs font-bold transition shadow-sm"
                >
                  <LogIn className="w-4 h-4" />
                  <span>Entrar com Microsoft</span>
                </Link>
              )}
            </div>
          </div>
        </div>
      )}

      {/* =================================================================== */}
      {/* 3. SIDEBAR DESKTOP FIXA (Visível a partir de lg)                    */}
      {/* =================================================================== */}
      <aside
        className={`hidden lg:flex fixed inset-y-0 left-0 z-40 bg-brand-navy text-white flex-col border-r border-border/20 transition-[width] duration-300 ease-in-out select-none ${
          isCollapsed ? "w-[72px]" : "w-64"
        }`}
        aria-label="Navegação Principal"
      >
        {/* Cabeçalho Superior: Logo & Toggle */}
        <div
          className={`h-16 flex items-center border-b border-white/10 px-4 transition-all ${
            isCollapsed ? "justify-center" : "justify-between"
          }`}
        >
          {isCollapsed ? (
            <Link
              href="/"
              className="group relative flex items-center justify-center"
              aria-label="Página Inicial Katalisis"
            >
              <KatalisisSymbol size={24} color="#B5343C" />
              {/* Tooltip flutuante */}
              <div className="absolute left-full ml-3 px-3 py-1.5 bg-brand-navy-700 text-white text-xs font-semibold rounded-lg shadow-xl border border-white/15 opacity-0 group-hover:opacity-100 pointer-events-none transition-opacity duration-150 whitespace-nowrap z-50">
                Katalisis • Método Outside-in
              </div>
            </Link>
          ) : (
            <div className="flex items-center justify-between w-full">
              <Link href="/" className="flex items-center gap-2.5 flex-shrink-0">
                <KatalisisLogo
                  size={22}
                  color="#B5343C"
                  showWordmark={true}
                  wordmarkColor="text-white text-xl"
                />
              </Link>
              <button
                onClick={toggleCollapsed}
                className="p-1.5 rounded-lg text-white/50 hover:text-white hover:bg-white/10 transition focus:outline-none focus:ring-1 focus:ring-white/30 flex-shrink-0"
                title="Recolher menu lateral"
                aria-label="Recolher menu lateral"
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
            </div>
          )}
        </div>

        {/* Faixa com a identificação do Método OUTSIDE-IN (apenas expandida) */}
        {!isCollapsed && (
          <div className="px-4 py-2 border-b border-white/5 bg-white/[0.02] flex items-center justify-between">
            <span className="text-[9px] font-black uppercase tracking-widest bg-white/10 text-white/90 px-2 py-0.5 rounded-full border border-white/10 whitespace-nowrap">
              MÉTODO OUTSIDE-IN
            </span>
            <span className="text-[10px] text-white/40 font-medium">Plataforma</span>
          </div>
        )}

        {/* Botão de expansão no topo quando recolhida */}
        {isCollapsed && (
          <div className="py-2 flex justify-center border-b border-white/5">
            <button
              onClick={toggleCollapsed}
              className="p-1.5 rounded-lg text-white/60 hover:text-white hover:bg-white/10 transition group relative"
              title="Expandir menu lateral"
              aria-label="Expandir menu lateral"
            >
              <ChevronRight className="w-4 h-4" />
              <div className="absolute left-full ml-3 px-2.5 py-1 bg-brand-navy-700 text-white text-xs font-semibold rounded-md shadow-xl border border-white/15 opacity-0 group-hover:opacity-100 pointer-events-none transition-opacity duration-150 whitespace-nowrap z-50">
                Expandir menu lateral
              </div>
            </button>
          </div>
        )}

        {/* Lista Principal de Itens */}
        <nav className="flex-1 px-3 py-4 space-y-1.5 overflow-y-auto overflow-x-hidden">
          {navLinks.map(({ href, label, icon: Icon, isActive }) => {
            if (isCollapsed) {
              return (
                <Link
                  key={href}
                  href={href}
                  aria-current={isActive ? "page" : undefined}
                  className={`group relative flex items-center justify-center w-11 h-11 mx-auto rounded-xl transition-colors duration-150 outline-none focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-red/80 focus-visible:ring-offset-2 focus-visible:ring-offset-brand-navy ${
                    isActive
                      ? "bg-white/[0.08] text-white shadow-sm"
                      : "text-white/70 hover:text-white hover:bg-white/10"
                  }`}
                >
                  {/* Indicador de item ativo: barra vertical vermelha de 3px */}
                  {isActive && (
                    <span className="absolute left-0 top-2 bottom-2 w-[3px] bg-brand-red rounded-r-full" />
                  )}
                  <Icon
                    className={`w-4 h-4 flex-shrink-0 transition-colors ${
                      isActive ? "text-brand-red" : "text-white/70 group-hover:text-white"
                    }`}
                  />
                  {/* Tooltip flutuante */}
                  <div className="absolute left-full ml-3.5 px-3 py-1.5 bg-brand-navy-700 text-white text-xs font-semibold rounded-lg shadow-xl border border-white/15 opacity-0 group-hover:opacity-100 pointer-events-none transition-opacity duration-150 whitespace-nowrap z-50 flex items-center gap-1.5">
                    {label}
                  </div>
                </Link>
              );
            }

            return (
              <Link
                key={href}
                href={href}
                aria-current={isActive ? "page" : undefined}
                className={`group relative flex items-center gap-3 pl-3.5 pr-3 py-2.5 rounded-xl font-medium text-xs transition-colors duration-150 outline-none focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-red/80 focus-visible:ring-offset-2 focus-visible:ring-offset-brand-navy ${
                  isActive
                    ? "bg-white/[0.08] text-white font-semibold shadow-sm"
                    : "text-white/75 hover:text-white hover:bg-white/10"
                }`}
              >
                {/* Barra vertical vermelha de 3px à esquerda */}
                {isActive && (
                  <span className="absolute left-0 top-1.5 bottom-1.5 w-[3px] bg-brand-red rounded-r-full" />
                )}
                <Icon
                  className={`w-4 h-4 flex-shrink-0 transition-colors ${
                    isActive ? "text-brand-red" : "text-white/70 group-hover:text-white"
                  }`}
                />
                <span className="truncate">{label}</span>
              </Link>
            );
          })}
        </nav>

        {/* Rodapé / Sessão & Perfil */}
        <div className="p-3 border-t border-white/10 bg-white/[0.02]">
          {userEmail ? (
            isCollapsed ? (
              <div className="flex flex-col items-center gap-2">
                {!isInstalled && canInstall && (
                  <button
                    type="button"
                    onClick={() => window.dispatchEvent(new CustomEvent("katalisis:request-install"))}
                    className="w-10 h-10 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 flex items-center justify-center text-white/70 hover:text-white transition group relative"
                    title="Instalar aplicativo"
                    aria-label="Instalar aplicativo"
                  >
                    <Download className="w-4 h-4 text-brand-red" />
                    <div className="absolute left-full ml-3.5 px-3 py-1.5 bg-brand-navy-700 text-white text-xs font-semibold rounded-lg shadow-xl border border-white/15 opacity-0 group-hover:opacity-100 pointer-events-none transition-opacity duration-150 whitespace-nowrap z-50">
                      Instalar aplicativo
                    </div>
                  </button>
                )}
                <div className="relative group flex justify-center">
                  <button
                    onClick={handleLogout}
                    className="w-10 h-10 rounded-xl bg-brand-navy-700 hover:bg-white/10 border border-white/10 flex items-center justify-center text-white font-bold text-xs transition"
                    aria-label="Perfil do usuário e logout"
                  >
                    {userInitial}
                  </button>
                  <div className="absolute left-full ml-3 bottom-0 p-3 bg-brand-navy-700 text-white rounded-xl shadow-2xl border border-white/15 opacity-0 group-hover:opacity-100 pointer-events-none group-hover:pointer-events-auto transition-opacity duration-150 whitespace-nowrap z-50 space-y-2">
                    <div>
                      <p className="text-xs font-semibold">{userEmail}</p>
                      <p className="text-[10px] text-white/60">Consultor Katalisis</p>
                    </div>
                    <button
                      onClick={handleLogout}
                      className="w-full flex items-center gap-1.5 text-xs text-brand-red hover:text-white font-semibold pt-1 border-t border-white/10"
                    >
                      <LogOut className="w-3.5 h-3.5" />
                      <span>Sair</span>
                    </button>
                  </div>
                </div>
              </div>
            ) : (
              <div className="space-y-2.5">
                {!isInstalled && canInstall && (
                  <button
                    type="button"
                    onClick={() => window.dispatchEvent(new CustomEvent("katalisis:request-install"))}
                    className="w-full flex items-center justify-between px-3 py-1.5 rounded-lg text-xs font-semibold text-white/75 hover:text-white hover:bg-white/10 transition border border-white/5"
                    title="Instalar aplicativo no dispositivo"
                  >
                    <span className="flex items-center gap-2 text-[11px]">
                      <Download className="w-3.5 h-3.5 text-brand-red" />
                      <span>Instalar aplicativo</span>
                    </span>
                    <span className="text-[9px] font-bold text-white/40 uppercase bg-white/5 px-1.5 py-0.5 rounded">
                      App
                    </span>
                  </button>
                )}

                <div className="flex items-center gap-2.5 px-2 py-1">
                  <div className="w-8 h-8 rounded-full bg-brand-red text-white flex items-center justify-center font-bold text-xs flex-shrink-0 shadow-sm">
                    {userInitial}
                  </div>
                  <div className="overflow-hidden flex-1">
                    <p className="text-xs font-semibold text-white truncate" title={userEmail}>
                      {userEmail}
                    </p>
                    <p className="text-[10px] text-white/60 flex items-center gap-1">
                      <Shield className="w-2.5 h-2.5 text-success" />
                      <span>Consultor</span>
                    </p>
                  </div>
                </div>

                <button
                  onClick={handleLogout}
                  className="w-full flex items-center justify-between px-3 py-1.5 rounded-lg text-xs font-semibold text-white/70 hover:text-white hover:bg-white/10 transition"
                  title="Encerrar sessão"
                >
                  <span className="text-[11px]">Sair da conta</span>
                  <LogOut className="w-3.5 h-3.5 text-white/60" />
                </button>
              </div>
            )
          ) : isCollapsed ? (
            <div className="flex flex-col items-center gap-2">
              {!isInstalled && canInstall && (
                <button
                  type="button"
                  onClick={() => window.dispatchEvent(new CustomEvent("katalisis:request-install"))}
                  className="w-11 h-11 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 flex items-center justify-center text-white/70 hover:text-white transition group relative"
                  title="Instalar aplicativo"
                  aria-label="Instalar aplicativo"
                >
                  <Download className="w-4 h-4 text-brand-red" />
                  <div className="absolute left-full ml-3.5 px-3 py-1.5 bg-brand-navy-700 text-white text-xs font-semibold rounded-lg shadow-xl border border-white/15 opacity-0 group-hover:opacity-100 pointer-events-none transition-opacity duration-150 whitespace-nowrap z-50">
                    Instalar aplicativo
                  </div>
                </button>
              )}
              <Link
                href="/login"
                className="group relative flex items-center justify-center w-11 h-11 mx-auto rounded-xl bg-brand-navy-700 hover:bg-white/15 border border-white/20 text-white transition shadow-sm"
                aria-label="Entrar com Microsoft"
              >
                <svg width={16} height={16} className="w-4 h-4 flex-shrink-0" viewBox="0 0 21 21" fill="none">
                  <path d="M1 1h9v9H1V1z" fill="#f25022" />
                  <path d="M11 1h9v9h-9V1z" fill="#7fba00" />
                  <path d="M1 11h9v9H1v-9z" fill="#00a4ef" />
                  <path d="M11 11h9v9h-9v-9z" fill="#ffb900" />
                </svg>
                <div className="absolute left-full ml-3.5 px-3 py-1.5 bg-brand-navy-700 text-white text-xs font-semibold rounded-lg shadow-xl border border-white/15 opacity-0 group-hover:opacity-100 pointer-events-none transition-opacity duration-150 whitespace-nowrap z-50">
                  Entrar com Microsoft
                </div>
              </Link>
            </div>
          ) : (
            <div className="space-y-2">
              {!isInstalled && canInstall && (
                <button
                  type="button"
                  onClick={() => window.dispatchEvent(new CustomEvent("katalisis:request-install"))}
                  className="w-full flex items-center justify-between px-3 py-2 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 text-xs font-semibold text-white/80 transition"
                >
                  <span className="flex items-center gap-2 text-xs">
                    <Download className="w-3.5 h-3.5 text-brand-red" />
                    <span>Instalar aplicativo</span>
                  </span>
                  <span className="text-[9px] uppercase font-bold text-white/40">App</span>
                </button>
              )}
              <Link
                href="/login"
                className="flex items-center justify-center gap-2 w-full py-2.5 px-3 rounded-xl bg-white/10 hover:bg-white/15 border border-white/20 text-white text-xs font-bold transition shadow-sm"
              >
                <svg width={16} height={16} className="w-3.5 h-3.5 flex-shrink-0" viewBox="0 0 21 21" fill="none">
                  <path d="M1 1h9v9H1V1z" fill="#f25022" />
                  <path d="M11 1h9v9h-9V1z" fill="#7fba00" />
                  <path d="M1 11h9v9H1v-9z" fill="#00a4ef" />
                  <path d="M11 11h9v9h-9v-9z" fill="#ffb900" />
                </svg>
                <span className="truncate">Entrar com Microsoft</span>
              </Link>
            </div>
          )}
        </div>
      </aside>
    </>
  );
}
