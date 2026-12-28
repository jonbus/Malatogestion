/* Prueba de las TARIFAS DEL PAN DE ZUAZA (D-425).

   · Valida el fichero único docs/precios/tarifas-pan-zuaza.json: los 8 panes,
     sus precios de COMPRA y de VENTA de 2026 y de 2027, y la regla del tramo
     vigente (2026-12-31 -> 2026 · 2027-01-01 -> 2027).
   · Abre la app de Gestión en Chrome sin ventana (BASE, por defecto el
     servidor local 8099) y comprueba que PANES_ZUAZA, la pantalla de Zuaza,
     el cotejo de facturas y el catálogo de PVP eligen el tramo por fecha.
   · Prueba docs/precios/aplicar-asador.py sobre una COPIA de la base del
     asador. Con --db <ruta> se usa esa copia (siempre se trabaja sobre una
     copia temporal); sin --db se crea una base de prueba con los 8 panes.
     Se comprueba: 2026-12-31 no cambia nada; 2027-01-01 cambia los 8;
     la copia de seguridad guarda los precios de antes; y es idempotente.

   Uso:
     node .tools/probar-tarifas.mjs
     BASE=http://127.0.0.1:8099/ node .tools/probar-tarifas.mjs
     node .tools/probar-tarifas.mjs --db "C:\ruta\app.db"

   Necesita Chrome (variable CHROME si no está en la ruta de siempre), Python
   y el servidor local/de la Pi levantado. No escribe en la base original.
*/

import { spawn, spawnSync } from 'node:child_process';
import { setTimeout as espera } from 'node:timers/promises';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const AQUI = path.dirname(fileURLToPath(import.meta.url));
const RAIZ = path.resolve(AQUI, '..');
const TARIFAS = path.join(RAIZ, 'docs', 'precios', 'tarifas-pan-zuaza.json');
const TARIFAS_TAHONA = path.join(RAIZ, 'docs', 'precios', 'tarifas-pan-tahona.json');
const TARIFAS_PANMALATO = path.join(RAIZ, 'docs', 'precios', 'tarifas-pan-panmalato.json');
const TARIFAS_TODAS = [TARIFAS, TARIFAS_TAHONA, TARIFAS_PANMALATO];
const ASADOR = path.join(RAIZ, 'docs', 'precios', 'aplicar-asador.py');
const GENERADOR = path.join(RAIZ, '.tools', 'generar-nube.py');
const PAGINA = path.join(RAIZ, 'docs', 'nube', 'public', 'index.html');
const PYTHON = process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
const BASE = (process.env.BASE || 'http://127.0.0.1:8099/').replace(/\/?$/, '/');
const CHROME = process.env.CHROME || 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const PUERTO = Number(process.env.PUERTO_TARIFAS || 9334);
const PERFIL = path.join(os.tmpdir(), 'malato-tarifas-cdp-' + process.pid + '-' + Date.now());

/* Los precios que confirmó la dueña. */
const PANES = {
  casero:       { nombre: 'Casero',        compra2026: 2.80, venta2026: 3.65, compra2027: 3.06, venta2027: 3.85, coma2026: '2,80', coma2027: '3,06' },
  pasas_nueces: { nombre: 'Pasas/Nueces',  compra2026: 3.41, venta2026: 4.65, compra2027: 3.62, venta2027: 4.85, coma2026: '3,41', coma2027: '3,62' },
  integral:     { nombre: 'Integral',      compra2026: 2.40, venta2026: 3.15, compra2027: 2.68, venta2027: 3.45, coma2026: '2,40', coma2027: '2,68' },
  txoripan:     { nombre: 'Txoripan',      compra2026: 1.25, venta2026: 1.85, compra2027: 1.50, venta2027: 1.95, coma2026: '1,25', coma2027: '1,50' },
  molde:        { nombre: 'Molde',         compra2026: 2.80, venta2026: 3.65, compra2027: 3.06, venta2027: 3.85, coma2026: '2,80', coma2027: '3,06' },
  barra_casera: { nombre: 'Barra Casera',  compra2026: 1.56, venta2026: 2.15, compra2027: 1.63, venta2027: 2.25, coma2026: '1,56', coma2027: '1,63' },
  cereales:     { nombre: 'Cereales',      compra2026: 2.80, venta2026: 3.85, compra2027: 3.09, venta2027: 3.99, coma2026: '2,80', coma2027: '3,09' },
  maiz:         { nombre: 'Maíz',          compra2026: 2.80, venta2026: 3.85, compra2027: 3.09, venta2027: 3.99, coma2026: '2,80', coma2027: '3,09' }
};
/* El orden de la pantalla de Zuaza (el de siempre). */
const ORDEN = ['casero', 'pasas_nueces', 'integral', 'txoripan', 'molde', 'barra_casera', 'cereales', 'maiz'];
/* Las claves de venta en el asador son las del catálogo; el Txoripan lleva sufijo. */
const CLAVE_ASADOR = { casero: 'casero', barra_casera: 'barra_casera', molde: 'molde', integral: 'integral',
  cereales: 'cereales', maiz: 'maiz', pasas_nueces: 'pasas_nueces', txoripan: 'txoripan_zuaza' };

/* D-428 · Tahona y PanMalato: los precios actuales del asador (2026) y los de
   compra de Tahona que ya tenía Gestión (PRECIOS_TAHONA, sin IVA, D-369). */
const TAHONA = {
  txapata:  { nombre: 'Txapata',       compra: 1.12, venta: 1.85 },
  txapatita: { nombre: 'Txapatita',     compra: 0.74, venta: 1.10 },
  barra:     { nombre: 'Barra de Pan',  compra: 0.98, venta: 1.50 },
  cuarto:    { nombre: 'Cuarto de Pan', compra: 0.74, venta: 1.20 },
  txoripan:  { nombre: 'Txoripan Tahona', compra: 0.98, venta: 1.80, alias: ['txoripan_tahona'] }
};
const PANMALATO = {
  mediterranea:       1.50,
  premiere:           1.45,
  baguette:           1.25,
  txapata_lena:       1.60,
  trainera_cereales:  1.95,
  trainera_maiz:      1.95,
  hogaza_sartaceno:   2.95,
  panmalato_4_puntas: 1.85
};
const NOMBRE_PANMALATO = {
  mediterranea: 'Mediterránea', premiere: 'Premiere', baguette: 'Baguette',
  txapata_lena: 'Txapata Leña', trainera_cereales: 'Trainera Cereales',
  trainera_maiz: 'Trainera Maíz', hogaza_sartaceno: 'Hogaza Trigo Sartaceno',
  panmalato_4_puntas: '4 Puntas'
};

