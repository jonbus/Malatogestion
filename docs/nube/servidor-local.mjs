/* Servidor local para probar la app antes de subirla.
   Sirve public/ y atiende /api/... con el mismo nucleo que usará Netlify.

   Uso:  node docs/nube/servidor-local.mjs [puerto]
*/
import http from 'node:http';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const nucleo = require('./netlify/functions/nucleo.js');

const AQUI = path.dirname(fileURLToPath(import.meta.url));
const PUBLICO = path.join(AQUI, 'public');
const EXTRAS = path.join(AQUI, 'extras'); /* EXTRA ASADOR */
const DATOS = path.join(AQUI, '.datos');
const FICHERO = path.join(DATOS, 'estado.json');
const PUERTO = Number(process.argv[2] || 8099);

/* Copias diarias de los datos de gestión. */
const COPIAS = path.resolve(process.env.COPIAS_DIR || path.join(os.homedir(), 'copias-gestion'));
/* Catálogo de panes: fuente única para MalatoGestión y el asador. */
const F_PANES = path.join(DATOS, 'panes.json');
const F_ACTIVIDADES = path.join(DATOS, 'actividades.json');
function leerActividades() {
  try {
    if (!fs.existsSync(F_ACTIVIDADES)) return {};
    const d = JSON.parse(fs.readFileSync(F_ACTIVIDADES, 'utf8') || '{}');
    return (d && typeof d === 'object' && !Array.isArray(d)) ? d : {};
  } catch (e) { return {}; }
}
function guardarActividades(d) {
  const txt = JSON.stringify(d || {}, null, 1);
  if (txt.length > 400000) throw new Error('demasiado grande');
  const tmp = F_ACTIVIDADES + '.tmp';
  fs.writeFileSync(tmp, txt, { mode: 0o600 });
  fs.renameSync(tmp, F_ACTIVIDADES);
  return d;
}
const PANES_DEFAULT = [
  { clave: 'casero', nombre: 'Casero', grupo: 'zuaza', coste: 3.65, pvp: 3.65, activo: true },
  { clave: 'pasas_nueces', nombre: 'Pasas/Nueces', grupo: 'zuaza', coste: 4.65, pvp: 4.65, activo: true },
  { clave: 'integral', nombre: 'Integral', grupo: 'zuaza', coste: 3.15, pvp: 3.15, activo: true },
  { clave: 'txoripan_zuaza', nombre: 'Txoripan', grupo: 'zuaza', coste: 1.85, pvp: 1.85, activo: true },
  { clave: 'molde', nombre: 'Molde', grupo: 'zuaza', coste: 3.65, pvp: 3.65, activo: true },
  { clave: 'barra_casera', nombre: 'Barra Casera', grupo: 'zuaza', coste: 2.15, pvp: 2.15, activo: true },
  { clave: 'cereales', nombre: 'Cereales', grupo: 'zuaza', coste: 3.85, pvp: 3.85, activo: true },
  { clave: 'maiz', nombre: 'Maíz', grupo: 'zuaza', coste: 3.85, pvp: 3.85, activo: true },
  { clave: 'txapata', nombre: 'Txapata', grupo: 'tahona', coste: 1.85, pvp: 1.85, activo: true },
  { clave: 'txapatita', nombre: 'Txapatita', grupo: 'tahona', coste: 1.10, pvp: 1.10, activo: true },
  { clave: 'barra', nombre: 'Barra', grupo: 'tahona', coste: 1.50, pvp: 1.50, activo: true },
  { clave: 'cuarto', nombre: 'Cuarto', grupo: 'tahona', coste: 1.20, pvp: 1.20, activo: true },
  { clave: 'txoripan_tahona', nombre: 'Txoripan', grupo: 'tahona', coste: 1.80, pvp: 1.80, activo: true },
  { clave: 'mediterranea', nombre: 'Mediterránea', grupo: 'panmalato', coste: 1.20, pvp: 1.50, activo: true },
  { clave: 'premiere', nombre: 'Premiere', grupo: 'panmalato', coste: 1.16, pvp: 1.45, activo: true },
  { clave: 'baguette', nombre: 'Baguette', grupo: 'panmalato', coste: 1.00, pvp: 1.25, activo: true },
  { clave: 'txapata_lena', nombre: 'Txapata Leña', grupo: 'panmalato', coste: 1.28, pvp: 1.60, activo: true },
  { clave: 'trainera_cereales', nombre: 'Trainera Cereales', grupo: 'panmalato', coste: 1.56, pvp: 1.95, activo: true },
  { clave: 'trainera_maiz', nombre: 'Trainera Maíz', grupo: 'panmalato', coste: 1.56, pvp: 1.95, activo: true },
  { clave: 'hogaza_sartaceno', nombre: 'Hogaza Trigo Sartaceno', grupo: 'panmalato', coste: 2.36, pvp: 2.95, activo: true }
];
const COOKIE_GERENCIA = 'malato_gerencia';
/* la Jefa no vuelve a meter su clave en ese dispositivo en una semana (D-310) */
const HORAS_GERENCIA = 168;
const COOKIE_SESION = 'malato_sesion';
const ID_COPIA = /^\d{4}-\d{2}-\d{2}_\d{6}$/;
/* las claves de cada trabajador: .datos/claves.json (D-365) */
const F_CLAVES = path.join(DATOS, 'claves.json');
function leerClaves() {
  try {
    if (!fs.existsSync(F_CLAVES)) return {};
    const d = JSON.parse(fs.readFileSync(F_CLAVES, 'utf8') || '{}');
    return (d && typeof d === 'object') ? d : {};
  } catch (e) { return {}; }
}
function guardarClaves(d) {
  const tmp = F_CLAVES + '.tmp';
  fs.writeFileSync(tmp, JSON.stringify(d || {}, null, 1), { encoding: 'utf8', mode: 0o600 });
  try { fs.chmodSync(tmp, 0o600); } catch (e) {}
  fs.renameSync(tmp, F_CLAVES);
}
/* «s.a.» -> «SA» */
function normIni(x) {
  return String(x || '').toUpperCase().normalize('NFD').replace(/[^A-Z0-9]/g, '');
}
/* busca al trabajador por sus iniciales */
function porIniciales(ini) {
  const claves = leerClaves();
  const buscado = normIni(ini);
  if (!buscado) return null;
  for (const id of Object.keys(claves)) {
    const x = claves[id] || {};
    if (normIni(x.ini) === buscado) return { id: id, ini: x.ini || '', pw: x.pw || '',
                                              puesto: x.puesto, numero: x.numero };
  }
  return null;
}
function porId(id) {
  const claves = leerClaves();
  const x = claves[id];
  if (!x) return null;
  return { id: id, ini: x.ini || '', pw: x.pw || '', puesto: x.puesto, numero: x.numero };
}

