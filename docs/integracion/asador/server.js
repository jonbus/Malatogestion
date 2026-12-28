'use strict';

const path = require('path');
const fs = require('fs');
const os = require('os');
const crypto = require('crypto');
const express = require('express');

const dbm = require('./db');
const printer = require('./printer');
const webPublica = require('./web');   // pedidos online (aplicación pública aparte)
const logger = require('./logger');
const avisos = require('./avisos');    // avisos al móvil cuando algo va mal

const app = express();
const PORT = process.env.PORT || 8080;
const HOST = process.env.HOST || '0.0.0.0';
const GESTION_URL = process.env.GESTION_URL || 'http://127.0.0.1:3001';

// ---------- Clave para el acceso DESDE INTERNET ----------
// El acceso público (Tailscale Funnel) se atiende en un PUERTO DISTINTO que sí
// pide clave; el puerto normal (red del comercio y Tailscale) no la pide. Así se
// distinguen con total seguridad, sin depender de direcciones IP.
//   · 8080 (todos)      → terminales del comercio y tus equipos de Tailscale
//   · 8081 (solo local) → entrada pública del Funnel, con usuario y clave
const CLAVE_EXTERNA = process.env.MALATO_WEB_PASS || '';
const PUERTO_EXTERNO = Number(process.env.MALATO_PORT_EXTERNO || 8081);
// Pedidos online: puerto propio para el formulario público (lo publica el Funnel).
const PUERTO_WEB = Number(process.env.MALATO_PORT_WEB || 8082);
// Puerto de los avisos internos (solo localhost: NO se publica en internet).
const PUERTO_AVISO = Number(process.env.MALATO_PORT_AVISO || 8077);

/**
 * Pide usuario y clave (HTTP Basic). El chequeo de salud queda abierto.
 *
 * OJO: la página y la propia aplicación usan la MISMA cabecera `Authorization` (la
 * página con la clave Basic, la app con su token Bearer). Si no se contempla el Bearer,
 * cada llamada de la app sustituye la clave y la puerta la rechaza («Error de la API»).
 * Por eso: con un token de sesión VÁLIDO se deja pasar (la app ya se protege sola con
 * su clave de Administración); sin token o con uno inventado, se sigue pidiendo la clave.
 */
function exigirClave(req, res, next) {
  if (req.path === '/api/health') return next(); // lo usan los vigilantes
  const cabecera = req.headers.authorization || '';
  if (cabecera.startsWith('Basic ')) {
    const partes = Buffer.from(cabecera.slice(6), 'base64').toString('utf8').split(':');
    const clave = partes.slice(1).join(':');
    if (clave && clave === CLAVE_EXTERNA) return next();
  } else if (cabecera.startsWith('Bearer ') && auth(req)) {
    return next(); // la propia aplicación, con su token de sesión
  }
  res.set('WWW-Authenticate', 'Basic realm="MALATO", charset="UTF-8"');
  res.status(401).send('Acceso restringido: introduce la clave de MALATO.');
}

/**
 * App para el acceso desde internet: pide clave y delega en la app normal.
 * Se levanta en PUERTO_EXTERNO (solo escucha en 127.0.0.1), y ahí apunta el Funnel.
 */
function crearAppExterno() {
  const externa = express();
  externa.use(exigirClave);
  externa.use((req, res) => app(req, res));
  return externa;
}
app.crearAppExterno = crearAppExterno;

app.use(express.json({ limit: '2mb' }));   // la copia CSV viaja en el cuerpo
// Archivos estáticos (frontend + logo). Sin caché: cada recarga trae la
// versión más reciente (evita que tablets/navegadores usen versiones viejas).
app.use(express.static(path.join(__dirname, 'public'), {
  setHeaders: (res) => res.setHeader('Cache-Control', 'no-cache, no-store, must-revalidate'),
}));

function ok(res, data, status = 200) {
  res.status(status).json(data);
}

function fail(res, err, status = 400) {
  const mensaje = err && err.message ? err.message : String(err);
  const donde = res.req ? `${res.req.method} ${res.req.originalUrl}` : '';
  // Los fallos del servidor (500) se anotan con su traza; los avisos de
  // validación (400/401/404) solo con el mensaje, para no llenar el registro.
  if (status >= 500) logger.error(`${donde} · ${mensaje}`, err);
  else logger.warn(`${donde} · ${mensaje}`);
  res.status(status).json({ error: mensaje || 'Error interno' });
}

/**
 * Direcciones IPv4 útiles de la Pi:
 *  - `local`: la del WiFi (wlan0) o del cable (eth0) → la que hay que escribir
 *    en los terminales del comercio.
 *  - `interfaz`: de dónde sale esa dirección (wlan0 / eth0).
 *  - `tailscale`: la de la VPN, que no cambia nunca → para entrar desde fuera.
 */
function direccionesRed() {
  const lista = [];
  for (const [nombre, dirs] of Object.entries(os.networkInterfaces())) {
    for (const d of dirs || []) {
      if (d.family !== 'IPv4' || d.internal) continue;
      lista.push({ nombre, ip: d.address });
    }
  }
  const esVpn = (x) => x.nombre.startsWith('tailscale');
  const local = lista.find((x) => x.nombre === 'wlan0')
    || lista.find((x) => x.nombre === 'eth0')
    || lista.find((x) => !esVpn(x))
    || null;
  const tailscale = lista.find(esVpn) || null;
  return {
    local: local ? local.ip : '',
    interfaz: local ? local.nombre : '',
    tailscale: tailscale ? tailscale.ip : '',
  };
}

