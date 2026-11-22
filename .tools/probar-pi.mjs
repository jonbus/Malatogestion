/* Prueba de la pantalla contra la app de la Pi, con sus datos de verdad.
   No crea, no tickea y no borra nada: solo lee /api/estado y pinta.
   Conduce Chrome sin ventana por el protocolo de depuración (CDP).

   node .tools/probar-pi.mjs
   BASE=http://otra:3001/ node .tools/probar-pi.mjs
*/

const PUERTO = 9333;
const PAGINA = (process.env.BASE || 'http://100.120.34.2:3001/').replace(/\/?$/, '/');
const CHROME = process.env.CHROME || 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const PERFIL = process.env.TEMP + '\\dsh-cdp-notas';

import { spawn } from 'node:child_process';
import { setTimeout as espera } from 'node:timers/promises';

const chrome = spawn(CHROME, [
  '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
  `--remote-debugging-port=${PUERTO}`, `--user-data-dir=${PERFIL}`, 'about:blank'
], { stdio: 'ignore', detached: false });

let salida = {};
try {
  /* esperar al endpoint de depuración */
  let lista = null;
  for (let i = 0; i < 40; i++) {
    try {
      const r = await fetch(`http://127.0.0.1:${PUERTO}/json/list`);
      lista = await r.json();
      if (lista.some(t => t.type === 'page')) break;
    } catch (e) { /* todavía no */ }
    await espera(250);
  }
  if (!lista) throw new Error('Chrome no abrió la depuración');
  const destino = lista.find(t => t.type === 'page');
  const ws = new WebSocket(destino.webSocketDebuggerUrl);
  await new Promise((ok, mal) => { ws.onopen = ok; ws.onerror = () => mal(new Error('no conecta el WebSocket')); });

  let id = 0;
  const pend = new Map();
  ws.onmessage = e => {
    const m = JSON.parse(e.data);
    if (m.id && pend.has(m.id)) { const p = pend.get(m.id); pend.delete(m.id); m.error ? p.mal(new Error(JSON.stringify(m.error))) : p.ok(m.result); }
  };
  const enviar = (method, params) => new Promise((ok, mal) => {
    const n = ++id; pend.set(n, { ok, mal });
    ws.send(JSON.stringify({ id: n, method, params: params || {} }));
  });
  const evaluar = async expr => {
    const r = await enviar('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
    return r.result.value;
  };
  const listo = async () => {
    for (let i = 0; i < 40; i++) {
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

  await enviar('Page.navigate', { url: PAGINA });
  await espera(800);
  await listo();

  /* 0 · la puerta con contraseña sigue puesta */
  salida.puertaPuesta = await evaluar(
    `(() => { const p = document.getElementById('puerta-clave'); 
             return !!p && getComputedStyle(p).display !== 'none'; })()`);

  /* se pasa la puerta como lo haría alguien que ya entró (localStorage) */
  await evaluar(`localStorage.setItem('malato-entrado', '1')`);
  await enviar('Page.reload', {});
  await espera(800);
  await listo();

  /* 1 · entrar como coordinación 2 y abrir el calendario, SIN fichar */
  for (let i = 0; i < 40; i++) {
    if (await evaluar(`typeof cargar === 'function'`)) break;
    await espera(250);
  }
  const res = await evaluar(`(async () => {
    const r = {};
    quien = { puesto: 'coordinacion', numero: 2, id: 'co2' };
    document.getElementById('login').hidden = true;
    document.getElementById('app').hidden = false;
    await cargar();                       /* leer /api/estado: no escribe nada */
    r.notasEnApi = (notas || []).length;
    r.version = (typeof VERSION !== 'undefined') ? VERSION : '';
    tab = 'calendario';
    fechaSel = DIA;
    pinta();
    const botones = [...document.querySelectorAll('#cuerpo button')];
    const b = botones.find(x => /Notas/.test(x.textContent || ''));
    if (!b) return Object.assign(r, { error: 'no sale el botón Notas' });
    b.click();                            /* el botón, no la función */
    await new Promise(ok => setTimeout(ok, 300));
    const h = document.getElementById('cuerpo').innerHTML;
    r.bloque = /Notas ·/.test(h);
    r.titulo = (h.match(/Notas · [^<]+/) || [''])[0];
    r.filas = document.querySelectorAll('.nota-fila').length;
    r.casillas = document.querySelectorAll('.nota-caja').length;
    r.tienePrueba = h.includes('Prueba');
    r.tienePuertaEntrada = h.includes('Puerta entrada');
    r.etiqueta28oct = /del 28 de octubre/.test(h);
    r.metaPersonal = h.includes('personal · Coordinación');
    r.metaGeneral = h.includes('>general<') || /class="nota-meta">general/.test(h);
    r.hechas = document.querySelectorAll('.nota-fila.hecha').length;
    r.errores = window.__errores || [];
    return r;
  })()`);
  salida = Object.assign(salida, res);

  /* 2 · mañana: la general se arrastra, la personal también */
  const manana = await evaluar(`(async () => {
    const d = new Date(fechaSel + 'T12:00:00'); d.setDate(d.getDate() + 1);
    const M = d.toLocaleDateString('en-CA');
    const r = {};
    fechaSel = M; pinta();
    const h = document.getElementById('cuerpo').innerHTML;
    r.bloqueManana = /Notas ·/.test(h);
    r.pruebaManana = h.includes('Prueba');
    r.puertaManana = h.includes('Puerta entrada');
    r.etiquetasManana = (h.match(/de ayer/g) || []).length;
    return r;
  })()`);
  salida.manana = manana;

  /* 3 · el alta de un encargo con varios productos, SIN guardar nada */
  const enc = await evaluar(`(async () => {
    const r = {};
    const espera = ms => new Promise(ok => setTimeout(ok, ms));
    const boton = re => [...document.querySelectorAll('#cuerpo button')]
        .find(x => re.test((x.textContent || '').trim()));
    tab = 'calendario'; fechaSel = DIA; pinta();
    const p = boton(/Encargos/);
    if (!p) return { error: 'no sale la pestaña Encargos' };
    p.click(); await espera(250);
    const z = boton(/^Zuaza$/);
    if (!z) return { error: 'no sale el botón Zuaza' };
    z.click(); await espera(250);
    const lineas = () => document.querySelectorAll('.enc-linea');
    r.lineas = lineas().length;
    r.selects = document.querySelectorAll('.enc-linea select').length;
    r.botonOtro = !!boton(/otro producto/);
    if (r.botonOtro) { boton(/otro producto/).click(); await espera(250); }
    r.lineasConDos = lineas().length;
    r.selectsConDos = document.querySelectorAll('.enc-linea select').length;
    /* y se cierra el formulario sin guardar: no se manda nada */
    if (typeof abrirCal === 'function') { abrirCal('encargos'); }
    return r;
  })()`);
  salida.encargos = enc;

  /* 4 · el lunes de coordinación trae la tarea de los encargos de la semana */
  const lunes = await evaluar(`(async () => {
    const r = {};
    const d = new Date(DIA + 'T12:00:00');
    const w = (d.getDay() + 6) % 7;              /* 0 = lunes */
    d.setDate(d.getDate() + ((7 - w) % 7));      /* el lunes de esta semana */
    const M = d.toLocaleDateString('en-CA');
    tab = 'dia'; fechaSel = M; pinta();
    await new Promise(ok => setTimeout(ok, 250));
    const h = document.getElementById('cuerpo').innerHTML;
    r.dia = M;
    r.cabecera = /Lo de hoy · Lunes/.test(h);
    r.tarea = h.includes('Guardar los encargos de la semana');
    r.nota = h.includes('no se arrastran');
    return r;
  })()`);
  salida.lunes = lunes;

  /* 5 · ¿ha escrito algo sin querer? el estado no debe haber cambiado */
  const antes = await fetch(PAGINA + 'api/estado').then(r => r.json());
  salida.versionEstado = antes.version;
  salida.notasServidor = antes.notas.length;
  salida.encargosServidor = antes.encargosFecha.length;
} catch (e) {
  salida.excepcion = String(e && e.message || e);
} finally {
  chrome.kill();
}

console.log(JSON.stringify(salida, null, 1));

const fallos = [];
if (salida.excepcion) fallos.push('excepción: ' + salida.excepcion);
if (salida.puertaPuesta !== true) fallos.push('la puerta con contraseña no sale');
if (salida.bloque !== true) fallos.push('no sale el bloque Notas');
if (!salida.filas) fallos.push('no hay filas de notas');
if (salida.casillas !== salida.filas) fallos.push('faltan casillas');
if (!salida.tienePrueba) fallos.push('no sale la nota «Prueba»');
if (!salida.tienePuertaEntrada) fallos.push('no sale la nota «Puerta entrada»');
if (!salida.etiqueta28oct) fallos.push('la nota del 28 de octubre no dice su origen');
if (!salida.metaPersonal) fallos.push('la personal no dice de qué puesto es');
if (!salida.manana || salida.manana.bloqueManana !== true) fallos.push('mañana no sale el bloque');
if (!salida.manana || !salida.manana.pruebaManana) fallos.push('la general no se arrastra a mañana');
if (!salida.encargos || salida.encargos.error) fallos.push('encargos: ' + (salida.encargos && salida.encargos.error || 'no se pudo abrir'));
if (salida.encargos && salida.encargos.lineas !== 1) fallos.push('el formulario no empieza con un producto');
if (salida.encargos && salida.encargos.lineasConDos !== 2) fallos.push('«+ otro producto» no añade la segunda línea');
if (salida.encargos && salida.encargos.selectsConDos !== 2) fallos.push('faltan los desplegables de producto');
if (!salida.lunes || salida.lunes.cabecera !== true) fallos.push('el lunes de coordinación no sale');
if (!salida.lunes || salida.lunes.tarea !== true) fallos.push('falta la tarea de los encargos de la semana');
if (!salida.lunes || salida.lunes.nota !== true) fallos.push('la tarea de los encargos no lleva su nota');
if (salida.errores && salida.errores.length) fallos.push('errores JS: ' + salida.errores.join(' | '));

console.log(fallos.length ? '\n   FALLOS: ' + fallos.join(' | ') : '\n   TODO BIEN');
process.exit(fallos.length ? 1 : 0);