if (!fs.existsSync(DATOS)) fs.mkdirSync(DATOS, { recursive: true });

/* almacén en un fichero, con la misma forma que Netlify Blobs */
const store = {
  async get(clave, opciones) {
    if (!fs.existsSync(FICHERO)) return null;
    const txt = fs.readFileSync(FICHERO, 'utf8');
    if (!txt) return null;
    const todo = JSON.parse(txt);
    const v = todo[clave];
    if (v === undefined) return null;
    return opciones && opciones.type === 'json' ? v : JSON.stringify(v);
  },
  async setJSON(clave, valor) {
    let todo = {};
    if (fs.existsSync(FICHERO)) {
      try { todo = JSON.parse(fs.readFileSync(FICHERO, 'utf8') || '{}'); } catch (e) { todo = {}; }
    }
    todo[clave] = valor;
    fs.writeFileSync(FICHERO, JSON.stringify(todo, null, 1), 'utf8');
  }
};

/* la clave de la jefa: del entorno, o de un fichero al lado */
let pinGerencia = String(process.env.GERENCIA_PIN || '').trim();
const F_PIN = path.join(AQUI, '.pin');
if (!pinGerencia && fs.existsSync(F_PIN)) {
  pinGerencia = fs.readFileSync(F_PIN, 'utf8').trim();
}
/* Modo prueba: estado completamente separado y sin registro de actividades. */
let pruebaPin = String(process.env.PRUEBA_PIN || '').trim();
const F_PRUEBA = path.join(AQUI, '.pin-prueba');
if (!pruebaPin && fs.existsSync(F_PRUEBA)) {
  pruebaPin = fs.readFileSync(F_PRUEBA, 'utf8').trim();
}
const storePrueba = {
  async get(clave, opciones) {
    return store.get(clave === 'estado' ? 'estado-prueba' : clave, opciones);
  },
  async setJSON(clave, valor) {
    return store.setJSON(clave === 'estado' ? 'estado-prueba' : clave, valor);
  }
};
const manejar = nucleo.crearManejador({ store, pinGerencia: pinGerencia });
const manejarPrueba = nucleo.crearManejador({ store: storePrueba, pinGerencia: '' });

/* ------------------------------------------------------------------ */
/*  La sesión de la Jefa: cookie firmada, para las copias              */
/* ------------------------------------------------------------------ */

function esHttps(req) {
  const proto = String(req.headers['x-forwarded-proto'] || '').split(',')[0].trim();
  return proto === 'https' || Boolean(req.socket.encrypted);
}

function firmaGerencia(expira) {
  return crypto.createHmac('sha256', pinGerencia)
    .update('malato-gerencia-v1.' + expira)
    .digest('base64url');
}

function crearTokenGerencia() {
  const expira = Date.now() + HORAS_GERENCIA * 60 * 60 * 1000;
  return `v1.${expira}.${firmaGerencia(expira)}`;
}

/* la sesión de un trabajador: id.expira.firma (vale una semana) */
function firmaSesion(id, expira, prueba = false) {
  return crypto.createHmac('sha256', pinGerencia || 'malato')
    .update('malato-sesion-v1.' + (prueba ? 'prueba.' : '') + id + '.' + expira)
    .digest('base64url');
}
function tokenSesion(id, prueba = false) {
  const expira = Date.now() + HORAS_GERENCIA * 60 * 60 * 1000;
  return `${prueba ? 'p.' : ''}${encodeURIComponent(id)}.${expira}.` +
         firmaSesion(id, expira, prueba);
}
function sesionValida(req) {
  const token = leerCookie(req, COOKIE_SESION);
  if (!token) return null;
  const trozos = String(token).split('.');
  let prueba = false, id = '', expira = 0, firma = '';
  if (trozos.length === 4 && trozos[0] === 'p') {
    prueba = true;
    id = decodeURIComponent(trozos[1]);
    expira = Number(trozos[2]);
    firma = trozos[3];
  } else if (trozos.length === 3) {
    id = decodeURIComponent(trozos[0]);
    expira = Number(trozos[1]);
    firma = trozos[2];
  } else return null;
  if (!id || !expira || expira <= Date.now()) return null;
  const esperada = Buffer.from(firmaSesion(id, expira, prueba));
  const dada = Buffer.from(firma);
  if (esperada.length !== dada.length) return null;
  if (!crypto.timingSafeEqual(esperada, dada)) return null;
  const tr = porId(id);
  if (!tr) return null;
  return { id: tr.id, puesto: tr.puesto, numero: tr.numero, ini: tr.ini, prueba };
}

/* el cuerpo de un POST, leído aquí mismo (antes de pasar al núcleo) */
function cuerpoDe(req) {
  return new Promise((ok) => {
    let t = '';
    req.on('data', c => { t += c; });
    req.on('end', () => ok(t));
  });
}

function leerCookie(req, nombre) {
  const crudo = req.headers.cookie || '';
  for (const trozo of crudo.split(';')) {
    const i = trozo.indexOf('=');
    if (i < 0) continue;
    if (trozo.slice(0, i).trim() !== nombre) continue;
    try { return decodeURIComponent(trozo.slice(i + 1).trim()); } catch (e) { return null; }
  }
  return null;
}

function gerenciaValida(req) {
  if (!pinGerencia) return false;
  const token = leerCookie(req, COOKIE_GERENCIA);
  if (!token) return false;
  const m = /^v1\.(\d{10,16})\.([A-Za-z0-9_-]{20,64})$/.exec(token);
  if (!m) return false;
  const expira = Number(m[1]);
  if (!Number.isFinite(expira) || expira < Date.now()) return false;
  const esperada = Buffer.from(firmaGerencia(expira));
  const dada = Buffer.from(m[2]);
  return esperada.length === dada.length && crypto.timingSafeEqual(esperada, dada);
}

function cookieGerencia(req, borrar = false) {
  const seguro = esHttps(req) ? '; Secure' : '';
  const valor = borrar ? '' : encodeURIComponent(crearTokenGerencia());
  const edad = borrar ? 0 : HORAS_GERENCIA * 60 * 60;
  return `${COOKIE_GERENCIA}=${valor}; Path=/; HttpOnly; SameSite=Lax; ` +
         `Max-Age=${edad}${seguro}`;
}

