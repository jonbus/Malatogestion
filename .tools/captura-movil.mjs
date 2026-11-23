/* Captura una pantalla con medidas de móvil de verdad (CDP), no con
   --window-size, que en headless no baja de ~500 px y recorta.
   node .tmp-shot-cdp.mjs <url> <salida.png> [ancho] [alto] */
import { spawn } from 'node:child_process';
import { setTimeout as espera } from 'node:timers/promises';
import fs from 'node:fs';

const [url, salida, anchoArg, altoArg] = process.argv.slice(2);
const ANCHO = Number(anchoArg || 390), ALTO = Number(altoArg || 844);
const PUERTO = 9334;
const CHROME = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const PERFIL = process.env.TEMP + '\\dsh-shot-' + Date.now();

const chrome = spawn(CHROME, [
  '--headless=new', '--disable-gpu', '--no-sandbox', '--no-first-run',
  `--remote-debugging-port=${PUERTO}`, `--user-data-dir=${PERFIL}`, 'about:blank'
], { stdio: 'ignore' });

try {
  let lista = null;
  for (let i = 0; i < 40; i++) {
    try { lista = await (await fetch(`http://127.0.0.1:${PUERTO}/json/list`)).json(); } catch (e) { /* */ }
    if (lista && lista.some(t => t.type === 'page')) break;
    await espera(250);
  }
  const destino = lista.find(t => t.type === 'page');
  const ws = new WebSocket(destino.webSocketDebuggerUrl);
  await new Promise((ok, mal) => { ws.onopen = ok; ws.onerror = () => mal(new Error('ws')); });

  let id = 0; const pend = new Map();
  ws.onmessage = e => {
    const m = JSON.parse(e.data);
    if (m.id && pend.has(m.id)) { const p = pend.get(m.id); pend.delete(m.id); m.error ? p.mal(new Error(JSON.stringify(m.error))) : p.ok(m.result); }
  };
  const enviar = (method, params) => new Promise((ok, mal) => {
    const n = ++id; pend.set(n, { ok, mal }); ws.send(JSON.stringify({ id: n, method, params: params || {} }));
  });

  await enviar('Page.enable');
  await enviar('Emulation.setDeviceMetricsOverride', {
    width: ANCHO, height: ALTO, deviceScaleFactor: 2, mobile: true
  });
  await enviar('Page.navigate', { url });
  await espera(3500);
  const r = await enviar('Page.captureScreenshot', { format: 'png', captureBeyondViewport: false });
  fs.writeFileSync(salida, Buffer.from(r.data, 'base64'));
  console.log('  ok  ' + salida);
} finally {
  chrome.kill();
  try { fs.rmSync(PERFIL, { recursive: true, force: true }); } catch (e) { /* */ }
}
