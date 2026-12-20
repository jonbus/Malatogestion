/* Prueba automática de la demo de turnos (Chrome headless por CDP).
   Uso:  node docs/turnos/prueba-demo.mjs [url]
   Por defecto abre el HTML directamente con file:// (sin servidor). */
import { spawn } from 'node:child_process';
import { setTimeout as espera } from 'node:timers/promises';
import { pathToFileURL, fileURLToPath } from 'node:url';
import path from 'node:path';
import fs from 'node:fs';

const AQUI = path.dirname(fileURLToPath(import.meta.url));
const HTML = path.join(AQUI, 'demo-turnos.html');
const URL_BASE = process.argv[2] || pathToFileURL(HTML).href;
const PUERTO = 9335;
const CHROME = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const PERFIL = process.env.TEMP + '\\dsh-prueba-turnos-' + Date.now();

const chrome = spawn(CHROME, [
  '--headless=new', '--disable-gpu', '--no-sandbox', '--no-first-run',
  `--remote-debugging-port=${PUERTO}`, `--user-data-dir=${PERFIL}`, 'about:blank'
], { stdio: 'ignore' });

let fallos = 0, pruebas = 0;
function ok(cond, nombre, extra) {
  pruebas++;
  if (cond) console.log('  ok   ' + nombre);
  else { fallos++; console.log('  FALLA ' + nombre + (extra !== undefined ? '  -> ' + JSON.stringify(extra) : '')); }
}

