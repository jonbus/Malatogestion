/* ═══════════════════════════════════════════════════════════════════════════
   Catálogo de panes de Jefa · extra de MalatoGestión
   ───────────────────────────────────────────────────────────────────────────
   · Botón flotante «🍞 Catálogo» solo si la sesión puede editar el catálogo.
   · Tres pestañas: Zuaza / Tahona / PanMalato.
   · Columnas Coste y PVP editables; Activo.
   · Guardar escribe el catálogo y manda los PVP al asador.
   · La API vive en /api/panes (relativa: funciona en / y en /workers/).
   ═══════════════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';
  if (window.__catalogoPanes) return;
  window.__catalogoPanes = true;

  const API = 'api/panes';
  const GRUPOS = ['zuaza', 'tahona', 'panmalato'];
  const NOMBRE = { zuaza: 'Zuaza', tahona: 'Tahona', panmalato: 'PanMalato' };
  let panes = [];
  let grupo = 'zuaza';
  let autorizado = false;
  let abierto = false;

  const $ = (s) => document.querySelector(s);

  /* ── estilos ── */
  const css = document.createElement('style');
  css.textContent = `
    #cp-fab{position:fixed;left:18px;bottom:18px;z-index:99997;border:0;border-radius:26px;
      padding:14px 20px;font:600 15px/1 Arial,Helvetica,sans-serif;color:#fff;background:#1E9A45;
      box-shadow:0 6px 18px rgba(0,0,0,.25);cursor:pointer;display:none}
    #cp-fab:active{transform:scale(.97)}
    #cp-panel{position:fixed;inset:0;z-index:99999;background:#f4f7f5;display:none;
      font:15px/1.45 Arial,Helvetica,sans-serif;color:#13251A;overflow:auto}
    #cp-panel.abierto{display:block}
    #cp-cab{position:sticky;top:0;background:#fff;border-bottom:1px solid #d6e6da;padding:12px 16px;
      display:flex;align-items:center;gap:12px;flex-wrap:wrap;z-index:1}
    #cp-cab b{font-size:18px;color:#1F4A2E}
    #cp-cab .cp-x{margin-left:auto;border:1px solid #cfd8dc;background:#fff;border-radius:10px;
      padding:8px 14px;font-size:15px;cursor:pointer;color:#37474f}
    #cp-cuerpo{padding:16px;max-width:1080px;margin:0 auto}
    .cp-tabs{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;padding:5px;border-radius:12px;
      background:#eef2f0;margin-bottom:14px}
    .cp-tab{border:0;background:transparent;color:#5E6E63;border-radius:8px;padding:10px 8px;
      font:inherit;font-weight:700;cursor:pointer;display:flex;align-items:center;justify-content:center;gap:7px}
    .cp-tab.on{background:#fff;color:#1E9A45;box-shadow:0 1px 3px rgba(0,0,0,.10)}
    .cp-tab .n{font-size:10.5px;color:#7C8A81;background:#fff;border:1px solid #d6e6da;
      border-radius:99px;padding:1px 6px}
    .cp-box{background:#fff;border:1px solid #d6e6da;border-radius:14px;overflow:auto}
    .cp-resumen{margin:0 0 10px;padding:8px 11px;border-radius:9px;background:#f7fdf9;
      border:1px solid #d6e6da;color:#1E9A45;font-size:12.5px;font-weight:700}
    .cp-resumen.alerta{background:#fff7f7;border-color:#f0c9c9;color:#b3261e}
    .cp-margen{font-size:12px;line-height:1.25;white-space:nowrap}
    .cp-margen b{display:block;font-size:13px}
    .cp-margen small{display:block;color:#5E6E63;font-size:11px;font-weight:400}
    .cp-margen.neg b,.cp-margen.neg small{color:#b3261e}
    .cp-box table{width:100%;border-collapse:collapse}
    .cp-box th{text-align:left;font-size:11px;letter-spacing:.10em;text-transform:uppercase;
      color:#5E6E63;padding:9px 12px;border-bottom:1px solid #d6e6da}
    .cp-box th.num,.cp-box td.num{text-align:right}
    .cp-box td{padding:9px 12px;border-bottom:1px solid #f0f6f2;vertical-align:middle}
    .cp-box tr:last-child td{border-bottom:0}
    .cp-pan{font-weight:650;font-size:14.5px}
    .cp-campo{width:96px;text-align:right;border:1px solid #d6e6da;border-radius:8px;
      padding:8px 9px;font:inherit;font-size:14px;color:#13251A;background:#fff}
    .cp-campo:focus{outline:none;border-color:#2EC258;box-shadow:0 0 0 3px rgba(46,194,88,.14)}
    .cp-nombre{width:100%;min-width:160px;border:1px solid transparent;border-radius:7px;
      padding:7px 8px;font:inherit;font-weight:650;font-size:14.5px;color:#13251A;background:transparent}
    .cp-nombre:hover{border-color:#d6e6da;background:#fff}
    .cp-nombre:focus{outline:none;border-color:#2EC258;background:#fff;box-shadow:0 0 0 3px rgba(46,194,88,.14)}
    .cp-quitar{border:1px solid #f0c9c9;background:#fff;color:#b3261e;border-radius:8px;
      padding:6px 9px;font:inherit;font-size:12px;cursor:pointer;white-space:nowrap}
    .cp-quitar:hover{background:#fff5f5;border-color:#d99}
    .cp-add-line{margin-top:10px}
    .cp-add{border:1px dashed #9fd8ae;background:#f7fdf9;color:#1E9A45;border-radius:9px;
      padding:8px 13px;font:inherit;font-weight:700;cursor:pointer}
    .cp-add:hover{background:#eefaf2}
    .cp-form{display:flex;gap:7px;align-items:center;flex-wrap:wrap;margin-top:10px;padding:10px;
      border:1px solid #d6e6da;border-radius:10px;background:#f8fcf9}
    .cp-form.hidden{display:none}
    .cp-form input{border:1px solid #d6e6da;border-radius:8px;padding:8px;font:inherit;min-width:0}
    .cp-form #cp-nuevo-nombre{flex:1 1 190px}
    .cp-form #cp-nuevo-coste,.cp-form #cp-nuevo-pvp{width:82px;text-align:right}
    .cp-activo{width:18px;height:18px;accent-color:#1E9A45}
    .cp-pie{display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap;margin-top:14px}
    .cp-estado{display:flex;align-items:center;gap:7px;color:#5E6E63;font-size:12.5px}
    .cp-punto{width:8px;height:8px;border-radius:99px;background:#2EC258;box-shadow:0 0 0 3px rgba(46,194,88,.15)}
    .cp-guardar{border:0;border-radius:10px;background:linear-gradient(135deg,#2EC258,#1E9A45);
      color:#fff;padding:12px 20px;font:inherit;font-weight:800;cursor:pointer}
    .cp-guardar:disabled{opacity:.55;cursor:not-allowed}
    .cp-nota{margin-top:14px;padding:11px 13px;border-radius:10px;background:#FBF8EE;
      border:1px solid #EADFC0;color:#6B5A2B;font-size:12.5px}
    .cp-aviso{margin-top:10px;font-size:12.5px;color:#c62828}
    .cp-ok{color:#1E9A45;font-weight:700}
    .hora-pedido{display:inline-flex;align-items:center;gap:4px;color:#5E6E63;font-size:12px;
      background:#fff;border:1px solid #d6e6da;border-radius:8px;padding:4px 7px;white-space:nowrap}
    .hora-pedido input[type=time]{border:0;background:transparent;font:inherit;color:#1F4A2E;
      padding:0;width:74px;cursor:pointer}
    .hora-pedido input[type=time]:disabled{color:#8B9490;cursor:not-allowed;opacity:.7}
    .enc-cal-auto{display:inline-block;margin-top:5px;padding:2px 7px;border-radius:99px;
      background:#FBF8EE;border:1px solid #EADFC0;color:#6B5A2B;font-size:11px;font-weight:700}
    @media(max-width:700px){
      .cp-box th,.cp-box td{padding:7px 8px;font-size:13px}
      .cp-campo{width:76px;padding:6px}
      .cp-tab{font-size:14px;gap:4px}
      .cp-pie{align-items:stretch}
      .cp-guardar{width:100%}
    }
  `;
  document.head.appendChild(css);

  /* ── UI ── */
  const fab = document.createElement('button');
  fab.id = 'cp-fab';
  fab.type = 'button';
  fab.textContent = '🍞 Catálogo';
  fab.title = 'Catálogo de panes · Coste y PVP';
  document.body.appendChild(fab);

  const panel = document.createElement('div');
  panel.id = 'cp-panel';
  panel.innerHTML = `
    <div id="cp-cab">
      <b>Catálogo de panes</b>
      <span style="color:#5E6E63;font-size:13px">Coste y PVP · los PVP se envían al asador</span>
      <button class="cp-x" type="button" id="cp-cerrar">Cerrar</button>
    </div>
    <div id="cp-cuerpo">
      <div class="cp-tabs" id="cp-tabs"></div>
      <div class="cp-resumen" id="cp-resumen"></div>
      <div class="cp-box">
        <table>
          <thead><tr><th>Pan</th><th class="num">Coste<br><small style="font-weight:400">con IVA y recargo</small></th><th class="num">PVP<br><small style="font-weight:400">con IVA</small></th><th class="num">Margen</th><th class="num">Activo</th><th class="num">Quitar</th></tr></thead>
          <tbody id="cp-filas"></tbody>
        </table>
      </div>
      <div class="cp-add-line"><button class="cp-add" type="button" id="cp-add">+ Añadir pan</button></div>
      <div class="cp-form hidden" id="cp-form">
        <input id="cp-nuevo-nombre" maxlength="80" placeholder="Nombre del pan">
        <input id="cp-nuevo-coste" inputmode="decimal" placeholder="Coste">
        <input id="cp-nuevo-pvp" inputmode="decimal" placeholder="PVP">
        <button class="cp-guardar" type="button" id="cp-nuevo-guardar" style="padding:9px 14px">Añadir</button>
        <button class="cp-x" type="button" id="cp-nuevo-cancelar">Cancelar</button>
      </div>
      <div class="cp-nota" id="cp-nota"></div>
      <div class="cp-nota" id="cp-nota-margen">IVA 4 % + recargo de equivalencia 0,5 % (Txoripan: IVA 10 % + recargo 1,4 %): PVP sin IVA = PVP / (1 + IVA + recargo). Margen principal sobre PVP sin IVA; entre paréntesis, sobre coste.</div>
      <div class="cp-aviso" id="cp-aviso"></div>
      <div class="cp-pie">
        <div>
          <div class="cp-estado"><span class="cp-punto"></span><span id="cp-estado">Catálogo cargado</span></div>
          <div style="color:#5E6E63;font-size:12px;margin-top:6px">Solo <b>Jefa</b> puede editar este catálogo.</div>
        </div>
        <button class="cp-guardar" type="button" id="cp-guardar">Guardar catálogo</button>
      </div>
    </div>`;
  document.body.appendChild(panel);

  const fmt = (n) => Number(n).toFixed(2).replace('.', ',');
  const num = (v) => Number(String(v).replace(',', '.').replace(/[^0-9.-]/g, ''));
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]
  ));
  const slug = (s) => String(s || '').toLowerCase().normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '').slice(0, 25);
  const FACTOR_IMPUESTOS = 1.045;  // IVA 4 % + recargo de equivalencia 0,5 %

  /* ── Tarifas del pan de Zuaza (D-425) ────────────────────────────────
     El fichero único docs/precios/tarifas-pan-zuaza.json va incrustado en
     la página (<script id="tarifas-pan-zuaza" type="application/json">).
     Los precios de Zuaza NO se editan aquí: se calculan por fecha, igual
     que en el asador. Así, el 1/1/2027 el catálogo enseña y guarda los
     precios nuevos, y «Guardar catálogo» no puede devolver los viejos. */
  function fechaTarifaZuaza() {
    try {
      if (typeof DIA === "string" && /^\d{4}-\d{2}-\d{2}$/.test(DIA)) return DIA;
    } catch (e) { /* todavía no hay sesión */ }
    const d = new Date();
    const p2 = (n) => String(n).padStart(2, "0");
    return d.getFullYear() + "-" + p2(d.getMonth() + 1) + "-" + p2(d.getDate());
  }
  function datosTarifasZuaza() {
    try {
      const el = document.getElementById("tarifas-pan-zuaza");
      if (!el) return null;
      return JSON.parse(el.textContent || "{}");
    } catch (e) { return null; }
  }
  function claveTarifaDePan(p) {
    const datos = datosTarifasZuaza();
    if (!datos || !datos.panes || !p) return "";
    if (datos.panes[p.clave]) return p.clave;
    for (const k of Object.keys(datos.panes)) {
      const alias = datos.panes[k].alias || [];
      if (alias.indexOf(p.clave) >= 0) return k;
    }
    return "";
  }
  function tramoVigenteTarifa(tramos, fecha) {
    const lista = (tramos || []).slice().sort((a, b) => String(a.desde).localeCompare(String(b.desde)));
    let elegido = null;
    for (const t of lista) if (String(t.desde) <= fecha) elegido = t;
    return elegido || lista[0] || null;
  }
  function tarifaPanDeZuaza(p, fecha) {
    const datos = datosTarifasZuaza();
    const k = claveTarifaDePan(p);
    if (!datos || !k) return null;
    const f = fecha || fechaTarifaZuaza();
    return {
      clave: k,
      compra: tramoVigenteTarifa(datos.panes[k].compra, f),
      venta: tramoVigenteTarifa(datos.panes[k].venta, f)
    };
  }
  function aplicarTarifasZuaza(lista, fecha) {
    if (!Array.isArray(lista)) return lista;
    for (const p of lista) {
      if (!p || p.grupo !== "zuaza") continue;
      const t = tarifaPanDeZuaza(p, fecha);
      if (!t) continue;
      if (t.compra) p.coste = Number(t.compra.precio);
      if (t.venta) p.pvp = Number(t.venta.precio);
      p.tarifa = true;
    }
    return lista;
  }
  /* Para las pruebas: aplicar la tarifa de un día a una lista de panes */
  window.__catalogoTarifas = { fecha: fechaTarifaZuaza, aplicar: aplicarTarifasZuaza, factor: factorPan };

  function factorPan(p) {
    const t = tarifaPanDeZuaza(p);
    const c = t && t.compra;
    if (c && c.iva !== undefined && c.iva !== null) {
      return 1 + (Number(c.iva) + Number(c.re || 0)) / 100;
    }
    return FACTOR_IMPUESTOS;
  }
  function margenPan(p) {
    const pvpNeto = Number(p.pvp) / factorPan(p);
    const abs = pvpNeto - Number(p.coste);
    const pctPvp = pvpNeto > 0 ? (abs / pvpNeto) * 100 : 0;
    const pctCoste = Number(p.coste) > 0 ? (abs / Number(p.coste)) * 100 : 0;
    return { pvpNeto, abs, pctPvp, pctCoste };
  }
  const pct = (v) => (v > 0 ? '+' : '') + v.toFixed(1).replace('.', ',') + ' %';
  function celdaMargen(p) {
    const m = margenPan(p);
    const clase = m.abs < -0.004 ? ' neg' : '';
    const signo = m.abs > 0.004 ? '+' : '';
    return `<div class="cp-margen${clase}" data-margen="${esc(p.clave)}" ` +
      `title="Margen sobre PVP sin IVA; entre paréntesis, sobre coste">` +
      `<b>${pct(m.pctPvp)}</b>` +
      `<small>${signo}${fmt(m.abs)} € · ${pct(m.pctCoste)} s/ coste</small></div>`;
  }
  function resumenMargen() {
    const lista = panes.filter((p) => p.grupo === grupo);
    const bajo = lista.filter((p) => margenPan(p).abs < -0.004).length;
    const caja = $('#cp-resumen');
    if (!lista.length) { caja.className = 'cp-resumen'; caja.textContent = 'Sin panes en este proveedor.'; return; }
    if (bajo) {
      caja.className = 'cp-resumen alerta';
      caja.textContent = '⚠ ' + bajo + ' de ' + lista.length + ' panes por debajo de coste.';
    } else {
      caja.className = 'cp-resumen';
      caja.textContent = '✓ ' + lista.length + ' panes con margen positivo.';
    }
  }
  function actualizarMargen(p) {
    const el = panel.querySelector('[data-margen="' + p.clave + '"]');
    if (el) el.outerHTML = celdaMargen(p);
    resumenMargen();
  }
  function nuevaClave(nombre) {
    const base = (grupo + '_' + (slug(nombre) || 'pan')).slice(0, 36);
    let k = base, n = 2;
    while (panes.some((p) => p.clave === k)) k = (base + '_' + (n++)).slice(0, 40);
    return k;
  }

  function tabs() {
    const caja = $('#cp-tabs');
    caja.innerHTML = GRUPOS.map((g) => {
      const n = panes.filter((p) => p.grupo === g).length;
      return `<button class="cp-tab ${g === grupo ? 'on' : ''}" type="button" data-g="${g}">
        ${NOMBRE[g]} <span class="n">${n}</span></button>`;
    }).join('');
    caja.querySelectorAll('[data-g]').forEach((b) => {
      b.addEventListener('click', () => { grupo = b.dataset.g; pintar(); });
    });
  }

  function pintar() {
    aplicarTarifasZuaza(panes);
    tabs();
    const lista = panes.filter((p) => p.grupo === grupo);
    /* Solo los Zuaza que están en el fichero de tarifas llevan los precios fijos */
    const fijoDe = (p) => grupo === "zuaza" && !!claveTarifaDePan(p);
    $('#cp-filas').innerHTML = lista.map((p) => `
      <tr>
        <td><input class="cp-nombre" value="${esc(p.nombre)}" maxlength="80"
          data-clave="${p.clave}" data-campo="nombre" aria-label="Nombre de ${esc(p.nombre)}"></td>
        <td class="num"><input class="cp-campo" inputmode="decimal" value="${fmt(p.coste)}"${fijoDe(p) ? ' readonly tabindex="-1" style="background:#f4f7f5;color:#5E6E63;cursor:not-allowed" title="Precio de tarifa: se cambia solo por fecha"' : ''}
          data-clave="${p.clave}" data-campo="coste" aria-label="Coste de ${esc(p.nombre)}"></td>
        <td class="num"><input class="cp-campo" inputmode="decimal" value="${fmt(p.pvp)}"${fijoDe(p) ? ' readonly tabindex="-1" style="background:#f4f7f5;color:#5E6E63;cursor:not-allowed" title="Precio de tarifa: se cambia solo por fecha"' : ''}
          data-clave="${p.clave}" data-campo="pvp" aria-label="PVP de ${esc(p.nombre)}"></td>
        <td class="num">${celdaMargen(p)}</td>
        <td class="num"><input class="cp-activo" type="checkbox" ${p.activo !== false ? 'checked' : ''}
          data-clave="${p.clave}" data-campo="activo" aria-label="Activo ${esc(p.nombre)}"></td>
        <td class="num"><button class="cp-quitar" type="button" data-quitar="${p.clave}"
          title="Quitar ${esc(p.nombre)}">Quitar</button></td>
      </tr>`).join('');
    resumenMargen();
    $('#cp-nota').textContent = grupo === 'panmalato'
      ? 'Panadería hecha en la tienda. Coste inicial = PVP - 20 %; editable a mano.'
      : grupo === 'zuaza'
        ? 'Precios de tarifa (D-425): los fija docs/precios/tarifas-pan-zuaza.json y cambian solos por fecha. Coste = compra con IVA y recargo; PVP = venta. No se editan a mano.'
        : 'Coste inicial tomado de la etiqueta de MalatoGestión. El PVP es el que tiene ahora el asador.';
    $('#cp-aviso').textContent = '';
    panel.querySelectorAll('input').forEach((inp) => {
      inp.addEventListener('input', () => {
        if (inp.readOnly) return;
        const p = panes.find((x) => x.clave === inp.dataset.clave);
        if (!p) return;
        if (inp.dataset.campo === 'nombre') p.nombre = inp.value;
        else if (inp.dataset.campo === 'activo') p.activo = inp.checked;
        else { p[inp.dataset.campo] = num(inp.value); actualizarMargen(p); }
      });
      inp.addEventListener('change', () => {
        if (inp.readOnly) return;
        const p = panes.find((x) => x.clave === inp.dataset.clave);
        if (!p) return;
        if (inp.dataset.campo === 'nombre') p.nombre = inp.value;
        else if (inp.dataset.campo === 'activo') p.activo = inp.checked;
        else { p[inp.dataset.campo] = num(inp.value); actualizarMargen(p); }
      });
    });
    panel.querySelectorAll('[data-quitar]').forEach((b) => {
      b.addEventListener('click', () => {
        const p = panes.find((x) => x.clave === b.dataset.quitar);
        if (!p) return;
        if (!confirm('¿Quitar ' + p.nombre + ' de ' + NOMBRE[grupo] +
                     '?\n\nDejará de venderse en el asador, pero el histórico se conserva.')) return;
        panes = panes.filter((x) => x.clave !== p.clave);
        pintar();
        $('#cp-aviso').textContent = 'Quitado de la lista. Pulsa «Guardar catálogo» para aplicarlo.';
      });
    });
  }

  async function cargar() {
    try {
      const r = await fetch(API, { cache: 'no-store' });
      if (!r.ok) return false;
      const d = await r.json();
      if (!d.ok || !Array.isArray(d.panes)) return false;
      panes = aplicarTarifasZuaza(d.panes);
      return true;
    } catch (e) { return false; }
  }

  async function comprobar() {
    /* El botón es SOLO de Jefa: si se cambia de perfil sin recargar,
       tiene que desaparecer inmediatamente. */
    if (typeof esJefa === 'function' && !esJefa()) {
      autorizado = false;
      fab.style.display = 'none';
      if (abierto) cerrar();
      return;
    }
    if (autorizado) { fab.style.display = 'block'; return; }
    if (await cargar()) {
      autorizado = true;
      fab.style.display = 'block';
    }
  }

  async function abrir() {
    if (typeof esJefa === 'function' && !esJefa()) {
      fab.style.display = 'none';
      alert('El catálogo solo lo puede abrir Jefa.');
      return;
    }
    const ok = await cargar();
    if (!ok) {
      alert('No se pudo abrir el catálogo. Entra como Jefa.');
      return;
    }
    abierto = true;
    panel.classList.add('abierto');
    fab.style.display = 'none';
    pintar();
  }

  function cerrar() {
    abierto = false;
    panel.classList.remove('abierto');
    fab.style.display = autorizado ? 'block' : 'none';
  }

  function abrirFormPan() {
    const f = $('#cp-form');
    f.classList.remove('hidden');
    $('#cp-nuevo-nombre').value = '';
    $('#cp-nuevo-coste').value = '';
    $('#cp-nuevo-pvp').value = '';
    $('#cp-nuevo-nombre').focus();
  }
  function cerrarFormPan() { $('#cp-form').classList.add('hidden'); }
  function anadirPan() {
    const nombre = $('#cp-nuevo-nombre').value.trim();
    const coste = num($('#cp-nuevo-coste').value);
    const pvp = num($('#cp-nuevo-pvp').value);
    if (!nombre) { alert('Pon un nombre al pan.'); return; }
    if (panes.some((p) => p.grupo === grupo &&
        p.nombre.toLocaleLowerCase('es') === nombre.toLocaleLowerCase('es'))) {
      alert('Ya hay un pan con ese nombre en ' + NOMBRE[grupo] + '.');
      return;
    }
    if (!Number.isFinite(coste) || coste < 0 || !Number.isFinite(pvp) || pvp < 0) {
      alert('Coste y PVP tienen que ser números.');
      return;
    }
    panes.push({ clave: nuevaClave(nombre), nombre, grupo, coste, pvp, activo: true });
    pintar();
    cerrarFormPan();
    $('#cp-aviso').textContent = 'Añadido. Pulsa «Guardar catálogo» para aplicarlo.';
  }

  async function guardar() {
    aplicarTarifasZuaza(panes);
    const btn = $('#cp-guardar');
    btn.disabled = true;
    btn.textContent = 'Guardando…';
    $('#cp-aviso').textContent = '';
    try {
      const r = await fetch(API, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ panes })
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok || !d.ok) throw new Error(d.error || ('HTTP ' + r.status));
      if (Array.isArray(d.panes)) panes = aplicarTarifasZuaza(d.panes);
      if (window.recargarPreciosPanes) await window.recargarPreciosPanes();
      if (d.sync && d.sync.ok) {
        $('#cp-estado').textContent = 'Guardado y sincronizado con el asador';
        $('#cp-aviso').innerHTML = '<span class="cp-ok">Asador actualizado.</span>';
      } else {
        $('#cp-estado').textContent = 'Guardado, pendiente de sincronizar';
        $('#cp-aviso').textContent = 'Guardado, pero el asador no respondió: ' +
          ((d.sync && d.sync.error) || 'sin detalle') + '. Se puede volver a guardar.';
      }
      pintar();
    } catch (e) {
      $('#cp-aviso').textContent = 'No se guardó: ' + (e.message || 'error');
    } finally {
      btn.disabled = false;
      btn.textContent = 'Guardar catálogo';
    }
  }

  fab.addEventListener('click', abrir);
  $('#cp-cerrar').addEventListener('click', cerrar);
  $('#cp-guardar').addEventListener('click', guardar);
  $('#cp-add').addEventListener('click', abrirFormPan);
  $('#cp-nuevo-cancelar').addEventListener('click', cerrarFormPan);
  $('#cp-nuevo-guardar').addEventListener('click', anadirPan);
  $('#cp-nuevo-nombre').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') { e.preventDefault(); anadirPan(); }
  });

  /* ── Horas de pedido de Zuaza/Tahona ── */
  let HORAS_PEDIDO = { zuaza: '08:00', tahona: '08:00' };
  let horasCargadas = false;

  function inputsHoras() {
    return [...document.querySelectorAll('.hora-prov')];
  }
  function esJefa() {
    try {
      const q = JSON.parse(localStorage.getItem('tienda-quien') || 'null');
      return !!(q && q.puesto === 'gerencia');
    } catch (e) { return false; }
  }
  function aplicarHoras() {
    const jefa = esJefa();
    inputsHoras().forEach((inp) => {
      const v = HORAS_PEDIDO[inp.dataset.prov];
      if (v && document.activeElement !== inp) inp.value = v;
      inp.disabled = !jefa;
      inp.title = jefa ? 'Hora de pedido' : 'Solo Jefa puede cambiar la hora de pedido';
    });
  }
  async function cargarHoras() {
    try {
      const r = await fetch('api/panes-config', { cache: 'no-store' });
      if (!r.ok) return false;
      const d = await r.json();
      if (!d.ok || !d.horasPedido) return false;
      HORAS_PEDIDO = {
        zuaza: d.horasPedido.zuaza || '08:00',
        tahona: d.horasPedido.tahona || '08:00'
      };
      horasCargadas = true;
      aplicarHoras();
      return true;
    } catch (e) { return false; }
  }
  async function guardarHoras() {
    const horas = {};
    inputsHoras().forEach((inp) => { horas[inp.dataset.prov] = inp.value; });
    if (!horas.zuaza || !horas.tahona) return;
    HORAS_PEDIDO = horas;
    try {
      await fetch('api/panes-config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ horasPedido: horas })
      });
    } catch (e) { /* se reintenta al volver a cambiar */ }
  }
  document.addEventListener('change', (e) => {
    if (e.target && e.target.classList && e.target.classList.contains('hora-prov')) {
      if (!esJefa()) { aplicarHoras(); return; }
      guardarHoras();
    }
  });
  setInterval(() => {
    if (inputsHoras().length) {
      if (!horasCargadas) cargarHoras();
      else aplicarHoras();
    }
  }, 2000);
  cargarHoras();

  /* La pantalla antigua de Panadería lee el Coste del catálogo. Se reintenta
     hasta que haya sesión (la app puede cargar antes de que se entre). */
  let preciosCargados = false;
  async function cargarPrecios() {
    if (!window.recargarPreciosPanes) return false;
    const ok = await window.recargarPreciosPanes();
    if (ok) preciosCargados = true;
    return ok;
  }
  cargarPrecios();
  setInterval(() => { if (!preciosCargados) cargarPrecios(); }, 2500);

  /* Si la app se queda abierta y se entra después, el botón aparece solo. */
  setInterval(comprobar, 2500);
  comprobar();
})();
