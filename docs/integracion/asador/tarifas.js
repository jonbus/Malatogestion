'use strict';

/**
 * Tarifas de venta del pan por FECHA DE RECOGIDA (D-429).
 *
 * Los ficheros de tarifas (docs/precios/tarifas-pan-*.json) se instalan en la Pi
 * en /opt/malato-precios/ (junto al script del timer). Aquí se leen con una
 * caché por firma de ficheros: si se añade o cambia un JSON, se recarga solo,
 * sin reiniciar el asador. Si la carpeta no existe o un fichero está mal, no se
 * rompe nada: ese grupo simplemente sigue usando products.price.
 *
 * La regla es la misma que en Gestión y en aplicar-asador.py:
 *   tarifa vigente = tramo con «desde» más reciente que sea <= la fecha;
 *   si no hay ninguno anterior, el tramo más antiguo.
 * Las fechas son AAAA-MM-DD y se comparan como texto.
 *
 * OJO: aquí solo se leen los precios de VENTA (los que se cobran en el asador).
 */

const fs = require('fs');
const path = require('path');

const DIR = process.env.MALATO_TARIFAS_DIR
  ? path.resolve(process.env.MALATO_TARIFAS_DIR)
  : '/opt/malato-precios';
const GRUPOS = ['zuaza', 'tahona', 'panmalato'];
const RE_FECHA = /^\d{4}-\d{2}-\d{2}$/;
const RE_FICHERO = /^tarifas-pan-([a-z0-9_]+)\.json$/;

let cache = { firma: null, grupos: new Map() };
const avisados = new Set();

