"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { supabase } from "@/lib/supabase";
import {
  LayoutDashboard,
  FolderKanban,
  KanbanSquare,
  Search,
  Network,
  LogOut,
  LogIn,
  ExternalLink,
} from "lucide-react";

import KatalisisLogo from "./KatalisisLogo";

export default function Navbar() {
  const pathname = usePathname();
  const [userEmail, setUserEmail] = useState<string | null>(null);

  useEffect(() => {
    supabase.auth.getUser().then(({ data }) => {
      setUserEmail(data.user?.email || null);
    });

    const { data: authListener } = supabase.auth.onAuthStateChange((_event, session) => {
      setUserEmail(session?.user?.email || null);
    });

    return () => {
      authListener.subscription.unsubscribe();
    };
  }, []);

  const handleLogout = async () => {
    await supabase.auth.signOut();
    window.location.href = "/login";
  };

  const navLinks = [
    { href: "/", label: "Painel", icon: LayoutDashboard },
    { href: "/projects", label: "Meus Projetos", icon: FolderKanban },
    { href: "/funil", label: "Funil de Propostas", icon: KanbanSquare },
    { href: "/acervo", label: "Consultar Acervo", icon: Search },
    { href: "/grafo", label: "Grafo de Projetos", icon: Network },
  ];

  return (
    <nav className="border-b border-border bg-brand-navy text-white sticky top-0 z-50 shadow-md">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        <div className="flex items-center space-x-6">
          <Link href="/" className="flex items-center space-x-3 group">
            <KatalisisLogo size={22} color="#B5343C" showWordmark={true} wordmarkColor="text-white text-xl" />
            <span className="text-[10px] font-black uppercase tracking-widest bg-tag-bg text-brand-navy-700 px-2 py-0.5 rounded-full">
              OUTSIDE-IN
            </span>
          </Link>

          <div className="hidden lg:flex items-center space-x-1 pl-4">
            {navLinks.map(({ href, label, icon: Icon }) => {
              const isActive = pathname === href;
              return (
                <Link
                  key={href}
                  href={href}
                  className={`text-xs font-semibold px-3.5 py-2 rounded-full transition flex items-center space-x-1.5 ${
                    isActive
                      ? "bg-brand-navy-700 text-white"
                      : "text-white/80 hover:text-white hover:bg-white/10"
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  <span>{label}</span>
                </Link>
              );
            })}
          </div>
        </div>

        <div className="flex items-center space-x-4">
          <Link
            href="/app/index.html"
            target="_blank"
            className="hidden sm:inline-flex items-center space-x-1 text-xs font-semibold px-3 py-1.5 rounded-full border border-white/30 text-white hover:bg-white/10 transition"
            title="Abrir Protótipo PWA Standalone"
          >
            <span>PWA Offline</span>
            <ExternalLink className="w-3 h-3 ml-1" />
          </Link>

          {userEmail ? (
            <div className="flex items-center space-x-3">
              <span className="text-xs text-white/80 hidden md:inline font-medium">{userEmail}</span>
              <button
                onClick={handleLogout}
                className="inline-flex items-center space-x-1 text-xs font-bold text-white/80 hover:text-white px-3 py-1.5 rounded-full hover:bg-white/10 transition"
              >
                <LogOut className="w-3.5 h-3.5" />
                <span className="hidden sm:inline">Sair</span>
              </button>
            </div>
          ) : (
            <Link
              href="/login"
              className="inline-flex items-center space-x-1.5 text-xs border border-white/30 text-white font-bold px-4 py-2 rounded-full hover:bg-white/10 transition"
            >
              <LogIn className="w-3.5 h-3.5" />
              <span>Entrar com Microsoft</span>
            </Link>
          )}
        </div>
      </div>
    </nav>
  );
}
