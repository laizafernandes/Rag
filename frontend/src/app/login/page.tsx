"use client";

import { useState } from "react";
import { supabase } from "@/lib/supabase";
import { Lock, Mail, AlertCircle, ArrowRight, ShieldCheck } from "lucide-react";

export default function LoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [msLoading, setMsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleEmailLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      const { error: signInError } = await supabase.auth.signInWithPassword({
        email,
        password,
      });
      if (signInError) throw signInError;
      window.location.href = "/projects";
    } catch (err: any) {
      setError(err.message || "E-mail ou senha inválidos.");
    } finally {
      setLoading(false);
    }
  };

  const handleMicrosoftLogin = async () => {
    setMsLoading(true);
    setError(null);
    try {
      const { error: oauthError } = await supabase.auth.signInWithOAuth({
        provider: "azure",
        options: {
          redirectTo: `${window.location.origin}/projects`,
          scopes: "email profile",
        },
      });
      if (oauthError) throw oauthError;
    } catch (err: any) {
      setError(err.message || "Erro ao conectar com Microsoft 365.");
      setMsLoading(false);
    }
  };

  return (
    <div className="max-w-md mx-auto mt-12 bg-white p-8 rounded-2xl border border-slate-200 shadow-sm font-sans">
      <div className="text-center mb-8">
        <div className="inline-flex p-3 bg-slate-900 rounded-xl text-white mb-3 shadow-sm">
          <span className="font-bold text-lg tracking-wider">KATALISIS</span>
        </div>
        <h2 className="text-2xl font-normal text-slate-900 tracking-tight">
          Acesso à Plataforma
        </h2>
        <p className="text-xs text-slate-500 mt-1">
          Ambiente corporativo de inteligência estratégica e acervo de projetos
        </p>
      </div>

      {error && (
        <div className="mb-6 p-3 bg-red-50 border border-red-200 rounded-lg flex items-center space-x-2 text-xs text-red-700">
          <AlertCircle className="w-4 h-4 flex-shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Botão Oficial: Microsoft 365 (Entra ID) */}
      <div className="space-y-4">
        <button
          onClick={handleMicrosoftLogin}
          disabled={msLoading}
          type="button"
          className="w-full py-2.5 px-4 bg-slate-900 hover:bg-slate-800 text-white font-medium rounded-full text-xs transition flex items-center justify-center space-x-2 shadow-sm disabled:opacity-50"
        >
          <svg className="w-4 h-4" viewBox="0 0 21 21" fill="none">
            <path d="M1 1h9v9H1V1z" fill="#f25022"/>
            <path d="M11 1h9v9h-9V1z" fill="#7fba00"/>
            <path d="M1 11h9v9H1v-9z" fill="#00a4ef"/>
            <path d="M11 11h9v9h-9v-9z" fill="#ffb900"/>
          </svg>
          <span>{msLoading ? "Conectando..." : "Entrar com Microsoft 365"}</span>
        </button>

        <div className="relative flex py-2 items-center">
          <div className="flex-grow border-t border-slate-200"></div>
          <span className="flex-shrink mx-3 text-[10px] text-slate-400 font-semibold uppercase tracking-wider">
            ou credencial corporativa
          </span>
          <div className="flex-grow border-t border-slate-200"></div>
        </div>

        {/* Login com E-mail e Senha */}
        <form onSubmit={handleEmailLogin} className="space-y-3">
          <div>
            <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-600 mb-1">
              E-mail Corporativo
            </label>
            <div className="relative">
              <Mail className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-3" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="nome@katalisis.com.br"
                className="w-full pl-9 pr-3 py-2 text-xs border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-slate-900 focus:border-transparent transition"
              />
            </div>
          </div>

          <div>
            <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-600 mb-1">
              Senha
            </label>
            <div className="relative">
              <Lock className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-3" />
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full pl-9 pr-3 py-2 text-xs border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-slate-900 focus:border-transparent transition"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 px-4 bg-[#C42D3F] hover:bg-[#a82232] text-white font-medium rounded-full text-xs transition flex items-center justify-center space-x-2 shadow-sm disabled:opacity-50 mt-2"
          >
            <span>{loading ? "Entrando..." : "Entrar com e-mail"}</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </form>
      </div>

      {/* Aviso de Governança: Sem cadastro aberto */}
      <div className="mt-8 pt-4 border-t border-slate-100 flex items-start space-x-2 text-[11px] text-slate-500">
        <ShieldCheck className="w-4 h-4 text-emerald-600 flex-shrink-0 mt-0.5" />
        <p>
          Acesso restrito à equipe da Katalisis. Sem cadastro público: novos acessos são criados exclusivamente pela administração.
        </p>
      </div>
    </div>
  );
}