function responderJson(res, estado, cuerpo) {
  res.writeHead(estado, { 'Content-Type': 'application/json; charset=utf-8',
                          'Cache-Control': 'no-store' });
  res.end(JSON.stringify(cuerpo));
}

/* ------------------------------------------------------------------ */
/*  Catálogo de panes                                                  */
/* ------------------------------------------------------------------ */

function leerPanes() {
  try {
    if (!fs.existsSync(F_PANES)) return PANES_DEFAULT.map((p) => ({ ...p }));
    const d = JSON.parse(fs.readFileSync(F_PANES, 'utf8') || '{}');
    const lista = Array.isArray(d) ? d : d.panes;
    if (!Array.isArray(lista)) return PANES_DEFAULT.map((p) => ({ ...p }));
    return lista;
  } catch (e) {
    return PANES_DEFAULT.map((p) => ({ ...p }));
  }
}

function guardarPanes(panes) {
  const tmp = F_PANES + '.tmp';
  fs.writeFileSync(tmp, JSON.stringify({ panes }, null, 1), { mode: 0o600 });
  fs.renameSync(tmp, F_PANES);
  try { fs.chmodSync(F_PANES, 0o600); } catch (e) {}
}

function validarPanes(entrada) {
  if (!Array.isArray(entrada)) throw new Error('El catálogo no es una lista.');
  if (entrada.length === 0 || entrada.length > 100) throw new Error('Número de panes no válido.');
  const claves = new Set();
  const nombres = new Set();
  const salida = [];
  for (const p of entrada) {
    const clave = String(p && p.clave || '').trim();
    const nombre = String(p && p.nombre || '').trim();
    const grupo = String(p && p.grupo || '').trim();
    const coste = Number(p && p.coste);
    const pvp = Number(p && p.pvp);
    if (!/^[a-z0-9_]{2,40}$/.test(clave)) throw new Error('Clave de pan no válida: ' + clave);
    if (claves.has(clave)) throw new Error('Clave repetida: ' + clave);
    if (!nombre || nombre.length > 80) throw new Error('Nombre de pan no válido: ' + clave);
    if (!['zuaza', 'tahona', 'panmalato'].includes(grupo)) throw new Error('Grupo no válido: ' + grupo);
    const nk = grupo + '|' + nombre.toLocaleLowerCase('es');
    if (nombres.has(nk)) throw new Error('Nombre repetido en el mismo proveedor: ' + nombre);
    nombres.add(nk);
    if (!Number.isFinite(coste) || coste < 0 || coste > 1000) throw new Error('Coste no válido: ' + clave);
    if (!Number.isFinite(pvp) || pvp < 0 || pvp > 1000) throw new Error('PVP no válido: ' + clave);
    claves.add(clave);
    salida.push({ clave, nombre, grupo, coste, pvp, activo: p.activo !== false });
  }
  return salida;
}

async function sincronizarAsador(panes) {
  try {
    const r = await fetch('http://127.0.0.1:8080/api/admin/sync-panes', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ panes })
    });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) return { ok: false, error: d.error || ('HTTP ' + r.status) };
    return { ok: true, ...d };
  } catch (e) {
    return { ok: false, error: e.message || 'no se pudo contactar con el asador' };
  }
}

function puedePanes(req) {
  /* El catálogo solo lo edita Jefa. */
  return gerenciaValida(req);
}

/* Lectura de precios para la pantalla antigua de Panadería: cualquier
   trabajador con sesión puede leer, pero solo Jefa puede editar. */
function puedeLeerPanes(req) {
  return gerenciaValida(req) || !!sesionValida(req);
}

/* ------------------------------------------------------------------ */
/*  Horas de pedido de los proveedores                                 */
/* ------------------------------------------------------------------ */

const F_PANES_CONFIG = path.join(DATOS, 'panes-config.json');
const HORAS_PEDIDO_DEFAULT = { zuaza: '08:00', tahona: '08:00' };
const PROVEEDORES_DEFAULT = {
  zuaza: { hora: '14:00', telefono: '34635739926', contacto: 'Patxi' },
  tahona: { hora: '14:00', telefono: '34650160078', contacto: 'Jon' }
};
const HORA_RE = /^([01]\d|2[0-3]):[0-5]\d$/;

function limpiaTelefono(v) {
  return String(v || '').replace(/\D/g, '').slice(0, 15);
}

function leerProveedoresConfig(d) {
  const g = (d && d.proveedores) || {};
  const salida = {};
  for (const k of ['zuaza', 'tahona']) {
    const x = g[k] || {};
    salida[k] = {
      hora: HORA_RE.test(String(x.hora || '')) ? String(x.hora) : PROVEEDORES_DEFAULT[k].hora,
      telefono: limpiaTelefono(x.telefono) || PROVEEDORES_DEFAULT[k].telefono,
      contacto: String(x.contacto || '').trim().slice(0, 60) || PROVEEDORES_DEFAULT[k].contacto
    };
  }
  return salida;
}

function leerConfigPanes() {
  try {
    if (!fs.existsSync(F_PANES_CONFIG)) {
      return { horasPedido: { ...HORAS_PEDIDO_DEFAULT }, proveedores: { ...PROVEEDORES_DEFAULT } };
    }
    const d = JSON.parse(fs.readFileSync(F_PANES_CONFIG, 'utf8') || '{}');
    const h = (d && d.horasPedido) || {};
    return { horasPedido: {
      zuaza: HORA_RE.test(h.zuaza || '') ? h.zuaza : HORAS_PEDIDO_DEFAULT.zuaza,
      tahona: HORA_RE.test(h.tahona || '') ? h.tahona : HORAS_PEDIDO_DEFAULT.tahona
    }, proveedores: leerProveedoresConfig(d) };
  } catch (e) {
    return { horasPedido: { ...HORAS_PEDIDO_DEFAULT }, proveedores: { ...PROVEEDORES_DEFAULT } };
  }
}