// ---------- Sesiones de administración ----------
// Tokens en memoria: se pierden al reiniciar el servidor (hay que volver a entrar).
const adminTokens = new Map(); // token -> { level, expires }
const TOKEN_TTL_MS = 12 * 60 * 60 * 1000; // 12 horas

function issueToken(level) {
  const token = crypto.randomBytes(24).toString('hex');
  adminTokens.set(token, { level, expires: Date.now() + TOKEN_TTL_MS });
  return token;
}

/** Devuelve la sesión si el token es válido (y de nivel suficiente), si no null. */
function auth(req, minLevel = 'admin') {
  const header = req.headers.authorization || '';
  const token = header.startsWith('Bearer ') ? header.slice(7) : null;
  const session = token && adminTokens.get(token);
  if (!session || session.expires < Date.now()) {
    if (token) adminTokens.delete(token);
    return null;
  }
  if (minLevel === 'super' && session.level !== 'super') return null;
  return session;
}

/** ¿La petición trae la clave de API de otras aplicaciones (solo lectura)? */
function apiKeyValida(req) {
  const recibida = String(req.headers['x-api-key'] || '').trim();
  const esperada = String(process.env.MALATO_API_KEY || '').trim();
  return !!(esperada && recibida && recibida === esperada);
}

/** Administración o clave de API: sirve para dejar leer a MalatoGestión. */
function requireAdminOApi() {
  return (req, res, next) => {
    if (apiKeyValida(req) || auth(req)) return next();
    return res.status(401).json({ error: 'Hace falta la clave de API (cabecera X-Api-Key) o la de Administración.' });
  };
}

function requireAdmin(minLevel = 'admin') {
  return (req, res, next) => {
    if (!auth(req, minLevel)) {
      return res.status(401).json({ error: 'Acceso no autorizado a Administración. Vuelve a identificarte.' });
    }
    next();
  };
}

/** Avisa a MalatoGestión de las reservas de pan del pedido.
 *  MalatoGestión decide si el encargo es «Sí, 1 día antes» o
 *  «No, ya está en la tienda» según la hora de pedido de cada proveedor.
 *  No bloquea el pedido si MalatoGestión no responde. */
function avisarReservaPan(order, opciones) {
  try {
    opciones = opciones || {};
    const cancelado = opciones.cancelado === true;
    const grupos = {};
    for (const it of (order && order.items) || []) {
      const p = dbm.productById(it.product_id);
      if (!p || p.category !== 'panaderia' || p.activo === 0 || !p.clave) continue;
      const g = p.grupo || 'panmalato';
      if (!grupos[g]) grupos[g] = [];
      grupos[g].push({ clave: p.clave, qty: Number(it.qty) });
    }
    /* En una edición se avisa aunque ya no queden panes: así se retiran los
       encargos antiguos. En un pedido nuevo sin panes no hace falta avisar. */
    if (!cancelado && !opciones.siempre && !Object.keys(grupos).length) return;
    if (!order.pickup_date) return;
    const cuerpo = {
      asador_id: order.id,
      order_number: order.order_number,
      cliente: order.name,
      pickup_date: order.pickup_date,
      pickup_time: order.pickup_time,
      created_at: order.created_at,
      grupos,
      cancelado
    };
    fetch(GESTION_URL + '/api/asador/encargo', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(cuerpo)
    }).then(async (r) => {
      if (!r.ok) {
        const t = await r.text().catch(() => '');
        logger.warn(`No se pudo crear el encargo de pan del pedido ${order.order_number}: ${r.status} ${t.slice(0, 200)}`);
      }
    }).catch((e) => {
      logger.warn(`No se pudo avisar a MalatoGestión del pedido ${order.order_number}: ${e.message}`);
    });
  } catch (e) {
    logger.warn(`Error preparando el aviso de pan del pedido: ${e.message}`);
  }
}

// ---------- Servir la app ----------
// index.html se sirve automáticamente desde public/ al entrar a la raíz.

// ---------- API ----------

// Catálogo de productos. Con ?date=AAAA-MM-DD los panes que tienen tarifa se
// sirven con el precio de venta de esa FECHA DE RECOGIDA (D-429); sin fecha (o
// con una fecha no válida) se usa la de hoy. `price` es el precio que se cobra,
// `price_base` el guardado en products.price y `tarifa` el tramo aplicado.
app.get('/api/products', (req, res) => ok(res, dbm.catalogoConTarifas(req.query.date)));

// Actualizar precios del catálogo. body: { prices: [{ id, price }] }
app.put('/api/products/prices', requireAdmin(), (req, res) => {
  try {
    const prices = req.body.prices;
    if (!Array.isArray(prices) || prices.length === 0) {
      return fail(res, new Error('Debes enviar los precios a actualizar.'));
    }
    ok(res, { products: dbm.productosConTarifas() });
  } catch (e) {
    fail(res, e);
  }
});

// Añadir producto nuevo. body: { name, price, category?: 'asador'|'panaderia' }
app.post('/api/products', requireAdmin(), (req, res) => {
  try {
    const b = req.body || {};
    const id = dbm.addProduct(b.name, b.price, b.category);
    ok(res, { ok: true, id, products: dbm.productosConTarifas() }, 201);
  } catch (e) {
    fail(res, e);
  }
});

// Editar producto. body: { name, price, category }
app.put('/api/products/:id', requireAdmin(), (req, res) => {
  try {
    const b = req.body || {};
    const product = dbm.updateProduct(Number(req.params.id), b.name, b.price, b.category);
    ok(res, { ok: true, product: dbm.productoConTarifas(product) });
  } catch (e) {
    fail(res, e);
  }
});

