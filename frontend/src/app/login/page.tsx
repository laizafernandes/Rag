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
      <div className="max-w-4xl w-full grid grid-cols-1 md:grid-cols-2 rounded-3xl overflow-hidden border border-[#E4E4EC] shadow-xl bg-white">
        {/* Painel Esquerdo: Identidade da Marca (Navy & Crimson) */}
        <div className="bg-[#002735] text-white p-8 md:p-12 flex flex-col justify-between relative overflow-hidden">
          {/* Logo Marca no Fundo com transparência sutil */}
          <div className="absolute -right-8 -bottom-10 opacity-10 pointer-events-none">
            <KatalisisSymbol size={180} color="#FFFFFF" />
          </div>

          <div className="space-y-6 relative z-10">
            <KatalisisLogo size={32} color="#C42D3F" wordmarkColor="text-white text-2xl" />

            <div className="pt-8 space-y-4">
              <span className="text-[10px] font-black uppercase tracking-widest text-[#EA7F5E]">
                MÉTODO OUTSIDE-IN
              </span>
              <h1 className="text-2xl sm:text-3xl font-light leading-snug tracking-tight text-white">
                Respondemos as perguntas de negócios,{" "}
                <span className="font-semibold text-[#C42D3F]">as mais difíceis.</span>
              </h1>
              <p className="text-xs text-slate-300 leading-relaxed max-w-sm">
                Ambiente corporativo de inteligência estratégica da Katalisis. Pesquisa primária, teste de hipóteses e acervo de mais de 1.000 projetos.
              </p>
            </div>
          </div>

          <div className="pt-12 text-[11px] text-[#8FB3BF] relative z-10 border-t border-white/10 mt-8">
            <p>Av. Paulista, 1636, 12º andar • São Paulo/SP</p>
            <p className="text-[10px] text-slate-400 mt-0.5">katalisis.com.br</p>
          </div>
        </div>

        {/* Painel Direito: Formulário de Autenticação */}
        <div className="p-8 md:p-12 flex flex-col justify-center">
          <div className="mb-6">
            <span className="text-[10px] font-black uppercase tracking-widest text-[#5F5E7C]">
              AUTENTICAÇÃO CORPORATIVA
            </span>
            <h2 className="text-2xl font-normal text-[#002735] tracking-tight mt-1">
              Entrar na Plataforma
            </h2>
            <p className="text-xs text-[#5F5E7C] mt-1">
              Acesso exclusivo para consultores e liderança da Katalisis.
            </p>
          </div>

          {error && (
            <div className="mb-6 p-3 bg-red-50 border border-red-200 rounded-xl flex items-center space-x-2 text-xs text-red-700">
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
              className="w-full py-3 px-4 bg-white hover:bg-slate-50 border-2 border-[#E4E4EC] hover:border-[#005268] text-[#002735] font-semibold rounded-full text-xs transition flex items-center justify-center space-x-2.5 shadow-sm disabled:opacity-50"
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
              <div className="flex-grow border-t border-[#E4E4EC]"></div>
              <span className="flex-shrink mx-4 text-[10px] uppercase font-bold tracking-wider text-[#5F5E7C]">
                ou com e-mail corporativo
              </span>
              <div className="flex-grow border-t border-[#E4E4EC]"></div>
            </div>

            <form onSubmit={handleEmailLogin} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-[#002735] mb-1">
                  E-mail institucional
                </label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="consultor@katalisis.com.br"
                    className="w-full pl-9 pr-3 py-2 text-xs border border-slate-300 rounded-xl focus:outline-none focus:border-[#005268] focus:ring-1 focus:ring-[#005268]"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#002735] mb-1">
                  Senha
                </label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                  <input
                    type="password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••"
                    className="w-full pl-9 pr-3 py-2 text-xs border border-slate-300 rounded-xl focus:outline-none focus:border-[#005268] focus:ring-1 focus:ring-[#005268]"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full py-2.5 px-4 bg-[#C42D3F] hover:bg-[#A5252F] text-white font-bold uppercase tracking-wider rounded-full text-xs transition shadow-sm disabled:opacity-50 flex items-center justify-center space-x-1"
              >
                <span>{loading ? "Entrando..." : "Entrar"}</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </form>
          </div>

          <div className="mt-6 pt-4 border-t border-slate-100 flex items-center justify-between text-[11px] text-[#5F5E7C]">
            <span className="flex items-center gap-1">
              <ShieldCheck className="w-3.5 h-3.5 text-[#1F7A55]" />
              <span>Ambiente Seguro SSL</span>
            </span>
            <span>Acessos gerenciados via Admin</span>
          </div>
        </div>
      </div>
    </div>
  );
}
