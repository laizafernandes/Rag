import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";
import sharp from "sharp";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const publicDir = path.resolve(__dirname, "../public");
const splashDir = path.resolve(publicDir, "splash");

if (!fs.existsSync(publicDir)) fs.mkdirSync(publicDir, { recursive: true });
if (!fs.existsSync(splashDir)) fs.mkdirSync(splashDir, { recursive: true });

// =========================================================================
// CONFIGURAÇÃO CENTRALIZADA (PARAMETRIZAÇÃO DE CORES & MARCA)
// =========================================================================
export const THEME_CONFIG = {
  // Cores do Design System Katalisis
  colors: {
    brandNavy: "#0E2230",       // Primária institucional
    brandRed: "#B5343C",        // Cor de destaque / símbolo
    white: "#FFFFFF",           // Alto contraste
    backgroundOffWhite: "#FAF9F7",
  },
  // Decisão de Ícones do Usuário:
  // - App icons (192, 512, maskable, apple-touch): Símbolo branco sobre navy
  // - Favicon: Símbolo vermelho sobre fundo transparente
  appIcon: {
    symbolColor: "#FFFFFF",
    bgColor: "#0E2230",
  },
  favicon: {
    symbolColor: "#B5343C",
    bgColor: null, // Transparente
  },
  splash: {
    symbolColor: "#FFFFFF",
    bgColor: "#0E2230",
  },
};

