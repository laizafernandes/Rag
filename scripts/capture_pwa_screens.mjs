import { spawn } from 'child_process';
import { writeFileSync, mkdirSync } from 'fs';

mkdirSync('docs', { recursive: true });

async function waitForDevTools(port) {
  for (let i = 0; i < 30; i++) {
    try {
      const res = await fetch(`http://127.0.0.1:${port}/json/version`);
      const text = await res.text();
      const data = JSON.parse(text);
      if (data && data.webSocketDebuggerUrl) {
        return data;
      }
    } catch {}
    await new Promise(r => setTimeout(r, 500));
  }
  throw new Error(`DevTools port ${port} did not become ready`);
}

async function runScenario({ name, ua, viewport, isMobile, hasTouch, clickInstall, outputPath, port }) {
  console.log(`Starting scenario: ${name}...`);
  const profileDir = `/tmp/chrome_prof_${port}_${Date.now()}`;
  const chromeProc = spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', [
    '--headless=new',
    `--remote-debugging-port=${port}`,
    '--remote-allow-origins=*',
    `--user-data-dir=${profileDir}`,
    '--no-sandbox',
    '--disable-gpu',
    'about:blank'
  ]);

  try {
    await waitForDevTools(port);

    const newTabRes = await fetch(`http://127.0.0.1:${port}/json/new?http://localhost:3000`, { method: 'PUT' });
    const tab = await newTabRes.json();
    const ws = new WebSocket(tab.webSocketDebuggerUrl);

    await new Promise((resolve, reject) => {
      ws.onopen = resolve;
      ws.onerror = reject;
    });

    let id = 1;
    function send(method, params = {}) {
      return new Promise((resolve, reject) => {
        const msgId = id++;
        const handler = (evt) => {
          const res = JSON.parse(evt.data);
          if (res.id === msgId) {
            ws.removeEventListener('message', handler);
            if (res.error) reject(new Error(JSON.stringify(res.error)));
            else resolve(res.result);
          }
        };
        ws.addEventListener('message', handler);
        ws.send(JSON.stringify({ id: msgId, method, params }));
      });
    }

    await send('Page.enable');
    await send('Network.enable');

    if (ua) {
      await send('Network.setUserAgentOverride', {
        userAgent: ua,
        platform: isMobile ? 'iPhone' : 'MacIntel'
      });
      await send('Emulation.setUserAgentOverride', {
        userAgent: ua,
        platform: isMobile ? 'iPhone' : 'MacIntel'
      });
    }

    if (viewport) {
      await send('Emulation.setDeviceMetricsOverride', {
        width: viewport.width,
        height: viewport.height,
        deviceScaleFactor: 2,
        mobile: !!isMobile,
        touch: !!hasTouch
      });
      if (hasTouch) {
        await send('Emulation.setTouchEmulationEnabled', { enabled: true, maxTouchPoints: 5 });
      }
    }

    // Navigate to local app
    await send('Page.navigate', { url: 'http://localhost:3000' });
    await new Promise(r => setTimeout(r, 3500));

    const evalTarget = await send('Runtime.evaluate', {
      expression: `JSON.stringify({ ua: navigator.userAgent, maxTouch: navigator.maxTouchPoints })`
    });
    console.log(`[${name}] Browser state:`, evalTarget.result.value);

    if (clickInstall) {
      console.log(`Triggering install modal for ${name}...`);
      await send('Runtime.evaluate', {
        expression: `window.dispatchEvent(new CustomEvent('katalisis:request-install'));`
      });
      await new Promise(r => setTimeout(r, 1500));
    }

    const { data } = await send('Page.captureScreenshot', { format: 'png' });
    writeFileSync(outputPath, Buffer.from(data, 'base64'));
    console.log(`✓ Saved screenshot to ${outputPath}`);

    ws.close();
  } finally {
    chromeProc.kill('SIGKILL');
    await new Promise(r => setTimeout(r, 1000));
  }
}

async function main() {
  // 1. Chrome Desktop
  await runScenario({
    name: 'Chrome Desktop',
    viewport: { width: 1280, height: 800 },
    isMobile: false,
    hasTouch: false,
    clickInstall: false,
    outputPath: 'docs/pwa_chrome_desktop.png',
    port: 9341
  });

  // 2. Safari macOS (Modal de Linha Única: Arquivo -> Adicionar ao Dock)
  await runScenario({
    name: 'Safari macOS',
    ua: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15',
    viewport: { width: 1280, height: 800 },
    isMobile: false,
    hasTouch: false,
    clickInstall: true,
    outputPath: 'docs/pwa_safari_macos.png',
    port: 9342
  });

  // 3. Safari iOS (Modal de Linha Única: Compartilhar -> Adicionar à Tela de Início)
  await runScenario({
    name: 'Safari iOS',
    ua: 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1',
    viewport: { width: 390, height: 844 },
    isMobile: true,
    hasTouch: true,
    clickInstall: true,
    outputPath: 'docs/pwa_safari_ios.png',
    port: 9343
  });

  console.log('All 3 PWA screenshots generated successfully.');
}

main().catch(err => {
  console.error(err);
  process.exit(1);
});
