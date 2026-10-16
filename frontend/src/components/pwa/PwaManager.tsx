"use client";

import React, { useEffect, useState } from "react";
import {
  WifiOff,
  Wifi,
  RefreshCw,
  Share,
  Download,
  X,
  Sparkles,
} from "lucide-react";
import { isAppInstalled, detectInstallTarget, PwaInstallTarget } from "@/lib/pwa";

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
  const [showInstructionModal, setShowInstructionModal] = useState(false);
  const [instructionType, setInstructionType] = useState<"ios_safari" | "macos_safari" | "chromium_manual">("ios_safari");
  const [isInstalled, setIsInstalled] = useState(false);

  // 1. Registro e Monitoramento do Service Worker & Standalone Mode
  useEffect(() => {
    if (typeof window === "undefined") return;

    // Verificar se já está rodando em modo standalone (instalado)
    const checkStandalone = () => {
      const installed = isAppInstalled();
      setIsInstalled(installed);
      if (installed) {
        window.dispatchEvent(
          new CustomEvent("katalisis:app-installed-status", { detail: { installed: true } })
        );
      }
    };
    checkStandalone();

    // Listener para mudanças no display-mode (ex: usuário abriu o app instalado)
    try {
      const mediaQuery = window.matchMedia("(display-mode: standalone)");
      const handleDisplayModeChange = (e: MediaQueryListEvent) => {
        if (e.matches) {
          setIsInstalled(true);
          window.dispatchEvent(
            new CustomEvent("katalisis:app-installed-status", { detail: { installed: true } })
          );
        }
      };
      mediaQuery.addEventListener("change", handleDisplayModeChange);
    } catch {
      // Ignora erro em navegadores que não suportam matchMedia addEventListener
    }

    // Registrar o sw.js para habilitar critérios PWA do Chrome
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker
        .register("/sw.js")
        .then((registration) => {
          registration.update().catch(() => {});

          if (registration.waiting) {
            setWaitingWorker(registration.waiting);
            setShowUpdateToast(true);
          }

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
          console.warn("Service Worker não registrado:", err);
        });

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
    // Se o script inline do layout.tsx já capturou antes da hidratação:
    if ((window as any).__katalisis_bip_prompt) {
      setDeferredPrompt((window as any).__katalisis_bip_prompt);
      window.dispatchEvent(
        new CustomEvent("katalisis:can-install", { detail: { available: true } })
      );
    }

    const handleBeforeInstall = (e: Event) => {
      e.preventDefault();
      (window as any).__katalisis_bip_prompt = e;
      setDeferredPrompt(e as BeforeInstallPromptEvent);
      window.dispatchEvent(
        new CustomEvent("katalisis:can-install", { detail: { available: true } })
      );
    };

    const handleAppInstalled = () => {
      setIsInstalled(true);
      setDeferredPrompt(null);
      (window as any).__katalisis_bip_prompt = null;
      setShowInstructionModal(false);
      window.dispatchEvent(
        new CustomEvent("katalisis:app-installed-status", { detail: { installed: true } })
      );
    };

    window.addEventListener("beforeinstallprompt", handleBeforeInstall);
    window.addEventListener("appinstalled", handleAppInstalled);

    // 4. Listener para solicitação de instalação vinda da Sidebar ou botões do app
    const handleTriggerInstall = async () => {
      // 1. Plataformas sem API de prompt nativo: Safari iOS/iPadOS ou Safari macOS
      const target = detectInstallTarget();
      if (target === "ios_safari") {
        setInstructionType("ios_safari");
        setShowInstructionModal(true);
        return;
      }

      if (target === "macos_safari") {
        setInstructionType("macos_safari");
        setShowInstructionModal(true);
        return;
      }

      // 2. Navegadores com suporte a prompt nativo (Chrome, Edge, Android)
      const bip = (window as any).__katalisis_bip_prompt || deferredPrompt;
      if (bip) {
        try {
          await bip.prompt();
          const choice = await bip.userChoice;
          if (choice.outcome === "accepted") {
            setIsInstalled(true);
            setDeferredPrompt(null);
            (window as any).__katalisis_bip_prompt = null;
            window.dispatchEvent(
              new CustomEvent("katalisis:app-installed-status", { detail: { installed: true } })
            );
          }
          return; // Concluído com sucesso via prompt nativo
        } catch (err) {
          console.warn("Prompt nativo já invocado ou indisponível:", err);
          // Fallback gracioso para orientação de instalação na barra de ferramentas
        }
      }

      // Fallback quando o prompt nativo ainda não disparou ou não está acessível programaticamente
      setInstructionType("chromium_manual");
      setShowInstructionModal(true);
    };

    window.addEventListener("katalisis:request-install", handleTriggerInstall);

    return () => {
      window.removeEventListener("offline", handleOffline);
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("beforeinstallprompt", handleBeforeInstall);
      window.removeEventListener("appinstalled", handleAppInstalled);
      window.removeEventListener("katalisis:request-install", handleTriggerInstall);
    };
  }, [deferredPrompt]);

  // Ação de atualizar versão do Service Worker
  const handleUpdate = () => {
    if (waitingWorker) {
      waitingWorker.postMessage({ type: "SKIP_WAITING" });
    }
  };

  return (
    <>
      {/* =================================================================== */}
      {/* 1. TOAST DE ATUALIZAÇÃO DE VERSÃO                                   */}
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
      {/* 2. TOASTS SUTIS DE CONEXÃO                                          */}
      {/* =================================================================== */}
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
      {/* 3. MODAL DE INSTRUÇÃO DE LINHA ÚNICA (Safari iOS/iPadOS ou macOS)   */}
      {/* =================================================================== */}
      {showInstructionModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="pwa-install-title"
        >
          <div
            className="fixed inset-0 bg-brand-navy/70 backdrop-blur-sm"
            onClick={() => setShowInstructionModal(false)}
            aria-hidden="true"
          />
          <div className="relative bg-surface rounded-2xl max-w-sm w-full p-5 shadow-2xl border border-border z-10 animate-in fade-in zoom-in-95 duration-150">
            <div className="flex items-center justify-between pb-3 border-b border-border">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-xl bg-brand-navy flex items-center justify-center flex-shrink-0">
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
                <h3 id="pwa-install-title" className="text-sm font-bold text-text-primary font-heading">
                  Instalar Katalisis
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setShowInstructionModal(false)}
                className="text-text-muted hover:text-text-primary p-1 rounded-lg"
                aria-label="Fechar instruções de instalação"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="mt-4">
              {instructionType === "ios_safari" ? (
                <div className="flex items-center gap-3 p-3 bg-[#FAF9F7] rounded-xl border border-border text-xs text-text-secondary leading-relaxed">
                  <div className="w-8 h-8 rounded-lg bg-surface flex items-center justify-center text-brand-red border border-border flex-shrink-0 shadow-sm">
                    <Share className="w-4 h-4" />
                  </div>
                  <p className="m-0 text-text-primary">
                    Toque em <span className="font-semibold text-brand-navy">Compartilhar</span>{" "}
                    <Share className="w-3 h-3 inline -mt-0.5 text-brand-red" /> e depois em{" "}
                    <span className="font-semibold text-brand-navy">Adicionar à Tela de Início</span>.
                  </p>
                </div>
              ) : instructionType === "macos_safari" ? (
                <div className="flex items-center gap-3 p-3 bg-[#FAF9F7] rounded-xl border border-border text-xs text-text-secondary leading-relaxed">
                  <div className="w-8 h-8 rounded-lg bg-surface flex items-center justify-center text-brand-red border border-border flex-shrink-0 shadow-sm">
                    <Download className="w-4 h-4" />
                  </div>
                  <p className="m-0 text-text-primary">
                    No menu do Safari, clique em <span className="font-semibold text-brand-navy">Arquivo</span>{" "}
                    &rarr; <span className="font-semibold text-brand-navy">Adicionar ao Dock</span>.
                  </p>
                </div>
              ) : (
                <div className="flex items-center gap-3 p-3 bg-[#FAF9F7] rounded-xl border border-border text-xs text-text-secondary leading-relaxed">
                  <div className="w-8 h-8 rounded-lg bg-surface flex items-center justify-center text-brand-red border border-border flex-shrink-0 shadow-sm">
                    <Download className="w-4 h-4" />
                  </div>
                  <p className="m-0 text-text-primary">
                    Clique no ícone de instalação <span className="font-semibold text-brand-navy">(⊕)</span> na barra de endereços no topo ou em <span className="font-semibold text-brand-navy">Menu (⋮) &rarr; Instalar</span>.
                  </p>
                </div>
              )}
            </div>

            <div className="mt-5 pt-3 border-t border-border flex justify-end">
              <button
                type="button"
                onClick={() => setShowInstructionModal(false)}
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