// Símbolo vetorial oficial Katalisis com viewBox exato
const getSvg = (
  sizeOrDimensions,
  symbolScale = 0.65,
  symbolColor = THEME_CONFIG.appIcon.symbolColor,
  bgColor = THEME_CONFIG.appIcon.bgColor
) => {
  const width = typeof sizeOrDimensions === "number" ? sizeOrDimensions : sizeOrDimensions.width;
  const height = typeof sizeOrDimensions === "number" ? sizeOrDimensions : sizeOrDimensions.height;

  const minDimension = Math.min(width, height);
  const symbolHeight = minDimension * symbolScale;
  const symbolWidth = symbolHeight * (75 / 130);
  const offsetX = (width - symbolWidth) / 2;
  const offsetY = (height - symbolHeight) / 2;

  const bgRect = bgColor ? `<rect width="100%" height="100%" fill="${bgColor}" />` : "";

  return `
    <svg width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" xmlns="http://www.w3.org/2000/svg">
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

// Criador de arquivo ICO multi-resolução nativo em Node.js (sem deps extras)
function createMultiResolutionIco(pngBuffers) {
  const count = pngBuffers.length;
  const headerLength = 6;
  const dirEntryLength = 16;
  let offset = headerLength + dirEntryLength * count;

  const header = Buffer.alloc(6);
  header.writeUInt16LE(0, 0); // reserved
  header.writeUInt16LE(1, 2); // type 1 = ICO
  header.writeUInt16LE(count, 4); // count

  const dirEntries = [];
  for (const { width, height, buffer } of pngBuffers) {
    const entry = Buffer.alloc(16);
    entry.writeUInt8(width === 256 ? 0 : width, 0);
    entry.writeUInt8(height === 256 ? 0 : height, 1);
    entry.writeUInt8(0, 2); // color palette count
    entry.writeUInt8(0, 3); // reserved
    entry.writeUInt16LE(1, 4); // color planes
    entry.writeUInt16LE(32, 6); // bits per pixel
    entry.writeUInt32LE(buffer.length, 8); // image size in bytes
    entry.writeUInt32LE(offset, 12); // image offset
    dirEntries.push(entry);
    offset += buffer.length;
  }

  return Buffer.concat([header, ...dirEntries, ...pngBuffers.map((p) => p.buffer)]);
}

async function generate() {
  console.log("🎨 Gerando ícones Katalisis e Splash Screens iOS...");

  // 1. Ícones do App (Variação A: Símbolo Branco #FFFFFF sobre Navy #0E2230)
  const appIcons = [
    { name: "icon-192x192.png", size: 192, scale: 0.65, symbol: THEME_CONFIG.appIcon.symbolColor, bg: THEME_CONFIG.appIcon.bgColor },
    { name: "icon-512x512.png", size: 512, scale: 0.65, symbol: THEME_CONFIG.appIcon.symbolColor, bg: THEME_CONFIG.appIcon.bgColor },
    { name: "icon-192x192-maskable.png", size: 192, scale: 0.52, symbol: THEME_CONFIG.appIcon.symbolColor, bg: THEME_CONFIG.appIcon.bgColor },
    { name: "icon-512x512-maskable.png", size: 512, scale: 0.52, symbol: THEME_CONFIG.appIcon.symbolColor, bg: THEME_CONFIG.appIcon.bgColor },
    { name: "apple-touch-icon.png", size: 180, scale: 0.62, symbol: THEME_CONFIG.appIcon.symbolColor, bg: THEME_CONFIG.appIcon.bgColor },
  ];

  for (const icon of appIcons) {
    const svg = getSvg(icon.size, icon.scale, icon.symbol, icon.bg);
    const dest = path.join(publicDir, icon.name);
    await sharp(Buffer.from(svg)).png({ compressionLevel: 9 }).toFile(dest);
    console.log(`✓ Gerado app icon: ${icon.name} (${icon.size}x${icon.size})`);
  }

  // 2. Favicons (Transparente com Símbolo Vermelho #B5343C)
  const favPngSvg = getSvg(32, 0.75, THEME_CONFIG.favicon.symbolColor, null);
  await sharp(Buffer.from(favPngSvg))
    .png({ compressionLevel: 9 })
    .toFile(path.join(publicDir, "favicon-32x32.png"));
  await sharp(Buffer.from(favPngSvg))
    .png({ compressionLevel: 9 })
    .toFile(path.join(publicDir, "favicon.png"));
  console.log(`✓ Gerado: favicon-32x32.png e favicon.png (transparente + vermelho)`);

  // 3. icon.svg para navegadores modernos
  const standaloneSvg = `
    <svg viewBox="62 36 75 130" xmlns="http://www.w3.org/2000/svg">
      <g fill="${THEME_CONFIG.favicon.symbolColor}">
        <rect x="70" y="40" width="28" height="54" rx="14" />
        <rect x="70" y="100" width="28" height="62" rx="14" />
        <rect x="105" y="100" width="28" height="40" rx="14" />
        <circle cx="119" cy="80" r="14" />
        <path d="M105 79.8 C104.79 94.29 98.7 100.21 84.2 100 L98 114.2 C98.21 99.71 104.3 93.79 118.8 94 Z" />
      </g>
    </svg>
  `;
  fs.writeFileSync(path.join(publicDir, "icon.svg"), standaloneSvg.trim());
  console.log(`✓ Gerado: icon.svg (vetorial nativo para navegadores modernos)`);

  // 4. Favicon.ico multi-resolução (16x16, 32x32, 48x48)
  const icoSizes = [16, 32, 48];
  const icoPngBuffers = [];
  for (const s of icoSizes) {
    const sSvg = getSvg(s, 0.75, THEME_CONFIG.favicon.symbolColor, null);
    const buf = await sharp(Buffer.from(sSvg)).png().toBuffer();
    icoPngBuffers.push({ width: s, height: s, buffer: buf });
  }
  const multiIco = createMultiResolutionIco(icoPngBuffers);
  fs.writeFileSync(path.join(publicDir, "favicon.ico"), multiIco);
  console.log(`✓ Gerado: favicon.ico (multi-resolução 16x16, 32x32, 48x48)`);

  // 5. iOS Splash Screens (Retrato e Paisagem para iPhones e iPads atuais)
  const splashDevices = [
    // iPhone 16 Pro Max / 15 Pro Max / 14 Pro Max
    { width: 1290, height: 2796, name: "apple-splash-1290-2796.png" },
    { width: 2796, height: 1290, name: "apple-splash-2796-1290.png" },
    // iPhone 16 Pro / 15 Pro / 14 Pro
    { width: 1179, height: 2556, name: "apple-splash-1179-2556.png" },
    { width: 2556, height: 1179, name: "apple-splash-2556-1179.png" },
    // iPhone 16 / 15 / 14 / 13
    { width: 1170, height: 2532, name: "apple-splash-1170-2532.png" },
    { width: 2532, height: 1170, name: "apple-splash-2532-1170.png" },
    // iPhone 14 Plus / 13 Pro Max
    { width: 1284, height: 2778, name: "apple-splash-1284-2778.png" },
    { width: 2778, height: 1284, name: "apple-splash-2778-1284.png" },
    // iPhone SE 3rd / 8
    { width: 750, height: 1334, name: "apple-splash-750-1334.png" },
    { width: 1334, height: 750, name: "apple-splash-1334-750.png" },
    // iPad Pro 12.9"
    { width: 2048, height: 2732, name: "apple-splash-2048-2732.png" },
    { width: 2732, height: 2048, name: "apple-splash-2732-2048.png" },
    // iPad Pro 11" / Air
    { width: 1668, height: 2388, name: "apple-splash-1668-2388.png" },
    { width: 2388, height: 1668, name: "apple-splash-2388-1668.png" },
  ];

  for (const dev of splashDevices) {
    const isPortrait = dev.height > dev.width;
    // Escala discreta e elegante de splash screen: ~22% do lado menor
    const scale = isPortrait ? 0.22 : 0.32;
    const splashSvg = getSvg(
      { width: dev.width, height: dev.height },
      scale,
      THEME_CONFIG.splash.symbolColor,
      THEME_CONFIG.splash.bgColor
    );
    await sharp(Buffer.from(splashSvg))
      .png({ compressionLevel: 8 })
      .toFile(path.join(splashDir, dev.name));
    console.log(`✓ Gerado iOS splash: ${dev.name} (${dev.width}x${dev.height})`);
  }

  console.log("✨ Todos os ícones oficiais e splash screens iOS foram gerados com sucesso!");
}

generate().catch((err) => {
  console.error("Erro ao gerar ícones:", err);
  process.exit(1);
});
