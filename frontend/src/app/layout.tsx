import type { Metadata, Viewport } from "next";
import { Montserrat } from "next/font/google";
import "./globals.css";
import AppShell from "@/components/AppShell";
import PwaManager from "@/components/pwa/PwaManager";

// Fonte Montserrat self-hosted através do Next.js (100% offline, zero requisição ao Google Fonts)
const montserrat = Montserrat({
  subsets: ["latin"],
  weight: ["300", "400", "500", "600", "700", "900"],
  variable: "--font-montserrat",
  display: "swap",
});

export const viewport: Viewport = {
  themeColor: "#0E2230",
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
};

export const metadata: Metadata = {
  title: "Katalisis | Consultoria Estratégica, Método Outside-in",
  description:
    "Plataforma corporativa de inteligência estratégica, acervo de mais de 1.000 projetos e teste de hipóteses da Katalisis.",
  manifest: "/manifest.webmanifest",
  icons: {
    icon: [
      { url: "/favicon-32x32.png", sizes: "32x32", type: "image/png" },
      { url: "/icon-192x192.png", sizes: "192x192", type: "image/png" },
    ],
    apple: [
      { url: "/apple-touch-icon.png", sizes: "180x180", type: "image/png" },
    ],
  },
  appleWebApp: {
    capable: true,
    title: "Katalisis",
    statusBarStyle: "default",
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="pt-BR" className={montserrat.variable}>
      <body className={`min-h-screen bg-background text-text-primary antialiased font-sans ${montserrat.className}`}>
        <PwaManager />
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
