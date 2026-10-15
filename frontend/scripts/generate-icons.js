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

  // 5. iOS Splash Screens (Retrato e Paisagem para todos os iPhones e iPads)
  const splashDevices = [
    // 1. iPhone 16 Pro Max / 17 Pro Max
    { width: 1320, height: 2868, name: "apple-splash-1320-2868.png" },
    { width: 2868, height: 1320, name: "apple-splash-2868-1320.png" },
    // 2. iPhone 16 Pro / 17 / 17 Pro
    { width: 1206, height: 2622, name: "apple-splash-1206-2622.png" },
    { width: 2622, height: 1206, name: "apple-splash-2622-1206.png" },
    // 3. iPhone Air (6.5")
    { width: 1260, height: 2736, name: "apple-splash-1260-2736.png" },
    { width: 2736, height: 1260, name: "apple-splash-2736-1260.png" },
    // 4. iPhone 16 Plus / 15 Pro Max / 15 Plus / 14 Pro Max
    { width: 1290, height: 2796, name: "apple-splash-1290-2796.png" },
    { width: 2796, height: 1290, name: "apple-splash-2796-1290.png" },
    // 5. iPhone 16 / 15 Pro / 15 / 14 Pro
    { width: 1179, height: 2556, name: "apple-splash-1179-2556.png" },
    { width: 2556, height: 1179, name: "apple-splash-2556-1179.png" },
    // 6. iPhone 14 Plus / 13 Pro Max / 12 Pro Max
    { width: 1284, height: 2778, name: "apple-splash-1284-2778.png" },
    { width: 2778, height: 1284, name: "apple-splash-2778-1284.png" },
    // 7. iPhone 16e / 14 / 13 Pro / 13 / 12 Pro / 12
    { width: 1170, height: 2532, name: "apple-splash-1170-2532.png" },
    { width: 2532, height: 1170, name: "apple-splash-2532-1170.png" },
    // 8. iPhone 13 mini / 12 mini / 11 Pro / XS / X
    { width: 1125, height: 2436, name: "apple-splash-1125-2436.png" },
    { width: 2436, height: 1125, name: "apple-splash-2436-1125.png" },
    // 9. iPhone 11 Pro Max / XS Max
    { width: 1242, height: 2688, name: "apple-splash-1242-2688.png" },
    { width: 2688, height: 1242, name: "apple-splash-2688-1242.png" },
    // 10. iPhone 11 / XR
    { width: 828, height: 1792, name: "apple-splash-828-1792.png" },
    { width: 1792, height: 828, name: "apple-splash-1792-828.png" },
    // 11. iPhone 8 Plus / 7 Plus / 6s Plus / 6 Plus
    { width: 1242, height: 2208, name: "apple-splash-1242-2208.png" },
    { width: 2208, height: 1242, name: "apple-splash-2208-1242.png" },
    // 12. iPhone SE (2ª e 3ª ger) / 8 / 7 / 6s / 6
    { width: 750, height: 1334, name: "apple-splash-750-1334.png" },
    { width: 1334, height: 750, name: "apple-splash-1334-750.png" },
    // 13. iPad Pro 13" (M4/M5) - Tandem OLED
    { width: 2064, height: 2752, name: "apple-splash-2064-2752.png" },
    { width: 2752, height: 2064, name: "apple-splash-2752-2064.png" },
    // 14. iPad Pro 11" (M4/M5) - Tandem OLED (834x1210 @2x)
    { width: 1668, height: 2420, name: "apple-splash-1668-2420.png" },
    { width: 2420, height: 1668, name: "apple-splash-2420-1668.png" },
    // 15. iPad Pro 12.9" (1ª a 6ª ger) / iPad Air 13" (M2/M3)
    { width: 2048, height: 2732, name: "apple-splash-2048-2732.png" },
    { width: 2732, height: 2048, name: "apple-splash-2732-2048.png" },
    // 16. iPad Pro 11" (1ª a 4ª ger)
    { width: 1668, height: 2388, name: "apple-splash-1668-2388.png" },
    { width: 2388, height: 1668, name: "apple-splash-2388-1668.png" },
    // 17. iPad 10ª geração / iPad Air 11" (M2/M3) / iPad Air (5ª e 4ª ger)
    { width: 1640, height: 2360, name: "apple-splash-1640-2360.png" },
    { width: 2360, height: 1640, name: "apple-splash-2360-1640.png" },
    // 18. iPad 9ª, 8ª e 7ª geração (10.2")
    { width: 1620, height: 2160, name: "apple-splash-1620-2160.png" },
    { width: 2160, height: 1620, name: "apple-splash-2160-1620.png" },
    // 19. iPad mini 7ª ger (A17 Pro) / 6ª geração
    { width: 1488, height: 2266, name: "apple-splash-1488-2266.png" },
    { width: 2266, height: 1488, name: "apple-splash-2266-1488.png" },
    // 20. iPad Pro 10.5" / iPad Air 3ª ger
    { width: 1668, height: 2224, name: "apple-splash-1668-2224.png" },
    { width: 2224, height: 1668, name: "apple-splash-2224-1668.png" },
    // 21. iPad 6ª/5ª ger / Air 2/1 / mini 5/4/3/2 / Pro 9.7"
    { width: 1536, height: 2048, name: "apple-splash-1536-2048.png" },
    { width: 2048, height: 1536, name: "apple-splash-2048-1536.png" },
  ];

  // Limpar splashes antigos para não deixar resíduos órfãos
  const existingFiles = fs.readdirSync(splashDir);
  for (const f of existingFiles) {
    if (f.startsWith("apple-splash-")) {
      fs.unlinkSync(path.join(splashDir, f));
    }
  }

  for (const dev of splashDevices) {
    const isPortrait = dev.height > dev.width;
    // Escala discreta e elegante de splash screen: ~22% no retrato, ~32% no landscape
    const scale = isPortrait ? 0.22 : 0.32;
    const splashSvg = getSvg(
      { width: dev.width, height: dev.height },
      scale,
      THEME_CONFIG.splash.symbolColor,
      THEME_CONFIG.splash.bgColor
    );
    // Compressão ultra-otimizada com palette indexada de 64 cores (redução de ~85% sem perda perceptível)
    await sharp(Buffer.from(splashSvg))
      .png({ palette: true, compressionLevel: 9, colours: 64 })
      .toFile(path.join(splashDir, dev.name));
    const sizeKb = (fs.statSync(path.join(splashDir, dev.name)).size / 1024).toFixed(1);
    console.log(`✓ Gerado iOS splash: ${dev.name} (${dev.width}x${dev.height}, ${sizeKb} KB)`);
  }

  console.log("✨ Todos os ícones oficiais e splash screens iOS foram gerados com sucesso!");
}

generate().catch((err) => {
  console.error("Erro ao gerar ícones:", err);
  process.exit(1);
});
