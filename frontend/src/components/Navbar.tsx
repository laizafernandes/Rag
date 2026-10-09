"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { supabase } from "@/lib/supabase";
import { Layers, LogOut, LogIn, FolderKanban } from "lucide-react";

export default function Navbar() {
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

  return (
    <nav className="border-b border-slate-200 bg-white sticky top-0 z-50 shadow-sm">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        <div className="flex items-center space-x-3">
          <Link href="/" className="flex items-center space-x-2 text-brand-600 font-bold text-xl">
            <Layers className="w-6 h-6 text-brand-600" />
            <span className="text-slate-900 tracking-tight">OntoRAG</span>
            <span className="text-xs bg-brand-50 text-brand-700 px-2 py-0.5 rounded-full font-semibold border border-brand-100">
              MVP
            </span>
          </Link>
          <div className="hidden md:flex ml-8 space-x-4">
            <Link
              href="/projects"
              className="text-sm font-medium text-slate-600 hover:text-slate-900 flex items-center space-x-1"
            >
              <FolderKanban className="w-4 h-4" />
              <span>Projetos</span>
            </Link>
          </div>
        </div>

        <div className="flex items-center space-x-4">
          {userEmail ? (
            <div className="flex items-center space-x-3">
              <span className="text-xs text-slate-500 hidden sm:inline">{userEmail}</span>
              <button
                onClick={handleLogout}
                className="inline-flex items-center space-x-1 text-sm text-slate-600 hover:text-red-600 font-medium px-3 py-1.5 rounded-md hover:bg-slate-50 transition"
              >
                <LogOut className="w-4 h-4" />
                <span className="hidden sm:inline">Sair</span>
              </button>
            </div>
          ) : (
            <Link
              href="/login"
              className="inline-flex items-center space-x-1 text-sm bg-brand-600 text-white font-medium px-4 py-2 rounded-lg hover:bg-brand-700 transition shadow-sm"
            >
              <LogIn className="w-4 h-4" />
              <span>Entrar</span>
            </Link>
          )}
        </div>
      </div>
    </nav>
  );
}
