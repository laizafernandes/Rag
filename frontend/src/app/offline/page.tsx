"use client";

import React, { useEffect, useState } from "react";

export default function OfflinePage() {
  const [isChecking, setIsChecking] = useState(false);

  // Retornar para a última página em que o consultor estava ao reconectar
  const handleRetry = () => {
    setIsChecking(true);
    let target = "/";
    try {
      const last = sessionStorage.getItem("katalisis_last_route");
      // Validação estrita de rota (Ajuste 4):
      // Só redireciona se começar com "/" e NÃO começar com "//"
      if (
        typeof last === "string" &&
        last.startsWith("/") &&
        !last.startsWith("//") &&
        last !== "/offline"
      ) {
        target = last;
      } else if (document.referrer && !document.referrer.includes("/offline")) {
        try {
          const refUrl = new URL(document.referrer);
          if (
            refUrl.origin === window.location.origin &&
            refUrl.pathname.startsWith("/") &&
            !refUrl.pathname.startsWith("//") &&
            refUrl.pathname !== "/offline"
          ) {
            target = refUrl.pathname + refUrl.search;
          }
        } catch {
          target = "/";
        }
      }
    } catch {
      target = "/";
    }
    window.location.href = target;
  };

  useEffect(() => {
    const handleOnline = () => {
      handleRetry();
    };
    window.addEventListener("online", handleOnline);
    return () => window.removeEventListener("online", handleOnline);
  }, []);

  return (
    <div className="min-h-[100dvh] bg-[#FAF9F7] text-[#14212B] flex flex-col items-center justify-between p-6 sm:p-12 font-sans select-none">
      {/* Topo: Logo Katalisis com símbolo inline SVG puro (zero dependência externa) */}
      <header className="w-full max-w-4xl flex items-center justify-between">
        <div className="flex items-center gap-3">
          <svg
            viewBox="62 36 75 130"
            width={26}
            height={45}
            className="inline-block flex-shrink-0"
            aria-hidden="true"
          >
            <g fill="#B5343C">
              <rect x="70" y="40" width="28" height="54" rx="14" />
              <rect x="70" y="100" width="28" height="62" rx="14" />
              <rect x="105" y="100" width="28" height="40" rx="14" />
              <circle cx="119" cy="80" r="14" />
              <path d="M105 79.8 C104.79 94.29 98.7 100.21 84.2 100 L98 114.2 C98.21 99.71 104.3 93.79 118.8 94 Z" />
            </g>
          </svg>
          <span className="font-bold tracking-tight text-xl lowercase text-[#0E2230]">
            katalisis
          </span>
        </div>

        <span className="text-[10px] font-black uppercase tracking-widest text-[#5B6670] bg-[#EEF0F1] px-2.5 py-1 rounded-full border border-[#E4E1DC]">
          Método Outside-In
        </span>
      </header>

      {/* Centro: Mensagem Sóbria de Alto Padrão */}
      <main className="max-w-md w-full text-center space-y-6 my-auto py-12">
        {/* Ícone de Estado de Conexão */}
        <div className="mx-auto w-16 h-16 rounded-2xl bg-white border border-[#E4E1DC] shadow-sm flex items-center justify-center">
          <svg
            className="w-8 h-8 text-[#B5343C]"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
            strokeWidth={1.5}
            aria-hidden="true"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              d="M3 3l18 18M8.53 8.53a9.96 9.96 0 013.47-.53c2.4 0 4.61.85 6.36 2.27m2.12 2.12c.57.85 1.02 1.79 1.32 2.81m-6.4 6.4a9.97 9.97 0 01-3.4.6c-2.4 0-4.61-.85-6.36-2.27M1.5 12.75a9.97 9.97 0 012.38-4.22M12 18.75a6 6 0 01-4.24-1.76M14.83 14.83a6 6 0 00-2.83-.58c-.9 0-1.75.2-2.5.56m-.33 3.94l.01.01M12 12a1.5 1.5 0 011.5 1.5"
            />
          </svg>
        </div>

        <div className="space-y-2">
          <span className="text-[11px] font-black uppercase tracking-widest text-[#8A939B] block">
            Estado de Conectividade
          </span>
          <h1 className="text-2xl sm:text-3xl font-light text-[#0E2230] tracking-tight">
            Você está sem conexão
          </h1>
          <p className="text-sm text-[#5B6670] leading-relaxed max-w-sm mx-auto">
            Assim que a internet voltar, sua plataforma estará disponível novamente.
          </p>
        </div>

        {/* Botão Tentar Novamente */}
        <div className="pt-2">
          <button
            type="button"
            onClick={handleRetry}
            disabled={isChecking}
            className="inline-flex items-center justify-center gap-2 px-6 py-2.5 rounded-xl bg-[#0E2230] text-white hover:bg-[#1B3A4B] transition text-xs font-bold uppercase tracking-wider shadow-sm disabled:opacity-50 focus:outline-none focus:ring-2 focus:ring-[#B5343C]"
          >
            {isChecking ? (
              <span>Verificando conexão...</span>
            ) : (
              <>
                <svg
                  className="w-4 h-4 text-[#B5343C]"
                  fill="none"
                  viewBox="0 0 24 24"
                  stroke="currentColor"
                  strokeWidth={2}
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"
                  />
                </svg>
                <span>Tentar novamente</span>
              </>
            )}
          </button>
        </div>
      </main>

      {/* Rodapé Sóbrio */}
      <footer className="text-center text-[11px] text-[#8A939B]">
        Katalisis Inteligência Estratégica • Segurança e Confidencialidade Garantidas
      </footer>
    </div>
  );
}
