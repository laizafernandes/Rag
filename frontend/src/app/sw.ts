import type { PrecacheEntry, SerwistGlobalConfig } from "serwist";
import {
  Serwist,
  NetworkOnly,
  CacheFirst,
  StaleWhileRevalidate,
  ExpirationPlugin,
} from "serwist";

declare global {
  interface WorkerGlobalScope extends SerwistGlobalConfig {
    __SW_MANIFEST: (PrecacheEntry | string)[] | undefined;
  }
}

declare const self: any;

const serwist = new Serwist({
  precacheEntries: self.__SW_MANIFEST,
  // Atualização controlada: skipWaiting desligado para exibir banner e aguardar clique do usuário
  skipWaiting: false,
  clientsClaim: true,
  navigationPreload: false,

  // Runtime Caching MANUAL (sem defaultCache, garantindo ZERO cache de dados confidenciais)
  runtimeCaching: [
    // 1. Navegações de página (HTML): NetworkOnly com fallback exclusivo para /offline
    {
      matcher({ request }) {
        return request.mode === "navigate";
      },
      handler: new NetworkOnly(),
    },

    // 2. React Server Components (RSC) e dados internos de rotas:
    // Garante que requisições com dados dinâmicos de projetos nunca sejam gravadas
    {
      matcher({ request, url }) {
        return (
          request.headers.get("RSC") === "1" ||
          request.headers.get("Next-Router-State-Tree") !== null ||
          url.pathname.includes("/_next/data/")
        );
      },
      handler: new NetworkOnly(),
    },

    // 3. Chamadas de API do backend (FastAPI / endpoints de negócio):
    // NetworkOnly como camada defensiva extra
    {
      matcher({ url }) {
        return url.pathname.startsWith("/api/") || url.pathname.startsWith("/projects/");
      },
      handler: new NetworkOnly(),
    },

    // 4. Chamadas ao Supabase (autenticação, banco e storage):
    // NetworkOnly estrito para não guardar tokens nem sessões
    {
      matcher({ url }) {
        return url.hostname.endsWith(".supabase.co") || url.hostname.includes("supabase");
      },
      handler: new NetworkOnly(),
    },

    // 5. Assets estáticos imutáveis do Next.js (/_next/static/*):
    // Apenas da própria origem, com expiração automática (30 dias / max 200 entradas)
    {
      matcher({ url }) {
        return (
          url.origin === self.location.origin &&
          url.pathname.startsWith("/_next/static/")
        );
      },
      handler: new CacheFirst({
        cacheName: "katalisis-static-chunks",
        plugins: [
          new ExpirationPlugin({
            maxEntries: 200,
            maxAgeSeconds: 30 * 24 * 60 * 60, // 30 dias
          }),
        ],
      }),
    },

    // 6. Fontes e ícones públicos da plataforma (apenas da própria origem):
    // Parênteses explícitos para evitar ambiguidades lógicas
    {
      matcher({ request, url }) {
        return (
          url.origin === self.location.origin &&
          (
            request.destination === "font" ||
            (
              request.destination === "image" &&
              (
                url.pathname.startsWith("/icon-") ||
                url.pathname.startsWith("/favicon") ||
                url.pathname.startsWith("/apple-touch-icon")
              )
            )
          )
        );
      },
      handler: new StaleWhileRevalidate({
        cacheName: "katalisis-static-assets",
        plugins: [
          new ExpirationPlugin({
            maxEntries: 50,
            maxAgeSeconds: 30 * 24 * 60 * 60,
          }),
        ],
      }),
    },
  ],

  // Fallback para navegações quando offline
  fallbacks: {
    entries: [
      {
        url: "/offline",
        matcher({ request }) {
          return request.mode === "navigate";
        },
      },
    ],
  },
});

// Listener para ativação imediata via mensagem disparada pelo banner de atualização
self.addEventListener("message", (event: any) => {
  if (event.data && event.data.type === "SKIP_WAITING") {
    self.skipWaiting();
  }
});

serwist.addEventListeners();