/** Fecha local (zona horaria de la máquina) en AAAA-MM-DD. */
function hoyLocal() {
  const d = new Date();
  const p2 = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}`;
}

/** Fecha válida AAAA-MM-DD; si no lo es, la de hoy. */
function normalizarFecha(fecha) {
  const f = String(fecha == null ? '' : fecha).trim().slice(0, 10);
  return RE_FECHA.test(f) ? f : hoyLocal();
}

function avisarUnaVez(clave, texto) {
  if (avisados.has(clave)) return;
  avisados.add(clave);
  try { console.warn(texto); } catch (e) { /* sin consola: no pasa nada */ }
}

function ficheros() {
  try {
    return fs.readdirSync(DIR).filter((n) => RE_FICHERO.test(n)).sort();
  } catch (e) {
    return [];
  }
}

function firmaDeFicheros(nombres) {
  return nombres.map((n) => {
    try {
      const st = fs.statSync(path.join(DIR, n));
      return `${n}:${st.size}:${st.mtimeMs}`;
    } catch (e) {
      return `${n}:?`;
    }
  }).join('|');
}

/** Lee (o devuelve de caché) el mapa grupo -> clave -> tramos de venta ordenados. */
function leerGrupos() {
  const nombres = ficheros();
  const firma = firmaDeFicheros(nombres);
  if (firma === cache.firma) return cache.grupos;

  const grupos = new Map();
  if (!nombres.length) {
    avisarUnaVez('sin-tarifas', `[tarifas] No hay tarifas-pan-*.json en ${DIR}: los panes usan products.price.`);
  }
  for (const nombre of nombres) {
    try {
      const json = JSON.parse(fs.readFileSync(path.join(DIR, nombre), 'utf8'));
      const grupo = String(json.grupo || (RE_FICHERO.exec(nombre) || [])[1] || '').trim().toLowerCase();
      if (!GRUPOS.includes(grupo)) {
        avisarUnaVez(`grupo:${nombre}`, `[tarifas] ${nombre}: grupo desconocido "${grupo}"; se ignora.`);
        continue;
      }
      if (!json.panes || typeof json.panes !== 'object' || Array.isArray(json.panes)) {
        avisarUnaVez(`panes:${nombre}`, `[tarifas] ${nombre}: no trae "panes"; se ignora.`);
        continue;
      }
      const mapa = grupos.get(grupo) || new Map();
      for (const [canon, pan] of Object.entries(json.panes)) {
        if (!pan || !Array.isArray(pan.venta)) continue;
        const tramos = pan.venta
          .map((t) => ({ desde: String((t && t.desde) || '').trim(), precio: Number(t && t.precio) }))
          .filter((t) => RE_FECHA.test(t.desde) && Number.isFinite(t.precio) && t.precio >= 0)
          .sort((a, b) => a.desde.localeCompare(b.desde));
        if (!tramos.length) {
          avisarUnaVez(`venta:${nombre}:${canon}`, `[tarifas] ${nombre}: "${canon}" no tiene tramos de venta válidos.`);
          continue;
        }
        // La clave canónica y sus alias (p. ej. txoripan -> txoripan_zuaza).
        const claves = [canon, ...(Array.isArray(pan.alias) ? pan.alias : [])];
        for (const c of claves) {
          const clave = String(c || '').trim().toLowerCase();
          if (clave && !mapa.has(clave)) mapa.set(clave, tramos);
        }
      }
      grupos.set(grupo, mapa);
    } catch (e) {
      avisarUnaVez(`leer:${nombre}`, `[tarifas] No se pudo leer ${nombre}: ${e.message}; se ignora.`);
    }
  }
  cache = { firma, grupos };
  return grupos;
}

/** Tramo vigente para una fecha: el último con «desde» <= fecha; si no, el más antiguo. */
function tramoVigente(tramos, fecha) {
  const f = normalizarFecha(fecha);
  let elegido = null;
  for (const t of tramos) {
    if (t.desde <= f) elegido = t;
    else break;
  }
  return elegido || tramos[0];
}

/**
 * Tarifa de venta de un pan para una fecha de recogida.
 * Devuelve { grupo, clave, fecha, desde, precio } o null si ese pan no tiene tarifa.
 */
function tarifaVigente(grupo, clave, fecha) {
  const g = String(grupo == null ? '' : grupo).trim().toLowerCase();
  const c = String(clave == null ? '' : clave).trim().toLowerCase();
  if (!g || !c) return null;
  const mapa = leerGrupos().get(g);
  const tramos = mapa && mapa.get(c);
  if (!tramos || !tramos.length) return null;
  const f = normalizarFecha(fecha);
  const t = tramoVigente(tramos, f);
  return { grupo: g, clave: c, fecha: f, desde: t.desde, precio: t.precio };
}

/** Precio de venta (número) o null si el producto no está en la tarifa. */
function precioVenta(grupo, clave, fecha) {
  const t = tarifaVigente(grupo, clave, fecha);
  return t ? t.precio : null;
}

/**
 * Copia los productos añadiendo:
 *   · price_base = el precio guardado en products.price (el del catálogo);
 *   · price = el PVP de la tarifa vigente a la fecha de recogida, solo para los
 *     panes (category='panaderia') que estén en la tarifa de su grupo;
 *   · tarifa = { grupo, clave, fecha, desde, precio } cuando se ha aplicado.
 * Los demás productos (asador, panes sin tarifa…) se quedan con products.price.
 */
function aplicarTarifas(productos, fecha) {
  const f = normalizarFecha(fecha);
  return (Array.isArray(productos) ? productos : []).map((p) => {
    const base = Number(p && p.price);
    const salida = Object.assign({}, p, { price_base: base });
    if (p && p.category === 'panaderia') {
      const t = tarifaVigente(p.grupo || 'panmalato', p.clave, f);
      if (t) {
        salida.price = t.precio;
        salida.tarifa = { grupo: t.grupo, clave: t.clave, fecha: t.fecha, desde: t.desde, precio: t.precio };
      }
    }
    return salida;
  });
}

/** Diagnóstico (para pruebas y para el registro): qué tarifas hay y cuál es la de hoy. */
function estado() {
  const grupos = leerGrupos();
  return {
    dir: DIR,
    fecha: normalizarFecha(),
    grupos: Array.from(grupos.keys()).map((g) => ({
      grupo: g,
      panes: Array.from(grupos.get(g).keys()),
    })),
  };
}

module.exports = {
  DIR,
  GRUPOS,
  hoyLocal,
  normalizarFecha,
  tramoVigente,
  tarifaVigente,
  precioVenta,
  aplicarTarifas,
  estado,
};
