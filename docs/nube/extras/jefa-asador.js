/* ═══════════════════════════════════════════════════════════════════════════
   Panel del ASADOR para la Jefa · extra de MalatoGestión
   ───────────────────────────────────────────────────────────────────────────
   Vive FUERA de public/index.html a propósito: el despliegue de una versión
   nueva de MalatoGestión sobrescribe index.html, pero este fichero no se toca.
   El servidor lo inyecta en el HTML que sirve (ver instalar.sh).

   · Añade un botón flotante «📊 Asador» solo cuando el puesto es gerencia.
   · Panel a pantalla completa con dos pestañas:
       - Estadísticas: unidades por mes y año (pollos, costilla, codillo)
       - Propuesta de compra: mínimo / recomendado / máximo + desglose por jornada
   · Los datos salen de los proxies /api/jefa/* del propio servidor de gestión
     (que hablan con el asador por dentro, con clave de API).

   Enlace directo:  /?asador=stats   ·   /?asador=compra
   ═══════════════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';
  if (window.__jefaAsador) return;
  window.__jefaAsador = true;

  const MES = ['Ene','Feb','Mar','Abr','May','Jun','Jul','Ago','Sep','Oct','Nov','Dic'];
  const RGB = { pollos: [0,121,107], costilla: [239,108,0], codillo: [21,101,192] };
  let prod = 'pollos';
  let abierto = false;

  /* ── estilos ── */
  const css = document.createElement('style');
  css.textContent = `
    #ja-fab{position:fixed;right:18px;bottom:18px;z-index:99997;border:0;border-radius:26px;
      padding:14px 20px;font:600 15px/1 Arial,Helvetica,sans-serif;color:#fff;background:#00897b;
      box-shadow:0 6px 18px rgba(0,0,0,.25);cursor:pointer;display:none}
    #ja-fab:active{transform:scale(.97)}
    #ja-panel{position:fixed;inset:0;z-index:99999;background:#f5f7f8;display:none;
      font:15px/1.45 Arial,Helvetica,sans-serif;color:#263238;overflow:auto}
    #ja-panel.abierto{display:block}
    #ja-cab{position:sticky;top:0;background:#fff;border-bottom:1px solid #e0e6e8;padding:12px 16px;
      display:flex;align-items:center;gap:12px;flex-wrap:wrap}
    #ja-cab b{font-size:18px;color:#1F4A2E}
    #ja-cab .ja-x{margin-left:auto;border:1px solid #cfd8dc;background:#fff;border-radius:10px;
      padding:8px 14px;font-size:15px;cursor:pointer;color:#37474f}
    #ja-cuerpo{padding:16px;max-width:1400px;margin:0 auto}
    .ja-tab{border:1px solid #cfd8dc;background:#fff;color:#37474f;border-radius:9px;padding:8px 16px;
      font-size:14px;cursor:pointer;margin-right:8px}
    .ja-tab.on{background:#00897b;color:#fff;border-color:#00897b}
    .ja-box{background:#fff;border:1px solid #e0e6e8;border-radius:12px;padding:14px;margin-bottom:14px;overflow:auto}
    .ja-box h4{margin:0 0 10px;font-size:15px;color:#37474f}
    .ja-tabla{border-collapse:collapse;font-size:13px;min-width:max-content}
    .ja-tabla th,.ja-tabla td{padding:3px 6px;text-align:center;min-width:2.3rem}
    .ja-tabla th{color:#546e7a;font-weight:600}
    .ja-tabla td.mes,.ja-tabla th.mes{text-align:left;white-space:nowrap;min-width:3.4rem;
      border-left:1px solid #e0e0e0;color:#455a64;font-weight:600;padding-left:10px}
    .ja-nota{color:#78909c;font-size:13px;margin:6px 0 0}
    .ja-sel{font-size:15px;padding:6px 10px;border-radius:9px;border:1px solid #cfd8dc}
    .ja-msg{color:#c62828}
    .ja-rec{font-weight:700}
  `;
  document.head.appendChild(css);

  /* ── acceso: sesión de la Jefa o clave de mantenimiento (?clave=) ── */
  let CLAVE = '';
  try {
    const q0 = new URLSearchParams(location.search).get('clave');
    if (q0) { CLAVE = q0; sessionStorage.setItem('ja-clave', q0); }
    else { CLAVE = sessionStorage.getItem('ja-clave') || ''; }
  } catch (e) { CLAVE = ''; }
  function conClave(params) {
    const p = new URLSearchParams(params || {});
    if (CLAVE) p.set('clave', CLAVE);
    const t = p.toString();
    return t ? '?' + t : '';
  }

  /* ── ¿es la Jefa? ── */
  function esJefa() {
    try {
      const q = JSON.parse(localStorage.getItem('tienda-quien') || 'null');
      return !!q && q.puesto === 'gerencia';
    } catch (e) { return false; }
  }

  /* ── botón flotante ── */
  const fab = document.createElement('button');
  fab.id = 'ja-fab';
  fab.type = 'button';
  fab.textContent = '📊 Asador';
  fab.addEventListener('click', () => abrir('stats'));
  document.body.appendChild(fab);

  setInterval(() => {
    if (abierto) { fab.style.display = 'none'; return; }
    fab.style.display = (esJefa() || CLAVE) ? 'block' : 'none';
  }, 1200);

  /* ── panel ── */
  const panel = document.createElement('div');
  panel.id = 'ja-panel';
  panel.innerHTML = '<div id="ja-cab"><b>Asador</b>' +
    '<span><button class="ja-tab on" data-v="stats" type="button">📊 Estadísticas</button>' +
    '<button class="ja-tab" data-v="compra" type="button">🛒 Propuesta de compra</button></span>' +
    '<button class="ja-x" type="button">✕ Cerrar</button></div>' +
    '<div id="ja-cuerpo"></div>';
  document.body.appendChild(panel);

  const cuerpo = panel.querySelector('#ja-cuerpo');
  const tabs = panel.querySelectorAll('.ja-tab');
  panel.querySelector('.ja-x').addEventListener('click', cerrar);
  tabs.forEach((t) => t.addEventListener('click', () => vista(t.dataset.v)));
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && abierto) cerrar(); });

  function abrir(v) {
    abierto = true; panel.classList.add('abierto'); fab.style.display = 'none';
    vista(v || 'stats');
  }
  function cerrar() { abierto = false; panel.classList.remove('abierto'); }

  function vista(v) {
    tabs.forEach((t) => t.classList.toggle('on', t.dataset.v === v));
    if (v === 'compra') return pintaCompra();
    return pintaStats();
  }

  function color(v, max, base) {
    const f = Math.max(0, Math.min(1, max ? v / max : 0));
    return 'rgb(' + Math.round(255 - (255 - base[0]) * f) + ',' +
      Math.round(255 - (255 - base[1]) * f) + ',' + Math.round(255 - (255 - base[2]) * f) + ')';
  }

  async function pintaStats() {
    cuerpo.innerHTML = '<div class="ja-box"><p>Cargando…</p></div>';
    let d;
    try {
      const r = await fetch('/api/jefa/estadisticas' + conClave(), { credentials: 'same-origin' });
      if (!r.ok) throw new Error('HTTP ' + r.status);
      d = (await r.json()).datos;
    } catch (e) {
      cuerpo.innerHTML = '<div class="ja-box"><p class="ja-msg">No se han podido cargar las estadísticas (' +
        e.message + '). Revisa que el asador esté encendido.</p></div>';
      return;
    }
    const productos = d.mensual.productos;
    const p = productos.find((x) => x.clave === prod) || productos[0];
    prod = p.clave;
    const anios = d.mensual.anios;
    const base = RGB[p.clave] || RGB.pollos;
    const max = Math.max(1, ...anios.flatMap((y) => p.datos[y] || []));
    let cab = '<tr>' + anios.map((y) => `<th>${String(y).slice(2)}</th>`).join('') + '<th class="mes">Mes</th></tr>';
    let filas = MES.map((m, i) => '<tr>' + anios.map((y) => {
      const v = (p.datos[y] || [])[i] || 0;
      return `<td style="background:${color(v, max, base)}${v ? ';color:' + (v / max > .55 ? '#fff' : '#263238') : ''}">${v || ''}</td>`;
    }).join('') + `<td class="mes">${m}</td></tr>`).join('');
    let pie = '<tr>' + anios.map((y) => `<td style="font-weight:700">${(p.datos[y] || []).reduce((a, b) => a + b, 0)}</td>`).join('') +
      '<td class="mes">Total</td></tr>';
    const sel = '<select class="ja-sel">' + productos.map((x) =>
      `<option value="${x.clave}"${x.clave === p.clave ? ' selected' : ''}>${x.name}</option>`).join('') + '</select>';
    cuerpo.innerHTML = '<div class="ja-box"><h4>Unidades por mes y año · 2007-2026</h4>' +
      '<p style="margin:0 0 10px">' + sel + ' <span class="ja-nota">más oscuro = más vendido · desde el asador</span></p>' +
      '<table class="ja-tabla">' + cab + filas + pie + '</table></div>';
    cuerpo.querySelector('.ja-sel').addEventListener('change', (e) => { prod = e.target.value; pintaStats(); });
  }

  async function pintaCompra(fecha) {
    const f = fecha || (cuerpo.querySelector('#ja-fecha') || {}).value ||
      new Date().toISOString().slice(0, 10);
    cuerpo.innerHTML = '<div class="ja-box"><p>Cargando…</p></div>';
    let d;
    try {
      const r = await fetch('/api/jefa/compra' + conClave({ date: f }), { credentials: 'same-origin' });
      if (!r.ok) throw new Error('HTTP ' + r.status);
      d = (await r.json()).datos;
    } catch (e) {
      cuerpo.innerHTML = '<div class="ja-box"><p class="ja-msg">No se ha podido cargar la propuesta (' +
        e.message + ').</p></div>';
      return;
    }
    const s = d.semana;
    const fest = d.festivos.length ? '🎉 ' + d.festivos.map((h) => h.name).join(', ') : 'sin festivos';
    let html = '<div class="ja-box"><h4>Propuesta de compra · ' + s.etiqueta + '</h4>' +
      '<p style="margin:0 0 10px"><label>Semana del <input type="date" id="ja-fecha" class="ja-sel" value="' + f + '"></label>' +
      ' <span class="ja-nota">del ' + s.desde + ' al ' + s.hasta + ' · ' + fest + '</span></p>' +
      '<table class="ja-tabla"><tr><th style="text-align:left">Producto</th>' +
      '<th>Mínimo</th><th>Recomendado</th><th>Máximo</th></tr>' +
      d.productos.map((p) => '<tr><td style="text-align:left;font-weight:600">' + p.name + '</td>' +
        '<td>' + p.minimo + '</td><td class="ja-rec">' + p.recomendado + '</td><td>' + p.maximo + '</td></tr>').join('') +
      '</table></div>';
    html += '<div class="ja-box"><h4>Desglose por jornada</h4>' +
      '<table class="ja-tabla"><tr><th style="text-align:left">Producto</th>' +
      d.productos[0].porJornada.map((j) => '<th>' + j.etiqueta + '</th>').join('') + '</tr>' +
      d.productos.map((p) => '<tr><td style="text-align:left;font-weight:600">' + p.name + '</td>' +
        p.porJornada.map((j) => '<td><strong>' + j.valor + '</strong><br><small>' + j.minimo + '–' + j.maximo +
          '</small></td>').join('') + '</tr>').join('') +
      '</table><p class="ja-nota">El domingo vale ~3,6 veces un sábado. El total es la suma de sábado, domingo y ' +
      'festivos. Sin 2020-2021 (COVID).</p></div>';
    cuerpo.innerHTML = html;
    cuerpo.querySelector('#ja-fecha').addEventListener('change', (e) => pintaCompra(e.target.value));
  }

  /* ── enlace directo ?asador=stats|compra (útil para enseñarlo) ── */
  const v = new URLSearchParams(location.search).get('asador');
  if (v === 'stats' || v === 'compra') {
    const cuando = () => { if (document.body) abrir(v); else setTimeout(cuando, 200); };
    cuando();
  }
})();