// Quitar producto (solo si no tiene pedidos ni stock histórico).
app.delete('/api/products/:id', requireAdmin(), (req, res) => {
  try {
    dbm.removeProduct(Number(req.params.id));
    ok(res, { ok: true, products: dbm.productosConTarifas() });
  } catch (e) {
    fail(res, e);
  }
});

// Stock por defecto por escenario (kind: 'sat' | 'sun'). GET ?kind=sat|sun
app.get('/api/admin/default-stock', requireAdmin(), (req, res) => {
  ok(res, { stock: dbm.getDefaultStock(req.query.kind === 'sun' ? 'sun' : 'sat') });
});

// body: { kind: 'sat'|'sun', stock: [{ product_id, qty }] }
app.put('/api/admin/default-stock', requireAdmin(), (req, res) => {
  try {
    const kind = (req.body && req.body.kind) === 'sun' ? 'sun' : 'sat';
    ok(res, { ok: true, stock: dbm.setDefaultStock(kind, req.body && req.body.stock) });
  } catch (e) {
    fail(res, e);
  }
});

// Máximo por producto por 15 min (salida de cocina). body: { max15: [{ product_id, qty }] }
app.put('/api/admin/max15', requireAdmin(), (req, res) => {
  try {
    ok(res, { ok: true, products: dbm.setMax15(req.body && req.body.max15) });
  } catch (e) { fail(res, e); }
});

// ---------- Festivos ----------
app.get('/api/holidays', (req, res) => ok(res, { holidays: dbm.getHolidays() }));
app.post('/api/holidays', requireAdmin(), (req, res) => {
  try {
    dbm.addHoliday(req.body && req.body.date, req.body && req.body.name);
    ok(res, { ok: true, holidays: dbm.getHolidays() }, 201);
  } catch (e) { fail(res, e); }
});
app.put('/api/holidays/:id', requireAdmin(), (req, res) => {
  try {
    dbm.updateHoliday(Number(req.params.id), req.body && req.body.date, req.body && req.body.name);
    ok(res, { ok: true, holidays: dbm.getHolidays() });
  } catch (e) { fail(res, e); }
});
app.delete('/api/holidays/:id', requireAdmin(), (req, res) => {
  try {
    dbm.removeHoliday(Number(req.params.id));
    ok(res, { ok: true, holidays: dbm.getHolidays() });
  } catch (e) { fail(res, e); }
});

// Ajustes de los pedidos online (Administración).
app.get('/api/admin/web', requireAdmin(), (req, res) => ok(res, { web: dbm.getWebConfig() }));

app.put('/api/admin/web', requireAdmin(), (req, res) => {
  try {
    const b = req.body || {};
    // Si se activan, la operadora tiene que existir: si no, los pedidos web no se
    // podrían registrar (mejor avisar aquí que fallar en silencio).
    if (b.activo) {
      const operadora = String(b.operadora || '').trim();
      if (!dbm.getOperators().some((o) => o.name === operadora)) {
        throw new Error(`La operadora "${operadora || '(sin nombre)'}" no existe. Créala en Operadoras antes de activar los pedidos online.`);
      }
    }
    ok(res, { ok: true, web: dbm.setWebConfig(b) });
  } catch (e) { fail(res, e); }
});

// Avisos al móvil (Administración): canales ntfy / Telegram, prueba y búsqueda del
// chat. Sirven para enterarse de un problema (app caída, impresora, disco, copias…)
// sin tener que mirar la pantalla.
function canalesAviso(cfg) {
  const lista = [];
  if (cfg.ntfy) lista.push('ntfy');
  if (cfg.telegramToken && cfg.telegramChat) lista.push('telegram');
  return lista;
}

app.get('/api/admin/avisos', requireAdmin(), (req, res) => {
  try {
    const cfg = dbm.getAvisosConfig();
    // Si es la primera vez, se le da un tema de ntfy listo para suscribirse.
    if (!cfg.ntfy) cfg.ntfy = dbm.asegurarTemaNtfy();
    ok(res, { avisos: cfg, canales: canalesAviso(cfg) });
  } catch (e) { fail(res, e); }
});

app.put('/api/admin/avisos', requireAdmin(), (req, res) => {
  try {
    const cfg = dbm.setAvisosConfig(req.body || {});
    logger.info(`Avisos al móvil actualizados · canales: ${canalesAviso(cfg).join(', ') || 'ninguno'}`);
    ok(res, { ok: true, avisos: cfg, canales: canalesAviso(cfg) });
  } catch (e) { fail(res, e); }
});

app.post('/api/admin/avisos/probar', requireAdmin(), async (req, res) => {
  try {
    const r = await avisos.probarAviso();
    ok(res, { ok: r.ok, motivo: r.motivo || '', canales: r.canales || [], errores: r.errores || [] });
  } catch (e) { fail(res, e); }
});

// Busca el chat de Telegram del móvil que haya escrito al bot (así no hay que
// copiar el identificador a mano).
app.post('/api/admin/avisos/chat', requireAdmin(), async (req, res) => {
  try {
    ok(res, { ok: true, ...(await avisos.buscarChatTelegram()) });
  } catch (e) { fail(res, e); }
});

/**
 * App de AVISOS INTERNOS: escucha SOLO en localhost y en su propio puerto, que no
 * está publicado en internet. Así los vigilantes de la Pi (y la copia de seguridad)
 * pueden pedir un aviso al móvil, pero nadie de fuera puede mandar mensajes al
 * teléfono del dueño (el Funnel solo apunta a los puertos 8080, 8081 y 8082).
 */