function guardarConfigPanes(cfg) {
  const actual = leerConfigPanes();
  const salida = {
    horasPedido: { ...actual.horasPedido },
    proveedores: JSON.parse(JSON.stringify(actual.proveedores))
  };
  if (cfg && cfg.horasPedido) {
    for (const k of ['zuaza', 'tahona']) {
      if (cfg.horasPedido[k] === undefined) continue;
      const v = String(cfg.horasPedido[k] || '').trim();
      if (!HORA_RE.test(v)) throw new Error('Hora no válida para ' + k);
      salida.horasPedido[k] = v;
    }
  }
  if (cfg && cfg.proveedores) {
    for (const k of ['zuaza', 'tahona']) {
      if (!cfg.proveedores[k]) continue;
      const x = cfg.proveedores[k] || {};
      const hora = String(x.hora || '').trim();
      if (!HORA_RE.test(hora)) throw new Error('Hora de aviso no válida para ' + k);
      const telefono = limpiaTelefono(x.telefono);
      if (telefono.length < 9) throw new Error('Teléfono WhatsApp no válido para ' + k);
      const contacto = String(x.contacto || '').trim().slice(0, 60);
      if (!contacto) throw new Error('Falta el nombre de contacto de ' + k);
      salida.proveedores[k] = { hora, telefono, contacto };
    }
  }
  const tmp = F_PANES_CONFIG + '.tmp';
  fs.writeFileSync(tmp, JSON.stringify(salida, null, 1), { mode: 0o600 });
  fs.renameSync(tmp, F_PANES_CONFIG);
  try { fs.chmodSync(F_PANES_CONFIG, 0o600); } catch (e) {}
  return salida;
}

/* Corte del pedido: para recoger el día D, el pedido sale el día D-1 a la
   hora configurada para ese proveedor. PanMalato no tiene proveedor. */
function antelacionDe(grupo, pickupDate, creado) {
  if (grupo === 'panmalato') return 0;
  const cfg = leerConfigPanes();
  const hora = cfg.horasPedido[grupo] || '08:00';
  const [hh, mm] = hora.split(':').map(Number);
  const corte = new Date(`${pickupDate}T${String(hh).padStart(2, '0')}:${String(mm).padStart(2, '0')}:00`);
  corte.setDate(corte.getDate() - 1);
  const t = creado instanceof Date && !Number.isNaN(creado.getTime()) ? creado : new Date();
  return t <= corte ? 1 : 0;
}

/* ------------------------------------------------------------------ */
/*  Asador -> encargos de pan                                          */
/* ------------------------------------------------------------------ */

function nombreGrupo(grupo) {
  return grupo === 'zuaza' ? 'Zuaza' : grupo === 'tahona' ? 'Tahona' : 'PanMalato';
}

async function crearEncargosAsador(datos) {
  const asadorId = String(datos && datos.asador_id || '').trim();
  if (!asadorId) throw new Error('falta el id del pedido del asador');
  const estado = (await store.get('estado', { type: 'json' })) || {};
  if (!Array.isArray(estado.encargosFecha)) estado.encargosFecha = [];

  /* Pedido anulado: se retiran todos sus encargos de pan. */
  if (datos && datos.cancelado === true) {
    const antes = estado.encargosFecha.length;
    estado.encargosFecha = estado.encargosFecha.filter((x) =>
      !(x && x.origen === 'asador' && String(x.asador_id) === asadorId)
    );
    const cancelados = antes - estado.encargosFecha.length;
    estado.version = Number(estado.version || 0) + 1;
    await store.setJSON('estado', estado);
    return { encargos: [], total: 0, cancelados };
  }

  const cliente = String(datos && datos.cliente || '').trim().slice(0, 60);
  const pickupDate = String(datos && datos.pickup_date || '');
  const pickupTime = String(datos && datos.pickup_time || '').slice(0, 5);
  const creado = new Date(String(datos && datos.created_at || '').replace(' ', 'T') || Date.now());
  if (!/^\d{4}-\d{2}-\d{2}$/.test(pickupDate)) throw new Error('fecha de recogida no válida');
  const grupos = (datos && datos.grupos) || {};
  const catalogo = leerPanes();
  const nombrePorClave = {};
  for (const p of catalogo) nombrePorClave[p.clave] = p.nombre;

  const hora = new Date().toLocaleTimeString('es-ES', { timeZone: 'Europe/Madrid', hour: '2-digit', minute: '2-digit' });
  const idsNuevos = new Set();
  const salida = [];

  for (const grupo of ['zuaza', 'tahona', 'panmalato']) {
    const items = Array.isArray(grupos[grupo]) ? grupos[grupo] : [];
    const lineas = items
      .map((x) => ({
        nombre: String((x && (nombrePorClave[x.clave] || x.nombre)) || '').trim().slice(0, 80),
        cantidad: Number(x && x.qty)
      }))
      .filter((x) => x.nombre && Number.isFinite(x.cantidad) && x.cantidad > 0);
    if (!lineas.length) continue;

    const id = 'asador-' + asadorId + '-' + grupo;
    idsNuevos.add(id);
    const antelacion = antelacionDe(grupo, pickupDate, creado);
    const e = estado.encargosFecha.find((x) => String(x.id) === id);
    if (e) {
      e.que = nombreGrupo(grupo);
      e.cliente = cliente;
      e.productos = lineas;
      e.producto = lineas[0].nombre;
      e.cantidad = lineas[0].cantidad;
      e.tipo = 'dia';
      e.desde = pickupDate;
      e.hasta = pickupDate;
      e.dias = [];
      e.quienPide = 'coordinacion';
      e.quienRecibe = e.quienRecibe || 'coordinacion';
      e.nota = 'Asador · recogida ' + (pickupTime || '');
      e.origen = 'asador';
      e.asador_id = asadorId;
      e.asador_grupo = grupo;
      /* Si el personal ya la cambió a mano, se respeta. */
      if (e.antelacion === e.antelacionAuto || e.antelacionAuto === undefined) {
        e.antelacion = antelacion;
        e.antelacionAuto = antelacion;
      }
      e.qEdit = 'asador';
      e.hEdit = hora;
      salida.push(e);
    } else {
      const nuevo = {
        id: id,
        que: nombreGrupo(grupo),
        cliente: cliente,
        productos: lineas,
        producto: lineas[0].nombre,
        cantidad: lineas[0].cantidad,
        tipo: 'dia',
        desde: pickupDate,
        hasta: pickupDate,
        dias: [],
        antelacion: antelacion,
        antelacionAuto: antelacion,
        quienPide: 'coordinacion',
        quienRecibe: 'coordinacion',
        nota: 'Asador · recogida ' + (pickupTime || ''),
        q: 'asador',
        h: hora,
        pedidos: {},
        recibidos: {},
        entregados: {},
        origen: 'asador',
        asador_id: asadorId,
        asador_grupo: grupo
      };
      estado.encargosFecha.push(nuevo);
      salida.push(nuevo);
    }
  }

  /* Si el pedido del asador ya no trae un grupo, se retira su encargo. */
  estado.encargosFecha = estado.encargosFecha.filter((x) =>
    !(x && x.origen === 'asador' && String(x.asador_id) === asadorId && !idsNuevos.has(String(x.id)))
  );

  estado.version = Number(estado.version || 0) + 1;
  await store.setJSON('estado', estado);
  return { encargos: salida, total: salida.length };
}