let hechas = 0;
const fallos = [];
function check(cond, msg) {
  hechas++;
  if (!cond) fallos.push(msg);
}
const num = (x) => Number(x);
const igual = (a, b) => Math.abs(num(a) - num(b)) < 0.001;
/* ───────────────────────── 1 · el fichero de tarifas ───────────────────────── */
let tarifas = null;
try {
  tarifas = JSON.parse(fs.readFileSync(TARIFAS, 'utf8'));
  check(tarifas && typeof tarifas === 'object', 'el fichero de tarifas no es un objeto');
  const panes = (tarifas && tarifas.panes) || {};
  check(JSON.stringify(Object.keys(panes).sort()) === JSON.stringify(Object.keys(PANES).sort()),
    'el fichero de tarifas no tiene exactamente los 8 panes: ' + Object.keys(panes).join(', '));
  for (const k of Object.keys(PANES)) {
    const p = panes[k] || {};
    const e = PANES[k];
    check(p.nombre === e.nombre, 'nombre de ' + k + ': ' + p.nombre + ' (esperaba ' + e.nombre + ')');
    for (const cual of ['compra', 'venta']) {
      const tramos = p[cual] || [];
      check(tramos.length === 2, k + ' · ' + cual + ': se esperaban 2 tramos y hay ' + tramos.length);
      const t26 = tramos.find((t) => t.desde === '2026-01-01');
      const t27 = tramos.find((t) => t.desde === '2027-01-01');
      check(!!t26, k + ' · ' + cual + ': falta el tramo desde 2026-01-01');
      check(!!t27, k + ' · ' + cual + ': falta el tramo desde 2027-01-01');
      if (t26) check(igual(t26.precio, cual === 'compra' ? e.compra2026 : e.venta2026),
        k + ' · ' + cual + ' 2026: ' + t26.precio + ' (esperaba ' + (cual === 'compra' ? e.compra2026 : e.venta2026) + ')');
      if (t27) check(igual(t27.precio, cual === 'compra' ? e.compra2027 : e.venta2027),
        k + ' · ' + cual + ' 2027: ' + t27.precio + ' (esperaba ' + (cual === 'compra' ? e.compra2027 : e.venta2027) + ')');
      if (cual === 'compra') {
        const iva = k === 'txoripan' ? 10 : 4;
        const re = k === 'txoripan' ? 1.4 : 0.5;
        for (const t of [t26, t27].filter(Boolean)) {
          check(igual(t.iva, iva) && igual(t.re, re),
            k + ': IVA/RE ' + t.iva + '/' + t.re + ' (esperaba ' + iva + '/' + re + ')');
        }
      }
    }
  }
  const tx = (panes.txoripan && panes.txoripan.alias) || [];
  check(tx.includes('txoripan_zuaza'), 'el Txoripan no lleva el alias txoripan_zuaza (clave del asador)');
  /* La regla, tal y como se aplica: el tramo con «desde» más reciente <= fecha. */
  const tramo = (tramos, f) => {
    const orden = (tramos || []).slice().sort((a, b) => String(a.desde).localeCompare(String(b.desde)));
    let e = null;
    for (const t of orden) if (String(t.desde) <= f) e = t;
    return e || orden[0] || null;
  };
  for (const k of Object.keys(PANES)) {
    for (const [f, cual, esperado] of [
      ['2026-01-01', 'compra', PANES[k].compra2026], ['2026-01-01', 'venta', PANES[k].venta2026],
      ['2026-12-31', 'compra', PANES[k].compra2026], ['2026-12-31', 'venta', PANES[k].venta2026],
      ['2027-01-01', 'compra', PANES[k].compra2027], ['2027-01-01', 'venta', PANES[k].venta2027],
      ['2027-12-31', 'compra', PANES[k].compra2027], ['2027-12-31', 'venta', PANES[k].venta2027]
    ]) {
      const t = tramo(((panes[k] || {})[cual]) || [], f);
      check(!!t && igual(t.precio, esperado),
        'regla de tarifa: ' + k + ' · ' + cual + ' el ' + f + ' -> ' + (t && t.precio) + ' (esperaba ' + esperado + ')');
    }
  }
  console.log('  ✓ fichero de tarifas: 8 panes, compra y venta, 2026 y 2027, IVA/RE y regla por fecha');
} catch (e) {
  fallos.push('no se pudo leer/validar ' + TARIFAS + ': ' + e.message);
}

/* D-428 · el fichero de Tahona: 5 panes, compra (SIN IVA) y venta, 2026 */
try {
  const t = JSON.parse(fs.readFileSync(TARIFAS_TAHONA, 'utf8'));
  check(t.grupo === 'tahona', 'tahona: el fichero no dice "grupo": "tahona"');
  const panes = t.panes || {};
  check(JSON.stringify(Object.keys(panes).sort()) === JSON.stringify(Object.keys(TAHONA).sort()),
    'tahona: los panes no son los 5 del asador (' + Object.keys(panes).join(', ') + ')');
  for (const k of Object.keys(TAHONA)) {
    const p = panes[k] || {};
    const e = TAHONA[k];
    check(p.nombre === e.nombre, 'tahona · ' + k + ': nombre ' + p.nombre + ' (esperaba ' + e.nombre + ')');
    for (const cual of ['compra', 'venta']) {
      const tramos = p[cual] || [];
      check(tramos.length === 1, 'tahona · ' + k + ' · ' + cual + ': se esperaba 1 tramo (2026) y hay ' + tramos.length);
      const t26 = tramos.find((x) => x.desde === '2026-01-01');
      check(!!t26, 'tahona · ' + k + ' · ' + cual + ': falta el tramo desde 2026-01-01');
      if (t26) check(igual(t26.precio, e[cual]),
        'tahona · ' + k + ' · ' + cual + ': ' + t26.precio + ' (esperaba ' + e[cual] + ')');
      if (t26 && cual === 'compra') {
        check(igual(t26.iva, 4) && igual(t26.re, 0.5),
          'tahona · ' + k + ': IVA/RE ' + t26.iva + '/' + t26.re + ' (esperaba 4/0,5)');
      }
    }
  }
  check(((panes.txoripan || {}).alias || []).includes('txoripan_tahona'),
    'tahona: el Txoripan no lleva el alias txoripan_tahona (clave del asador)');
  console.log('  ✓ fichero de tarifas de Tahona: 5 panes, compra (sin IVA) y venta, 2026');
} catch (e) {
  fallos.push('no se pudo leer/validar ' + TARIFAS_TAHONA + ': ' + e.message);
}

/* D-428 · el fichero de PanMalato: 8 panes del asador, solo venta */
try {
  const t = JSON.parse(fs.readFileSync(TARIFAS_PANMALATO, 'utf8'));
  check(t.grupo === 'panmalato', 'panmalato: el fichero no dice "grupo": "panmalato"');
  const panes = t.panes || {};
  check(JSON.stringify(Object.keys(panes).sort()) === JSON.stringify(Object.keys(PANMALATO).sort()),
    'panmalato: los panes no son los 8 del asador (' + Object.keys(panes).join(', ') + ')');
  for (const k of Object.keys(PANMALATO)) {
    const p = panes[k] || {};
    check(p.nombre === NOMBRE_PANMALATO[k], 'panmalato · ' + k + ': nombre ' + p.nombre + ' (esperaba ' + NOMBRE_PANMALATO[k] + ')');
    check(!('compra' in p) || !p.compra, 'panmalato · ' + k + ': no debería tener precios de compra inventados');
    const tramos = p.venta || [];
    check(tramos.length === 1, 'panmalato · ' + k + ': se esperaba 1 tramo de venta (2026) y hay ' + tramos.length);
    const t26 = tramos.find((x) => x.desde === '2026-01-01');
    check(!!t26, 'panmalato · ' + k + ': falta el tramo desde 2026-01-01');
    if (t26) check(igual(t26.precio, PANMALATO[k]),
      'panmalato · ' + k + ' · venta: ' + t26.precio + ' (esperaba ' + PANMALATO[k] + ')');
  }
  console.log('  ✓ fichero de tarifas de PanMalato: 8 panes, venta 2026 (sin compra inventada)');
} catch (e) {
  fallos.push('no se pudo leer/validar ' + TARIFAS_PANMALATO + ': ' + e.message);
}

