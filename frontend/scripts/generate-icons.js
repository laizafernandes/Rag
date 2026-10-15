import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";
import sharp from "sharp";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const publicDir = path.resolve(__dirname, "../public");
const previewsDir = path.resolve(publicDir, "icon-previews");

if (!fs.existsSync(publicDir)) fs.mkdirSync(publicDir, { recursive: true });
if (!fs.existsSync(previewsDir)) fs.mkdirSync(previewsDir, { recursive: true });

// Símbolo vetorial oficial Katalisis
const getSvg = (size, symbolScale, symbolColor = "#B5343C", bgColor = "#0E2230") => {
  const symbolHeight = size * symbolScale;
  const symbolWidth = symbolHeight * (75 / 130);
  const offsetX = (size - symbolWidth) / 2;
  const offsetY = (size - symbolHeight) / 2;

  const bgRect = bgColor ? `<rect width="100%" height="100%" fill="${bgColor}" />` : "";

  return `
    <svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" xmlns="http://www.w3.org/2000/svg">
      ${bgRect}
      <g transform="translate(${offsetX}, ${offsetY}) scale(${symbolHeight / 130}) translate(-62, -36)">
        <g fill="${symbolColor}">
          <!-- Nódulo vertical superior esquerdo -->
          <rect x="70" y="40" width="28" height="54" rx="14" />
          <!-- Nódulo vertical inferior esquerdo -->
          <rect x="70" y="100" width="28" height="62" rx="14" />
          <!-- Nódulo vertical inferior direito -->
          <rect x="105" y="100" width="28" height="40" rx="14" />
          <!-- Círculo superior direito -->
          <circle cx="119" cy="80" r="14" />
          <!-- Conector orgânico em curva -->
          <path d="M105 79.8 C104.79 94.29 98.7 100.21 84.2 100 L98 114.2 C98.21 99.71 104.3 93.79 118.8 94 Z" />
        </g>
      </g>
    </svg>
  `;
};

async function generate() {
  console.log("🎨 Gerando ícones padrão e variações de contraste...");

  // 1. Ícones Oficiais de Produção (Vermelho #B5343C sobre Navy #0E2230)
  const officialIcons = [
    { name: "icon-192x192.png", size: 192, scale: 0.65, symbol: "#B5343C", bg: "#0E2230", target: publicDir },
    { name: "icon-512x512.png", size: 512, scale: 0.65, symbol: "#B5343C", bg: "#0E2230", target: publicDir },
    { name: "icon-192x192-maskable.png", size: 192, scale: 0.52, symbol: "#B5343C", bg: "#0E2230", target: publicDir },
    { name: "icon-512x512-maskable.png", size: 512, scale: 0.52, symbol: "#B5343C", bg: "#0E2230", target: publicDir },
    { name: "apple-touch-icon.png", size: 180, scale: 0.62, symbol: "#B5343C", bg: "#0E2230", target: publicDir },
    { name: "favicon-32x32.png", size: 32, scale: 0.70, symbol: "#B5343C", bg: "#0E2230", target: publicDir },
    { name: "favicon.png", size: 32, scale: 0.70, symbol: "#B5343C", bg: "#0E2230", target: publicDir },
  ];

  // 2. Variações Alternativas para Avaliação do Usuário
  const comparisonIcons = [
    // Variação A: Símbolo Branco #FFFFFF sobre Navy #0E2230 (máximo contraste)
    { name: "icon-512x512-white-on-navy.png", size: 512, scale: 0.65, symbol: "#FFFFFF", bg: "#0E2230", target: previewsDir },
    { name: "favicon-32x32-white-on-navy.png", size: 32, scale: 0.70, symbol: "#FFFFFF", bg: "#0E2230", target: previewsDir },

    // Variação B: Símbolo Vermelho #B5343C sobre Off-White #FAF9F7 (fundo claro da plataforma)
    { name: "icon-512x512-red-on-offwhite.png", size: 512, scale: 0.65, symbol: "#B5343C", bg: "#FAF9F7", target: previewsDir },
    { name: "favicon-32x32-red-on-offwhite.png", size: 32, scale: 0.70, symbol: "#B5343C", bg: "#FAF9F7", target: previewsDir },

    // Favicons Transparentes (para navegador)
    { name: "favicon-32x32-transparent-red.png", size: 32, scale: 0.75, symbol: "#B5343C", bg: null, target: previewsDir },
    { name: "favicon-32x32-transparent-navy.png", size: 32, scale: 0.75, symbol: "#0E2230", bg: null, target: previewsDir },
  ];

  for (const icon of [...officialIcons, ...comparisonIcons]) {
    const svg = getSvg(icon.size, icon.scale, icon.symbol, icon.bg);
    const dest = path.join(icon.target, icon.name);
    await sharp(Buffer.from(svg))
      .png({ compressionLevel: 9 })
      .toFile(dest);
    console.log(`✓ Gerado: ${path.relative(publicDir, dest)} (${icon.size}x${icon.size})`);
  }

  // Copiar favicon.ico oficial
  fs.copyFileSync(path.join(publicDir, "favicon-32x32.png"), path.join(publicDir, "favicon.ico"));
  console.log(`✓ Gerado: favicon.ico`);
  console.log("✨ Todos os ícones padrão e variações foram gerados com sucesso!");
}

generate().catch((err) => {
  console.error("Erro ao gerar ícones:", err);
  process.exit(1);
});