function crearAppAvisos() {
  const a = express();
  a.use(express.json());
  a.post('/api/aviso', async (req, res) => {
    const ip = String((req.socket && req.socket.remoteAddress) || '');
    if (!['127.0.0.1', '::1', '::ffff:127.0.0.1'].includes(ip)) {
      return fail(res, new Error('Solo desde la propia máquina.'), 403);
    }
    try {
      const b = req.body || {};
      const texto = String(b.texto || '').trim();
      if (!texto) return fail(res, new Error('Falta el texto del aviso.'));
      const r = await avisos.enviarAviso(texto, {
        clave: String(b.clave || 'sistema'),
        forzar: b.forzar === true,
        silencioso: b.silencioso === true ? true : undefined,
      });
      ok(res, { ok: r.ok, motivo: r.motivo || '', canales: r.canales || [], errores: r.errores || [] });
    } catch (e) { fail(res, e); }
  });
  a.get('/api/aviso/salud', (req, res) => ok(res, { ok: true }));
  return a;
}
app.crearAppAvisos = crearAppAvisos;

// Comparativas: esta semana contra la anterior y este año contra el pasado.
// Panes reservados para un día (pestaña Panadería). Sin clave, como Cocina.
app.get('/api/panaderia', (req, res) => {
  try {
    const fecha = String(req.query.date || '').slice(0, 10) || dbm.localDate();
    ok(res, { date: fecha, panes: dbm.panaderiaDelDia(fecha) });
  } catch (e) { fail(res, e); }
});

// Previsión semanal: unidades de cada producto en la misma semana de otros años.
app.get('/api/prevision', requireAdmin(), (req, res) => {
  try {
    const fecha = String(req.query.date || '').slice(0, 10) || dbm.localDate();
    const metrica = req.query.metrica === 'euros' ? 'euros' : 'unidades';
    ok(res, dbm.previsionSemana(fecha, metrica));
  } catch (e) { fail(res, e); }
});

// Comparativa de stock con el histórico (2007-2026), solo pollos/costilla/codillo.
app.get('/api/comparativa/historica', requireAdminOApi(), (req, res) => {
  try {
    const fecha = String(req.query.date || '').slice(0, 10) || dbm.localDate();
    ok(res, dbm.comparativaHistorica(fecha));
  } catch (e) { fail(res, e); }
});

// Tabla dinámica: unidades por mes y año de los tres productos del stock.
app.get('/api/comparativa/mensual', requireAdminOApi(), (req, res) => {
  try { ok(res, dbm.comparativaMensual()); } catch (e) { fail(res, e); }
});

// Propuesta de compra para una semana (mínimo / recomendado / máximo).
app.get('/api/compra', requireAdminOApi(), (req, res) => {
  try {
    const fecha = String(req.query.date || '').slice(0, 10) || dbm.localDate();
    ok(res, dbm.propuestaCompra(fecha));
  } catch (e) { fail(res, e); }
});

// Histórico de jornadas en crudo (para MalatoGestión · JEFA).
app.get('/api/historico/resumen', requireAdminOApi(), (req, res) => {
  try { ok(res, dbm.historicoResumen()); } catch (e) { fail(res, e); }
});
app.get('/api/historico/jornadas', requireAdminOApi(), (req, res) => {
  try {
    ok(res, {
      jornadas: dbm.historicoJornadas({
        desde: req.query.desde, hasta: req.query.hasta,
        tipo: req.query.tipo, anio: req.query.anio,
      }),
    });
  } catch (e) { fail(res, e); }
});

// Visitas al formulario on-line, mes a mes (para el bloque de Estadísticas).
app.get('/api/admin/visitas', requireAdmin(), (req, res) => {
  try {
    const meses = Math.min(24, Math.max(1, Number(req.query.meses) || 12));
    ok(res, dbm.visitasMensuales(meses));
  } catch (e) { fail(res, e); }
});

// Stock mínimo por producto (lo que hace saltar el aviso naranja en Cocina).
app.put('/api/admin/min-stock', requireAdmin(), (req, res) => {
  try {
    const minimos = (req.body && req.body.minimos) || [];
    const productos = dbm.setMinStock(minimos);
    logger.info('Stock mínimo actualizado en ' + minimos.length + ' producto(s)');
    ok(res, { ok: true, products: productos });
  } catch (e) { fail(res, e); }
});

// Copia de los datos en CSV (ligera, para mandarla por WhatsApp). Solo superusuario:
// lleva los pedidos con nombres y teléfonos de clientes.
app.get('/api/admin/copia.csv', requireAdmin('super'), (req, res) => {
  try {
    const csv = dbm.exportarCSV();
    const fecha = dbm.localDate();
    res.setHeader('Content-Type', 'text/csv; charset=utf-8');
    res.setHeader('Content-Disposition', `attachment; filename="malato-datos-${fecha}.csv"`);
    logger.warn(`Copia de datos en CSV descargada (${(csv.length / 1024).toFixed(1)} KB)`);
    res.send(csv);
  } catch (e) { fail(res, e); }
});

// Descargas de CSV con enlace temporal de un solo uso.
//
// El navegador baja el fichero como una descarga normal (con Content-Disposition),
// sin blobs de JavaScript: es lo que se comporta igual en todos los navegadores (en
// Firefox, los blobs daban problemas). El enlace vale una sola vez y caduca en un
// minuto, así que la clave de administración no viaja en la URL.
const descargasTemporales = new Map();