/* Estáticos: el generador lee el fichero y la página lleva los tramos. */
try {
  const gen = fs.readFileSync(GENERADOR, 'utf8');
  const html = fs.readFileSync(PAGINA, 'utf8');
  check(gen.includes('docs/precios/tarifas-pan-zuaza.json'),
    'el generador no lee docs/precios/tarifas-pan-zuaza.json');
  check(!gen.includes('const PANES_ZUAZA = ['),
    'el generador todavía tiene PANES_ZUAZA con precios fijos');
  check(html.includes('id="tarifas-pan-zuaza"'), 'la página generada no lleva incrustado el fichero de tarifas');
  check(html.includes('function precioPanZuaza('), 'la página no define precioPanZuaza');
  check(html.includes('let PANES_ZUAZA = construirPanesZuaza()'), 'PANES_ZUAZA no se construye en tiempo de ejecución');
  check(html.includes('actualizarPreciosPanZuaza()'), 'la página no refresca los precios al cambiar el día');
  check(!html.includes('__TARIFAS_ZUAZA__'), 'la página se ha quedado con el marcador __TARIFAS_ZUAZA__ sin sustituir');
  /* D-428 · Tahona y PanMalato: mismos ficheros, incrustados en la página */
  check(gen.includes('docs/precios/tarifas-pan-tahona.json'),
    'el generador no lee docs/precios/tarifas-pan-tahona.json');
  check(gen.includes('docs/precios/tarifas-pan-panmalato.json'),
    'el generador no lee docs/precios/tarifas-pan-panmalato.json');
  check(!gen.includes('const PRECIOS_TAHONA = {'),
    'el generador todavía tiene PRECIOS_TAHONA con precios fijos');
  check(!gen.includes('["txapata", "Txapata", "1,85"]'),
    'el generador todavía tiene los precios de venta de Tahona escritos a mano');
  check(html.includes('id="tarifas-pan-tahona"'), 'la página no lleva incrustado el fichero de tarifas de Tahona');
  check(html.includes('id="tarifas-pan-panmalato"'), 'la página no lleva incrustado el fichero de tarifas de PanMalato');
  check(html.includes('function precioPanTahona('), 'la página no define precioPanTahona');
  check(html.includes('function precioPanPanmalato('), 'la página no define precioPanPanmalato');
  check(html.includes('actualizarPreciosPanTahona()'), 'la página no refresca los precios de Tahona al cambiar el día');
  check(!html.includes('__TARIFAS_TAHONA__'), 'la página se ha quedado con el marcador __TARIFAS_TAHONA__ sin sustituir');
  check(!html.includes('__TARIFAS_PANMALATO__'), 'la página se ha quedado con el marcador __TARIFAS_PANMALATO__ sin sustituir');
} catch (e) {
  fallos.push('no se pudo revisar generador/página: ' + e.message);
}