try {
  let lista = null;
  for (let i = 0; i < 50; i++) {
    try { lista = await (await fetch(`http://127.0.0.1:${PUERTO}/json/list`)).json(); } catch (e) { /* */ }
    if (lista && lista.some(t => t.type === 'page')) break;
    await espera(200);
  }
  const destino = lista.find(t => t.type === 'page');
  const ws = new WebSocket(destino.webSocketDebuggerUrl);
  await new Promise((ok2, mal) => { ws.onopen = ok2; ws.onerror = () => mal(new Error('ws')); });
  let id = 0; const pend = new Map(); const errores = [];
  ws.onmessage = e => {
    const m = JSON.parse(e.data);
    if (m.id && pend.has(m.id)) { const p = pend.get(m.id); pend.delete(m.id); m.error ? p.mal(new Error(JSON.stringify(m.error))) : p.ok(m.result); }
    if (m.method === 'Runtime.exceptionThrown') errores.push('excepción: ' + (m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text));
    if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') errores.push('console.error: ' + m.params.args.map(a => a.value || a.description).join(' '));
  };
  const enviar = (method, params) => new Promise((ok2, mal) => {
    const n = ++id; pend.set(n, { ok: ok2, mal }); ws.send(JSON.stringify({ id: n, method, params: params || {} }));
  });
  await enviar('Page.enable');
  await enviar('Runtime.enable');
  await enviar('Emulation.setDeviceMetricsOverride', { width: 390, height: 900, deviceScaleFactor: 2, mobile: true });

  async function ir(url) {
    // pasar por about:blank para que un cambio de solo-hash recargue de verdad
    await enviar('Page.navigate', { url: 'about:blank' });
    await espera(120);
    await enviar('Page.navigate', { url });
    await espera(900);
  }
  async function ev(expr) {
    const r = await enviar('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true });
    if (r.exceptionDetails) throw new Error('eval: ' + (r.exceptionDetails.exception?.description || r.exceptionDetails.text));
    return r.result.value;
  }
  const snapshot = `(() => {
    const $$ = s => Array.from(document.querySelectorAll(s));
    const filas = $$('#tabla tbody tr:not(.sep)');
    return {
      titulo: document.querySelector('#titulo-semana').textContent.replace(/\\s+/g,' ').trim(),
      pills: document.querySelector('#pills-semana').textContent.replace(/\\s+/g,' ').trim(),
      filas: filas.map(tr => ({
        p: tr.querySelector('.pnom').textContent,
        marca: (tr.querySelector('.marca') || {}).textContent || '',
        celdas: Array.from(tr.querySelectorAll('.celda')).map(b => b.textContent.replace(/\\s+/g,' ').trim()),
        fd: tr.children[8].textContent, m: tr.children[9].textContent, t: tr.children[10].textContent, total: tr.children[11].textContent,
        editadas: tr.querySelectorAll('.celda.editada').length
      })),
      pie: $$('#tabla tfoot tr.pie td').map(td => td.textContent.replace(/\\s+/g,' ').trim()),
      cards: $$('.rcard').length,
      resumenTotal: document.querySelector('#resumen-total').textContent.replace(/\\s+/g,' ').trim(),
      dlgAbierto: document.querySelector('#dlg-editor').open,
      edTitulo: document.querySelector('#ed-titulo').textContent,
      edTurno: document.querySelector('#ed-turno').value,
      edHoras: document.querySelector('#ed-horas').value,
      edIni1: document.querySelector('#ed-ini1').value, edFin1: document.querySelector('#ed-fin1').value,
      edIni2: document.querySelector('#ed-ini2').value, edFin2: document.querySelector('#ed-fin2').value,
      edT2Oculta: document.querySelector('#fila-t2').hidden,
      edNota: document.querySelector('#ed-nota').value,
      edPreview: document.querySelector('#ed-prev-celda').textContent.replace(/\\s+/g,' ').trim(),
      edPrevTxt: document.querySelector('#ed-prev-txt').textContent.replace(/\\s+/g,' ').trim(),
      edBorrarOculta: document.querySelector('#ed-borrar').hidden,
      toast: document.querySelector('#toast').textContent,
      toastVisible: document.querySelector('#toast').classList.contains('visible'),
      bodyClases: document.body.className,
      avisoYo: !document.querySelector('#aviso-yo').hidden,
      avisoSolo: !document.querySelector('#aviso-solo').hidden,
      avisoYoTxt: document.querySelector('#aviso-yo-txt').textContent.replace(/\\s+/g,' ').trim(),
      selSemana: document.querySelector('#sel-semana').value,
      selSemanaTxt: document.querySelector('#sel-semana').selectedOptions[0]?.textContent || '',
      almacen: localStorage.getItem('malato.turnos.demo.v1'),
      scrollLeft: document.querySelector('#scroll').scrollLeft
    };
  })()`;

  const clic = (sel) => ev(`(() => { const b = document.querySelector(${JSON.stringify(sel)}); if (!b) return 'no existe'; b.click(); return 'ok'; })()`);
  const celda = (pi, di) => `#tabla .celda[data-pi="${pi}"][data-di="${di}"]`;
  const esperar = () => espera(120);

  console.log('URL:', URL_BASE);

  // ---------- 1 · arranque y datos reales ----------
  await ir(URL_BASE);
  let s = await ev(snapshot);
  ok(s.filas.length === 6, '6 filas (OP 1-3, COORD 1-2, YO)', s.filas.length);
  ok(s.filas.every(f => f.celdas.length === 7), '7 días por fila');
  ok(s.filas[0].p === 'OP 1' && s.filas[0].marca === 'FD', 'OP 1 con marca FD');
  ok(s.filas[0].total === '18,50' && s.filas[1].total === '11,50' && s.filas[2].total === '16,00', 'totales OP: 18,50 / 11,50 / 16,00', s.filas.slice(0,3).map(f=>f.total));
  ok(s.filas[3].total === '35,50' && s.filas[4].total === '14,50', 'totales COORD: 35,50 / 14,50', s.filas.slice(3,5).map(f=>f.total));
  ok(s.filas[5].p === 'YO' && s.filas[5].total === '7,00', 'fila YO con 7,00 h', s.filas[5].total);
  ok(s.filas[0].fd === '14,50' && s.filas[0].m === '0,00' && s.filas[0].t === '4,00', 'reparto OP 1: FD 14,50 · M 0,00 · T 4,00', [s.filas[0].fd, s.filas[0].m, s.filas[0].t]);
  ok(s.filas[1].m === '11,50', 'OP 2: M 11,50');
  ok(s.filas[2].t === '16,00', 'OP 3: T 16,00');
  ok(s.filas[3].fd === '13,00' && s.filas[3].m === '22,50', 'COORD 1: FD 13,00 · M 22,50');
  ok(s.filas[4].fd === '7,00' && s.filas[4].m === '7,50', 'COORD 2: FD 7,00 · M 7,50');
  ok(s.pie[0].startsWith('11,50') && s.pie[0].includes('2 personas') && s.pie[6].startsWith('23,50') && s.pie[6].includes('3 personas'), 'total por día: lun 11,50 (2) · dom 23,50 (3)', [s.pie[0], s.pie[6]]);
  ok(s.pie[7] === '41,50' && s.pie[8] === '41,50' && s.pie[9] === '20,00' && s.pie[10] === '103,00', 'totales semana: 41,50 / 41,50 / 20,00 / 103,00', s.pie.slice(7));
  ok(s.filas[0].celdas[0].includes('17,30-21,30') && s.filas[0].celdas[0].includes('4,00'), 'casilla OP1 lunes: 17,30-21,30 + 4,00 h', s.filas[0].celdas[0]);
  ok(s.filas[0].celdas[6].includes('9-15') && s.filas[0].celdas[6].includes('17-21,30') && s.filas[0].celdas[6].includes('10,50') && s.filas[0].celdas[6].includes('partido'), 'OP1 domingo: partido 9-15 + 17-21,30 = 10,50', s.filas[0].celdas[6]);
  ok(s.filas[1].celdas[6].includes('libre'), 'OP2 domingo: libre', s.filas[1].celdas[6]);
  ok(s.cards === 6, '6 tarjetas de resumen', s.cards);
  ok(s.titulo.startsWith('Semana 1') && s.titulo.includes('15/06'), 'título Semana 1 · 15/06 – 21/06', s.titulo);
  ok(s.pills.includes('103,00 h') && s.pills.includes('datos originales'), 'pills: total y datos originales', s.pills);
  ok(s.filas.every(f => f.editadas === 0), 'ninguna casilla editada al arrancar');

  // ---------- 2 · editar: cambiar un turno a libre y recálculo ----------
  await clic(celda(1, 1)); await esperar();
  s = await ev(snapshot);
  ok(s.dlgAbierto, 'la casilla OP 2 · martes abre el editor');
  ok(s.edTitulo === 'OP 2 · MARTES', 'título del editor: OP 2 · MARTES', s.edTitulo);
  ok(s.edTurno === 'm12' && s.edIni1 === '11:30' && s.edFin1 === '14:30' && s.edHoras === '3,00', 'editor carga el turno real 11:30–14:30 · 3,00 h', [s.edTurno, s.edIni1, s.edFin1, s.edHoras]);
  ok(s.edPreview.includes('11,30-14,30') && s.edPrevTxt.includes('11,50'), 'vista previa con horario y total actual', s.edPreview + ' / ' + s.edPrevTxt);
  await ev(`(() => { const s = document.querySelector('#ed-turno'); s.value='__libre__'; s.dispatchEvent(new Event('change',{bubbles:true})); })()`);
  await esperar();
  s = await ev(snapshot);
  ok(s.edPreview.includes('libre') && s.edPreview.includes('0,00'), 'al elegir libre, la vista previa cambia', s.edPreview);
  ok(s.edPrevTxt.includes('8,50') && s.edPrevTxt.includes('→'), 'la vista previa avisa del nuevo total 8,50', s.edPrevTxt);
  ok(await ev(`document.querySelector('#bloque-trabajo').hidden === true`), 'se oculta el bloque de horario al elegir libre');
  await clic('#ed-guardar'); await esperar();
  s = await ev(snapshot);
  ok(!s.dlgAbierto, 'Guardar cierra el editor');
  ok(s.filas[1].total === '8,50' && s.filas[1].m === '8,50', 'OP 2 baja a 8,50 h y M 8,50', [s.filas[1].total, s.filas[1].m]);
  ok(s.pie[10] === '100,00' && s.pie[1].startsWith('4,00') && s.pie[1].includes('1 persona'), 'total semana 100,00 y martes 4,00 con 1 persona', [s.pie[10], s.pie[1]]);
  ok(s.filas[1].editadas === 1, 'la casilla queda marcada como editada');
  ok(s.pills.includes('1 cambio en esta semana'), 'pill de cambios: 1', s.pills);
  ok(s.filas[1].celdas[1].includes('libre') && s.filas[1].celdas[1].includes('0,00'), 'la casilla muestra libre y 0,00', s.filas[1].celdas[1]);
  ok(s.almacen && s.almacen.includes('"libre"'), 'se guardó en localStorage', (s.almacen || '').slice(0, 60));
  ok(s.toast.includes('totales recalculados'), 'toast de guardado', s.toast);
  // la tabla no se ha desplazado
  ok(s.scrollLeft === 0, 'scroll horizontal intacto');

  // ---------- 3 · persistencia tras recargar ----------
  await ir(URL_BASE);
  s = await ev(snapshot);
  ok(s.filas[1].total === '8,50', 'tras recargar sigue en 8,50 h (localStorage)', s.filas[1].total);
  ok(s.filas[1].editadas === 1, 'tras recargar la casilla sigue marcada como editada');

  // ---------- 4 · editar horas a mano y elegir presets ----------
  await clic(celda(2, 1)); await esperar();   // OP 3 martes: 17:30-21:30 · 4,00
  s = await ev(snapshot);
  ok(s.edTurno === 't2' && s.edHoras === '4,00', 'OP 3 martes carga tarde 17:30–21:30 · 4,00', [s.edTurno, s.edHoras]);
  await ev(`(() => { const h = document.querySelector('#ed-horas'); h.value='4,50'; h.dispatchEvent(new Event('input',{bubbles:true})); })()`);
  await esperar();
  s = await ev(snapshot);
  ok(s.edPreview.includes('4,50') && s.edPrevTxt.includes('16,50'), 'cambiar horas a 4,50 sube OP 3 a 16,50 en la vista previa', [s.edPreview, s.edPrevTxt]);
  ok(await ev(`document.querySelector('#ed-ayuda').textContent.includes('dura')`), 'el editor avisa de que el horario dura 4,00 h');
  await clic('#ed-guardar'); await esperar();
  s = await ev(snapshot);
  ok(s.filas[2].total === '16,50' && s.filas[2].t === '16,50', 'OP 3 queda en 16,50 h (T 16,50)', [s.filas[2].total, s.filas[2].t]);
  ok(s.pie[10] === '100,50', 'total semana 100,50', s.pie[10]);

  // ---------- 5 · añadir un turno partido a una casilla libre ----------
  await clic(celda(1, 0)); await esperar();   // OP 2 lunes: libre
  s = await ev(snapshot);
  ok(s.edTurno === '__libre__' && await ev(`document.querySelector('#bloque-trabajo').hidden`), 'OP 2 lunes (libre) abre con el bloque de trabajo oculto');
  await ev(`(() => { const s = document.querySelector('#ed-turno'); s.value='p1'; s.dispatchEvent(new Event('change',{bubbles:true})); })()`);
  await esperar();
  s = await ev(snapshot);
  ok(s.edIni1 === '09:00' && s.edFin1 === '15:00' && s.edIni2 === '17:00' && s.edFin2 === '21:30' && !s.edT2Oculta, 'preset partido p1 carga los dos tramos', [s.edIni1, s.edFin1, s.edIni2, s.edFin2, s.edT2Oculta]);
  ok(s.edHoras === '10,50', 'preset partido pone 10,50 h', s.edHoras);
  ok(s.edPreview.includes('9-15') && s.edPreview.includes('17-21,30') && s.edPreview.includes('partido'), 'vista previa de partido', s.edPreview);
  await clic('#ed-guardar'); await esperar();
  s = await ev(snapshot);
  ok(s.filas[1].total === '19,00' && s.filas[1].fd === '0,00' && s.filas[1].m === '14,50' && s.filas[1].t === '4,50', 'OP 2: 19,00 h (M 14,50 · T 4,50) tras el partido', [s.filas[1].total, s.filas[1].fd, s.filas[1].m, s.filas[1].t]);
  ok(s.filas[1].celdas[0].includes('partido') && s.filas[1].celdas[0].includes('10,50'), 'celda de OP 2 lunes con partido y 10,50', s.filas[1].celdas[0]);
  ok(s.filas[1].celdas[0].includes('09') === false && s.filas[1].celdas[0].includes('9-15'), 'el horario se muestra como en el Excel (9-15)', s.filas[1].celdas[0]);

  // ---------- 6 · quitar el cambio de una casilla ----------
  await clic(celda(1, 1)); await esperar();
  s = await ev(snapshot);
  ok(!s.edBorrarOculta, 'el botón «Quitar el cambio» aparece en una casilla editada');
  await clic('#ed-borrar'); await esperar();
  s = await ev(snapshot);
  ok(!s.dlgAbierto, 'quitar cambio cierra el editor');
  ok(s.filas[1].celdas[1].includes('11,30-14,30') && s.filas[1].editadas === 1, 'la casilla vuelve al turno original y queda solo la otra editada', [s.filas[1].celdas[1], s.filas[1].editadas]);

  // ---------- 7 · cambiar de semana (datos reales de la semana 2) ----------
  await ev(`(() => { const s = document.querySelector('#sel-semana'); s.value='1'; s.dispatchEvent(new Event('change',{bubbles:true})); })()`);
  await esperar();
  s = await ev(snapshot);
  ok(s.titulo.startsWith('Semana 2') && s.titulo.includes('22/06'), 'cambia a la semana 2 · 22/06 – 28/06', s.titulo);
  ok(s.filas[0].celdas.every(c => c.includes('VAC')), 'OP 1 de vacaciones toda la semana', s.filas[0].celdas);
  ok(s.filas[0].total === '0,00' && s.filas[1].total === '26,50' && s.filas[2].total === '0,00', 'totales semana 2: 0,00 / 26,50 / 0,00', s.filas.slice(0,3).map(f=>f.total));
  ok(s.filas[5].total === '14,00', 'YO semana 2: 14,00 h (sábado y domingo)', s.filas[5].total);
  ok(s.selSemanaTxt.includes('Semana 2'), 'el selector marca la semana 2', s.selSemanaTxt);
  ok(s.pills.includes('datos originales'), 'la semana 2 está sin cambios');
  ok(s.scrollLeft === 0, 'al cambiar de semana el scroll vuelve a 0');
  // editar la semana 2 no toca la semana 1
  await clic(celda(2, 3)); await esperar();  // OP 3 jueves VAC
  s = await ev(snapshot);
  ok(s.edTurno === '__vac__' && s.edPreview.includes('VAC'), 'OP 3 jueves semana 2 abre como vacaciones', [s.edTurno, s.edPreview]);
  await ev(`(() => { const s = document.querySelector('#ed-turno'); s.value='t1'; s.dispatchEvent(new Event('change',{bubbles:true})); })()`);
  await esperar();
  await clic('#ed-guardar'); await esperar();
  s = await ev(snapshot);
  ok(s.filas[2].total === '4,50' && s.filas[2].t === '4,50', 'OP 3 semana 2 pasa a 4,50 h', [s.filas[2].total, s.filas[2].t]);
  ok(await ev(`document.querySelector('#sel-semana').selectedOptions[0].textContent.includes('✎ 1')`), 'el selector marca la semana 2 con ✎ 1');
  await ev(`(() => { const s = document.querySelector('#sel-semana'); s.value='0'; s.dispatchEvent(new Event('change',{bubbles:true})); })()`);
  await esperar();
  s = await ev(snapshot);
  ok(s.filas[1].total === '22,00' && s.filas[2].total === '16,50', 'la semana 1 conserva sus cambios (22,00 / 16,50)', [s.filas[1].total, s.filas[2].total]);

  // ---------- 8 · modo YO ----------
  await clic('#btn-yo'); await esperar();
  s = await ev(snapshot);
  ok(s.bodyClases.includes('modo-yo') && s.avisoYo, 'Modo YO activa la clase y el aviso');
  ok(s.avisoYoTxt.includes('7,00 h') && s.avisoYoTxt.includes('dom 8-15'), 'el aviso de YO resume su semana: 7,00 h · dom 8-15', s.avisoYoTxt);
  ok(await ev(`document.querySelector('#btn-yo').getAttribute('aria-pressed') === 'true'`), 'Modo YO queda pulsado');
  await clic('#btn-yo'); await esperar();

  // ---------- 9 · solo lectura ----------
  await clic('#btn-solo'); await esperar();
  s = await ev(snapshot);
  ok(s.bodyClases.includes('solo-lectura') && s.avisoSolo, 'Solo lectura activa la clase y el aviso');
  ok(s.pills.includes('solo lectura'), 'pill de solo lectura');
  await clic(celda(0, 0)); await esperar();
  s = await ev(snapshot);
  ok(!s.dlgAbierto, 'en solo lectura, tocar una casilla no abre el editor');
  ok(s.toast.includes('solo lectura') && s.toastVisible, 'toast explicando el modo solo lectura', s.toast);
  await clic('#btn-reset'); await esperar();
  s = await ev(snapshot);
  ok(!(await ev(`document.querySelector('#dlg-confirmar').open`)), 'en solo lectura no se abre el confirmar de reset');
  ok(s.toast.includes('Modo solo lectura'), 'toast al intentar reset en solo lectura', s.toast);
  await clic('#btn-solo'); await esperar();
  ok(!(await ev(`document.body.classList.contains('solo-lectura')`)), 'se desactiva solo lectura');

  // ---------- 10 · volver a los datos de partida ----------
  await clic('#btn-reset'); await esperar();
  let conf = await ev(`(() => ({ abierto: document.querySelector('#dlg-confirmar').open, txt: document.querySelector('#conf-txt').textContent.replace(/\\s+/g,' ').trim() }))()`);
  ok(conf.abierto && conf.txt.includes('3 cambios'), 'el confirmar dice cuántos cambios se borran (3)', conf);
  await clic('#conf-si'); await esperar();
  s = await ev(snapshot);
  ok(!(await ev(`document.querySelector('#dlg-confirmar').open`)), 'el confirmar se cierra');
  ok(s.titulo.startsWith('Semana 1'), 'vuelve a la semana 1', s.titulo);
  ok(s.filas[0].total === '18,50' && s.filas[1].total === '11,50' && s.filas[2].total === '16,00' && s.filas[3].total === '35,50' && s.filas[4].total === '14,50', 'totales de partida restaurados', s.filas.map(f=>f.total));
  ok(s.pie[10] === '103,00' && s.pie[7] === '41,50' && s.pie[8] === '41,50' && s.pie[9] === '20,00', 'pie restaurado: 41,50 / 41,50 / 20,00 / 103,00', s.pie.slice(7));
  ok(s.filas.every(f => f.editadas === 0), 'ninguna casilla editada');
  const alm = s.almacen ? JSON.parse(s.almacen) : {};
  ok(!alm.ediciones || Object.keys(alm.ediciones).length === 0, 'localStorage sin ediciones', alm.ediciones);
  ok(s.toast.includes('datos de partida'), 'toast de reset', s.toast);

  // ---------- 11 · atajos de URL (#semana / #yo / #editar) ----------
  await ir(URL_BASE.split('#')[0] + '#editar=OP1-6');
  s = await ev(snapshot);
  ok(s.dlgAbierto && s.edTitulo === 'OP 1 · DOMINGO', 'hash #editar=OP1-6 abre OP 1 · DOMINGO', s.edTitulo);
  ok(s.edTurno === 'p1' && s.edIni1 === '09:00' && s.edIni2 === '17:00' && s.edHoras === '10,50' && !s.edT2Oculta, 'editor con el partido real de OP 1 domingo', [s.edTurno, s.edIni1, s.edIni2, s.edHoras, s.edT2Oculta]);
  await ev(`document.querySelector('#ed-cerrar').click()`); await esperar();
  s = await ev(snapshot);
  ok(!s.dlgAbierto, 'la ✕ cierra sin guardar');
  await ir(URL_BASE.split('#')[0] + '#semana=2&yo=1');
  s = await ev(snapshot);
  ok(s.titulo.startsWith('Semana 2') && s.bodyClases.includes('modo-yo') && s.avisoYo, 'hash #semana=2&yo=1 abre semana 2 en modo YO');
  ok(s.avisoYoTxt.includes('14,00 h'), 'aviso YO en semana 2: 14,00 h', s.avisoYoTxt);

  // ---------- 12 · sin errores de JS ----------
  ok(errores.length === 0, 'sin errores de JavaScript en consola', errores);

  console.log('\n' + (fallos ? 'RESULTADO: ' + fallos + ' FALLOS de ' + pruebas + ' pruebas' : 'RESULTADO: ' + pruebas + ' pruebas, todo OK'));
  process.exitCode = fallos ? 1 : 0;
} catch (e) {
  console.error('ERROR en la prueba:', e);
  process.exitCode = 2;
} finally {
  chrome.kill();
  try { fs.rmSync(PERFIL, { recursive: true, force: true }); } catch (e) { /* */ }
}
