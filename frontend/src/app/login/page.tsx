"use client";

import { useState } from "react";
import { supabase } from "@/lib/supabase";
import { Lock, Mail, AlertCircle, ArrowRight, ShieldCheck, Sparkles } from "lucide-react";
import KatalisisLogo, { KatalisisSymbol } from "@/components/KatalisisLogo";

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
      window.location.href = "/";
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
          redirectTo: `${window.location.origin}/`,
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
    <div className="min-h-[85vh] flex items-center justify-center py-10 px-4">
      <div className="max-w-4xl w-full grid grid-cols-1 md:grid-cols-2 rounded-3xl overflow-hidden border border-border shadow-xl bg-surface">
        {/* Painel Esquerdo: Identidade da Marca (Navy & Crimson) */}
        <div className="bg-brand-navy text-white p-8 md:p-12 flex flex-col justify-between relative overflow-hidden">
          {/* Logo Marca no Fundo com transparência sutil */}
          <div className="absolute -right-8 -bottom-10 opacity-10 pointer-events-none">
            <KatalisisSymbol size={180} color="#FFFFFF" />
          </div>

          <div className="space-y-6 relative z-10">
            <KatalisisLogo size={32} color="#B5343C" wordmarkColor="text-white text-2xl" />

            <div className="pt-8 space-y-4">
              <span className="text-[10px] font-black uppercase tracking-widest text-tag-bg">
                MÉTODO OUTSIDE-IN
              </span>
              <h1 className="text-2xl sm:text-3xl font-light leading-snug tracking-tight text-white">
                Respondemos as perguntas de negócios,{" "}
                <span className="font-semibold text-white">as mais difíceis.</span>
              </h1>
              <p className="text-xs text-white/70 leading-relaxed max-w-sm">
                Ambiente corporativo de inteligência estratégica da Katalisis. Pesquisa primária, teste de hipóteses e acervo de mais de 1.000 projetos.
              </p>
            </div>
          </div>

          <div className="pt-12 text-[11px] text-white/70 relative z-10 border-t border-white/10 mt-8">
            <p>Av. Paulista, 1636, 12º andar • São Paulo/SP</p>
            <p className="text-[10px] text-white/60 mt-0.5">katalisis.com.br</p>
          </div>
        </div>

        {/* Painel Direito: Formulário de Autenticação */}
        <div className="p-8 md:p-12 flex flex-col justify-center bg-surface">
          <div className="mb-6">
            <span className="text-[10px] font-black uppercase tracking-widest text-text-secondary">
              AUTENTICAÇÃO CORPORATIVA
            </span>
            <h2 className="text-2xl font-normal text-text-primary tracking-tight mt-1">
              Entrar na Plataforma
            </h2>
            <p className="text-xs text-text-secondary mt-1">
              Acesso exclusivo para consultores e liderança da Katalisis.
            </p>
          </div>

          {error && (
            <div className="mb-6 p-3 bg-tag-bg border border-border rounded-xl flex items-center space-x-2 text-xs text-text-primary">
              <AlertCircle className="w-4 h-4 flex-shrink-0 text-brand-navy-700" />
              <span>{error}</span>
            </div>
          )}

          {/* Botão Oficial: Microsoft 365 (Entra ID) */}
          <div className="space-y-4">
            <button
              onClick={handleMicrosoftLogin}
              disabled={msLoading}
              type="button"
              className="w-full py-3 px-4 bg-brand-navy hover:bg-brand-navy-700 border border-white/30 text-white font-semibold rounded-full text-xs transition flex items-center justify-center space-x-2.5 shadow-sm disabled:opacity-50"
            >
              <svg className="w-4 h-4" viewBox="0 0 21 21" fill="none">
                <path d="M1 1h9v9H1V1z" fill="#f25022" />
                <path d="M11 1h9v9h-9V1z" fill="#7fba00" />
                <path d="M1 11h9v9H1v-9z" fill="#00a4ef" />
                <path d="M11 11h9v9h-9v-9z" fill="#ffb900" />
              </svg>
              <span>{msLoading ? "Conectando..." : "Entrar com Microsoft 365"}</span>
            </button>

            <div className="relative flex py-2 items-center">
              <div className="flex-grow border-t border-border"></div>
              <span className="flex-shrink mx-4 text-[10px] uppercase font-bold tracking-wider text-text-secondary">
                ou com e-mail corporativo
              </span>
              <div className="flex-grow border-t border-border"></div>
            </div>

            <form onSubmit={handleEmailLogin} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-text-primary mb-1">
                  E-mail institucional
                </label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-text-muted absolute left-3 top-3" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="consultor@katalisis.com.br"
                    className="w-full pl-9 pr-3 py-2 text-xs border border-border bg-surface text-text-primary rounded-xl focus:outline-none focus:border-brand-navy-700 focus:ring-1 focus:ring-brand-navy-700"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-text-primary mb-1">
                  Senha
                </label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-text-muted absolute left-3 top-3" />
                  <input
                    type="password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••"
                    className="w-full pl-9 pr-3 py-2 text-xs border border-border bg-surface text-text-primary rounded-xl focus:outline-none focus:border-brand-navy-700 focus:ring-1 focus:ring-brand-navy-700"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full py-2.5 px-4 bg-brand-navy hover:bg-brand-navy-700 text-white font-bold uppercase tracking-wider rounded-full text-xs transition shadow-sm disabled:opacity-50 flex items-center justify-center space-x-1"
              >
                <span>{loading ? "Entrando..." : "Entrar"}</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </form>
          </div>

          <div className="mt-6 pt-4 border-t border-border flex items-center justify-between text-[11px] text-text-secondary">
            <span className="flex items-center gap-1">
              <ShieldCheck className="w-3.5 h-3.5 text-success" />
              <span>Ambiente Seguro SSL</span>
            </span>
            <span>Acessos gerenciados via Admin</span>
          </div>
        </div>
      </div>
    </div>
  );
}