/* ───────────────────────── 2 · la app de Gestión, en Chrome ───────────────────────── */
let resultadoApp = null;
let chrome = null;
try {
  if (!fs.existsSync(CHROME)) throw new Error('no encuentro Chrome en ' + CHROME + ' (usa la variable CHROME)');
  chrome = spawn(CHROME, [
    '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
    `--remote-debugging-port=${PUERTO}`, `--user-data-dir=${PERFIL}`, 'about:blank'
  ], { stdio: 'ignore', detached: false });

  let lista = null;
  for (let i = 0; i < 60; i++) {
    try {
      const r = await fetch(`http://127.0.0.1:${PUERTO}/json/list`);
      lista = await r.json();
      if (lista.some((t) => t.type === 'page')) break;
    } catch (e) { /* todavía no */ }
    await espera(250);
  }
  if (!lista || !lista.some((t) => t.type === 'page')) throw new Error('Chrome no abrió la depuración');
  const destino = lista.find((t) => t.type === 'page');
  const ws = new WebSocket(destino.webSocketDebuggerUrl);
  await new Promise((ok, mal) => { ws.onopen = ok; ws.onerror = () => mal(new Error('no conecta el WebSocket')); });

  let id = 0;
  const pend = new Map();
  ws.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.id && pend.has(m.id)) {
      const p = pend.get(m.id); pend.delete(m.id);
      m.error ? p.mal(new Error(JSON.stringify(m.error))) : p.ok(m.result);
    }
  };
  const enviar = (method, params) => new Promise((ok, mal) => {
    const n = ++id; pend.set(n, { ok, mal });
    ws.send(JSON.stringify({ id: n, method, params: params || {} }));
  });
  const evaluar = async (expr) => {
    const r = await enviar('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
    return r.result.value;
  };
  const listo = async () => {
    for (let i = 0; i < 60; i++) {
      const s = await evaluar('document.readyState').catch(() => '');
      if (s === 'complete') return true;
      await espera(250);
    }
    return false;
  };

  await enviar('Page.enable');
  await enviar('Runtime.enable');
  await enviar('Page.addScriptToEvaluateOnNewDocument', {
    source: `window.__errores = [];
      addEventListener('error', e => window.__errores.push(String(e.message) + ' @' + e.lineno));
      addEventListener('unhandledrejection', e => window.__errores.push('promesa: ' + ((e.reason && e.reason.message) || e.reason)));`
  });
  await enviar('Page.navigate', { url: BASE });
  await espera(1000);
  await listo();
  await evaluar(`localStorage.setItem('malato-entrado', '1')`);
  await enviar('Page.reload', {});
  await espera(1000);
  await listo();

  resultadoApp = await evaluar(`(async () => {
    const r = {};
    const espera = ms => new Promise(ok => setTimeout(ok, ms));
    document.getElementById('login').hidden = true;
    document.getElementById('app').hidden = false;
    quien = { puesto: 'coordinacion', numero: 2, id: 'co2' };
    await cargar();
    const diaOriginal = DIA;
    const mapa = () => ({
      orden: PANES_ZUAZA.map(p => p[0]),
      panes: Object.fromEntries(PANES_ZUAZA.map(([k, n, p]) => [k, { nombre: n, precio: p }]))
    });
    const texto = () => ((document.getElementById('cuerpo') || {}).textContent || '');

    /* 2026-12-31: los precios de 2026 */
    DIA = '2026-12-31'; actualizarPreciosPanZuaza();
    r.panes2026 = mapa();
    r.precio2026 = { casero: precioPanZuaza('casero'), venta: precioPanZuaza('casero', '2026-12-31', 'venta') };
    tab = 'panes'; panVista = 'zuaza'; zuaCotejo = false; zuazaResumenMes = false; fechaSel = '2026-12-31'; pinta();
    r.texto2026 = texto();
    r.tarifas2026 = tarifasZuazaDelDia('2026-12-31');
    /* D-428 · Tahona y PanMalato: precios de 2026 desde su fichero */
    r.tahona2026 = {
      precios: Object.assign({}, PRECIOS_TAHONA),
      txapata: precioPanTahona('txapata'),
      ventaTxapata: precioPanTahona('txapata', '2026-12-31', 'venta'),
      ventaTxoripan: precioPanTahona('txoripan', '2026-12-31', 'venta'),
      tarifas: tarifasTahonaDelDia('2026-12-31')
    };
    r.panmalato2026 = {
      tarifas: tarifasPanmalatoDelDia('2026-12-31'),
      mediterranea: precioPanPanmalato('mediterranea', '2026-12-31'),
      cuatroPuntas: precioPanPanmalato('panmalato_4_puntas', '2026-12-31', 'venta')
    };

    /* 2027-01-01: los nuevos. Da igual que la pantalla mire otro día: manda DIA. */
    DIA = '2027-01-01'; pinta();
    r.panes2027 = mapa();
    r.precio2027 = { casero: precioPanZuaza('casero'), ventaTxoripan: precioPanZuaza('txoripan', '2027-01-01', 'venta') };
    r.texto2027 = texto();
    r.tarifas2027 = tarifasZuazaDelDia('2027-01-01');
    /* Tahona y PanMalato no tienen tramo 2027: el 1/1/2027 siguen igual */
    r.tahona2027 = {
      precios: Object.assign({}, PRECIOS_TAHONA),
      txapata: precioPanTahona('txapata'),
      ventaTxoripan: precioPanTahona('txoripan', '2027-01-01', 'venta')
    };
    r.panmalato2027 = {
      mediterranea: precioPanPanmalato('mediterranea', '2027-01-01'),
      cuatroPuntas: precioPanPanmalato('panmalato_4_puntas', '2027-01-01', 'venta')
    };

    /* El cotejo de facturas: 10 Caseros -> 28,00 € en 2026 y 30,60 € en 2027 */
    zuaFactura = { '2026-12-31|casero': { e: '10', d: '0' } };
    zuaCotejo = true; zuaCotejoFecha = '2026-12-31'; DIA = '2026-12-31'; pinta(); actualizarCotejo();
    r.cotejo2026 = ((document.getElementById('cot-total') || {}).textContent || '');
    DIA = '2027-01-01'; pinta(); actualizarCotejo();
    r.cotejo2027 = ((document.getElementById('cot-total') || {}).textContent || '');

    /* El catálogo de PVP: los Zuaza se calculan por fecha; los demás no se tocan */
    const cat = () => [
      { clave: 'casero', nombre: 'Casero', grupo: 'zuaza', coste: 2.8, pvp: 3.65 },
      { clave: 'txoripan_zuaza', nombre: 'Txoripan', grupo: 'zuaza', coste: 1.25, pvp: 1.85 },
      { clave: 'txapata', nombre: 'Txapata', grupo: 'tahona', coste: 1.85, pvp: 1.85 }
    ];
    r.catalogo2026 = window.__catalogoTarifas
      ? JSON.parse(JSON.stringify(window.__catalogoTarifas.aplicar(cat(), '2026-12-31'))) : null;
    r.catalogo2027 = window.__catalogoTarifas
      ? JSON.parse(JSON.stringify(window.__catalogoTarifas.aplicar(cat(), '2027-01-01'))) : null;
    r.factores = window.__catalogoTarifas ? {
      casero: window.__catalogoTarifas.factor({ clave: 'casero', grupo: 'zuaza' }),
      txoripan: window.__catalogoTarifas.factor({ clave: 'txoripan_zuaza', grupo: 'zuaza' }),
      txapata: window.__catalogoTarifas.factor({ clave: 'txapata', grupo: 'tahona' })
    } : null;

    /* D-426 · el resumen del mes de Zuaza con COSTE.
       Datos de mentira en memoria (no se guarda nada): la semana real del
       21 al 27 de diciembre de 2026 que validó la dueña. Casero: 80 entradas
       y 9 devoluciones = 71 netos; el resto, entradas sin devolución. */
    const zuazaAntes = zuaza;
    zuaza = {
      '2026-12-21': {
        entrada: { casero: 80, barra_casera: 18, molde: 4, integral: 2,
                   cereales: 3, maiz: 6, pasas_nueces: 23, txoripan: 25 },
        devolucion: { casero: 9 }
      }
    };
    DIA = '2026-12-28';
    tab = 'panes'; panVista = 'zuaza'; zuaCotejo = false;
    zuazaResumenMes = true; zuazaMes = '2026-12'; zuazaCosteUltima = false;
    pinta();
    const txtRes = () => ((document.getElementById('cuerpo') || {}).textContent || '').replace(/\\s+/g, ' ');
    const btnCoste = () => {
      const b = document.getElementById('zua-coste-ultima');
      return b ? { texto: (b.textContent || '').replace(/\\s+/g, ' ').trim(),
                   activo: /activo/.test(b.className || ''),
                   aria: b.getAttribute('aria-pressed') || '' } : null;
    };
    r.resumen = {};
    r.resumen.mes2026 = { texto: txtRes(), boton: btnCoste() };
    const b1 = document.getElementById('zua-coste-ultima');
    if(b1) b1.click();
    r.resumen.ultima = { texto: txtRes(), boton: btnCoste() };
    const b2 = document.getElementById('zua-coste-ultima');
    if(b2) b2.click();
    r.resumen.vuelta = { texto: txtRes(), boton: btnCoste() };
    /* un mes de 2027 usa por defecto la tarifa de 2027 y ya no hace falta botón */
    zuazaMes = '2027-01'; pinta();
    r.resumen.mes2027 = { texto: txtRes(), boton: btnCoste() };
    /* se deja todo como estaba */
    zuaza = zuazaAntes; zuazaResumenMes = false; zuazaMes = ''; zuazaCosteUltima = false;

    /* Se deja la app como estaba (no se guarda nada) */
    DIA = diaOriginal; zuaFactura = {}; zuaCotejo = false; zuaCotejoFecha = '';
    tab = 'menu'; panVista = ''; actualizarPreciosPanZuaza(); pinta();
    r.errores = window.__errores || [];
    r.diaOriginal = diaOriginal;
    return r;
  })()`);
  console.log('  ✓ app de Gestión: tarifa por fecha en PANES_ZUAZA, pantalla, cotejo y catálogo');
} catch (e) {
  fallos.push('app de Gestión: ' + e.message);
} finally {
  if (chrome) { try { chrome.kill(); } catch (e) {} }
  try { fs.rmSync(PERFIL, { recursive: true, force: true }); } catch (e) {}
}

