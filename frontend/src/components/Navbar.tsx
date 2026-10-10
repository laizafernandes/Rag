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
    <nav className="border-b border-[#E4E4EC] bg-[#002735] text-white sticky top-0 z-50 shadow-md">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        <div className="flex items-center space-x-6">
          <Link href="/" className="flex items-center space-x-2.5">
            <span className="w-8 h-8 rounded-full bg-[#C42D3F] flex items-center justify-center font-black text-white text-base shadow">
              K
            </span>
            <span className="font-bold text-lg tracking-wider text-white">KATALISIS</span>
            <span className="text-[10px] font-black uppercase tracking-widest bg-[#005268] text-white px-2 py-0.5 rounded-full border border-[#8FB3BF]/20">
              ESTRATÉGIA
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
                      ? "bg-[#C42D3F] text-white shadow-sm"
                      : "text-slate-200 hover:text-white hover:bg-white/10"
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
            className="hidden sm:inline-flex items-center space-x-1 text-xs font-semibold px-3 py-1.5 rounded-full bg-[#005268] text-[#E8EEF1] hover:bg-[#005268]/80 transition border border-white/10"
            title="Abrir Protótipo PWA Standalone"
          >
            <span>PWA Offline</span>
            <ExternalLink className="w-3 h-3 ml-1" />
          </Link>

          {userEmail ? (
            <div className="flex items-center space-x-3">
              <span className="text-xs text-slate-300 hidden md:inline font-medium">{userEmail}</span>
              <button
                onClick={handleLogout}
                className="inline-flex items-center space-x-1 text-xs font-bold text-slate-200 hover:text-white px-3 py-1.5 rounded-full hover:bg-white/10 transition"
              >
                <LogOut className="w-3.5 h-3.5" />
                <span className="hidden sm:inline">Sair</span>
              </button>
            </div>
          ) : (
            <Link
              href="/login"
              className="inline-flex items-center space-x-1.5 text-xs bg-[#C42D3F] text-white font-bold px-4 py-2 rounded-full hover:bg-[#A5252F] transition shadow"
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