function purgarDescargas() {
  const ahora = Date.now();
  for (const [token, d] of descargasTemporales) if (d.caduca < ahora) descargasTemporales.delete(token);
}

/** Prepara una descarga y devuelve { url, nombre, bytes, pedidos }. */
function prepararDescarga(tipo) {
  purgarDescargas();
  const pedidos = tipo === 'pedidos';
  const csv = pedidos ? dbm.exportarPedidosCSV() : dbm.exportarCSV();
  const nombre = pedidos ? `malato-pedidos-${dbm.localDate()}.csv` : `malato-datos-${dbm.localDate()}.csv`;
  const token = crypto.randomBytes(16).toString('hex');
  descargasTemporales.set(token, { csv, nombre, caduca: Date.now() + 60 * 1000 });
  return {
    url: '/api/descarga/' + token,
    nombre,
    bytes: Buffer.byteLength(csv, 'utf8'),
    pedidos: pedidos ? csv.split('\n').filter(Boolean).length - 1 : 0,
  };
}

// Pide el enlace para descargar la copia («datos») o la lista de pedidos («pedidos»).
app.post('/api/admin/descarga', requireAdmin('super'), (req, res) => {
  try {
    const tipo = (req.body && req.body.tipo) === 'pedidos' ? 'pedidos' : 'datos';
    const info = prepararDescarga(tipo);
    logger.warn(`Descarga preparada (${tipo}): ${info.nombre} (${(info.bytes / 1024).toFixed(1)} KB)`);
    ok(res, info);
  } catch (e) { fail(res, e); }
});

// El enlace temporal: baja el fichero y se gasta (un solo uso).
app.get('/api/descarga/:token', (req, res) => {
  const d = descargasTemporales.get(req.params.token);
  if (!d || d.caduca < Date.now()) {
    return res.status(410).type('text/plain; charset=utf-8')
      .send('Ese enlace de descarga ya no vale. Vuelve a pedir la copia desde Administración.');
  }
  descargasTemporales.delete(req.params.token);
  res.setHeader('Content-Type', 'text/csv; charset=utf-8');
  res.setHeader('Content-Disposition', `attachment; filename="${d.nombre}"`);
  res.send(d.csv);
});

// Todos los pedidos en un CSV sencillo (una línea por pedido), para Excel o el móvil.
app.get('/api/admin/pedidos.csv', requireAdmin('super'), (req, res) => {
  try {
    const csv = dbm.exportarPedidosCSV();
    const lineas = csv.split('\n').filter(Boolean).length - 1;   // sin la cabecera
    res.setHeader('Content-Type', 'text/csv; charset=utf-8');
    res.setHeader('Content-Disposition', `attachment; filename="malato-pedidos-${dbm.localDate()}.csv"`);
    logger.warn(`Listado de TODOS los pedidos descargado (${lineas} pedidos, ${(csv.length / 1024).toFixed(1)} KB)`);
    res.send(csv);
  } catch (e) { fail(res, e); }
});

// Restaurar desde un CSV de esos (sustituye todos los datos; antes guarda copia).
app.post('/api/admin/restaurar-csv', requireAdmin('super'), (req, res) => {
  try {
    const csv = String((req.body && req.body.csv) || '');
    const r = dbm.importarCSV(csv);
    logger.warn(`Datos restaurados desde un CSV · ${r.pedidos} pedidos · ${r.productos} productos · ` +
      `lo anterior guardado en ${r.copia_de_seguridad}`);
    ok(res, { ok: true, ...r, copias: dbm.listarCopias() });
  } catch (e) { fail(res, e); }
});

app.get('/api/admin/comparativa', requireAdmin(), (req, res) => {
  try {
    ok(res, dbm.getComparativa());
  } catch (e) {
    fail(res, e, 500);
  }
});

// Copias de seguridad: listar, hacer una ahora y restaurar (solo superusuario).
app.get('/api/admin/copias', requireAdmin('super'), (req, res) => {
  try {
    ok(res, { copias: dbm.listarCopias() });
  } catch (e) { fail(res, e, 500); }
});

app.post('/api/admin/copias', requireAdmin('super'), (req, res) => {
  try {
    const ahora = new Date();
    const p2 = (n) => String(n).padStart(2, '0');
    const nombre = `${ahora.getFullYear()}-${p2(ahora.getMonth() + 1)}-${p2(ahora.getDate())}_` +
      `${p2(ahora.getHours())}${p2(ahora.getMinutes())}${p2(ahora.getSeconds())}`;
    const copia = dbm.crearCopia(nombre);
    logger.warn(`Copia de seguridad hecha a mano: ${copia.nombre} (${copia.bytes} bytes)`);
    ok(res, { ok: true, copia, copias: dbm.listarCopias() }, 201);
  } catch (e) { fail(res, e); }
});

app.post('/api/admin/restaurar', requireAdmin('super'), (req, res) => {
  try {
    const nombre = String((req.body && req.body.copia) || '');
    const r = dbm.restaurarCopia(nombre);
    logger.warn(`Datos restaurados desde la copia ${r.restaurado} · ${r.pedidos} pedidos · ` +
      `lo anterior guardado en ${r.copia_de_seguridad}`);
    ok(res, { ok: true, ...r, copias: dbm.listarCopias() });
  } catch (e) { fail(res, e); }
});

// Estadísticas por rango de fechas (por defecto el mes en curso). ?from=YYYY-MM-DD&to=YYYY-MM-DD
app.get('/api/admin/stats', requireAdmin(), (req, res) => {
  try {
    ok(res, dbm.getStats(req.query.from, req.query.to));
  } catch (e) {
    fail(res, e);
  }
});