if (resultadoApp) {
  const R = resultadoApp;
  for (const [etiqueta, fechas] of [['2026', R.panes2026], ['2027', R.panes2027]]) {
    const esperadoCompra = etiqueta === '2026' ? 'coma2026' : 'coma2027';
    check(JSON.stringify(fechas.orden) === JSON.stringify(ORDEN),
      'PANES_ZUAZA ' + etiqueta + ': el orden no es el de siempre (' + fechas.orden.join(', ') + ')');
    check(Object.keys(fechas.panes).length === 8, 'PANES_ZUAZA ' + etiqueta + ': no trae los 8 panes');
    for (const k of ORDEN) {
      const p = fechas.panes[k] || {};
      check(p.nombre === PANES[k].nombre, 'PANES_ZUAZA ' + etiqueta + ' · ' + k + ': nombre ' + p.nombre);
      check(p.precio === PANES[k][esperadoCompra],
        'PANES_ZUAZA ' + etiqueta + ' · ' + k + ': precio ' + p.precio + ' (esperaba ' + PANES[k][esperadoCompra] + ')');
    }
  }
  for (const k of ORDEN) {
    check(igual(R.tarifas2026[k].compra, PANES[k].compra2026) && igual(R.tarifas2026[k].venta, PANES[k].venta2026),
      'tarifa 2026 · ' + k + ': compra/venta ' + R.tarifas2026[k].compra + '/' + R.tarifas2026[k].venta);
    check(igual(R.tarifas2027[k].compra, PANES[k].compra2027) && igual(R.tarifas2027[k].venta, PANES[k].venta2027),
      'tarifa 2027 · ' + k + ': compra/venta ' + R.tarifas2027[k].compra + '/' + R.tarifas2027[k].venta);
    check(R.texto2026.includes(PANES[k].coma2026 + ' €'),
      'pantalla de Zuaza 2026: no sale ' + PANES[k].nombre + ' a ' + PANES[k].coma2026 + ' €');
    check(R.texto2027.includes(PANES[k].coma2027 + ' €'),
      'pantalla de Zuaza 2027: no sale ' + PANES[k].nombre + ' a ' + PANES[k].coma2027 + ' €');
  }
  check(!R.texto2026.includes('3,06 €'), 'la pantalla de Zuaza en 2026 enseña ya el 3,06 (tarifa 2027)');
  check(!R.texto2027.includes('2,80 €'), 'la pantalla de Zuaza en 2027 sigue enseñando el 2,80 (tarifa 2026)');
  check(igual(R.precio2026.casero, 2.80) && igual(R.precio2026.venta, 3.65),
    'precioPanZuaza en 2026: ' + JSON.stringify(R.precio2026));
  check(igual(R.precio2027.casero, 3.06) && igual(R.precio2027.ventaTxoripan, 1.95),
    'precioPanZuaza en 2027: ' + JSON.stringify(R.precio2027));
  check(R.cotejo2026 === '28,00 €', 'cotejo 2026: 10 Caseros deberían dar 28,00 € y da ' + R.cotejo2026);
  check(R.cotejo2027 === '30,60 €', 'cotejo 2027: 10 Caseros deberían dar 30,60 € y da ' + R.cotejo2027);
  /* catálogo */
  const C26 = R.catalogo2026 || [], C27 = R.catalogo2027 || [];
  const buscar = (lista, clave) => lista.find((p) => p.clave === clave) || {};
  check(C26.length === 3 && C27.length === 3,
    'el catálogo no está cargado en la página (¿falta el extra catalogo-panes.js?)');
  if (C26.length === 3 && C27.length === 3) {
    const c26 = buscar(C26, 'casero'), c27 = buscar(C27, 'casero');
    const t26 = buscar(C26, 'txoripan_zuaza'), t27 = buscar(C27, 'txoripan_zuaza');
    const x26 = buscar(C26, 'txapata'), x27 = buscar(C27, 'txapata');
    check(igual(c26.coste, 2.80) && igual(c26.pvp, 3.65), 'catálogo 2026 · Casero: ' + c26.coste + '/' + c26.pvp);
    check(igual(c27.coste, 3.06) && igual(c27.pvp, 3.85), 'catálogo 2027 · Casero: ' + c27.coste + '/' + c27.pvp);
    check(igual(t26.coste, 1.25) && igual(t26.pvp, 1.85), 'catálogo 2026 · Txoripan (txoripan_zuaza): ' + t26.coste + '/' + t26.pvp);
    check(igual(t27.coste, 1.50) && igual(t27.pvp, 1.95), 'catálogo 2027 · Txoripan (txoripan_zuaza): ' + t27.coste + '/' + t27.pvp);
    check(igual(x26.coste, 1.85) && igual(x26.pvp, 1.85) && igual(x27.coste, 1.85) && igual(x27.pvp, 1.85),
      'el catálogo toca un pan que no es de Zuaza (Tahona)');
    check(R.factores && igual(R.factores.casero, 1.045) && igual(R.factores.txoripan, 1.114) && igual(R.factores.txapata, 1.045),
      'factor de IVA+RE del catálogo: ' + JSON.stringify(R.factores));
  }
  /* D-428 · Tahona y PanMalato en la app */
  const T26 = R.tahona2026 || {}, T27 = R.tahona2027 || {};
  check(T26.precios && igual(T26.precios.txapata, 1.12) && igual(T26.precios.txapatita, 0.74) &&
    igual(T26.precios.barra, 0.98) && igual(T26.precios.cuarto, 0.74) && igual(T26.precios.txoripan, 0.98),
    'PRECIOS_TAHONA 2026 (compra sin IVA) no sale del fichero: ' + JSON.stringify(T26.precios));
  check(igual(T26.txapata, 1.12) && igual(T26.ventaTxapata, 1.85) && igual(T26.ventaTxoripan, 1.80),
    'precioPanTahona en 2026: ' + JSON.stringify({ txapata: T26.txapata, venta: T26.ventaTxapata, txoripan: T26.ventaTxoripan }));
  let tahonaOk = true;
  for (const k of Object.keys(TAHONA)) {
    const t = (T26.tarifas || {})[k] || {};
    if (!igual(t.compra, TAHONA[k].compra) || !igual(t.venta, TAHONA[k].venta)) tahonaOk = false;
  }
  check(tahonaOk, 'tarifasTahonaDelDia(2026-12-31) no da los 5 precios de compra y venta: ' + JSON.stringify(T26.tarifas));
  check(T27.precios && igual(T27.precios.txapata, 1.12) && igual(T27.txapata, 1.12) && igual(T27.ventaTxoripan, 1.80),
    'Tahona no debería cambiar el 1/1/2027 (aún no hay tramo 2027): ' + JSON.stringify(T27));
  const PM26 = R.panmalato2026 || {}, PM27 = R.panmalato2027 || {};
  let pmOk = true;
  for (const k of Object.keys(PANMALATO)) {
    const t = (PM26.tarifas || {})[k] || {};
    if (!igual(t.venta, PANMALATO[k])) pmOk = false;
    if (!t.tramoVenta || t.tramoVenta.desde !== '2026-01-01') pmOk = false;
  }
  check(pmOk, 'tarifasPanmalatoDelDia(2026-12-31) no da los 8 precios de venta: ' + JSON.stringify(PM26.tarifas));
  check(igual(PM26.mediterranea, 1.50) && igual(PM26.cuatroPuntas, 1.85) && igual(PM27.mediterranea, 1.50) &&
    igual(PM27.cuatroPuntas, 1.85), 'precioPanPanmalato en 2026 y 2027: ' + JSON.stringify({ PM26, PM27 }));

  /* D-426 · el resumen del mes de Zuaza con coste (semana 21–27 dic 2026) */
  const RS = R.resumen || {};
  const TX26 = (RS.mes2026 || {}).texto || '', TX27 = (RS.ultima || {}).texto || '';
  const TXV = (RS.vuelta || {}).texto || '', TXM27 = (RS.mes2027 || {}).texto || '';
  check(TX26.includes('con costes 2026 (tarifa del mes, a 31/12/2026)'),
    'el resumen de dic-2026 no avisa de que usa los costes de 2026');
  check(TX26.includes('Total Coste') && TX26.includes('Total coste semana 4: 377,76 €'),
    'la semana 21–27 dic 2026 no da 377,76 € con costes 2026');
  for (const v of ['198,80 €', '28,08 €', '11,20 €', '4,80 €', '8,40 €', '16,80 €', '78,43 €', '31,25 €']) {
    check(TX26.includes(v), 'resumen 2026: no sale el importe de un pan ' + v);
  }
  for (const v of ['coste 2,80 €', 'coste 1,56 €', 'coste 2,40 €', 'coste 3,41 €', 'coste 1,25 €']) {
    check(TX26.includes(v), 'resumen 2026: no sale debajo del pan «' + v + '»');
  }
  const B26 = RS.mes2026 || {}, B27 = RS.ultima || {}, BV = RS.vuelta || {};
  check(B26.boton && B26.boton.texto === 'Ver con costes 2027' && B26.boton.activo === false &&
    B26.boton.aria === 'false', 'el botón «Ver con costes 2027» no sale apagado: ' + JSON.stringify(B26.boton));
  check(TX27.includes('con costes 2027 (última tarifa, desde 01/01/2027)'),
    'con el botón no se avisa de que se usan los costes de 2027');
  check(TX27.includes('Total coste semana 4: 412,77 €'),
    'la semana 21–27 dic 2026 no da 412,77 € con la última tarifa (2027)');
  for (const v of ['217,26 €', '29,34 €', '12,24 €', '5,36 €', '9,27 €', '18,54 €', '83,26 €', '37,50 €']) {
    check(TX27.includes(v), 'resumen con costes 2027: no sale el importe de un pan ' + v);
  }
  for (const v of ['coste 3,06 €', 'coste 1,63 €', 'coste 2,68 €', 'coste 3,09 €', 'coste 3,62 €', 'coste 1,50 €']) {
    check(TX27.includes(v), 'resumen con costes 2027: no sale debajo del pan «' + v + '»');
  }
  check(B27.boton && B27.boton.activo === true && B27.boton.aria === 'true' &&
    B27.boton.texto === '◀ Ver con costes del mes',
    'el botón no queda activado con «◀ Ver con costes del mes»: ' + JSON.stringify(B27.boton));
  check(TXV.includes('377,76 €') && !TXV.includes('412,77 €') &&
    BV.boton && BV.boton.activo === false && BV.boton.texto === 'Ver con costes 2027',
    'al volver no se restaura la tarifa del mes (2026)');
  check(TXM27.includes('con costes 2027 (tarifa del mes, a 31/01/2027)'),
    'un mes de 2027 no usa los costes de 2027 por defecto: ' + TXM27.slice(0, 220));
  check((RS.mes2027 || {}).boton === null,
    'en un mes de 2027 sale el botón de la última tarifa sin hacer falta');
  check((R.errores || []).length === 0, 'errores JS en la app: ' + (R.errores || []).join(' | '));
} else {
  fallos.push('no se pudo ejecutar la prueba de la app de Gestión');
}

