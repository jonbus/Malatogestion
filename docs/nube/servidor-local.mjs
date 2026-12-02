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
const manejar = nucleo.crearManejador({ store, pinGerencia: pinGerencia });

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
function firmaSesion(id, expira) {
  return crypto.createHmac('sha256', pinGerencia || 'malato')
    .update('malato-sesion-v1.' + id + '.' + expira)
    .digest('base64url');
}
function tokenSesion(id) {
  const expira = Date.now() + HORAS_GERENCIA * 60 * 60 * 1000;
  return `${encodeURIComponent(id)}.${expira}.${firmaSesion(id, expira)}`;
}
function sesionValida(req) {
  const token = leerCookie(req, COOKIE_SESION);
  if (!token) return null;
  const trozos = String(token).split('.');
  if (trozos.length !== 3) return null;
  const id = decodeURIComponent(trozos[0]);
  const expira = Number(trozos[1]);
  if (!id || !expira || expira <= Date.now()) return null;
  const esperada = Buffer.from(firmaSesion(id, expira));
  const dada = Buffer.from(trozos[2]);
  if (esperada.length !== dada.length) return null;
  if (!crypto.timingSafeEqual(esperada, dada)) return null;
  const tr = porId(id);
  if (!tr) return null;
  return { id: tr.id, puesto: tr.puesto, numero: tr.numero, ini: tr.ini };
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

  /* ¿quién está dentro en este dispositivo? (la sesión de la semana) */
  if (url.pathname === '/api/sesion' && req.method === 'GET') {
    const s = sesionValida(req);
    if (!s) return responderJson(res, 401, { ok: false });
    return responderJson(res, 200, { ok: true, ...s });
  }

  /* Salir: se borra la sesión y, si la hay, la de la Jefa. */
  if (url.pathname === '/api/salir' && req.method === 'POST') {
    res.setHeader('Set-Cookie', [
      `${COOKIE_SESION}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0`,
      cookieGerencia(req, true)
    ]);
    return responderJson(res, 200, { ok: true });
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

  if (url.pathname.startsWith('/api/')) {
    let cuerpo = null;
    if (req.method === 'POST' || req.method === 'PUT') {
      cuerpo = await new Promise((ok) => {
        let t = '';
        req.on('data', c => { t += c; });
        req.on('end', () => ok(t));
      });
    }
    const salida = await manejar({ metodo: req.method, ruta: url.pathname, cuerpo });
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
  if (url.pathname === '/extras/jefa-asador.js') {
    const f = path.join(EXTRAS, 'jefa-asador.js');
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
    const html = salida.toString('utf8');
    if (!html.includes('/extras/jefa-asador.js')) {
      salida = Buffer.from(html.replace('</body>', '<script src="/extras/jefa-asador.js"></script></body>'), 'utf8');
    }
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