// Estado de un día (abierto o no, stock y pedidos). Por defecto el día de
// trabajo activo; se puede pedir cualquier fecha con ?date=YYYY-MM-DD
// (no cambia el día activo).
app.get('/api/day/current', (req, res) => ok(res, dbm.getCurrentDay(req.query.date)));

// Iniciar / reiniciar la jornada con el stock inicial.
// body: { date?: 'YYYY-MM-DD', stock: [{ product_id, qty }] }
app.post('/api/day/start', requireAdmin(), (req, res) => {
  try {
    const date = req.body.date || dbm.localDate();
    const stock = req.body.stock || [];
    if (!Array.isArray(stock) || stock.length === 0) {
      return fail(res, new Error('Debes indicar el stock inicial de la jornada.'));
    }
    const operador = String((req.body && req.body.operator_name) || '').trim().slice(0, 60);
    const dayId = dbm.startDay(date, stock, { operador: operador, origen: 'jornada' }); // se devuelve el día incluso si es una reapertura
    ok(res, { ok: true, date, day_id: dayId, stock: dbm.getStock(dayId) });
  } catch (e) {
    fail(res, e, 500);
  }
});

// Ajustar el stock DISPONIBLE de una jornada ya iniciada (sumar/restar unidades).
// Sin clave: también se usa desde Cocina.
// body: { date: 'YYYY-MM-DD', adjustments: [{ product_id, delta }] }
app.put('/api/day/stock', (req, res) => {
  try {
    const b = req.body || {};
    /* Queda registrado quién lo pide (lo manda la app) y desde qué IP. */
    const operador = String(b.operator_name || '').trim().slice(0, 60);
    const ip = String((req.socket && req.socket.remoteAddress) || '').slice(0, 40);
    const stock = dbm.adjustDayStock(b.date, b.adjustments, {
      operador: operador, origen: 'app', nota: ip ? 'IP ' + ip : ''
    });
    ok(res, { ok: true, stock });
  } catch (e) {
    fail(res, e);
  }
});

// Historial de cambios de stock (auditoría). Solo Administración.
// GET /api/admin/stock-audit?date=YYYY-MM-DD&limit=50
app.get('/api/admin/stock-audit', requireAdmin(), (req, res) => {
  try {
    ok(res, { audit: dbm.stockAudit(req.query.date || '', Number(req.query.limit) || 50) });
  } catch (e) { fail(res, e); }
});

// Crear pedido: valida stock, descuenta, asigna nº de orden e imprime.
// body: { name, phone, pickup_time, operator_name, items: [{ product_id, qty }] }
app.post('/api/orders', async (req, res) => {
  try {
    const b = req.body || {};
    // El canal lo pone el servidor: por aquí (app interna) siempre es mostrador;
    // los pedidos web entran por el módulo público. `permitirExcesoCupo` es el
    // "sí, forzar" del mostrador cuando se pasa del máximo de la tanda.
    const order = dbm.createOrder({ ...b, channel: 'mostrador', permitirExcesoCupo: b.permitirExcesoCupo === true });
    avisarReservaPan(order);
    // Si la instalación no tiene impresora (PRINTER_ENABLED=false) no se
    // intenta imprimir ni se devuelve error: el pedido queda guardado igual.
    let print = { ok: false, disabled: true, message: 'Impresión desactivada' };
    if (printer.CONFIG.enabled) {
      print = { ok: false, message: '' };
      try {
        await printer.printTicket(order);
        print = { ok: true };
        avisos.anotarImpresion(true);
      } catch (err) {
        print = { ok: false, message: err.message };
        logger.warn(`No se pudo imprimir el pedido ${order.order_number}: ${err.message}`);
        avisos.anotarImpresion(false, err.message);
      }
    }
    ok(res, { order, print }, 201);
  } catch (e) {
    fail(res, e);
  }
});

// Reimprimir un pedido existente.
app.get('/api/print/:orderId', async (req, res) => {
  try {
    const order = dbm.getOrderById(Number(req.params.orderId));
    if (!order) return fail(res, new Error('Pedido no encontrado.'), 404);
    let print = { ok: false, disabled: true, message: 'Impresión desactivada' };
    if (printer.CONFIG.enabled) {
      print = { ok: false, message: '' };
      try {
        await printer.printTicket(order);
        print = { ok: true };
        avisos.anotarImpresion(true);
      } catch (err) {
        print = { ok: false, message: err.message };
        logger.warn(`No se pudo reimprimir el pedido ${order.order_number}: ${err.message}`);
        avisos.anotarImpresion(false, err.message);
      }
    }
    ok(res, { order, print });
  } catch (e) {
    fail(res, e, 500);
  }
});

// Pedido de una fecha PASADA (solo Administración): se guarda directamente como
// ENTREGADO, para poder dejar registrado un pedido antiguo. No imprime ticket.
app.post('/api/admin/orders', requireAdmin(), (req, res) => {
  try {
    const order = dbm.createOrder({ ...(req.body || {}), permitirPasado: true, channel: 'mostrador' });
    avisarReservaPan(order);
    ok(res, { order, print: { ok: false, disabled: true, message: 'Pedido antiguo' } }, 201);
  } catch (e) {
    fail(res, e);
  }
});

// Listar pedidos de una fecha (por defecto hoy).
app.get('/api/orders', (req, res) => {
  const date = req.query.date || dbm.localDate();
  ok(res, { date, orders: dbm.getOrdersByDate(date) });
});