/* ───────────────────────── 3 · el asador, sobre una COPIA ───────────────────────── */
const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'malato-tarifas-'));
const dbCopia = path.join(temp, 'app.db');
const backups = path.join(temp, 'backups');
let dbOrigen = '';
const argDb = (() => {
  const i = process.argv.findIndex((a) => a === '--db' || a.startsWith('--db='));
  if (i < 0) return '';
  const a = process.argv[i];
  return a.includes('=') ? a.slice(a.indexOf('=') + 1) : (process.argv[i + 1] || '');
})();
dbOrigen = argDb || process.env.ASADOR_COPIA || '';

const pyLeer = path.join(temp, 'leer-db.py');
const pyCrear = path.join(temp, 'crear-copia.py');
fs.writeFileSync(pyLeer, [
  'import json, sqlite3, sys',
  'from pathlib import Path',
  'sys.stdout.reconfigure(encoding="utf-8")',
  'c = sqlite3.connect(Path(sys.argv[1]).resolve().as_uri() + "?mode=ro", uri=True)',
  'tablas = sorted(r[0] for r in c.execute("select name from sqlite_master where type=\'table\'"))',
  'out = {"zuaza": {}, "tahona": {}, "panmalato": {}, "productos": c.execute("select count(*) from products").fetchone()[0], "tablas": tablas}',
  'for grupo in ("zuaza", "tahona", "panmalato"):',
  '    for r in c.execute("select clave, name, price, activo from products where category=\'panaderia\' and grupo=? order by id", (grupo,)):',
  '        out[grupo][r[0]] = {"nombre": r[1], "precio": round(float(r[2]), 2), "activo": bool(r[3])}',
  'for t in ("orders", "day_stock", "day"):',
  '    if t in tablas: out[t] = c.execute("select count(*) from " + t).fetchone()[0]',
  'print(json.dumps(out, ensure_ascii=False))'
].join('\n'), 'utf8');
fs.writeFileSync(pyCrear, [
  'import sqlite3, sys',
  'c = sqlite3.connect(sys.argv[1])',
  'c.execute("""CREATE TABLE products (',
  '  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE, price REAL NOT NULL,',
  '  category TEXT NOT NULL DEFAULT \'asador\', capacity_per_15min TEXT,',
  '  max_per_15min INTEGER NOT NULL DEFAULT 0, min_stock INTEGER NOT NULL DEFAULT 2,',
  '  grupo TEXT NOT NULL DEFAULT \'varios\', clave TEXT, activo INTEGER NOT NULL DEFAULT 1)""")',
  'filas = [',
  '  ("Casero Zuaza", 3.65, "panaderia", "zuaza", "casero", 1, 0),',
  '  ("Barra Casera Zuaza", 2.15, "panaderia", "zuaza", "barra_casera", 1, 0),',
  '  ("Molde Zuaza", 3.65, "panaderia", "zuaza", "molde", 1, 0),',
  '  ("Integral Zuaza", 3.15, "panaderia", "zuaza", "integral", 1, 0),',
  '  ("Cereales Zuaza", 3.85, "panaderia", "zuaza", "cereales", 1, 0),',
  '  ("Maíz Zuaza", 3.85, "panaderia", "zuaza", "maiz", 1, 0),',
  '  ("Pasas/Nueces Zuaza", 4.65, "panaderia", "zuaza", "pasas_nueces", 1, 0),',
  '  ("Txoripan Zuaza", 1.85, "panaderia", "zuaza", "txoripan_zuaza", 1, 0),',
  '  ("Txapata Tahona", 1.85, "panaderia", "tahona", "txapata", 1, 0),',
  '  ("Txapatita Tahona", 1.10, "panaderia", "tahona", "txapatita", 1, 0),',
  '  ("Barra Tahona", 1.50, "panaderia", "tahona", "barra", 1, 0),',
  '  ("Cuarto Tahona", 1.20, "panaderia", "tahona", "cuarto", 1, 0),',
  '  ("Txoripan Tahona", 1.80, "panaderia", "tahona", "txoripan_tahona", 1, 0),',
  '  ("Mediterránea", 1.50, "panaderia", "panmalato", "mediterranea", 1, 0),',
  '  ("Premiere", 1.45, "panaderia", "panmalato", "premiere", 1, 0),',
  '  ("Baguette", 1.25, "panaderia", "panmalato", "baguette", 1, 0),',
  '  ("Txapata Leña", 1.60, "panaderia", "panmalato", "txapata_lena", 1, 0),',
  '  ("Trainera Cereales", 1.95, "panaderia", "panmalato", "trainera_cereales", 1, 0),',
  '  ("Trainera Maíz", 1.95, "panaderia", "panmalato", "trainera_maiz", 1, 0),',
  '  ("Hogaza Trigo Sartaceno", 2.95, "panaderia", "panmalato", "hogaza_sartaceno", 1, 0),',
  '  ("4 Puntas", 1.85, "panaderia", "panmalato", "panmalato_4_puntas", 1, 0),',
  '  ("Pollo", 10.95, "asador", "varios", None, 1, 2)',
  ']',
  'c.executemany("INSERT INTO products (name, price, category, grupo, clave, activo, min_stock) VALUES (?,?,?,?,?,?,?)", filas)',
  'c.commit(); c.close()'
].join('\n'), 'utf8');

