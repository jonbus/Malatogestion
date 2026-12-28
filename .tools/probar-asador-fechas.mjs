/* Prueba del PRECIO DEL PAN POR FECHA DE RECOGIDA en el asador (D-429).

   Qué comprueba:
   · GET /api/products?date=... : los 8 panes de Zuaza a la tarifa de la fecha
     (31/12/2026 -> 2026; 1/1/2027 y 2/1/2027 -> 2027), sin cambiar el precio
     base de la base; Tahona/PanMalato y los productos del Asador, intactos.
     Sin fecha se usa la fecha de hoy (Europe/Madrid).
   · La PANTALLA de "Nuevo pedido": al abrir (con la fecha por defecto) y al
     elegir las fechas, la pestaña Panadería enseña el precio de la fecha de
     recogida; una reserva de pan ya elegida se recalcula al cambiar de fecha.
   · Un PEDIDO real de prueba con recogida 2026-12-31 (Casero 3,65) y otro con
     2027-01-02 (Casero 3,85): unit_price de cada línea y total guardados, y
     que editar el pedido conserva lo ya pedido y cobra lo nuevo a la tarifa
     de la fecha de recogida. Los pedidos de prueba se BORRAN al terminar.
   · El resto de pedidos (los reales) no se tocan.

   IMPORTANTE: por defecto se ejecuta contra el asador REAL de la Pi y CREA un
   festivo temporal (2026-12-31) y pedidos de prueba que luego borra. El 31/12/2026
   es jueves y el asador solo admite recogidas en sábado, domingo o festivo: sin
   ese festivo temporal no se podría ni elegir la fecha ni crear el pedido.
   El festivo y los pedidos se eliminan siempre en el bloque finally.

   Uso:
     node .tools/probar-asador-fechas.mjs
     BASE=http://127.0.0.1:8090/ node .tools/probar-asador-fechas.mjs
     node .tools/probar-asador-fechas.mjs --solo-lectura   (sin pedidos, festivos ni jornadas nuevas; salta pedidos)
     node .tools/probar-asador-fechas.mjs --sin-navegador  (sin Chrome)
     node .tools/probar-asador-fechas.mjs --base http://127.0.0.1:8090/

   Variables: BASE, MALATO_ADMIN_KEY (por defecto 1234), CHROME, PUERTO_ASADOR_FECHAS.
   El script deja el contador de nº de pedido de cada día avanzado (borrar un
   pedido no lo hace retroceder) y la jornada del 31/12/2026 creada al consultar
   la fecha; si se quiere dejar impecable, se reinician a mano. En la Pi, tras
   la pasada del 28/12/2026 se dejó todo como estaba (ver README).
*/

import { spawn } from 'node:child_process';
import { setTimeout as espera } from 'node:timers/promises';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const args = process.argv.slice(2);
const argBase = (() => {
  const i = args.indexOf('--base');
  return i >= 0 ? args[i + 1] : '';
})();
const BASE = (argBase || process.env.BASE || 'http://100.120.34.2:8080/').replace(/\/?$/, '/');
const CHROME = process.env.CHROME || 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const PUERTO = Number(process.env.PUERTO_ASADOR_FECHAS || 9336);
const PERFIL = path.join(os.tmpdir(), 'malato-asador-fechas-' + process.pid + '-' + Date.now());
const SOLO_LECTURA = args.includes('--solo-lectura');
const SIN_NAVEGADOR = args.includes('--sin-navegador');
const NOMBRE_PRUEBA = 'PRUEBA-FECHAS-' + new Date().toISOString().replace(/[-:TZ.]/g, '').slice(0, 14);

/* ─────────────────── Lo que la dueña confirmó (D-425 · D-428) ─────────────────── */
const ZUAZA = {
  'Casero Zuaza':          { 2026: 3.65, 2027: 3.85 },
  'Pasas/Nueces Zuaza':    { 2026: 4.65, 2027: 4.85 },
  'Integral Zuaza':        { 2026: 3.15, 2027: 3.45 },
  'Txoripan Zuaza':        { 2026: 1.85, 2027: 1.95 },
  'Molde Zuaza':           { 2026: 3.65, 2027: 3.85 },
  'Barra Casera Zuaza':    { 2026: 2.15, 2027: 2.25 },
  'Cereales Zuaza':        { 2026: 3.85, 2027: 3.99 },
  'Maíz Zuaza':            { 2026: 3.85, 2027: 3.99 }
};
const ORDEN_ZUAZA = Object.keys(ZUAZA);
const TAHONA = {
  'Txapata Tahona': 1.85, 'Txapatita Tahona': 1.10, 'Barra Tahona': 1.50,
  'Cuarto Tahona': 1.20, 'Txoripan Tahona': 1.80
};
const PANMALATO = {
  'Mediterránea': 1.50, 'Premiere': 1.45, 'Baguette': 1.25, 'Txapata Leña': 1.60,
  'Trainera Cereales': 1.95, 'Trainera Maíz': 1.95, 'Hogaza Trigo Sartaceno': 2.95,
  '4 Puntas': 1.85
};