// Pedido individual (con su desglose) — para reenvíos por WhatsApp.
app.get('/api/orders/:orderId', (req, res) => {
  const order = dbm.getOrderById(Number(req.params.orderId));
  if (!order) return fail(res, new Error('Pedido no encontrado.'), 404);
  ok(res, { order });
});

// Cambiar el estado de un pedido. body: { to: 'ENCARGADO'|'COBRADO'|'ENTREGADO' }
app.patch('/api/orders/:orderId/state', (req, res) => {
  try {
    const state = dbm.setOrderState(Number(req.params.orderId), req.body && req.body.to);
    ok(res, { ok: true, state });
  } catch (e) { fail(res, e); }
});

// Editar un pedido no pagado (productos/cantidades, hora del mismo día y/u
// observaciones). body: { pickup_time?, observation?, items: [{ product_id, qty }] }
app.put('/api/orders/:orderId', (req, res) => {
  try {
    const order = dbm.updateOrder(Number(req.params.orderId), req.body || {});
    avisarReservaPan(order, { siempre: true });
    ok(res, { order });
  } catch (e) {
    fail(res, e);
  }
});

// Borrar un pedido (solo Administración). Devuelve el stock del Asador.
app.delete('/api/orders/:orderId', requireAdmin(), (req, res) => {
  try {
    const id = Number(req.params.orderId);
    const order = dbm.getOrderById(id);
    dbm.removeOrder(id);
    if (order) avisarReservaPan(order, { cancelado: true, siempre: true });
    ok(res, { ok: true });
  } catch (e) { fail(res, e); }
});

// ---------- Cocina (solo productos del Asador) ----------
// Datos de cocina de una fecha (por defecto la activa). Acceso público: la
// usa el personal de cocina, que no tiene clave de Administración.
app.get('/api/kitchen', (req, res) => ok(res, dbm.getKitchen(req.query.date)));

// Marcar una línea de pedido como entregada / pendiente. body: { line_id, delivered }
app.put('/api/kitchen/deliver', (req, res) => {
  try {
    const b = req.body || {};
    dbm.setOrderItemDelivered(b.line_id, !!b.delivered);
    ok(res, { ok: true });
  } catch (e) {
    fail(res, e);
  }
});

// Marcar TODO un pedido como entregado / pendiente. body: { order_id, delivered }
app.put('/api/kitchen/deliver-order', (req, res) => {
  try {
    const b = req.body || {};
    dbm.setOrderDelivered(b.order_id, !!b.delivered);
    ok(res, { ok: true });
  } catch (e) {
    fail(res, e);
  }
});

// Resumen de administración (por defecto hoy).
app.get('/api/admin/summary', requireAdmin(), (req, res) => {
  const date = req.query.date || dbm.localDate();
  ok(res, dbm.getSummary(date));
});

// ---------- Administración: acceso ----------

// Entrar en Administración con la clave de acceso o la de superusuario.
app.post('/api/admin/login', (req, res) => {
  const key = req.body && req.body.key;
  const level = dbm.verifyKey(key);
  if (!level) return fail(res, new Error('Clave incorrecta.'), 401);
  ok(res, { ok: true, level, token: issueToken(level) });
});

// Cerrar sesión (invalida el token actual).
app.post('/api/admin/logout', requireAdmin(), (req, res) => {
  const header = req.headers.authorization || '';
  const token = header.startsWith('Bearer ') ? header.slice(7) : null;
  if (token) adminTokens.delete(token);
  ok(res, { ok: true });
});

// Cambiar la clave de acceso y/o la de superusuario (solo con clave de superusuario).
// body: { admin_key?: string, super_key?: string } (al menos una)
app.post('/api/admin/change-password', requireAdmin('super'), (req, res) => {
  try {
    const { admin_key, super_key } = req.body || {};
    if ((admin_key === undefined || admin_key === null || admin_key === '') &&
        (super_key === undefined || super_key === null || super_key === '')) {
      return fail(res, new Error('Escribe al menos una clave nueva.'));
    }
    if (admin_key !== undefined && admin_key !== null && admin_key !== '') dbm.setKey('admin', admin_key);
    if (super_key !== undefined && super_key !== null && super_key !== '') dbm.setKey('super', super_key);
    ok(res, { ok: true });
  } catch (e) {
    fail(res, e);
  }
});

// ---------- Operadoras ----------

// Lista de operadoras (la necesita también el formulario de pedido).
app.get('/api/operators', (req, res) => ok(res, { operators: dbm.getOperators() }));

// Añadir operadora. body: { name }
app.post('/api/operators', requireAdmin(), (req, res) => {
  try {
    const id = dbm.addOperator(req.body && req.body.name);
    ok(res, { ok: true, id, operators: dbm.getOperators() }, 201);
  } catch (e) {
    fail(res, e);
  }
});

// Quitar operadora.
app.delete('/api/operators/:id', requireAdmin(), (req, res) => {
  try {
    dbm.removeOperator(Number(req.params.id));
    ok(res, { ok: true, operators: dbm.getOperators() });
  } catch (e) {
    fail(res, e);
  }
});

// Healthcheck.
app.get('/api/health', (req, res) => ok(res, { ok: true, time: new Date().toISOString() }));

// Versión del frontend que se está sirviendo: la que referencia index.html
// (app.js?v=N). Las tablets del comercio dejan la aplicación abierta durante
// días y el navegador sigue ejecutando el app.js que cargó al abrirla, así que
// la propia aplicación consulta aquí y se actualiza sola cuando hay una nueva.
function versionFrontend() {
  try {
    const html = fs.readFileSync(path.join(__dirname, 'public', 'index.html'), 'utf8');
    const m = html.match(/app\.js\?v=(\d+)/);
    return m ? m[1] : null;
  } catch (e) {
    logger.warn(`No se pudo leer la versión del frontend: ${e.message}`);
    return null;
  }
}

