/**
 * Utilitários de detecção e gerenciamento de PWA para a Plataforma Katalisis.
 * Cobre detecção de navegadores (Chrome/Edge, Safari iOS/iPadOS, Safari macOS)
 * e verificação estrita de standalone mode.
 */

export type PwaInstallTarget = "native_prompt" | "ios_safari" | "macos_safari" | "unsupported";

/**
 * Detecta se a aplicação já está em execução como PWA instalado (Standalone Mode).
 * Cobre navegadores modernos via display-mode e iOS legatário via navigator.standalone.
 */
export function isAppInstalled(): boolean {
  if (typeof window === "undefined") return false;
  try {
    const isStandaloneDisplay = window.matchMedia("(display-mode: standalone)").matches;
    const isIosStandalone = (window.navigator as any).standalone === true;
    return Boolean(isStandaloneDisplay || isIosStandalone);
  } catch {
    return false;
  }
}

/**
 * Identifica o público-alvo de instalação para adaptar o fluxo:
 * - "native_prompt": Chrome, Edge, Android (suportam beforeinstallprompt 1-click)
 * - "ios_safari": iPhone e iPad (instrução de 1 linha: Compartilhar -> Adicionar à Tela de Início)
 * - "macos_safari": Safari desktop no macOS (instrução de 1 linha: Arquivo -> Adicionar ao Dock)
 * - "unsupported": Firefox desktop e outros sem suporte a PWA (esconde botão)
 */
export function detectInstallTarget(): PwaInstallTarget {
  if (typeof window === "undefined" || typeof navigator === "undefined") {
    return "unsupported";
  }

  // 1. Se já estiver instalado em modo standalone, nenhuma ação é necessária
  if (isAppInstalled()) {
    return "unsupported";
  }

  const ua = navigator.userAgent;

  // 2. Detecção iOS / iPadOS
  const isIphone = /iPhone|iPod/.test(ua) && !(window as any).MSStream;
  // iPads modernos com iPadOS reportam platform MacIntel mas possuem multi-touch (maxTouchPoints > 1)
  const isIpad =
    /iPad/.test(ua) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  const isIosDevice = isIphone || isIpad;

  if (isIosDevice) {
    // Safari no iOS não possui identificadores de terceiros como CriOS, FxiOS ou EdgiOS
    const isOtherIosBrowser = /CriOS|FxiOS|EdgiOS|OPiOS/.test(ua);
    if (!isOtherIosBrowser) {
      return "ios_safari";
    }
    return "unsupported";
  }

  // 3. Detecção Safari no macOS (Desktop Mac com no máximo 1 ponto de toque)
  const isMac = /Macintosh|Mac OS X/.test(ua) && navigator.maxTouchPoints <= 1;
  const isSafari =
    /Safari/.test(ua) && !/Chrome|Chromium|Edg|OPR|Firefox|Vivaldi/.test(ua);
  if (isMac && isSafari) {
    return "macos_safari";
  }

  // 4. Se o evento nativo beforeinstallprompt já foi capturado (Chrome/Edge/Android)
  if ((window as any).__katalisis_bip_prompt) {
    return "native_prompt";
  }

  // 5. Navegadores baseados em Chromium desktop/Android (Chrome, Edge, Brave, Opera)
  // que suportam o evento nativo beforeinstallprompt
  const isChromium = /Chrome|Chromium|Edg|OPR|Brave/.test(ua);
  if (isChromium) {
    return "native_prompt";
  }

  // 6. Navegadores sem suporte a instalação (ex: Firefox desktop)
  return "unsupported";
}
