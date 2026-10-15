"use client";

import React, { useEffect, useState } from "react";
import {
  WifiOff,
  Wifi,
  RefreshCw,
  Share,
  PlusSquare,
  X,
  Sparkles,
  CheckCircle2,
} from "lucide-react";

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed"; platform: string }>;
}

export default function PwaManager() {
  // Estado de Atualização do Service Worker
  const [waitingWorker, setWaitingWorker] = useState<ServiceWorker | null>(null);
  const [showUpdateToast, setShowUpdateToast] = useState(false);

  // Estado de Conectividade de Rede
  const [isOfflineToast, setIsOfflineToast] = useState(false);
  const [isOnlineToast, setIsOnlineToast] = useState(false);

  // Estado de Instalação do App
  const [deferredPrompt, setDeferredPrompt] = useState<BeforeInstallPromptEvent | null>(null);
  const [showIosModal, setShowIosModal] = useState(false);
  const [isInstalled, setIsInstalled] = useState(false);

  // 1. Registro e Monitoramento do Service Worker
  useEffect(() => {
    if (typeof window === "undefined" || !("serviceWorker" in navigator)) return;

    // Verificar se já está rodando em modo standalone (instalado)
    const checkStandalone = () => {
      const isStandalone =
        window.matchMedia("(display-mode: standalone)").matches ||
        (window.navigator as any).standalone === true;
      setIsInstalled(isStandalone);
      if (isStandalone) {
        window.dispatchEvent(new CustomEvent("katalisis:app-installed-status", { detail: { installed: true } }));
      }
    };
    checkStandalone();

    // Registrar o sw.js em produção
    if (process.env.NODE_ENV !== "development") {
      navigator.serviceWorker
        .register("/sw.js")
        .then((registration) => {
          // Caso já haja um worker esperando para assumir
          if (registration.waiting) {
            setWaitingWorker(registration.waiting);
            setShowUpdateToast(true);
          }

          // Listener para quando uma nova versão for encontrada
          registration.addEventListener("updatefound", () => {
            const newWorker = registration.installing;
            if (!newWorker) return;

            newWorker.addEventListener("statechange", () => {
              if (newWorker.state === "installed" && navigator.serviceWorker.controller) {
                setWaitingWorker(newWorker);
                setShowUpdateToast(true);
              }
            });
          });
        })
        .catch((err) => {
          console.error("Erro ao registrar Service Worker:", err);
        });

      // Recarregar quando o novo controller assumir (controllerchange)
      let refreshing = false;
      navigator.serviceWorker.addEventListener("controllerchange", () => {
        if (!refreshing) {
          refreshing = true;
          window.location.reload();
        }
      });
    }

    // 2. Monitoramento de Rede Online / Offline
    const handleOffline = () => {
      setIsOfflineToast(true);
      setIsOnlineToast(false);
    };

    const handleOnline = () => {
      setIsOfflineToast(false);
      setIsOnlineToast(true);
      const timer = setTimeout(() => setIsOnlineToast(false), 4000);
      return () => clearTimeout(timer);
    };

    window.addEventListener("offline", handleOffline);
    window.addEventListener("online", handleOnline);

    // 3. Captura do Evento beforeinstallprompt (Chrome / Edge / Android)
    const handleBeforeInstall = (e: Event) => {
      e.preventDefault();
      setDeferredPrompt(e as BeforeInstallPromptEvent);
      window.dispatchEvent(
        new CustomEvent("katalisis:can-install", { detail: { available: true } })
      );
    };

    window.addEventListener("beforeinstallprompt", handleBeforeInstall);

    // 4. Listener para solicitação de instalação vinda da Sidebar
    const handleTriggerInstall = async () => {
      // Se for iOS / Safari
      const isIos =
        /iPad|iPhone|iPod/.test(navigator.userAgent) && !(window as any).MSStream;
      if (isIos) {
        setShowIosModal(true);
        return;
      }

      // Se houver prompt nativo capturado
      if (deferredPrompt) {
        await deferredPrompt.prompt();
        const choice = await deferredPrompt.userChoice;
        if (choice.outcome === "accepted") {
          setIsInstalled(true);
          setDeferredPrompt(null);
          window.dispatchEvent(
            new CustomEvent("katalisis:app-installed-status", { detail: { installed: true } })
          );
        }
      } else {
        // Fallback informativo elegante
        setShowIosModal(true);
      }
    };

    window.addEventListener("katalisis:request-install", handleTriggerInstall);

    return () => {
      window.removeEventListener("offline", handleOffline);
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("beforeinstallprompt", handleBeforeInstall);
      window.removeEventListener("katalisis:request-install", handleTriggerInstall);
    };
  }, [deferredPrompt]);

  // Ação de atualizar versão
  const handleUpdate = () => {
    if (waitingWorker) {
      waitingWorker.postMessage({ type: "SKIP_WAITING" });
    }
  };

  return (
    <>
      {/* =================================================================== */}
      {/* 1. TOAST DE ATUALIZAÇÃO DE VERSÃO (Ajuste 4)                        */}
      {/* =================================================================== */}
      {showUpdateToast && (
        <aside
          role="status"
          aria-live="polite"
          className="fixed bottom-[max(1.25rem,env(safe-area-inset-bottom))] right-[max(1.25rem,env(safe-area-inset-right))] z-50 max-w-sm bg-brand-navy text-white p-4 rounded-2xl shadow-2xl border border-white/20 animate-in fade-in slide-in-from-bottom-4 duration-200"
        >
          <div className="flex items-start gap-3">
            <div className="w-8 h-8 rounded-xl bg-brand-navy-700 flex items-center justify-center flex-shrink-0 text-brand-red border border-white/10">
              <Sparkles className="w-4 h-4 text-brand-red" />
            </div>
            <div className="flex-1 pr-2">
              <h3 className="text-xs font-bold text-white tracking-tight font-heading">
                Nova versão disponível
              </h3>
              <p className="text-[11px] text-white/70 mt-0.5 leading-relaxed">
                Atualize para carregar as melhorias mais recentes da plataforma.
              </p>
              <div className="mt-2.5 flex items-center gap-2">
                <button
                  type="button"
                  onClick={handleUpdate}
                  className="px-3 py-1.5 rounded-lg bg-brand-red hover:bg-brand-red-hover text-white text-[11px] font-bold uppercase tracking-wider transition flex items-center gap-1.5 shadow-sm"
                >
                  <RefreshCw className="w-3 h-3" />
                  <span>Atualizar</span>
                </button>
                <button
                  type="button"
                  onClick={() => setShowUpdateToast(false)}
                  className="px-2.5 py-1.5 text-[11px] text-white/60 hover:text-white transition"
                >
                  Depois
                </button>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setShowUpdateToast(false)}
              className="text-white/40 hover:text-white text-xs"
              aria-label="Fechar notificação"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </aside>
      )}

      {/* =================================================================== */}
      {/* 2. TOASTS SUTIS DE CONEXÃO (Passo 4 / Ajuste 2)                      */}
      {/* =================================================================== */}
      {/* Indicador de Perda de Conexão */}
      {isOfflineToast && (
        <aside
          role="status"
          aria-live="assertive"
          className="fixed top-[max(0.75rem,env(safe-area-inset-top))] left-1/2 -translate-x-1/2 z-50 bg-brand-navy/95 backdrop-blur-sm text-white px-4 py-2 rounded-full shadow-xl border border-brand-red/50 flex items-center gap-2 text-xs font-semibold animate-in fade-in slide-in-from-top-2 duration-150"
        >
          <WifiOff className="w-3.5 h-3.5 text-brand-red flex-shrink-0" />
          <span>Você está offline. Operações em tempo real estão suspensas.</span>
          <button
            type="button"
            onClick={() => setIsOfflineToast(false)}
            className="ml-2 text-white/60 hover:text-white"
            aria-label="Dispensar aviso de offline"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </aside>
      )}

      {/* Indicador de Conexão Restabelecida */}
      {isOnlineToast && (
        <aside
          role="status"
          aria-live="polite"
          className="fixed top-[max(0.75rem,env(safe-area-inset-top))] left-1/2 -translate-x-1/2 z-50 bg-brand-navy/95 backdrop-blur-sm text-white px-4 py-2 rounded-full shadow-xl border border-emerald-500/50 flex items-center gap-2 text-xs font-semibold animate-in fade-in slide-in-from-top-2 duration-150"
        >
          <Wifi className="w-3.5 h-3.5 text-success flex-shrink-0" />
          <span>Conexão restabelecida. Plataforma sincronizada.</span>
        </aside>
      )}

      {/* =================================================================== */}
      {/* 3. MODAL DE INSTALAÇÃO NO IOS / SAFARI (Passo 5)                    */}
      {/* =================================================================== */}
      {showIosModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="pwa-install-title"
        >
          <div
            className="fixed inset-0 bg-brand-navy/70 backdrop-blur-sm"
            onClick={() => setShowIosModal(false)}
            aria-hidden="true"
          />
          <div className="relative bg-surface rounded-2xl max-w-sm w-full p-6 shadow-2xl border border-border z-10 animate-in fade-in zoom-in-95 duration-150">
            <div className="flex items-start justify-between pb-3 border-b border-border">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-xl bg-brand-navy flex items-center justify-center">
                  <svg viewBox="62 36 75 130" width={16} height={28} aria-hidden="true">
                    <g fill="#B5343C">
                      <rect x="70" y="40" width="28" height="54" rx="14" />
                      <rect x="70" y="100" width="28" height="62" rx="14" />
                      <rect x="105" y="100" width="28" height="40" rx="14" />
                      <circle cx="119" cy="80" r="14" />
                      <path d="M105 79.8 C104.79 94.29 98.7 100.21 84.2 100 L98 114.2 C98.21 99.71 104.3 93.79 118.8 94 Z" />
                    </g>
                  </svg>
                </div>
                <div>
                  <h3 id="pwa-install-title" className="text-sm font-bold text-text-primary font-heading">
                    Instalar Katalisis
                  </h3>
                  <span className="text-[10px] text-text-muted">Método Outside-In</span>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setShowIosModal(false)}
                className="text-text-muted hover:text-text-primary p-1 rounded-lg"
                aria-label="Fechar instruções de instalação"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="mt-4 space-y-3.5 text-xs text-text-secondary leading-relaxed">
              <p className="font-medium text-text-primary">
                Para instalar o app no seu dispositivo iOS ou navegador:
              </p>

              <div className="flex items-start gap-3 p-2.5 bg-[#FAF9F7] rounded-xl border border-border">
                <div className="w-6 h-6 rounded-lg bg-surface flex items-center justify-center text-brand-navy-700 font-bold border border-border flex-shrink-0 text-[11px]">
                  1
                </div>
                <div className="pt-0.5">
                  Toque no botão <span className="font-bold text-text-primary">Compartilhar</span>{" "}
                  <Share className="w-3.5 h-3.5 inline text-brand-navy-700 -mt-0.5" /> na barra inferior do Safari.
                </div>
              </div>

              <div className="flex items-start gap-3 p-2.5 bg-[#FAF9F7] rounded-xl border border-border">
                <div className="w-6 h-6 rounded-lg bg-surface flex items-center justify-center text-brand-navy-700 font-bold border border-border flex-shrink-0 text-[11px]">
                  2
                </div>
                <div className="pt-0.5">
                  Role a lista e selecione{" "}
                  <span className="font-bold text-text-primary">Adicionar à Tela de Início</span>{" "}
                  <PlusSquare className="w-3.5 h-3.5 inline text-brand-navy-700 -mt-0.5" />.
                </div>
              </div>

              <div className="flex items-start gap-3 p-2.5 bg-[#FAF9F7] rounded-xl border border-border">
                <div className="w-6 h-6 rounded-lg bg-surface flex items-center justify-center text-brand-navy-700 font-bold border border-border flex-shrink-0 text-[11px]">
                  3
                </div>
                <div className="pt-0.5">
                  Toque em <span className="font-bold text-text-primary">Adicionar</span> no canto superior direito para concluir.
                </div>
              </div>
            </div>

            <div className="mt-5 pt-3 border-t border-border flex justify-end">
              <button
                type="button"
                onClick={() => setShowIosModal(false)}
                className="px-4 py-2 text-xs font-bold uppercase tracking-wider rounded-xl bg-brand-navy text-white hover:bg-brand-navy-700 transition shadow-sm"
              >
                Entendido
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