app.get('/api/version', (req, res) => ok(res, { version: versionFrontend() }));

// Direcciones de red de la Pi: la del comercio (WiFi o cable) para configurar los
// terminales del local, y la de Tailscale (que nunca cambia) para entrar de fuera.
app.get('/api/info', (req, res) => ok(res, { ...direccionesRed(), port: PORT }));

// Sincronización del catálogo de panes que manda MalatoGestión (solo localhost).
app.post('/api/admin/sync-panes', (req, res) => {
  const ip = req.socket.remoteAddress || '';
  if (!['127.0.0.1', '::1', '::ffff:127.0.0.1'].includes(ip)) {
    return fail(res, new Error('Sincronización solo desde la propia máquina.'), 403);
  }
  try {
    ok(res, dbm.syncPanes(req.body && req.body.panes));
  } catch (e) {
    fail(res, e);
  }
});

// Última parada: cualquier error que no recoja una ruta (JSON mal formado, un
// fallo inesperado…) se anota en el registro y se responde en JSON, nunca con
// una página de error en HTML.
app.use((err, req, res, next) => {
  if (res.headersSent) return next(err);
  const mensaje = err && err.message ? err.message : String(err);
  logger.error(`${req.method} ${req.originalUrl} · ${mensaje}`, err);
  res.status(err && err.status ? err.status : 500).json({ error: mensaje || 'Error interno del servidor' });
});

// Avisos del sistema: si algo se escapa, queda anotado antes de reiniciar.
process.on('uncaughtException', async (err) => {
  logger.error('Error no controlado: la aplicación se reinicia', err);
  // Se intenta avisar al móvil antes de reiniciar (con un tope de tiempo: no se
  // puede dejar la aplicación colgada esperando a internet).
  try {
    await Promise.race([
      avisos.enviarAviso(
        `MALATO · La aplicación se ha caído\n${err && err.message ? err.message : String(err)}\n` +
        `Se reinicia sola. Si se repite, mira el registro.`,
        { clave: 'caida' }
      ),
      new Promise((r) => setTimeout(r, 8000)),
    ]);
  } catch (e) { /* si no se puede avisar, el error ya está en el registro */ }
  process.exit(1);
});
process.on('unhandledRejection', (motivo) => {
  const err = motivo instanceof Error ? motivo : new Error(String(motivo));
  logger.error('Promesa rechazada sin controlar', err);
});
for (const senal of ['SIGTERM', 'SIGINT']) {
  process.on(senal, () => {
    logger.info(`Parando la aplicación (${senal})`);
    process.exit(0);
  });
}

// Se arranca solo al ejecutar el fichero directamente (las pruebas importan
// `app` y levantan su propio servidor en un puerto libre).
if (require.main === module) {
  app.listen(PORT, HOST, () => {
    console.log('──────────────────────────────────────────────');
    console.log(`  MALATO · Recepción de pedidos`);
    console.log(`  Servidor local: http://localhost:${PORT}`);
    console.log(`  Impresora:      ${printer.CONFIG.enabled ? `${printer.CONFIG.host}:${printer.CONFIG.port}` : 'desactivada'}`);
    if (CLAVE_EXTERNA) console.log(`  Acceso público: puerto ${PUERTO_EXTERNO} (con clave)`);
    console.log('──────────────────────────────────────────────');
    logger.info(
      `Aplicación iniciada · puerto ${PORT} · impresora ` +
      (printer.CONFIG.enabled ? `${printer.CONFIG.host}:${printer.CONFIG.port}` : 'desactivada') +
      ` · registro en ${logger.LOG_FILE}`
    );
  });

  // Puerto para el acceso desde internet (el Funnel apunta aquí): pide clave.
  if (CLAVE_EXTERNA) {
    crearAppExterno().listen(PUERTO_EXTERNO, '127.0.0.1', () => {
      logger.info(`Acceso desde internet con clave · puerto ${PUERTO_EXTERNO} (solo local, para el Funnel)`);
    });
  }

  // Avisos internos (vigilantes y copia de seguridad): solo en localhost.
  crearAppAvisos().listen(PUERTO_AVISO, '127.0.0.1', () => {
    logger.info(`Avisos internos en http://127.0.0.1:${PUERTO_AVISO}/api/aviso (solo desde la propia Pi)`);
  });

  // Revisión de salud cada 30 minutos (disco, copias de seguridad e impresora) y
  // una primera pasada al minuto de arrancar.
  const MS_REVISION = 30 * 60 * 1000;
  const revisar = () => {
    avisos.comprobarSalud().catch((e) => logger.warn(`Revisión de avisos: ${e.message}`));
  };
  setTimeout(revisar, 60 * 1000).unref();
  setInterval(revisar, MS_REVISION).unref();

  // PEDIDOS ONLINE: aplicación pública en su propio puerto. Es lo único que se
  // publica a internet (el formulario del cliente); no da acceso a la app interna.
  webPublica.listen(PUERTO_WEB, '0.0.0.0', () => {
    const cfg = dbm.getWebConfig();
    console.log(`  Pedidos online: http://localhost:${PUERTO_WEB}` +
      (cfg.activo ? ' (activados)' : ' (desactivados desde Administración)'));
    logger.info(`Pedidos online en el puerto ${PUERTO_WEB} · ${cfg.activo ? 'activados' : 'desactivados'}`);
  });
}

module.exports = app;