/* ------------------------------------------------------------------ */
/*  Las copias de seguridad                                            */
/* ------------------------------------------------------------------ */

function listarCopias() {
  if (!fs.existsSync(COPIAS)) return [];
  const salida = [];
  for (const e of fs.readdirSync(COPIAS, { withFileTypes: true })) {
    if (!e.isDirectory() || !ID_COPIA.test(e.name)) continue;
    const dir = path.join(COPIAS, e.name);
    const f = path.join(dir, 'estado.json');
    if (!fs.existsSync(f)) continue;
    let marcas = null, encargos = null;
    try {
      const info = fs.readFileSync(path.join(dir, 'INFO.txt'), 'utf8');
      for (const linea of info.split('\n')) {
        const i = linea.indexOf(':');
        if (i < 0) continue;
        const k = linea.slice(0, i).trim();
        const v = linea.slice(i + 1).trim();
        if (k === 'Marcas' && /^\d+$/.test(v)) marcas = Number(v);
        if (k === 'Encargos' && /^\d+$/.test(v)) encargos = Number(v);
      }
    } catch (e) { /* sin INFO: se enseña igual, sin contadores */ }
    const [fecha, hora] = e.name.split('_');
    const [a, m, d] = fecha.split('-');
    salida.push({
      id: e.name,
      fecha: `${d}/${m}/${a} ${hora.slice(0, 2)}:${hora.slice(2, 4)}`,
      tamano: fs.statSync(f).size,
      marcas: marcas,
      encargos: encargos
    });
  }
  return salida.sort((a, b) => b.id.localeCompare(a.id));
}

/* ------------------------------------------------------------------ */
/*  El servidor                                                        */
/* ------------------------------------------------------------------ */

const TIPOS = {
  '.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8', '.json': 'application/json; charset=utf-8',
  '.png': 'image/png', '.svg': 'image/svg+xml', '.ico': 'image/x-icon',
  '.webmanifest': 'application/manifest+json'
};