/* ───────────────────────────── utilidades ───────────────────────────── */
function hoyMadrid() {
  const p = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Madrid', year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(new Date());
  const g = (t) => p.find((x) => x.type === t).value;
  return `${g('year')}-${g('month')}-${g('day')}`;
}
function esFinDeSemana(iso) {
  const d = new Date(iso + 'T12:00:00Z');
  return d.getUTCDay() === 0 || d.getUTCDay() === 6;
}
function siguienteValida(desde, festivos) {
  const d = new Date(desde + 'T12:00:00Z');
  for (let i = 0; i < 400; i++) {
    const iso = d.toISOString().slice(0, 10);
    if (esFinDeSemana(iso) || festivos.includes(iso)) return iso;
    d.setUTCDate(d.getUTCDate() + 1);
  }
  return desde;
}
function tramo(fecha) {
  // La regla: tramo con «desde» más reciente <= fecha (2026-01-01 / 2027-01-01).
  return String(fecha) >= '2027-01-01' ? 2027 : 2026;
}
function igual(a, b) {
  return Math.abs(Number(a) - Number(b)) < 1e-9;
}
function euros(n) {
  return Number(n).toFixed(2).replace('.', ',') + ' €';
}
function sinSufijo(nombre) {
  return String(nombre).replace(/\s+(Zuaza|Tahona)$/i, '').trim();
}

let total = 0;
let fallos = 0;
const errores = [];
function check(cond, msg) {
  total++;
  if (cond) console.log('  ✓ ' + msg);
  else { fallos++; console.log('  ✗ ' + msg); }
}
function seccion(t) {
  console.log('\n' + t);
}