function correr(programa, args) {
  const r = spawnSync(programa, args, { encoding: 'utf8', maxBuffer: 32 * 1024 * 1024 });
  if (r.error) throw new Error('no se pudo ejecutar ' + programa + ': ' + r.error.message);
  return r;
}
function leerDb(ruta) {
  const r = correr(PYTHON, [pyLeer, ruta]);
  if (r.status !== 0) throw new Error('no se pudo leer la base ' + ruta + ': ' + (r.stderr || r.stdout));
  return JSON.parse(r.stdout);
}
function asador(fecha, extra = []) {
  /* Sin --tarifas: el script tiene que encontrar ÉL SOLO los tres
     tarifas-pan-*.json que están junto a él (Zuaza, Tahona y PanMalato). */
  const r = correr(PYTHON, [ASADOR, '--db', dbCopia, '--fecha', fecha, ...extra]);
  const txt = (r.stdout || '') + (r.stderr || '');
  if (r.status !== 0) throw new Error('el script del asador falló (' + fecha + '): ' + txt.trim());
  return txt;
}
function asadorCon(fecha, rutas, extra = []) {
  const r = correr(PYTHON, [ASADOR, '--db', dbCopia, '--fecha', fecha,
    ...rutas.flatMap((x) => ['--tarifas', x]), ...extra]);
  const txt = (r.stdout || '') + (r.stderr || '');
  if (r.status !== 0) throw new Error('el script del asador falló (' + fecha + '): ' + txt.trim());
  return txt;
}
function copias() {
  if (!fs.existsSync(backups)) return [];
  return fs.readdirSync(backups).filter((n) => fs.statSync(path.join(backups, n)).isDirectory());
}
const ventaZuaza = (cual) => Object.fromEntries(Object.keys(PANES).map((k) =>
  [CLAVE_ASADOR[k], cual === '2026' ? PANES[k].venta2026 : PANES[k].venta2027]));
const ventaTahona = () => Object.fromEntries(Object.keys(TAHONA).map((k) => {
  const alias = (TAHONA[k].alias || [])[0];
  return [alias || k, TAHONA[k].venta];
}));
const ventaPanmalato = () => ({ ...PANMALATO });
const esperadoVenta = (cual) => ({
  zuaza: ventaZuaza(cual === '2027' ? '2027' : '2026'),
  tahona: ventaTahona(),
  panmalato: ventaPanmalato()
});
function grupoIgual(dbGrupo, esperado) {
  const claves = Object.keys(esperado);
  return !!dbGrupo && Object.keys(dbGrupo).length === claves.length &&
    claves.every((k) => dbGrupo[k] && igual(dbGrupo[k].precio, esperado[k]));
}
function preciosIguales(db, esperado) {
  return grupoIgual(db.zuaza, esperado.zuaza) && grupoIgual(db.tahona, esperado.tahona) &&
    grupoIgual(db.panmalato, esperado.panmalato);
}