const servidor = http.createServer(async (req, res) => {
  const url = new URL(req.url, 'http://localhost');

  /* Entrar con iniciales y contraseña (D-365). La Jefa, con su clave, en cualquiera. */
  if (url.pathname === '/api/entrar' && req.method === 'POST') {
    let c = {};
    try { c = JSON.parse((await cuerpoDe(req)) || '{}'); } catch (e) { c = {}; }

    /* Modo prueba: clave maestra + persona concreta. Estado aislado. */
    const prueba = String(c.prueba || '').trim();
    if (prueba) {
      if (!pruebaPin || prueba !== String(pruebaPin).trim()) {
        return responderJson(res, 401, { ok: false, error: 'clave de prueba incorrecta' });
      }
      const tr = porId(String(c.id || '').trim()) || porIniciales(c.iniciales);
      if (!tr || tr.puesto === 'gerencia') {
        return responderJson(res, 401, { ok: false, error: 'elige una persona de tienda o coordinación' });
      }
      res.setHeader('Set-Cookie',
        `${COOKIE_SESION}=${encodeURIComponent(tokenSesion(tr.id, true))}; Path=/; ` +
        `HttpOnly; SameSite=Lax; Max-Age=${HORAS_GERENCIA * 60 * 60}`);
      return responderJson(res, 200, { ok: true, id: tr.id, puesto: tr.puesto,
        numero: tr.numero, ini: tr.ini, prueba: true });
    }

    /* la Jefa por el logo: su clave, como siempre (D-371) */
    const pin = String(c.pin || '').trim();
    if (pin && !String(c.id || '').trim() && !String(c.iniciales || '').trim()) {
      if (!pinGerencia || pin !== String(pinGerencia).trim()) {
        return responderJson(res, 401, { ok: false, error: 'clave incorrecta' });
      }
      res.setHeader('Set-Cookie', cookieGerencia(req));
      return responderJson(res, 200, { ok: true, puesto: 'gerencia' });
    }

    const clave = String(c.clave || '').trim();
    const tr = porIniciales(c.iniciales) || porId(String(c.id || '').trim());
    if (!tr) {
      return responderJson(res, 401, { ok: false, error: 'no existe ese trabajador' });
    }
    const pw = String(tr.pw || '');
    const esJefa = !!pinGerencia && clave === String(pinGerencia).trim();
    /* sin contraseña puesta todavía: se entra sin pedirla (D-368) */
    const sinClave = !pw;
    if (!sinClave && (clave !== pw && !esJefa)) {
      return responderJson(res, 401, { ok: false,
        error: clave ? 'contraseña incorrecta' : 'falta la contraseña' });
    }
    res.setHeader('Set-Cookie',
      `${COOKIE_SESION}=${encodeURIComponent(tokenSesion(tr.id))}; Path=/; ` +
      `HttpOnly; SameSite=Lax; Max-Age=${HORAS_GERENCIA * 60 * 60}`);
    return responderJson(res, 200, { ok: true, id: tr.id, puesto: tr.puesto,
      numero: tr.numero, ini: tr.ini, jefa: esJefa });
  }

  /* las iniciales de cada uno, para los botones (sin contraseñas) (D-367) */
  if (url.pathname === '/api/trabajadores' && req.method === 'GET') {
    const claves = leerClaves();
    const salida = {};
    for (const id of Object.keys(claves)) {
      const x = claves[id] || {};
      salida[id] = { ini: x.ini || '', puesto: x.puesto, numero: x.numero };
    }
    return responderJson(res, 200, { ok: true, trabajadores: salida });
  }
  /* Altas, cambios y bajas de trabajadoras: solo la Jefa. */
  if (url.pathname === '/api/trabajadores' && req.method === 'POST') {
    if (!gerenciaValida(req)) return responderJson(res, 401, { ok: false, error: 'solo Jefa' });
    try {
      const d = JSON.parse((await cuerpoDe(req)) || '{}');
      const claves = leerClaves();
      const idPedido = String(d.id || '').trim();
      const ini = String(d.ini || '').trim().slice(0, 40);
      const clave = String(d.clave || '');
      if (!ini) return responderJson(res, 400, { ok: false, error: 'falta el nombre' });
      if (!normIni(ini)) {
        return responderJson(res, 400, { ok: false, error: 'el nombre necesita alguna letra o número' });
      }
      for (const id of Object.keys(claves)) {
        if (id === idPedido) continue;
        if (normIni((claves[id] || {}).ini) === normIni(ini)) {
          return responderJson(res, 400, { ok: false, error: 'ya hay alguien con ese nombre' });
        }
      }
      if (idPedido) {
        const x = claves[idPedido];
        if (!x) return responderJson(res, 400, { ok: false, error: 'no existe esa trabajadora' });
        const puestoPedido = String(d.puesto || '').trim();
        if (puestoPedido && puestoPedido !== x.puesto) {
          return responderJson(res, 400, { ok: false,
            error: 'el puesto no se cambia; da de baja y vuelve a dar de alta' });
        }
        x.ini = ini;
        /* La clave de acceso de la Jefa (la del logo) se cambia en el servidor;
           aquí solo se cambia su nombre. */
        if (clave && x.puesto !== 'gerencia') x.pw = clave;
        guardarClaves(claves);
        return responderJson(res, 200, { ok: true, id: idPedido,
          trabajador: { ini: x.ini, puesto: x.puesto, numero: x.numero } });
      }
      /* Sin `puesto`, se mantiene el comportamiento anterior: alta de Asador. */
      const puesto = String(d.puesto || 'asador').trim();
      if (!['tienda', 'coordinacion', 'asador'].includes(puesto)) {
        return responderJson(res, 400, { ok: false, error: 'puesto no válido' });
      }
      if (!clave) return responderJson(res, 400, { ok: false, error: 'falta la contraseña' });
      const prefijo = puesto === 'tienda' ? 'op' : (puesto === 'coordinacion' ? 'co' : 'as');
      /* Tienda y Coordinación ocupan plazas fijas (1–3 y 1–2): si una queda
         libre por una baja, la siguiente alta ocupa esa plaza para que su
         fila del cuadrante y su contrato de Turno sigan cuadrando. Los
         Asadores y las plazas por encima de las fijas van al siguiente número. */
      let numero = 0;
      if (puesto === 'tienda' || puesto === 'coordinacion') {
        const maxPlazas = puesto === 'tienda' ? 3 : 2;
        for (let n = 1; n <= maxPlazas; n++) {
          const idCand = prefijo + n;
          const ocupado = Object.keys(claves).some(id => id === idCand ||
            ((claves[id] || {}).puesto === puesto && Number((claves[id] || {}).numero) === n));
          if (!ocupado) { numero = n; break; }
        }
      }
      if (!numero) {
        numero = 1;
        for (const id of Object.keys(claves)) {
          const x = claves[id] || {};
          if (x.puesto === puesto) numero = Math.max(numero, (Number(x.numero) || 0) + 1);
        }
      }
      /* El id tiene la forma de su puesto: op1, co2, as3… (como ge1):
         así el núcleo lo reconoce como persona y puede validar quién apunta. */
      let id = prefijo + numero;
      while (claves[id]) { numero++; id = prefijo + numero; }
      claves[id] = { ini: ini, puesto: puesto, numero: numero, pw: clave };
      guardarClaves(claves);
      return responderJson(res, 200, { ok: true, id: id,
        trabajador: { ini: ini, puesto: puesto, numero: numero } });
    } catch (e) {
      return responderJson(res, 400, { ok: false, error: e.message || 'no se pudo guardar' });
    }
  }
  if (url.pathname.startsWith('/api/trabajadores/') && req.method === 'DELETE') {
    if (!gerenciaValida(req)) return responderJson(res, 401, { ok: false, error: 'solo Jefa' });
    let id = '';
    try { id = decodeURIComponent(url.pathname.slice('/api/trabajadores/'.length)); }
    catch (e) { id = ''; }
    const claves = leerClaves();
    const x = claves[id];
    if (!x) return responderJson(res, 400, { ok: false, error: 'no existe esa trabajadora' });
    if (x.puesto === 'gerencia') {
      return responderJson(res, 400, { ok: false, error: 'a la Jefa no se le puede dar de baja' });
    }
    delete claves[id];
    guardarClaves(claves);
    return responderJson(res, 200, { ok: true, id: id });
  }

  /* ¿quién está dentro en este dispositivo? (la sesión de la semana) */
  if (url.pathname === '/api/sesion' && req.method === 'GET') {
    const s = sesionValida(req);
    if (!s) return responderJson(res, 401, { ok: false });
    return responderJson(res, 200, { ok: true, ...s, prueba: !!s.prueba });
  }

  /* Salir: se borra la sesión y, si la hay, la de la Jefa. */
  if (url.pathname === '/api/salir' && req.method === 'POST') {
    res.setHeader('Set-Cookie', [
      `${COOKIE_SESION}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0`,
      cookieGerencia(req, true)
    ]);
    return responderJson(res, 200, { ok: true });
  }

  /* Horas de pedido de Zuaza/Tahona. */
  if (url.pathname === '/api/panes-config' && req.method === 'GET') {
    if (!puedeLeerPanes(req)) return responderJson(res, 401, { ok: false, error: 'no autorizado' });
    return responderJson(res, 200, { ok: true, ...leerConfigPanes() });
  }
  if (url.pathname === '/api/panes-config' && req.method === 'POST') {
    /* La hora de pedido solo la cambia Jefa. */
    if (!gerenciaValida(req)) return responderJson(res, 401, { ok: false, error: 'solo Jefa' });
    try {
      const d = JSON.parse((await cuerpoDe(req)) || '{}');
      return responderJson(res, 200, { ok: true, ...guardarConfigPanes(d) });
    } catch (e) {
      return responderJson(res, 400, { ok: false, error: e.message || 'configuración no válida' });
    }
  }

  /* El asador avisa de una reserva de pan. Solo desde la propia máquina. */
  if (url.pathname === '/api/asador/encargo' && req.method === 'POST') {
    const ip = req.socket.remoteAddress || '';
    if (!['127.0.0.1', '::1', '::ffff:127.0.0.1'].includes(ip)) {
      return responderJson(res, 403, { ok: false, error: 'solo desde la propia máquina' });
    }
    try {
      const d = JSON.parse((await cuerpoDe(req)) || '{}');
      const r = await crearEncargosAsador(d);
      return responderJson(res, 200, { ok: true, ...r });
    } catch (e) {
      return responderJson(res, 400, { ok: false, error: e.message || 'reserva no válida' });
    }
  }

  /* Festivos que dan de alta la Jefa en la app del Asador. Solo lectura. */
  if (url.pathname === '/api/asador/festivos' && req.method === 'GET') {
    try {
      const senal = (typeof AbortSignal !== 'undefined' && AbortSignal.timeout)
        ? AbortSignal.timeout(3000) : undefined;
      const r = await fetch('http://127.0.0.1:8080/api/holidays',
        senal ? { signal: senal } : undefined);
      if (!r.ok) return responderJson(res, 502, { ok: false, error: 'el asador no respondió' });
      const d = await r.json();
      const festivos = (d.holidays || []).map((h) => ({
        f: String(h.date || ''), nombre: String(h.name || '')
      })).filter((h) => /^\d{4}-\d{2}-\d{2}$/.test(h.f));
      return responderJson(res, 200, { ok: true, festivos: festivos });
    } catch (e) {
      return responderJson(res, 502, { ok: false, error: 'no se pudo contactar con el asador' });
    }
  }

  /* Entregados del día según Cocina: solo productos y cantidades, sin clientes. */
  if (url.pathname === '/api/asador/cocina' && req.method === 'GET') {
    const ses = sesionValida(req);
    if (!ses && !gerenciaValida(req)) {
      return responderJson(res, 401, { ok: false, error: 'no autorizado' });
    }
    const fecha = String(url.searchParams.get('fecha') || '');
    if (!/^\d{4}-\d{2}-\d{2}$/.test(fecha)) {
      return responderJson(res, 400, { ok: false, error: 'fecha no válida' });
    }
    try {
      const senal = (typeof AbortSignal !== 'undefined' && AbortSignal.timeout)
        ? AbortSignal.timeout(5000) : undefined;
      const r = await fetch('http://127.0.0.1:8080/api/kitchen?date=' + encodeURIComponent(fecha),
        senal ? { signal: senal } : undefined);
      if (!r.ok) return responderJson(res, 502, { ok: false, error: 'el asador no respondió' });
      const d = await r.json();
      const stock = (d.stock || []).filter((s) => s && s.category === 'asador');
      const idx = {};
      stock.forEach((s) => {
        idx[s.product_id] = { nombre: String(s.name || ''), entregados: 0 };
      });
      (d.lines || []).forEach((l) => {
        const p = idx[l.product_id];
        if (!p) return;
        if (String(l.order_state || '') === 'ENTREGADO') {
          p.entregados += Number(l.qty) || 0;
        }
      });
      return responderJson(res, 200, { ok: true, fecha: fecha,
        productos: stock.map((s) => idx[s.product_id]) });
    } catch (e) {
      return responderJson(res, 502, { ok: false, error: 'no se pudo contactar con el asador' });
    }
  }

  /* Precios de solo lectura para la pantalla de Panadería. */
  if (url.pathname === '/api/panes-precios' && req.method === 'GET') {
    if (!puedeLeerPanes(req)) return responderJson(res, 401, { ok: false, error: 'no autorizado' });
    return responderJson(res, 200, {
      ok: true,
      panes: leerPanes().map((p) => ({
        clave: p.clave, nombre: p.nombre, grupo: p.grupo, coste: p.coste, pvp: p.pvp
      }))
    });
  }

  /* Catálogo de panes: solo Jefa. */
  if (url.pathname === '/api/panes' && req.method === 'GET') {
    if (!puedePanes(req)) return responderJson(res, 401, { ok: false, error: 'no autorizado' });
    return responderJson(res, 200, { ok: true, panes: leerPanes() });
  }
  if (url.pathname === '/api/panes' && req.method === 'POST') {
    if (!puedePanes(req)) return responderJson(res, 401, { ok: false, error: 'no autorizado' });
    try {
      const d = JSON.parse((await cuerpoDe(req)) || '{}');
      const panes = validarPanes(d.panes);
      guardarPanes(panes);
      const sync = await sincronizarAsador(panes);
      return responderJson(res, 200, { ok: true, panes, sync });
    } catch (e) {
      return responderJson(res, 400, { ok: false, error: e.message || 'catálogo no válido' });
    }
  }

  /* Lista de copias: solo con la sesión de la Jefa. */
  if (url.pathname === '/api/copias' && req.method === 'GET') {
    if (!gerenciaValida(req)) {
      return responderJson(res, 401, { ok: false, error: 'no autorizado' });
    }
    try {
      return responderJson(res, 200, { ok: true, copias: listarCopias() });
    } catch (e) {
      return responderJson(res, 500, { ok: false, error: 'no se pudieron leer las copias' });
    }
  }

  /* Descargar una copia concreta. */
  if (url.pathname.startsWith('/api/copia/') && req.method === 'GET') {
    if (!gerenciaValida(req)) {
      return responderJson(res, 401, { ok: false, error: 'no autorizado' });
    }
    let id;
    try { id = decodeURIComponent(url.pathname.slice('/api/copia/'.length)); }
    catch (e) { return responderJson(res, 400, { ok: false, error: 'copia no válida' }); }
    if (!ID_COPIA.test(id)) {
      return responderJson(res, 400, { ok: false, error: 'copia no válida' });
    }
    const f = path.join(COPIAS, id, 'estado.json');
    if (!f.startsWith(COPIAS + path.sep) || !fs.existsSync(f)) {
      return responderJson(res, 404, { ok: false, error: 'copia no encontrada' });
    }
    res.writeHead(200, {
      'Content-Type': 'application/json; charset=utf-8',
      'Content-Disposition': `attachment; filename="malato-gestion-${id}.json"`,
      'Cache-Control': 'no-store'
    });
    return fs.createReadStream(f).pipe(res);
  }

  /* Estadísticas del asador para la Jefa: proxy de solo lectura (clave de API). */
  /* EXTRA ASADOR PROXIES v2: solo lectura hacia el asador.
     Autoriza la sesión de la Jefa o, para mantenimiento, ?clave=<MALATO_API_KEY>. */
  if ((url.pathname === '/api/jefa/estadisticas' || url.pathname === '/api/jefa/compra') && req.method === 'GET') {
    const clave = String(process.env.MALATO_API_KEY || '').trim();
    if (!clave) return responderJson(res, 500, { ok: false, error: 'falta MALATO_API_KEY' });
    const porClave = url.searchParams.get('clave') === clave;
    if (!gerenciaValida(req) && !porClave) return responderJson(res, 401, { ok: false, error: 'no autorizado' });
    const esCompra = url.pathname === '/api/jefa/compra';
    const cabeceras = { headers: { 'X-Api-Key': clave } };
    const destino = esCompra
      ? 'http://localhost:8080/api/compra?date=' + encodeURIComponent(url.searchParams.get('date') || '')
      : 'http://localhost:8080/api/comparativa/mensual';
    try {
      const r = await fetch(destino, cabeceras);
      if (!r.ok) return responderJson(res, 502, { ok: false, error: 'el asador no respondió' });
      const datos = await r.json();
      if (esCompra) return responderJson(res, 200, { ok: true, datos });
      const rh = await fetch('http://localhost:8080/api/comparativa/historica', cabeceras);
      const historica = rh.ok ? await rh.json() : null;
      return responderJson(res, 200, { ok: true, datos: { mensual: datos, historica } });
    } catch (e) {
      return responderJson(res, 502, { ok: false, error: 'no se pudo contactar con el asador' });
    }
  }

  /* Plantilla editable de actividades: la Jefa manda; la app la lee al arrancar. */
  if (url.pathname === '/api/actividades' && req.method === 'GET') {
    return responderJson(res, 200, { ok: true, actividades: leerActividades() });
  }
  if (url.pathname === '/api/actividades' && req.method === 'POST') {
    if (!gerenciaValida(req)) return responderJson(res, 401, { ok: false, error: 'solo Jefa' });
    try {
      const d = JSON.parse((await cuerpoDe(req)) || '{}');
      if (!d || typeof d !== 'object' || Array.isArray(d)) throw new Error('formato no válido');
      return responderJson(res, 200, { ok: true, actividades: guardarActividades(d) });
    } catch (e) {
      return responderJson(res, 400, { ok: false, error: e.message || 'no válido' });
    }
  }

  if (url.pathname.startsWith('/api/')) {
    let cuerpo = null;
    if (req.method === 'POST' || req.method === 'PUT') {
      cuerpo = await new Promise((ok) => {
        let t = '';
        req.on('data', c => { t += c; });
        req.on('end', () => ok(t));
      });
    }
    const sesion = sesionValida(req);
    if (sesion && sesion.prueba && url.pathname === '/api/registro') {
      return responderJson(res, 200, { ok: true, registro: [] });
    }
    /* Las horas de contrato de Turno solo las cambia la Jefa: se exige su
       cookie de gerencia además de la comprobación que hace el núcleo. */
    if (url.pathname === '/api/turnos/contratos' && req.method === 'POST' &&
        !gerenciaValida(req)) {
      return responderJson(res, 401, { ok: false, error: 'solo la Jefa' });
    }
    const salida = await (sesion && sesion.prueba ? manejarPrueba : manejar)(
      { metodo: req.method, ruta: url.pathname, cuerpo });
    const cabeceras = { 'Content-Type': 'application/json; charset=utf-8',
                        'Cache-Control': 'no-store' };
    /* Al entrar en gerencia, se firma una cookie para poder pedir las copias. */
    if (url.pathname === '/api/entrar' && salida.status === 200 && pinGerencia) {
      cabeceras['Set-Cookie'] = cookieGerencia(req);
    }
    res.writeHead(salida.status, cabeceras);
    res.end(JSON.stringify(salida.body));
    return;
  }

  /* EXTRA ASADOR: el panel vive en extras/, fuera de public/ */
  if (url.pathname === '/extras/jefa-asador.js' || url.pathname === '/extras/catalogo-panes.js' || url.pathname === '/extras/actividades.js') {
    const f = path.join(EXTRAS, path.basename(url.pathname));
    if (!fs.existsSync(f)) { res.writeHead(404, { 'Content-Type': 'text/plain' }); return res.end('no encontrado'); }
    res.writeHead(200, { 'Content-Type': 'text/javascript; charset=utf-8', 'Cache-Control': 'no-store' });
    return res.end(fs.readFileSync(f));
  }

  let rel = url.pathname === '/' ? '/index.html' : url.pathname;
  const fich = path.join(PUBLICO, rel);
  if (!fich.startsWith(PUBLICO) || !fs.existsSync(fich) || fs.statSync(fich).isDirectory()) {
    res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end('no encontrado');
    return;
  }
  const tipo = TIPOS[path.extname(fich)] || 'application/octet-stream';
  let salida = fs.readFileSync(fich);
  /* EXTRA ASADOR: se inyecta el panel en el HTML servido (sin tocar index.html) */
  if (path.extname(fich) === '.html') {
    let html = salida.toString('utf8');
    /* Se incrustan en el HTML: así funcionan igual en / y en /workers/,
       sin depender de una ruta /extras que el túnel no siempre sirve. */
    for (const [fichero, marca] of [
      ['jefa-asador.js', '__jefaAsador'],
      ['catalogo-panes.js', '__catalogoPanes'],
      ['actividades.js', '__actividades']
    ]) {
      if (html.includes(marca)) continue;
      try {
        const js = fs.readFileSync(path.join(EXTRAS, fichero), 'utf8');
        html = html.replace('</body>', `<script>${js}</script></body>`);
      } catch (e) { /* si falta el extra, la app sigue funcionando */ }
    }
    salida = Buffer.from(html, 'utf8');
  }
  res.writeHead(200, { 'Content-Type': tipo, 'Cache-Control': 'no-store' });
  res.end(salida);
});

/* Escucha en TODAS las direcciones, no solo en 127.0.0.1.
   Antes solo contestaba a este ordenador, así que los móviles y las
   tablets de la tienda no podían entrar sin pasar por el túnel. */
const HOST = process.env.HOST_LOCAL || '0.0.0.0';

servidor.listen(PUERTO, HOST, () => {
  console.log(`\n  servidor local en marcha`);
  console.log(`    en este ordenador:   http://127.0.0.1:${PUERTO}`);
  for (const dir of Object.values(os.networkInterfaces()).flat()) {
    if (dir && dir.family === 'IPv4' && !dir.internal) {
      console.log(`    desde la red wifi:   http://${dir.address}:${PUERTO}`);
    }
  }
  console.log(`    copias:              ${COPIAS}`);
  console.log(`\n  (sin túnel: solo funciona dentro de la misma wifi)`);
});