/* ───────────────────────────── HTTP ───────────────────────────── */
let token = '';
async function http(method, ruta, body, opciones = {}) {
  const headers = {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (opciones.admin && token) headers.Authorization = 'Bearer ' + token;
  const res = await fetch(BASE + ruta.replace(/^\//, ''), {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(`${method} ${ruta} -> ${res.status} ${data.error || ''}`.trim());
    err.status = res.status;
    throw err;
  }
  return data;
}
async function entrarAdmin() {
  const claves = [process.env.MALATO_ADMIN_KEY || '1234', process.env.MALATO_SUPER_KEY || 'malato2024'];
  for (const key of claves) {
    try {
      const r = await http('POST', '/api/admin/login', { key });
      if (r.token) { token = r.token; return; }
    } catch (e) {
      if (e.status !== 401) throw e;
    }
  }
  throw new Error('No se pudo entrar en Administración (prueba MALATO_ADMIN_KEY / MALATO_SUPER_KEY).');
}
async function catalogo(fecha) {
  return http('GET', '/api/products' + (fecha ? '?date=' + encodeURIComponent(fecha) : ''));
}

/* ───────────────────────── 1 · catálogo por fecha ───────────────────────── */
async function pruebaCatalogo() {
  seccion('1 · Catálogo del asador: precio de venta por FECHA DE RECOGIDA');
  const hoy = hoyMadrid();
  const catHoy = await catalogo();
  const catBase = catHoy.products;
  const base = {};
  catBase.forEach((p) => { base[p.name] = p.price_base; });

  check(catHoy.date === hoy, `GET /api/products (sin fecha) usa la fecha de hoy de Madrid (${hoy})`);
  const hoyEsperado = tramo(hoy);
  for (const n of ORDEN_ZUAZA) {
    const p = catBase.find((x) => x.name === n);
    check(p && igual(p.price, ZUAZA[n][hoyEsperado]), `sin fecha: ${sinSufijo(n)} = ${euros(ZUAZA[n][hoyEsperado])} (tarifa ${hoyEsperado})`);
  }
  check(catBase.every((p) => p.price_base !== undefined), 'todos los productos traen price_base (precio del catálogo)');
  check(catBase.every((p) => igual(p.price_base, base[p.name])), 'price_base es el precio guardado (no se ha tocado la base)');

  for (const fecha of ['2026-12-30', '2026-12-31', '2027-01-01', '2027-01-02', '2027-06-15']) {
    const t = tramo(fecha);
    const cat = await catalogo(fecha);
    check(cat.date === fecha, `?date=${fecha} devuelve date=${fecha}`);
    const malos = [];
    for (const n of ORDEN_ZUAZA) {
      const p = cat.products.find((x) => x.name === n);
      if (!p || !igual(p.price, ZUAZA[n][t]) || !p.tarifa || p.tarifa.desde !== (t === 2027 ? '2027-01-01' : '2026-01-01')) {
        malos.push(`${sinSufijo(n)}: ${p ? p.price : 'falta'} (esperado ${ZUAZA[n][t]})`);
      }
    }
    check(malos.length === 0, `fecha ${fecha}: los 8 panes de Zuaza a tarifa ${t}${malos.length ? ' → ' + malos.join(' · ') : ''}`);
    check(cat.products.every((p) => igual(p.price_base, base[p.name])), `fecha ${fecha}: price_base sigue siendo el del catálogo (no se escribe en la base)`);
    for (const [n, v] of Object.entries(TAHONA)) {
      const p = cat.products.find((x) => x.name === n);
      check(p && igual(p.price, v), `fecha ${fecha}: ${n} = ${euros(v)} (tarifa Tahona)`);
    }
    for (const [n, v] of Object.entries(PANMALATO)) {
      const p = cat.products.find((x) => x.name === n);
      check(p && igual(p.price, v), `fecha ${fecha}: ${n} = ${euros(v)} (tarifa PanMalato)`);
    }
    const asador = cat.products.filter((p) => p.category === 'asador');
    check(asador.length > 0 && asador.every((p) => igual(p.price, p.price_base)), `fecha ${fecha}: los productos del Asador siguen con su precio de siempre`);
  }

  const invalida = await catalogo('no-es-una-fecha');
  check(invalida.date === hoy, 'una fecha no válida en ?date= cae en la de hoy (no rompe)');
  const textoApp = await (await fetch(BASE + 'app.js')).text();
  check(textoApp.includes('pickupProducts') && textoApp.includes('/api/products?date='), 'la app servida pide el catálogo con la fecha de recogida (app.js nuevo)');
  const ver = await http('GET', '/api/version');
  check(!!ver.version, `el asador sirve versión de frontend ${ver.version}`);
}

/* ───────────────────────── 2 · la pantalla, en Chrome ───────────────────────── */
let chrome = null;
async function pruebaPantalla(festivos, soloLectura) {
  seccion('2 · La pantalla de Nuevo pedido (Chrome sin ventana)');
  if (!fs.existsSync(CHROME)) throw new Error('No encuentro Chrome en ' + CHROME + ' (usa CHROME o --sin-navegador)');

  chrome = spawn(CHROME, [
    '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
    `--remote-debugging-port=${PUERTO}`, `--user-data-dir=${PERFIL}`, 'about:blank',
  ], { stdio: 'ignore', detached: false });

  let lista = null;
  for (let i = 0; i < 80; i++) {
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
  await new Promise((ok, mal) => { ws.onopen = ok; ws.onerror = () => mal(new Error('no conecta el WebSocket de Chrome')); });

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

  await enviar('Page.enable');
  await enviar('Runtime.enable');
  await enviar('Page.addScriptToEvaluateOnNewDocument', {
    source: `window.__errores = [];
      addEventListener('error', e => window.__errores.push(String(e.message) + ' @' + e.lineno));
      addEventListener('unhandledrejection', e => window.__errores.push('promesa: ' + ((e.reason && e.reason.message) || e.reason)));`,
  });
  await enviar('Page.navigate', { url: BASE });
  await espera(700);

  // Esperar a que loadAll() haya pintado el formulario con el catálogo de la fecha.
  let cargada = false;
  for (let i = 0; i < 100; i++) {
    try {
      cargada = await evaluar(`(() => {
        if (typeof orderDay === 'undefined' || !orderDay.date) return false;
        if (typeof pickupProducts === 'undefined' || !pickupProducts.length) return false;
        if (pickupProductsDate !== orderDay.date) return false;
        const input = document.getElementById('f-pickup-date');
        return !!input && input.value === orderDay.date && document.querySelectorAll('#pan-grupo .pan-row').length > 0;
      })()`);
      if (cargada) break;
    } catch (e) { /* aún cargando */ }
    await espera(250);
  }
  if (!cargada) throw new Error('La app no llegó a cargar el formulario de pedido');

  const fechaPorDefecto = siguienteValida(hoyMadrid(), festivos);
  const estadoInicial = await evaluar(`({ fecha: orderDay.date, input: document.getElementById('f-pickup-date').value, boton: document.getElementById('pickup-date-btn').textContent.trim(), catalogoFecha: pickupProductsDate, grupos: Array.from(document.querySelectorAll('#pan-tabs .pan-tab')).map(b => b.textContent.replace(/\\s+/g,' ').trim()) })`);
  check(estadoInicial.fecha === fechaPorDefecto, `al abrir, la fecha por defecto es la primera válida (${fechaPorDefecto})`);
  check(estadoInicial.input === fechaPorDefecto && estadoInicial.catalogoFecha === fechaPorDefecto, 'el catálogo de la pantalla es el de esa fecha de recogida');

  const leerPanes = async () => evaluar(`Object.fromEntries(Array.from(document.querySelectorAll('#pan-grupo .pan-row')).map(r => [r.querySelector('.pan-name').textContent.trim(), r.querySelector('.pan-price').textContent.trim()]))`);
  const leerOrden = async () => evaluar(`Array.from(document.querySelectorAll('#pan-grupo .pan-row')).map(r => r.querySelector('.pan-name').textContent.trim())`);
  const leerAsador = async () => evaluar(`Array.from(document.querySelectorAll('#product-rows tr')).map(tr => ({ n: (tr.querySelector('.pname')||{}).textContent || '', p: (tr.querySelector('td:nth-child(2)')||{}).textContent || '' }))`);

  // 2.a · la fecha por defecto (hoy 28/12/2026 -> sábado 2/1/2027): precios 2027
  let panes = await leerPanes();
  let orden = await leerOrden();
  let t = tramo(fechaPorDefecto);
  check(JSON.stringify(orden) === JSON.stringify(ORDEN_ZUAZA.map(sinSufijo)), `pestaña Zuaza con los 8 panes en su orden: ${orden.join(', ')}`);
  for (const n of ORDEN_ZUAZA) {
    check(panes[sinSufijo(n)] === euros(ZUAZA[n][t]), `al abrir (${fechaPorDefecto}): ${sinSufijo(n)} enseña ${euros(ZUAZA[n][t])} (tarifa ${t})`);
  }
  let asador = await leerAsador();
  check(asador.length > 0 && asador[0].p.trim() === euros(10.95), `el Asador no cambia: Pollo ${euros(10.95)} (leído: ${asador && asador[0] ? asador[0].p.trim() : '—'})`);

  // 2.b · elegir los panes en el borrador y añadirlos a la reserva
  await evaluar(`document.querySelector('#pan-grupo [data-pan-mas]').click()`);
  await evaluar(`document.querySelector('#pan-grupo [data-pan-mas]').click()`);
  const borrador = await evaluar(`({ total: document.getElementById('pan-draft-total').textContent.trim(), cuenta: document.getElementById('pan-draft-count').textContent.trim() })`);
  const casero = fechaPorDefecto >= '2027-01-01' ? ZUAZA['Casero Zuaza'][2027] : ZUAZA['Casero Zuaza'][2026];
  check(borrador.total === euros(casero * 2), `borrador: 2 Casero = ${euros(casero * 2)}`);
  await evaluar(`document.getElementById('btn-pan-add').click()`);
  await espera(150);
  let sub = await evaluar(`({ pan: document.getElementById('subtotal-panaderia').textContent.trim(), total: document.getElementById('total').textContent.trim(), linea: (document.querySelector('#pan-lines .pl-sub') || {}).textContent || '' })`);
  check(sub.pan === euros(casero * 2), `reserva añadida: subtotal Panadería = ${euros(casero * 2)}`);
  check(sub.total === euros(casero * 2), `total del pedido = ${euros(casero * 2)}`);
  check(sub.linea.trim() === euros(casero * 2), `línea de la reserva = ${euros(casero * 2)}`);

  // 2.c · cambiar de fecha: la pantalla y la reserva ya elegida pasan a la tarifa nueva
  const meses = ['Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio', 'Julio', 'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre'];
  const etiquetaMes = (iso) => { const [y, m] = iso.split('-'); return `${meses[Number(m) - 1]} ${y}`; };
  async function irAFecha(iso, porCalendario) {
    if (!porCalendario) {
      await evaluar(`loadOrderDay(${JSON.stringify(iso)})`);
    } else {
      await evaluar(`(() => { const p = document.getElementById('date-popup'); if (p.classList.contains('hidden')) document.getElementById('pickup-date-btn').click(); return true; })()`);
      await espera(120);
      const objetivo = etiquetaMes(iso);
      for (let i = 0; i < 36; i++) {
        const actual = await evaluar(`document.getElementById('date-month').textContent.trim()`);
        if (actual === objetivo) break;
        const [mesA, anioA] = actual.split(' ');
        const [mesO, anioO] = objetivo.split(' ');
        const va = Number(anioA) * 12 + meses.indexOf(mesA);
        const vo = Number(anioO) * 12 + meses.indexOf(mesO);
        await evaluar(`document.querySelector('${va < vo ? '#date-next' : '#date-prev'}').click()`);
        await espera(100);
      }
      const pulsado = await evaluar(`(() => { const b = document.querySelector('#date-grid button.day[data-iso=${JSON.stringify(iso)}]'); if (!b || b.disabled) return false; b.click(); return true; })()`);
      if (!pulsado) {
        // Fecha no seleccionable en el calendario (p. ej. un día pasado o un
        // jueves sin festivo): se carga igual, que es lo que hace el clic.
        console.log(`  · (el calendario no deja elegir ${iso}; se carga la fecha directamente)`);
        await evaluar(`loadOrderDay(${JSON.stringify(iso)})`);
      }
    }
    for (let i = 0; i < 100; i++) {
      const est = await evaluar(`({ d: (typeof orderDay !== 'undefined' && orderDay.date) || '', p: (typeof pickupProductsDate !== 'undefined' && pickupProductsDate) || '', i: (document.getElementById('f-pickup-date') || {}).value || '' })`);
      if (est.d === iso && est.p === iso && est.i === iso) return;
      await espera(120);
    }
    throw new Error('La pantalla no cargó la fecha ' + iso);
  }

  if (!soloLectura) {
    // El 31/12/2026 es jueves y no es festivo: se carga directamente. El 2/1/2027
    // (sábado) sí se elige en el calendario, como lo haría la operadora.
    // En --solo-lectura se salta esta parte: cargar el 31/12 crearía su jornada.
    await irAFecha('2026-12-31', false);
    panes = await leerPanes();
    for (const n of ORDEN_ZUAZA) {
      check(panes[sinSufijo(n)] === euros(ZUAZA[n][2026]), `fecha 2026-12-31: ${sinSufijo(n)} enseña ${euros(ZUAZA[n][2026])} (tarifa 2026)`);
    }
    sub = await evaluar(`({ pan: document.getElementById('subtotal-panaderia').textContent.trim(), total: document.getElementById('total').textContent.trim(), linea: (document.querySelector('#pan-lines .pl-sub') || {}).textContent || '' })`);
    check(sub.pan === euros(3.65 * 2), 'al cambiar a 31/12/2026, la reserva ya elegida se recalcula a 7,30 €');
    check(sub.total === euros(3.65 * 2), 'el total del pedido baja a 7,30 € con la fecha 31/12/2026');
    asador = await leerAsador();
    check(asador.length > 0 && asador[0].p.trim() === euros(10.95), 'el Asador sigue igual con la fecha 31/12/2026');

    await irAFecha('2027-01-02', true);
    panes = await leerPanes();
    for (const n of ORDEN_ZUAZA) {
      check(panes[sinSufijo(n)] === euros(ZUAZA[n][2027]), `fecha 2027-01-02: ${sinSufijo(n)} enseña ${euros(ZUAZA[n][2027])} (tarifa 2027)`);
    }
    sub = await evaluar(`({ pan: document.getElementById('subtotal-panaderia').textContent.trim(), total: document.getElementById('total').textContent.trim(), linea: (document.querySelector('#pan-lines .pl-sub') || {}).textContent || '' })`);
    check(sub.pan === euros(3.85 * 2), 'al volver a 2/1/2027, la reserva se recalcula a 7,70 €');
    check(sub.linea.trim() === euros(7.70), 'la línea de la reserva enseña 7,70 €');
  } else {
    console.log('  · (--solo-lectura: se salta el cambio a 31/12/2026 para no crear su jornada)');
  }

  const errs = await evaluar(`window.__errores || []`);
  check(!errs || errs.length === 0, `sin errores de JavaScript en la pantalla${errs && errs.length ? ' → ' + errs.join(' | ') : ''}`);

  // Dejar el formulario limpio (no se confirma ningún pedido desde la pantalla).
  await evaluar(`(() => { panLines = []; panDraft = {}; renderPanLines(); renderPanForm(); recalc(); return true; })()`);
  ws.close();
  try { chrome.kill(); } catch (e) { /* ya cerrado */ }
  chrome = null;
}

/* ───────────────────────── 3 · pedidos de prueba ───────────────────────── */
async function pruebaPedidos() {
  seccion('3 · Pedidos de prueba: lo que se cobra y lo que queda guardado');
  const cat2026 = (await catalogo('2026-12-31')).products;
  const cat2027 = (await catalogo('2027-01-02')).products;
  const idDe = (lista, nombre) => { const p = lista.find((x) => x.name === nombre); if (!p) throw new Error('No existe el producto ' + nombre); return p.id; };
  const ids = {
    casero: idDe(cat2027, 'Casero Zuaza'),
    txoripan: idDe(cat2027, 'Txoripan Zuaza'),
    txapata: idDe(cat2027, 'Txapata Tahona'),
    mediterranea: idDe(cat2027, 'Mediterránea'),
    pollo: idDe(cat2027, 'Pollo'),
    integral: idDe(cat2027, 'Integral Zuaza'),
  };
  const items = [
    { product_id: ids.casero, qty: 2 },
    { product_id: ids.txoripan, qty: 1 },
    { product_id: ids.txapata, qty: 1 },
    { product_id: ids.mediterranea, qty: 1 },
    { product_id: ids.pollo, qty: 1 },
  ];
  const lineasEsperadas = (t) => ([
    ['Casero Zuaza', ZUAZA['Casero Zuaza'][t], 2],
    ['Txoripan Zuaza', ZUAZA['Txoripan Zuaza'][t], 1],
    ['Txapata Tahona', TAHONA['Txapata Tahona'], 1],
    ['Mediterránea', PANMALATO['Mediterránea'], 1],
    ['Pollo', 10.95, 1],
  ]);
  const totalEsperado = (t) => lineasEsperadas(t).reduce((s, [, u, q]) => s + u * q, 0);

  // Foto de pedidos reales de un día pasado, para comprobar que no se tocan.
  const antesReales = JSON.stringify((await http('GET', '/api/orders?date=2026-12-27')).orders);

  // Stock del Asador antes (el día 02/01/2027 ya existe; el 31/12/2026 se crea al consultarlo).
  const dia2026 = await http('GET', '/api/day/current?date=2026-12-31');
  const dia2027 = await http('GET', '/api/day/current?date=2027-01-02');
  const stockDe = (dia, pid) => { const s = (dia.stock || []).find((x) => x.product_id === pid); return s ? s.remaining_qty : null; };
  const pollo2026Antes = stockDe(dia2026, ids.pollo);
  const pollo2027Antes = stockDe(dia2027, ids.pollo);

  const creados = [];
  try {
    // Pedido A · 2026-12-31 (jueves declarado festivo temporalmente)
    const a = await http('POST', '/api/orders', {
      name: NOMBRE_PRUEBA + '-A', phone: '', pickup_time: '13:00', pickup_date: '2026-12-31',
      operator_name: 'Malato', observation: 'PRUEBA TEMPORAL D-429 (se borra)', items,
    });
    creados.push(a.order.id);
    check(a.order.pickup_date === '2026-12-31', 'pedido A: recogida guardada 2026-12-31');
    check(igual(a.order.total, totalEsperado(2026)), `pedido A (31/12/2026): total ${euros(a.order.total)} = ${euros(totalEsperado(2026))}`);
    for (const [nombre, unit, qty] of lineasEsperadas(2026)) {
      const l = a.order.items.find((i) => i.name === nombre);
      check(l && igual(l.unit_price, unit) && l.qty === qty && igual(l.subtotal, unit * qty), `pedido A: ${nombre} × ${qty} a ${euros(unit)} (unit_price ${l ? l.unit_price : '—'})`);
    }
    const aGet = (await http('GET', '/api/orders/' + a.order.id)).order;
    check(igual(aGet.total, totalEsperado(2026)) && aGet.items.filter((i) => i.name === 'Casero Zuaza').every((i) => igual(i.unit_price, 3.65)), 'pedido A: GET /api/orders/:id devuelve total y unit_price de 2026');
    const lista2026 = await http('GET', '/api/orders?date=2026-12-31');
    check(lista2026.orders.some((o) => o.id === a.order.id && igual(o.total, totalEsperado(2026))), 'pedido A: aparece en /api/orders?date=2026-12-31');

    // Pedido B · 2027-01-02 (sábado)
    const b = await http('POST', '/api/orders', {
      name: NOMBRE_PRUEBA + '-B', phone: '', pickup_time: '13:00', pickup_date: '2027-01-02',
      operator_name: 'Malato', observation: 'PRUEBA TEMPORAL D-429 (se borra)', items,
    });
    creados.push(b.order.id);
    check(b.order.pickup_date === '2027-01-02', 'pedido B: recogida guardada 2027-01-02');
    check(igual(b.order.total, totalEsperado(2027)), `pedido B (02/01/2027): total ${euros(b.order.total)} = ${euros(totalEsperado(2027))}`);
    for (const [nombre, unit, qty] of lineasEsperadas(2027)) {
      const l = b.order.items.find((i) => i.name === nombre);
      check(l && igual(l.unit_price, unit) && l.qty === qty, `pedido B: ${nombre} × ${qty} a ${euros(unit)} (unit_price ${l ? l.unit_price : '—'})`);
    }
    const bGet = (await http('GET', '/api/orders/' + b.order.id)).order;
    check(igual(bGet.total, totalEsperado(2027)) && bGet.items.filter((i) => i.name === 'Casero Zuaza').every((i) => igual(i.unit_price, 3.85)), 'pedido B: GET /api/orders/:id devuelve total y unit_price de 2027');
    const lista2027 = await http('GET', '/api/orders?date=2027-01-02');
    check(lista2027.orders.some((o) => o.id === b.order.id && igual(o.total, totalEsperado(2027))), 'pedido B: aparece en /api/orders?date=2027-01-02');

    // Editar B: se añade un pan nuevo (Integral ×2). Las líneas ya pedidas conservan
    // su precio; la nueva se cobra a la tarifa de la fecha de recogida (3,45).
    const bEdit = await http('PUT', '/api/orders/' + b.order.id, {
      pickup_time: '14:00',
      items: [...items, { product_id: ids.integral, qty: 2 }],
    });
    const totalEdit = totalEsperado(2027) + 3.45 * 2;
    check(igual(bEdit.order.total, totalEdit), `al editar B y añadir 2 Integral: total ${euros(bEdit.order.total)} = ${euros(totalEdit)}`);
    const caseroEdit = bEdit.order.items.find((i) => i.name === 'Casero Zuaza');
    const integralEdit = bEdit.order.items.find((i) => i.name === 'Integral Zuaza');
    check(caseroEdit && igual(caseroEdit.unit_price, 3.85) && caseroEdit.qty === 2, 'al editar B: el Casero ya pedido conserva 3,85 € y su cantidad');
    check(integralEdit && igual(integralEdit.unit_price, 3.45) && integralEdit.qty === 2, 'al editar B: el Integral nuevo se cobra a 3,45 € (tarifa de la recogida 2/1/2027)');

    // Stock del Asador descontado y los pedidos reales intactos.
    const ahora2027 = await http('GET', '/api/day/current?date=2027-01-02');
    check(stockDe(ahora2027, ids.pollo) === pollo2027Antes - 1, `stock: el Pollo del 2/1/2027 baja de ${pollo2027Antes} a ${stockDe(ahora2027, ids.pollo)}`);
    const despuesReales = JSON.stringify((await http('GET', '/api/orders?date=2026-12-27')).orders);
    check(despuesReales === antesReales, 'los pedidos reales del 27/12/2026 no han cambiado (ni precio ni total)');
    const dia2026Despues = await http('GET', '/api/day/current?date=2026-12-31');
    check(stockDe(dia2026Despues, ids.pollo) === pollo2026Antes - 1, `stock: el Pollo del 31/12/2026 baja de ${pollo2026Antes} a ${stockDe(dia2026Despues, ids.pollo)}`);

    // Limpieza: borrar los pedidos de prueba (y comprobar que el stock vuelve).
    for (const id of creados.splice(0).reverse()) {
      await http('DELETE', '/api/orders/' + id, undefined, { admin: true });
    }
    const tras2026 = await http('GET', '/api/orders?date=2026-12-31');
    const tras2027 = await http('GET', '/api/orders?date=2027-01-02');
    check(!tras2026.orders.some((o) => o.name.startsWith(NOMBRE_PRUEBA)), 'limpieza: no queda el pedido de prueba del 31/12/2026');
    check(!tras2027.orders.some((o) => o.name.startsWith(NOMBRE_PRUEBA)), 'limpieza: no queda el pedido de prueba del 2/1/2027');
    const fin2027 = await http('GET', '/api/day/current?date=2027-01-02');
    check(stockDe(fin2027, ids.pollo) === pollo2027Antes, `limpieza: el stock del Pollo del 2/1/2027 vuelve a ${pollo2027Antes}`);
    const fin2026 = await http('GET', '/api/day/current?date=2026-12-31');
    check(stockDe(fin2026, ids.pollo) === pollo2026Antes, `limpieza: el stock del Pollo del 31/12/2026 vuelve a ${pollo2026Antes}`);
  } finally {
    // Si algo falló antes de tiempo, borrar igualmente lo creado.
    for (const id of creados.splice(0).reverse()) {
      try { await http('DELETE', '/api/orders/' + id, undefined, { admin: true }); } catch (e) { errores.push('No se pudo borrar el pedido de prueba ' + id + ': ' + e.message); }
    }
  }
}

/* ───────────────────────────── orquestación ───────────────────────────── */
let festivoTemporalId = null;
let festivos = [];
try {
  console.log(`Prueba del asador por FECHA DE RECOGIDA (D-429) · ${BASE}`);
  console.log(`Modo: ${SOLO_LECTURA ? 'solo lectura (sin pedidos ni festivos)' : 'completo (pedido de prueba que se borra)'}${SIN_NAVEGADOR ? ' · sin navegador' : ''}`);
  const salud = await http('GET', '/api/health');
  check(!!salud.ok, 'el asador responde /api/health');

  if (!SOLO_LECTURA) await entrarAdmin();

  await pruebaCatalogo();

  const hs = await http('GET', '/api/holidays');
  festivos = (hs.holidays || []).map((h) => h.date);

  // La pantalla se prueba ANTES de crear el festivo temporal, para reproducir el
  // caso de la dueña: hoy (28/12/2026) la primera fecha válida es el sábado
  // 2/1/2027 y Panadería debe enseñar ya los precios de 2027. El 31/12/2026 se
  // carga directamente (es jueves y sin festivo no sale en el calendario).
  if (!SIN_NAVEGADOR) await pruebaPantalla(festivos, SOLO_LECTURA);
  else console.log('\n2 · Pantalla: omitida (--sin-navegador)');

  if (!SOLO_LECTURA && !festivos.includes('2026-12-31')) {
    const r = await http('POST', '/api/holidays', { date: '2026-12-31', name: 'PRUEBA-FECHAS (temporal D-429)' }, { admin: true });
    const nuevo = (r.holidays || []).find((h) => h.date === '2026-12-31' && h.name === 'PRUEBA-FECHAS (temporal D-429)');
    festivoTemporalId = nuevo ? nuevo.id : null;
    festivos = (r.holidays || []).map((h) => h.date);
    check(!!festivoTemporalId, 'festivo temporal 2026-12-31 creado para poder probar la recogida de ese día');
  }

  if (!SOLO_LECTURA) await pruebaPedidos();
  else console.log('\n3 · Pedidos: omitidos (--solo-lectura)');
} catch (e) {
  fallos++;
  errores.push(e && e.stack ? e.stack : String(e));
  console.log('\n✗ ERROR: ' + (e && e.message ? e.message : e));
} finally {
  if (festivoTemporalId) {
    try {
      await http('DELETE', '/api/holidays/' + festivoTemporalId, undefined, { admin: true });
      const hs = await http('GET', '/api/holidays');
      const queda = (hs.holidays || []).some((h) => h.date === '2026-12-31' && h.name === 'PRUEBA-FECHAS (temporal D-429)');
      check(!queda, 'limpieza: el festivo temporal 2026-12-31 se ha quitado');
    } catch (e) {
      errores.push('No se pudo quitar el festivo temporal: ' + e.message);
      console.log('  ✗ ERROR al quitar el festivo temporal: ' + e.message);
    }
  }
  if (chrome) { try { chrome.kill(); } catch (e) { /* ya cerrado */ } }
  try { fs.rmSync(PERFIL, { recursive: true, force: true }); } catch (e) { /* perfil temporal */ }
  if (token) { try { await http('POST', '/api/admin/logout', undefined, { admin: true }); } catch (e) { /* sesión caducada */ } }
}

seccion('Resultado');
if (errores.length) errores.forEach((e) => console.log('  · ' + e));
console.log(`  ${total - fallos}/${total} comprobaciones bien` + (fallos ? ` · ${fallos} FALLO(S)` : ' · TODO BIEN'));
if (!SOLO_LECTURA) console.log('  Nota: borrar los pedidos de prueba no reinicia next_order_number de esos días.');
process.exit(fallos ? 1 : 0);