try {
  /* La copia de trabajo: nunca se toca la base original. */
  if (dbOrigen) {
    if (!fs.existsSync(dbOrigen)) throw new Error('no encuentro la base indicada en --db: ' + dbOrigen);
    fs.copyFileSync(dbOrigen, dbCopia);
    for (const suf of ['-wal', '-shm']) {
      if (fs.existsSync(dbOrigen + suf)) fs.copyFileSync(dbOrigen + suf, dbCopia + suf);
    }
  } else {
    const r = correr(PYTHON, [pyCrear, dbCopia]);
    if (r.status !== 0) throw new Error('no se pudo crear la base de prueba: ' + (r.stderr || r.stdout));
  }
  const antes = leerDb(dbCopia);
  check(preciosIguales(antes, esperadoVenta('2026')),
    'la copia de partida no tiene los precios de venta de 2026 de Zuaza, Tahona y PanMalato: ' +
    JSON.stringify({ zuaza: antes.zuaza, tahona: antes.tahona, panmalato: antes.panmalato }));
  check(Object.keys(antes.zuaza).length === 8, 'la copia de partida no tiene 8 panes de Zuaza');
  check(Object.keys(antes.tahona).length === 5, 'la copia de partida no tiene 5 panes de Tahona');
  check(Object.keys(antes.panmalato).length === 8, 'la copia de partida no tiene 8 panes de PanMalato');

  const salida26 = asador('2026-12-31');
  check(/Sin cambios/.test(salida26), 'el 31/12/2026 el asador no dice «Sin cambios»');
  check(/los 21 precios de venta/.test(salida26), 'el 31/12/2026 no se cuentan los 21 precios (8+5+8)');
  check(preciosIguales(leerDb(dbCopia), esperadoVenta('2026')), 'el 31/12/2026 el asador ha cambiado algún precio');
  check(copias().length === 0, 'el 31/12/2026 el asador ha hecho copia de seguridad sin cambiar nada');

  const salidaDry = asador('2027-01-01', ['--dry-run']);
  check(/\[Zuaza\] Cambios de precio de VENTA \(8 de 8\)/.test(salidaDry), 'el --dry-run del 1/1/2027 no ve los 8 cambios de Zuaza');
  check(/\[Tahona\] Sin cambios/.test(salidaDry), 'el --dry-run del 1/1/2027 toca Tahona (no tiene tramo 2027)');
  check(/\[PanMalato\] Sin cambios/.test(salidaDry), 'el --dry-run del 1/1/2027 toca PanMalato (no tiene tramo 2027)');
  check(/SIMULACIÓN/.test(salidaDry), 'el --dry-run no avisa de que no toca nada');
  check(preciosIguales(leerDb(dbCopia), esperadoVenta('2026')), 'el --dry-run ha tocado la base');
  check(copias().length === 0, 'el --dry-run ha hecho copia de seguridad');

  const salida27 = asador('2027-01-01');
  check(/Aplicados 8 cambios y verificados los 8 precios de Zuaza/.test(salida27), 'el 1/1/2027 el asador no aplica los 8 cambios de Zuaza');
  check(/Aplicados 8 cambios y verificados los 21 precios/.test(salida27), 'el 1/1/2027 no se verifican los 21 precios');
  const despues = leerDb(dbCopia);
  check(preciosIguales(despues, esperadoVenta('2027')), 'el 1/1/2027 los precios del asador no son los nuevos: ' + JSON.stringify(despues.zuaza));
  check(Object.keys(despues.zuaza).length === 8, 'tras aplicar quedan ' + Object.keys(despues.zuaza).length + ' panes de Zuaza');
  check(Object.keys(despues.tahona).length === 5 && Object.keys(despues.panmalato).length === 8,
    'tras aplicar no quedan los 5 de Tahona y los 8 de PanMalato');
  check(despues.productos === antes.productos, 'el script ha añadido o quitado productos del asador');
  for (const t of ['orders', 'day_stock', 'day']) {
    if (t in antes) check(despues[t] === antes[t], 'el script ha tocado ' + t + ' (' + antes[t] + ' -> ' + despues[t] + ')');
  }

  const cs = copias();
  check(cs.length === 1, 'el 1/1/2027 debería haber 1 copia de seguridad y hay ' + cs.length);
  if (cs.length) {
    const dir = path.join(backups, cs[0]);
    const ficheros = fs.readdirSync(dir);
    check(ficheros.length === 1 && ficheros[0] === 'app.db',
      'la copia de seguridad no es un solo app.db autocontenido: ' + ficheros.join(', '));
    const copia = leerDb(path.join(dir, 'app.db'));
    check(preciosIguales(copia, esperadoVenta('2026')), 'la copia de seguridad no guarda los precios de ANTES');
    check(copia.productos === antes.productos, 'la copia de seguridad no tiene todos los productos');
    for (const t of ['orders', 'day_stock', 'day']) {
      if (t in antes) check(copia[t] === antes[t], 'la copia de seguridad no tiene todos los ' + t);
    }
  }

  const salida27b = asador('2027-01-01');
  check(/Sin cambios/.test(salida27b), 'la segunda pasada del 1/1/2027 no es idempotente');
  check(copias().length === 1, 'la segunda pasada del 1/1/2027 hace otra copia de seguridad');
  check(preciosIguales(leerDb(dbCopia), esperadoVenta('2027')), 'la segunda pasada del 1/1/2027 mueve los precios');

  /* D-428 · que Tahona y PanMalato SÍ se apliquen cuando tengan un tramo
     futuro. Se prueba con copias temporales de sus ficheros (los de verdad no
     se tocan): +0,10 € a Tahona y +0,20 € a PanMalato desde el 1/1/2027. */
  const futTahona = path.join(temp, 'tarifas-pan-tahona-futura.json');
  const futPanmalato = path.join(temp, 'tarifas-pan-panmalato-futura.json');
  const datosT = JSON.parse(fs.readFileSync(TARIFAS_TAHONA, 'utf8'));
  for (const k of Object.keys(datosT.panes)) {
    const base = datosT.panes[k].venta[0].precio;
    datosT.panes[k].venta.push({ desde: '2027-01-01', precio: Math.round((base + 0.10) * 100) / 100 });
  }
  fs.writeFileSync(futTahona, JSON.stringify(datosT, null, 2), 'utf8');
  const datosP = JSON.parse(fs.readFileSync(TARIFAS_PANMALATO, 'utf8'));
  for (const k of Object.keys(datosP.panes)) {
    const base = datosP.panes[k].venta[0].precio;
    datosP.panes[k].venta.push({ desde: '2027-01-01', precio: Math.round((base + 0.20) * 100) / 100 });
  }
  fs.writeFileSync(futPanmalato, JSON.stringify(datosP, null, 2), 'utf8');
  const fut = [futTahona, futPanmalato];
  const esperadoFuturo = {
    zuaza: ventaZuaza('2027'),
    tahona: Object.fromEntries(Object.keys(TAHONA).map((k) => {
      const alias = (TAHONA[k].alias || [])[0];
      return [alias || k, Math.round((TAHONA[k].venta + 0.10) * 100) / 100];
    })),
    panmalato: Object.fromEntries(Object.keys(PANMALATO).map((k) =>
      [k, Math.round((PANMALATO[k] + 0.20) * 100) / 100]))
  };
  const dryFut26 = asadorCon('2026-12-31', fut, ['--dry-run']);
  check(/Sin cambios/.test(dryFut26), 'un tramo 2027 de Tahona/PanMalato se aplica antes de tiempo (31/12/2026)');
  const dryFut = asadorCon('2027-01-01', fut, ['--dry-run']);
  check(/\[Tahona\] Cambios de precio de VENTA \(5 de 5\)/.test(dryFut),
    'el --dry-run no ve los 5 cambios de Tahona con su tramo 2027');
  check(/\[PanMalato\] Cambios de precio de VENTA \(8 de 8\)/.test(dryFut),
    'el --dry-run no ve los 8 cambios de PanMalato con su tramo 2027');
  check(preciosIguales(leerDb(dbCopia), esperadoVenta('2027')), 'el --dry-run con tramos futuros ha tocado la base');
  const salidaFut = asadorCon('2027-01-01', fut);
  check(/Aplicados 5 cambios y verificados los 5 precios de Tahona/.test(salidaFut) &&
    /Aplicados 8 cambios y verificados los 8 precios de PanMalato/.test(salidaFut) &&
    /Aplicados 13 cambios y verificados los 13 precios/.test(salidaFut),
    'no se aplican los tramos futuros de Tahona (5) y PanMalato (8): ' + salidaFut.slice(0, 600));
  check(preciosIguales(leerDb(dbCopia), esperadoFuturo),
    'tras aplicar los tramos futuros no quedan los precios esperados: ' + JSON.stringify(leerDb(dbCopia).tahona));
  const cs2 = copias().sort();
  check(cs2.length === 2, 'con los tramos futuros debería haber 2 copias de seguridad y hay ' + cs2.length);
  if (cs2.length === 2) {
    const ultima = leerDb(path.join(backups, cs2[cs2.length - 1], 'app.db'));
    check(preciosIguales(ultima, esperadoVenta('2027')),
      'la copia de la segunda pasada no guarda los precios de antes (Zuaza 2027, Tahona/PanMalato 2026)');
  }
  const salidaFut2 = asadorCon('2027-01-01', fut);
  check(/Sin cambios/.test(salidaFut2) && copias().length === 2, 'los tramos futuros de Tahona/PanMalato no son idempotentes');
  /* y --tarifas con un solo fichero sigue valiendo (solo toca su grupo) */
  const soloZuaza = asadorCon('2027-01-01', [TARIFAS]);
  check(/Sin cambios: los 8 precios de venta/.test(soloZuaza) && /\[Zuaza\] sin cambios: 8 precios/.test(soloZuaza),
    '--tarifas con un solo fichero (Zuaza) ya no funciona: ' + soloZuaza.slice(0, 300));
  console.log('  ✓ asador sobre copia' + (dbOrigen ? ' (' + dbOrigen + ')' : ' (base de prueba)') +
              ': 2026 sin cambios · 2027 aplica 8 de Zuaza · copia previa · idempotente · ' +
              'Tahona/PanMalato 5+8 con tramo futuro');
} catch (e) {
  fallos.push('asador: ' + e.message);
} finally {
  try { fs.rmSync(temp, { recursive: true, force: true }); } catch (e) {}
}

/* ───────────────────────── resultado ───────────────────────── */
if (fallos.length) {
  console.log('\n   FALLOS (' + fallos.length + '):');
  for (const f of fallos) console.log('    · ' + f);
  console.log('\n   ' + (hechas - fallos.length) + ' de ' + hechas + ' comprobaciones bien');
  process.exit(1);
}
console.log('\n   TODO BIEN · ' + hechas + ' comprobaciones');
process.exit(0);
