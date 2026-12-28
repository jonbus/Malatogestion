'use strict';

const path = require('path');
const fs = require('fs');
const crypto = require('crypto');
const { DatabaseSync } = require('node:sqlite');
const tarifas = require('./tarifas');   // tarifas de venta del pan por fecha de recogida (D-429)

// Carpeta de datos. Se puede sobreescribir con MALATO_DATA_DIR (lo usan las
// pruebas para trabajar sobre una base de datos temporal y no tocar la real).
const DATA_DIR = process.env.MALATO_DATA_DIR
  ? path.resolve(process.env.MALATO_DATA_DIR)
  : path.join(__dirname, 'data');
if (!fs.existsSync(DATA_DIR)) fs.mkdirSync(DATA_DIR, { recursive: true });

const db = new DatabaseSync(path.join(DATA_DIR, 'app.db'));
db.exec('PRAGMA journal_mode = WAL;');
db.exec('PRAGMA foreign_keys = ON;');

// Catálogo inicial. Cada producto es unitario (1 unidad = 1 ración).
const PRODUCT_SEEDS = [
  { name: 'Pollo', price: 12, category: 'asador' },
  { name: 'Codillo', price: 13, category: 'asador' },
  { name: 'Costilla', price: 14, category: 'asador' },
  { name: 'Patatas', price: 2, category: 'asador' },
];

// Stock por defecto con el que se prellena cada jornada al iniciarla
// (por nombre del producto inicial; editable desde Administración).
const DEFAULT_STOCK_SEEDS = {
  'Pollo': 30,
  'Codillo': 25,
  'Costilla': 20,
  'Patatas': 100,
};

const PICKUP_TIMES = ['1pm', '2pm', '3pm'];

// La numeración de pedidos de cada día empieza en 11 (no en 1).
const FIRST_ORDER_NUMBER = 11;

// Claves por defecto del panel de Administración (solo se crean la primera vez).
// Cámbialas desde Administración con la clave de superusuario.
const DEFAULT_ADMIN_KEY = '1234';
const DEFAULT_SUPER_KEY = 'malato2024';

/** Fecha local en formato YYYY-MM-DD (zona horaria de la máquina). */
function localDate() {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

/**
 * Fecha del día de trabajo activo (la jornada en curso), o hoy si todavía
 * no se ha iniciado ninguna jornada. Se fija al iniciar una jornada.
 */
function currentDayDate() {
  return getSetting('active_day') || localDate();
}

/** Transacción manual (node:sqlite no expone db.transaction). */
function tx(fn) {
  db.exec('BEGIN');
  try {
    const result = fn();
    db.exec('COMMIT');
    return result;
  } catch (err) {
    db.exec('ROLLBACK');
    throw err;
  }
}

function initDb() {
  db.exec(`
    CREATE TABLE IF NOT EXISTS products (
      id       INTEGER PRIMARY KEY AUTOINCREMENT,
      name     TEXT    NOT NULL UNIQUE,
      price    REAL    NOT NULL,
      category TEXT    NOT NULL DEFAULT 'asador'
    );

    CREATE TABLE IF NOT EXISTS day (
      id                INTEGER PRIMARY KEY AUTOINCREMENT,
      date              TEXT    NOT NULL UNIQUE,
      next_order_number INTEGER NOT NULL DEFAULT 1
    );

    CREATE TABLE IF NOT EXISTS day_stock (
      id            INTEGER PRIMARY KEY AUTOINCREMENT,
      day_id        INTEGER NOT NULL,
      product_id    INTEGER NOT NULL,
      initial_qty   INTEGER NOT NULL DEFAULT 0,
      remaining_qty INTEGER NOT NULL DEFAULT 0,
      UNIQUE(day_id, product_id),
      FOREIGN KEY (day_id) REFERENCES day(id),
      FOREIGN KEY (product_id) REFERENCES products(id)
    );

    CREATE TABLE IF NOT EXISTS orders (
      id             INTEGER PRIMARY KEY AUTOINCREMENT,
      order_number   TEXT    NOT NULL,
      day_id         INTEGER NOT NULL,
      name           TEXT    NOT NULL,
      phone          TEXT,
      pickup_time    TEXT,
      pickup_date    TEXT,
      operator_name  TEXT    NOT NULL DEFAULT '',
      total          REAL    NOT NULL,
      status         TEXT    NOT NULL DEFAULT 'confirmed',
      created_at     TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
      FOREIGN KEY (day_id) REFERENCES day(id)
    );

    CREATE TABLE IF NOT EXISTS order_items (
      id         INTEGER PRIMARY KEY AUTOINCREMENT,
      order_id   INTEGER NOT NULL,
      product_id INTEGER NOT NULL,
      qty        INTEGER NOT NULL,
      unit_price REAL    NOT NULL,
      delivered  INTEGER NOT NULL DEFAULT 0,
      FOREIGN KEY (order_id) REFERENCES orders(id),
      FOREIGN KEY (product_id) REFERENCES products(id)
    );

    CREATE TABLE IF NOT EXISTS operators (
      id   INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT NOT NULL UNIQUE
    );

    CREATE TABLE IF NOT EXISTS settings (
      key   TEXT PRIMARY KEY,
      value TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS holidays (
      id   INTEGER PRIMARY KEY AUTOINCREMENT,
      date TEXT NOT NULL UNIQUE,
      name TEXT NOT NULL
    );
  `);

  // Migración: añade la columna de operadora y la de fecha de recogida a pedidos ya existentes.
  const orderCols = db.prepare('PRAGMA table_info(orders)').all().map((c) => c.name);
  if (!orderCols.includes('operator_name')) {
    db.exec("ALTER TABLE orders ADD COLUMN operator_name TEXT NOT NULL DEFAULT ''");
  }
  if (!orderCols.includes('pickup_date')) {
    db.exec('ALTER TABLE orders ADD COLUMN pickup_date TEXT');
  }

  // Migración: categoría de producto (todo lo existente es 'asador').
  const prodCols = db.prepare('PRAGMA table_info(products)').all().map((c) => c.name);
  if (!prodCols.includes('category')) {
    db.exec("ALTER TABLE products ADD COLUMN category TEXT NOT NULL DEFAULT 'asador'");
  }
  db.exec("UPDATE products SET category = 'asador' WHERE category IS NULL OR category = ''");

  // Grupo de los panes: zuaza / tahona / panmalato.
  if (!prodCols.includes('grupo')) {
    db.exec("ALTER TABLE products ADD COLUMN grupo TEXT NOT NULL DEFAULT 'panmalato'");
  }
  // Clave estable para sincronizar con MalatoGestión (no cambia al renombrar).
  if (!prodCols.includes('clave')) {
    db.exec('ALTER TABLE products ADD COLUMN clave TEXT');
  }
  // Un pan desactivado deja de ofrecerse, pero no se borra (pedidos históricos).
  if (!prodCols.includes('activo')) {
    db.exec('ALTER TABLE products ADD COLUMN activo INTEGER NOT NULL DEFAULT 1');
  }

  // Migración: máximo por producto por 15 min (salida de cocina).
  if (!prodCols.includes('max_per_15min')) {
    db.exec('ALTER TABLE products ADD COLUMN max_per_15min INTEGER NOT NULL DEFAULT 0');
  }
  // Stock mínimo por producto: cuando lo disponible baja de ahí, Cocina lo avisa
  // poniendo la etiqueta del producto en naranja. Por defecto 2 en el Asador
  // (0 = sin mínimo, para los productos que se quieran dejar sin aviso).
  if (!prodCols.includes('min_stock')) {
    db.exec('ALTER TABLE products ADD COLUMN min_stock INTEGER NOT NULL DEFAULT 0');
  }
  // Relleno de una sola vez (por si la columna se creó antes con 0): se deja 2 en
  // los productos del Asador. Se hace una vez y se apunta, para no pisar nunca un 0
  // que se haya puesto a propósito.
  if (getSetting('min_stock_por_defecto') !== '1') {
    db.exec("UPDATE products SET min_stock = 2 WHERE category = 'asador' AND min_stock = 0");
    setSetting('min_stock_por_defecto', '1');
  }
  // Visitas al formulario on-line: una fila por visita, con un identificador de
  // visitante que CAMBIA CADA DÍA (hash de fecha + IP + navegador). Así se pueden
  // contar visitantes distintos sin poder seguir a nadie de un día para otro.
  db.exec(`CREATE TABLE IF NOT EXISTS web_visits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha TEXT NOT NULL,
    hora INTEGER NOT NULL DEFAULT 0,
    idioma TEXT NOT NULL DEFAULT 'es',
    visitante TEXT NOT NULL DEFAULT ''
  )`);
  db.exec('CREATE INDEX IF NOT EXISTS idx_web_visits_fecha ON web_visits(fecha)');

  // Los panes no llevan stock: su mínimo se deja a 0 (no se usan en el aviso).
  db.exec("UPDATE products SET min_stock = 0 WHERE category = 'panaderia' AND min_stock <> 0");

  // Migración: observaciones del pedido.
  if (!orderCols.includes('observation')) {
    db.exec("ALTER TABLE orders ADD COLUMN observation TEXT NOT NULL DEFAULT ''");
  }

  // Migración: canal de entrada del pedido ('mostrador' o 'web') y la fecha en
  // que el cliente aceptó la política de privacidad (solo pedidos web).
  if (!orderCols.includes('channel')) {
    db.exec("ALTER TABLE orders ADD COLUMN channel TEXT NOT NULL DEFAULT 'mostrador'");
  }
  if (!orderCols.includes('terms_at')) {
    db.exec('ALTER TABLE orders ADD COLUMN terms_at TEXT');
  }

  // Migración: estado del pedido (ENCARGADO / COBRADO / ENTREGADO).
  if (!orderCols.includes('state')) {
    db.exec("ALTER TABLE orders ADD COLUMN state TEXT NOT NULL DEFAULT 'ENCARGADO'");
  }
  db.exec("UPDATE orders SET state='ENTREGADO' WHERE state IN ('DELIVERED')");
  db.exec("UPDATE orders SET state='COBRADO' WHERE state IN ('PAID')");
  db.exec("UPDATE orders SET state='ENCARGADO' WHERE state IN ('PENDING') OR state IS NULL OR state=''");

  // Migración: momento del cobro. Sirve para ordenar los pedidos pagados por
  // hora de pago (el primero que se cobró, primero) en la pantalla de Cocina.
  if (!orderCols.includes('paid_at')) {
    db.exec('ALTER TABLE orders ADD COLUMN paid_at TEXT');
  }
  // Los pedidos que ya estaban cobrados o entregados antes de esta columna no
  // tienen hora de pago: se les pone la de creación para que no queden sin orden.
  db.exec("UPDATE orders SET paid_at = created_at WHERE paid_at IS NULL AND state IN ('COBRADO','ENTREGADO')");

  // Migración: columna 'delivered' (entregado) en las líneas de pedido.
  const itemCols = db.prepare('PRAGMA table_info(order_items)').all().map((c) => c.name);
  if (!itemCols.includes('delivered')) {
    db.exec('ALTER TABLE order_items ADD COLUMN delivered INTEGER NOT NULL DEFAULT 0');
  }

  // Limpieza: los panes (Panadería) no tienen stock; se quitan del stock diario.
  db.exec("DELETE FROM day_stock WHERE product_id IN (SELECT id FROM products WHERE category = 'panaderia')");

  // Nombres de producto con la primera letra en mayúsculas (idempotente).
  db.exec("UPDATE products SET name = UPPER(SUBSTR(name, 1, 1)) || SUBSTR(name, 2)");
  // 'Costillas' -> 'Costilla' (singular), por si existía de versiones anteriores.
  db.exec("UPDATE products SET name = 'Costilla' WHERE name IN ('Costillas', 'costillas')");

  // Claves iniciales del panel de Administración.
  if (!getSetting('admin_key_hash')) setSetting('admin_key_hash', hashKey(DEFAULT_ADMIN_KEY));
  if (!getSetting('super_key_hash')) setSetting('super_key_hash', hashKey(DEFAULT_SUPER_KEY));

  // Operadora 'Malato' por defecto (idempotente: se crea si no existe).
  const malato = db.prepare("SELECT id FROM operators WHERE name = 'Malato'").get();
  if (!malato) db.prepare("INSERT INTO operators (name) VALUES ('Malato')").run();

  // Catálogo inicial. Se inserta ANTES de calcular el stock por defecto, porque
  // ese cálculo necesita conocer los ids de los productos ya creados.
  const count = db.prepare('SELECT COUNT(*) AS c FROM products').get().c;
  if (count === 0) {
    const ins = db.prepare('INSERT INTO products (name, price, category, min_stock) VALUES (?, ?, ?, ?)');
    tx(() => {
      // Los productos del Asador nacen con stock mínimo 2 (los panes, con 0).
      for (const p of PRODUCT_SEEDS) ins.run(p.name, p.price, p.category, p.category === 'asador' ? 2 : 0);
    });
  }

  // Stock por defecto: dos escenarios (sábado y domingo/festivo).
  const seedMap = {};
  for (const p of PRODUCT_SEEDS) {
    const row = db.prepare('SELECT id FROM products WHERE name = ?').get(p.name);
    if (row) seedMap[row.id] = DEFAULT_STOCK_SEEDS[p.name];
  }
  // Si existía el stock por defecto único (versiones anteriores), se usa como base.
  const oldDefault = getSetting('default_stock');
  const base = oldDefault ? oldDefault : JSON.stringify(seedMap);
  if (!getSetting('default_stock_sat')) setSetting('default_stock_sat', base);
  if (!getSetting('default_stock_sun')) setSetting('default_stock_sun', base);
}

initDb();

// ---------- Helpers ----------
function getProducts(category) {
  if (category) {
    return db.prepare(
      'SELECT id, name, price, category, grupo, clave, activo, max_per_15min, min_stock FROM products WHERE category = ? ORDER BY id'
    ).all(category);
  }
  return db.prepare('SELECT id, name, price, category, grupo, clave, activo, max_per_15min, min_stock FROM products ORDER BY id').all();
}

/**
 * Precio de venta de un producto para una FECHA DE RECOGIDA (D-429).
 * Los panes (category='panaderia') que estén en la tarifa de su grupo se cobran
 * al PVP del tramo vigente a esa fecha; el resto, a products.price.
 * El precio no depende del día en que se hace el pedido, sino del día de recogida.
 */
function precioVentaProducto(prod, fecha) {
  if (!prod) return null;
  if (prod.category === 'panaderia') {
    const precio = tarifas.precioVenta(prod.grupo || 'panmalato', prod.clave, fecha);
    if (precio !== null && precio !== undefined) return precio;
  }
  return Number(prod.price);
}

/** Catálogo con el precio de venta aplicado para una fecha (por defecto, hoy). */
function productosConTarifas(fecha) {
  return tarifas.aplicarTarifas(getProducts(), fecha);
}

/**
 * Catálogo para la API: { date, products }. `date` es la fecha con la que se ha
 * calculado el precio (la pedida; si no se pasa o no es válida, hoy).
 */
function catalogoConTarifas(fecha) {
  const f = tarifas.normalizarFecha(fecha);
  return { date: f, products: productosConTarifas(f) };
}

/** Un solo producto con el mismo formato que productosConTarifas. */
function productoConTarifas(prod, fecha) {
  return tarifas.aplicarTarifas([prod], fecha)[0];
}

function productById(id) {
  return db.prepare('SELECT id, name, price, category, grupo, clave, activo, max_per_15min FROM products WHERE id = ?').get(id);
}

function padSeq(n) {
  return String(n).padStart(2, '0');
}

/** Nº de orden: yyyymmdd-nn  (ej. 20250115-01). */
function formatOrderNumber(date, seq) {
  return `${date.replace(/-/g, '')}-${padSeq(seq)}`;
}

// ---------- Auditoría del stock del día ----------
// Deja rastro de quién cambia el stock disponible y cuándo: los ajustes hechos
// desde «Modificar stock» no se podían reconstruir después.
db.exec(`CREATE TABLE IF NOT EXISTS stock_audit (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
  fecha TEXT NOT NULL,
  day_id INTEGER,
  product_id INTEGER,
  producto TEXT,
  antes INTEGER,
  delta INTEGER,
  despues INTEGER,
  tipo TEXT NOT NULL,
  operador TEXT,
  origen TEXT,
  nota TEXT
)`);
db.exec('CREATE INDEX IF NOT EXISTS idx_stock_audit_fecha ON stock_audit(fecha)');

/** Guarda una línea de auditoría de stock (no falla nunca: si no se puede, no rompe el ajuste). */
function auditarStock(d) {
  try {
    db.prepare(
      `INSERT INTO stock_audit (fecha, day_id, product_id, producto, antes, delta, despues, tipo, operador, origen, nota)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`
    ).run(
      String(d.fecha || ''), d.day_id === undefined ? null : Number(d.day_id),
      d.product_id === undefined ? null : Number(d.product_id), String(d.producto || ''),
      d.antes === null || d.antes === undefined ? null : Number(d.antes),
      d.delta === null || d.delta === undefined ? null : Number(d.delta),
      d.despues === null || d.despues === undefined ? null : Number(d.despues),
      String(d.tipo || 'ajuste'), String(d.operador || '').slice(0, 60),
      String(d.origen || '').slice(0, 40), String(d.nota || '').slice(0, 200)
    );
  } catch (e) { /* la auditoría nunca debe romper el cambio de stock */ }
}

/** Últimos movimientos de stock (opcionalmente de un día). */
function stockAudit(fecha, limite) {
  const n = Math.max(1, Math.min(500, Number(limite) || 50));
  const f = String(fecha || '').trim();
  const filas = f
    ? db.prepare('SELECT * FROM stock_audit WHERE fecha = ? ORDER BY id DESC LIMIT ?').all(f, n)
    : db.prepare('SELECT * FROM stock_audit ORDER BY id DESC LIMIT ?').all(n);
  return filas;
}

// ---------- Jornada ----------
function startDay(date, stockItems, meta = {}) {
  // stockItems: [{ product_id, qty }]
  date = date || localDate();

  return tx(() => {
    let day = db.prepare('SELECT * FROM day WHERE date = ?').get(date);
    const antesStock = {};
    let soldMap = {};
    if (day) {
      // Unidades ya vendidas en los pedidos confirmados de esta jornada:
      // al reiniciar el stock se descuentan del nuevo stock inicial para que
      // los pedidos existentes no "desaparezcan" del disponible.
      const sold = db.prepare(
        `SELECT oi.product_id, SUM(oi.qty) AS qty
           FROM order_items oi
           JOIN orders o ON o.id = oi.order_id
          WHERE o.day_id = ? AND o.status = 'confirmed'
          GROUP BY oi.product_id`
      ).all(day.id);
      for (const s of sold) soldMap[s.product_id] = s.qty;
      // Reabrir el mismo día: se resetea SOLO el stock; el contador de pedidos
      // se conserva si el día ya tiene pedidos (evita duplicar números), pero
      // si no tiene ningún pedido, vuelve a arrancar en FIRST_ORDER_NUMBER.
      if (Object.keys(soldMap).length === 0) {
        db.prepare('UPDATE day SET next_order_number = ? WHERE id = ?').run(FIRST_ORDER_NUMBER, day.id);
        day.next_order_number = FIRST_ORDER_NUMBER;
      }
      /* se recuerda el disponible anterior para la auditoría */
      for (const r of db.prepare('SELECT product_id, remaining_qty FROM day_stock WHERE day_id = ?').all(day.id)) {
        antesStock[r.product_id] = r.remaining_qty;
      }
      db.prepare('DELETE FROM day_stock WHERE day_id = ?').run(day.id);
    } else {
      // Día nuevo: el contador de pedidos arranca en FIRST_ORDER_NUMBER.
      const info = db.prepare('INSERT INTO day (date, next_order_number) VALUES (?, ?)').run(date, FIRST_ORDER_NUMBER);
      day = { id: Number(info.lastInsertRowid), date, next_order_number: 1 };
    }

    const insStock = db.prepare(
      'INSERT INTO day_stock (day_id, product_id, initial_qty, remaining_qty) VALUES (?, ?, ?, ?)'
    );
    for (const item of stockItems) {
      const prod = productById(item.product_id);
      if (!prod || prod.category === 'panaderia') continue; // los panes no tienen stock
      const qty = Number(item.qty) || 0;
      const soldQty = soldMap[item.product_id] || 0;
      // El disponible parte del nuevo stock inicial menos lo ya vendido.
      insStock.run(day.id, item.product_id, qty, Math.max(0, qty - soldQty));
      auditarStock({
        fecha: date, day_id: day.id, product_id: prod.id, producto: prod.name,
        antes: antesStock[prod.id] === undefined ? null : antesStock[prod.id],
        delta: null, despues: Math.max(0, qty - soldQty),
        tipo: 'inicio', operador: meta.operador || '', origen: 'jornada', nota: meta.nota || ''
      });
    }

    // El día iniciado pasa a ser el día de trabajo activo: la app trabaja con
    // su stock y sus pedidos (aunque la fecha del sistema sea otra).
    setSetting('active_day', date);
    return Number(day.id);
  });
}

function getDay(date) {
  date = date || localDate();
  return db.prepare('SELECT * FROM day WHERE date = ?').get(date);
}

/**
 * Crea la jornada de un día (contador 1 + stock por defecto del Asador).
 * SIN transacción propia: debe ejecutarse dentro del tx de createOrder o
 * envuelto por ensureDay() para los casos de solo lectura.
 */
function createDay(date) {
  const porDefecto = {};
  for (const s of getDefaultStock(kindForDate(date))) porDefecto[s.product_id] = s.qty;
  // Se crea fila para TODOS los productos del Asador (con 0 si no tienen
  // cantidad por defecto), para que el stock del día salga completo.
  const stock = db.prepare("SELECT id FROM products WHERE category = 'asador' ORDER BY id").all()
    .map((p) => ({ product_id: p.id, qty: porDefecto[p.id] || 0 }));
  const info = db.prepare('INSERT INTO day (date, next_order_number) VALUES (?, ?)')
    .run(date, FIRST_ORDER_NUMBER);
  const id = Number(info.lastInsertRowid);
  const insStock = db.prepare(
    'INSERT INTO day_stock (day_id, product_id, initial_qty, remaining_qty) VALUES (?, ?, ?, ?)'
  );
  for (const s of stock) insStock.run(id, s.product_id, s.qty, s.qty);
  return { id, date, next_order_number: FIRST_ORDER_NUMBER };
}

/**
 * Activa un día con el stock por defecto si todavía no tiene jornada:
 * así los días están disponibles sin que la administradora tenga que
 * iniciarlos manualmente. No cambia el día de trabajo activo.
 */
function ensureDay(date) {
  const existing = getDay(date);
  if (existing) return existing;
  return tx(() => createDay(date));
}

function getStock(dayId) {
  // Se listan TODOS los productos del Asador, aunque la jornada no tenga fila
  // suya (por ejemplo, si el producto se creó después de iniciar el día). Así el
  // stock del día sale siempre completo, con 0 en lo que no tenga configurado.
  return db.prepare(
    `SELECT p.id AS product_id, p.name, p.price, p.category, p.min_stock,
            COALESCE(s.initial_qty, 0)   AS initial_qty,
            COALESCE(s.remaining_qty, 0) AS remaining_qty
       FROM products p
       LEFT JOIN day_stock s ON s.product_id = p.id AND s.day_id = ?
      WHERE p.category = 'asador'
      ORDER BY p.id`
  ).all(dayId);
}

/**
 * Ajusta el stock DISPONIBLE (remaining_qty) de una jornada ya iniciada,
 * sumando o restando unidades. No toca el stock inicial (initial_qty).
 * adjustments: [{ product_id, delta }]  (delta: +n añade, -n quita)
 */
function adjustDayStock(date, adjustments, meta = {}) {
  date = String(date || '').trim() || currentDayDate();
  if (!Array.isArray(adjustments) || adjustments.length === 0) {
    throw new Error('Debes indicar al menos un ajuste.');
  }
  const day = getDay(date);
  if (!day) throw new Error('El día no tiene jornada iniciada. Inicia primero la jornada.');
  const getRem = db.prepare('SELECT remaining_qty FROM day_stock WHERE day_id = ? AND product_id = ?');
  const upd = db.prepare('UPDATE day_stock SET remaining_qty = remaining_qty + ? WHERE day_id = ? AND product_id = ?');
  const ins = db.prepare('INSERT INTO day_stock (day_id, product_id, initial_qty, remaining_qty) VALUES (?, ?, ?, ?)');
  tx(() => {
    for (const a of adjustments) {
      const pid = Number(a.product_id);
      const delta = Number(a.delta);
      const prod = productById(pid);
      if (!prod || prod.category === 'panaderia') {
        throw new Error('Producto no válido o sin stock (solo Asador).');
      }
      if (!Number.isInteger(delta) || delta === 0) {
        throw new Error('El ajuste debe ser un número entero distinto de 0.');
      }
      const row = getRem.get(day.id, pid);
      if (!row) {
        // El producto todavía no tenía fila en esta jornada (se creó después de
        // iniciarla): se estrena con el ajuste, para que inicial y disponible
        // cuadren y no quede fuera del stock del día.
        if (delta < 0) {
          throw new Error(`"${prod.name}" no tiene stock en esta jornada: no hay unidades que quitar.`);
        }
        ins.run(day.id, pid, delta, delta);
        auditarStock({
          fecha: date, day_id: day.id, product_id: pid, producto: prod.name,
          antes: 0, delta: delta, despues: delta,
          tipo: 'ajuste', operador: meta.operador || '', origen: meta.origen || 'app', nota: meta.nota || ''
        });
        continue;
      }
      if (row.remaining_qty + delta < 0) {
        throw new Error(`No se pueden quitar más unidades de las disponibles para "${prod.name}".`);
      }
      upd.run(delta, day.id, pid);
      auditarStock({
        fecha: date, day_id: day.id, product_id: pid, producto: prod.name,
        antes: row.remaining_qty, delta: delta, despues: row.remaining_qty + delta,
        tipo: 'ajuste', operador: meta.operador || '', origen: meta.origen || 'app', nota: meta.nota || ''
      });
    }
  });
  return getStock(day.id);
}

function getOrders(dayId) {
  return db.prepare(
    `SELECT o.id, o.order_number, o.name, o.phone, o.pickup_time, o.pickup_date, o.operator_name, o.observation, o.total, o.status, o.state, o.created_at
       FROM orders o
      WHERE o.day_id = ?
      ORDER BY o.id DESC`
  ).all(dayId);
}

function getCurrentDay(date) {
  date = date || currentDayDate();
  const day = ensureDay(date);
  return {
    open: true,
    date: day.date,
    day_id: day.id,
    stock: getStock(day.id),
    orders: getOrders(day.id),
  };
}

// ---------- Pedidos ----------
const WEEKDAY_NAMES = ['domingo', 'lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado'];
const PICKUP_LABELS = { '1pm': '13:00', '2pm': '14:00', '3pm': '15:00' };
/** Unidades de un producto ya pedidas en una franja (día + hora). */
function cupoOcupado(dayId, hora, productId) {
  const r = db.prepare(
    `SELECT COALESCE(SUM(oi.qty), 0) AS q
       FROM order_items oi JOIN orders o ON o.id = oi.order_id
      WHERE o.day_id = ? AND o.pickup_time = ? AND oi.product_id = ?`
  ).get(Number(dayId), String(hora), Number(productId));
  return r ? Number(r.q) : 0;
}

/** Franjas de recogida del día (las mismas que usan las tablas de Cocina). */
const TRAMOS = (() => {
  const a = [];
  for (let h = 12; h <= 14; h++) {
    for (const m of ['00', '15', '30', '45']) {
      if (h === 14 && m === '45') continue;
      a.push(`${String(h).padStart(2, '0')}:${m}`);
    }
  }
  return a;
})();

/** Fecha y hora locales de un tramo (para calcular la antelación mínima). */
function fechaHoraDe(date, hora) {
  const [y, m, d] = String(date).split('-').map(Number);
  const [hh, mm] = String(hora).split(':').map(Number);
  return new Date(y, m - 1, d, hh, mm, 0, 0);
}

/** Minutos que faltan para el inicio de un tramo (negativo si ya ha pasado). */
function minutosHasta(date, hora, ahora = new Date()) {
  return (fechaHoraDe(date, hora).getTime() - ahora.getTime()) / 60000;
}

/**
 * Huecos de un día para los pedidos online: qué franjas se pueden ofrecer y
 * cuántas unidades libres quedan de cada producto en cada una.
 * Solo cuentan los productos del Asador con máximo por tanda (los demás no limitan).
 */
function huecosDelDia(date, { horasMinimas = 0, ahora = new Date() } = {}) {
  const day = getDay(date);
  const dayId = day ? day.id : null;
  // Si el día todavía no tiene jornada, el stock que tendrá es el por defecto de
  // su escenario (es lo que se creará al entrar el primer pedido). Así los días
  // futuros se pueden ofrecer con sus cantidades reales.
  const previsto = {};
  if (!day) for (const s of getDefaultStock(kindForDate(date))) previsto[s.product_id] = s.qty;
  const productos = getProducts('asador').map((p) => {
    const stock = dayId
      ? db.prepare('SELECT remaining_qty FROM day_stock WHERE day_id = ? AND product_id = ?').get(dayId, p.id)
      : null;
    const qty = stock ? Number(stock.remaining_qty) : (previsto[p.id] || 0);
    return { ...p, stock: qty };
  });

  const tramos = TRAMOS.map((hora) => {
    const minutos = minutosHasta(date, hora, ahora);
    const aTiempo = minutos >= Number(horasMinimas) * 60;
    const libres = {};
    let hayCupo = false;
    let hayMaximo = false;
    productos.forEach((p) => {
      if (!p.max_per_15min) { libres[p.id] = null; return; } // sin máximo: no limita
      hayMaximo = true;
      const ocupado = dayId ? cupoOcupado(dayId, hora, p.id) : 0;
      const cupo = Math.max(0, p.max_per_15min - ocupado);
      libres[p.id] = cupo;
      if (cupo > 0) hayCupo = true;
    });
    // Una franja se puede ofrecer si no ha pasado (antelación configurada, 0 por
    // defecto) y queda cupo de algo (si ningún producto tiene máximo, no limita).
    return { hora, aTiempo, disponible: aTiempo && (hayCupo || !hayMaximo), libres };
  });

  return { date, tramos, productos };
}

function createOrder({ name, phone, pickup_time, pickup_date, operator_name, observation, items, permitirPasado = false, channel = 'mostrador', termsAt = null, permitirExcesoCupo = false }) {
  return tx(() => {
    if (!name || String(name).trim() === '') throw new Error('El nombre es obligatorio.');
    // Teléfono opcional, pero si se indica: 9 números, sin espacios.
    const phoneClean = String(phone || '').replace(/\s+/g, '');
    if (phoneClean && !/^\d{9}$/.test(phoneClean)) {
      throw new Error('El teléfono debe tener 9 números, sin espacios.');
    }
    // Hora de recogida en HH:MM (11:00–14:15, minutos 00/15/30/45).
    const TIME_MAP = { '1pm': '13:00', '2pm': '14:00', '3pm': '15:00' };
    const pt = TIME_MAP[pickup_time] || pickup_time;
    const mh = /^(\d{2}):(\d{2})$/.exec(String(pt || ''));
    if (!mh) throw new Error('Hora de recogida no válida.');
    const hh = Number(mh[1]);
    if (hh < 11 || hh > 14 || !['00', '15', '30', '45'].includes(mh[2])) {
      throw new Error('Hora de recogida fuera de rango (11:00–14:15).');
    }
    if (!operator_name || String(operator_name).trim() === '') {
      throw new Error('Debes indicar qué operadora recibe el pedido.');
    }
    if (!Array.isArray(items) || items.length === 0) throw new Error('El pedido no tiene productos.');

    // Fecha de recogida: por defecto el día de trabajo activo; debe ser hoy o
    // posterior y caer en sábado, domingo **o en un festivo** (aunque el festivo
    // caiga entre semana, que es justo cuando más se trabaja).
    let pd = String(pickup_date || '').trim();
    if (!pd) pd = currentDayDate();
    if (!/^\d{4}-\d{2}-\d{2}$/.test(pd)) throw new Error('Fecha de recogida no válida.');
    // Un pedido de una fecha pasada solo se admite desde Administración (para
    // dejar registrado un pedido antiguo) y se guarda ya como ENTREGADO.
    const esPasado = pd < localDate();
    if (esPasado && !permitirPasado) {
      throw new Error('La fecha de recogida no puede ser anterior a hoy.');
    }
    const dow = new Date(pd + 'T00:00:00').getDay(); // 0 = domingo, 6 = sábado
    if (dow !== 0 && dow !== 6 && !isHoliday(pd)) {
      throw new Error('Solo se admiten pedidos con recogida en sábado, domingo o festivo.');
    }

    // El día de recogida se activa automáticamente con el stock por defecto si
    // todavía no tenía jornada (creado dentro de ESTA transacción, sin tx anidada).
    const day = getDay(pd) || createDay(pd);
    // D-429: la tarifa del pan que se cobra es la de la FECHA DE RECOGIDA. Si el
    // pedido no trae fecha, se usa la de hoy (aunque la fecha guardada siga
    // siendo el día activo, como antes).
    const fechaTarifa = String(pickup_date || '').trim() ? pd : localDate();

    // CUPO POR TRAMO: además del stock del día, cada producto puede tener un
    // máximo por franja de 15 minutos (el "tope por tanda"). Antes solo se
    // dibujaba en las tablas y se podía vender de más; ahora se comprueba.
    // Lo pedido en esta petición se agrupa por producto (por si llega repetido).
    const pedidoPorProducto = new Map();
    for (const it of items) {
      const q = Number(it.qty);
      if (!Number.isInteger(q) || q <= 0) continue;
      pedidoPorProducto.set(Number(it.product_id), (pedidoPorProducto.get(Number(it.product_id)) || 0) + q);
    }
    if (!permitirExcesoCupo) {
      for (const [productId, qty] of pedidoPorProducto) {
        const prod = productById(productId);
        if (!prod || !prod.max_per_15min || prod.category === 'panaderia') continue;
        const yaPedido = cupoOcupado(day.id, pt, productId);
        if (yaPedido + qty > prod.max_per_15min) {
          const libres = Math.max(0, prod.max_per_15min - yaPedido);
          throw new Error(
            `No queda cupo de "${prod.name}" a las ${pt}: el máximo de esa tanda es ${prod.max_per_15min} ` +
            `y ya hay ${yaPedido} pedido(s) (quedan ${libres}).`
          );
        }
      }
    }

    // Validar cantidades. El stock del día SOLO aplica a productos del Asador:
    // los panes (Panadería) no tienen stock y no se descuentan.
    for (const it of items) {
      const qty = Number(it.qty);
      if (!Number.isInteger(qty) || qty < 0) throw new Error('Cantidad no válida para un producto.');
      if (qty === 0) continue;
      const prod = productById(it.product_id);
      if (!prod) throw new Error('Producto no encontrado.');
      if (prod.category === 'panaderia') continue; // sin stock
      const stock = db.prepare(
        'SELECT remaining_qty FROM day_stock WHERE day_id = ? AND product_id = ?'
      ).get(day.id, it.product_id);
      if (!stock) throw new Error('Producto sin stock configurado para el día de recogida.');
      if (stock.remaining_qty < qty) {
        throw new Error(`Stock insuficiente para "${prod.name}" (disponible: ${stock.remaining_qty}).`);
      }
    }

    const seq = day.next_order_number;
    const orderNumber = formatOrderNumber(pd, seq);

    // Calcular total y desglose.
    const lineItems = [];
    let total = 0;
    for (const it of items) {
      const qty = Number(it.qty);
      if (qty === 0) continue;
      const prod = productById(it.product_id);
      const unit = precioVentaProducto(prod, fechaTarifa);
      const subtotal = unit * qty;
      total += subtotal;
      lineItems.push({ product_id: prod.id, name: prod.name, qty, unit_price: unit, subtotal });
    }

    const obs = String(observation || '').trim();
    // El estado se fija explícitamente (la columna pudo quedar con DEFAULT
    // 'PENDING' en bases antiguas; los pedidos nuevos SIEMPRE son ENCARGADO).
    const oinfo = db.prepare(
      `INSERT INTO orders (order_number, day_id, name, phone, pickup_time, pickup_date, operator_name, observation, total, state, paid_at, channel, terms_at)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ${esPasado ? "datetime('now','localtime')" : 'NULL'}, ?, ?)`
    ).run(orderNumber, day.id, String(name).trim(), phoneClean, pt, pd, String(operator_name).trim(), obs, total,
          esPasado ? 'ENTREGADO' : 'ENCARGADO',
          channel === 'web' ? 'web' : 'mostrador', termsAt || null);
    const orderId = Number(oinfo.lastInsertRowid);
    const created_at = db.prepare('SELECT created_at FROM orders WHERE id = ?').get(orderId).created_at;

    const insItem = db.prepare(
      'INSERT INTO order_items (order_id, product_id, qty, unit_price) VALUES (?, ?, ?, ?)'
    );
    for (const li of lineItems) insItem.run(orderId, li.product_id, li.qty, li.unit_price);

    // Descontar stock (solo Asador; los panes no tienen stock) e incrementar contador.
    const dec = db.prepare(
      'UPDATE day_stock SET remaining_qty = remaining_qty - ? WHERE day_id = ? AND product_id = ?'
    );
    for (const li of lineItems) {
      const prodCat = db.prepare('SELECT category FROM products WHERE id = ?').get(li.product_id);
      if (prodCat && prodCat.category !== 'panaderia') dec.run(li.qty, day.id, li.product_id);
    }
    db.prepare('UPDATE day SET next_order_number = next_order_number + 1 WHERE id = ?').run(day.id);

    return {
      id: orderId,
      order_number: orderNumber,
      name: String(name).trim(),
      phone: phoneClean,
      pickup_time: pt,
      pickup_date: pd,
      operator_name: String(operator_name).trim(),
      observation: String(observation || '').trim(),
      // Se devuelve el estado para que la respuesta del POST sea coherente con
      // la de GET/PUT (antes se omitía y el cliente no lo conocía).
      state: esPasado ? 'ENTREGADO' : 'ENCARGADO',
      channel: channel === 'web' ? 'web' : 'mostrador',
      created_at,
      total,
      items: lineItems,
    };
  });
}

function getOrderById(orderId) {
  const order = db.prepare(
    `SELECT id, order_number, name, phone, pickup_time, pickup_date, operator_name, observation, state, channel, total, created_at
       FROM orders WHERE id = ?`
  ).get(orderId);
  if (!order) return null;
  order.items = db.prepare(
    `SELECT oi.product_id, p.name, oi.qty, oi.unit_price, (oi.qty * oi.unit_price) AS subtotal
       FROM order_items oi
       JOIN products p ON p.id = oi.product_id
      WHERE oi.order_id = ?`
  ).all(orderId);
  return order;
}

function getOrdersByDate(date) {
  date = date || currentDayDate();
  const day = ensureDay(date);
  return getOrders(day.id).map((o) => ({ ...getOrderById(o.id) }));
}

function getSummary(date) {
  date = date || currentDayDate();
  const day = ensureDay(date);
  const orderCount = db.prepare('SELECT COUNT(*) AS c FROM orders WHERE day_id = ?').get(day.id).c;
  const revenue = db.prepare('SELECT COALESCE(SUM(total), 0) AS t FROM orders WHERE day_id = ?').get(day.id).t;
  return {
    date,
    open: true,
    day_id: day.id,
    order_count: orderCount,
    revenue,
    stock: getStock(day.id),
    orders: getOrders(day.id),
  };
}

/** Actualiza el precio de varios productos. Aplica a futuros pedidos. */
function updateProductPrices(prices) {
  tx(() => {
    const upd = db.prepare('UPDATE products SET price = ? WHERE id = ?');
    for (const p of prices) {
      const id = Number(p.id);
      const price = Number(p.price);
      if (!Number.isFinite(price) || price < 0) throw new Error('Precio no válido.');
      const info = upd.run(price, id);
      if (info.changes === 0) throw new Error(`Producto no encontrado (id ${id}).`);
    }
  });
  return getProducts();
}

/** Nombre único para la tabla products: los panes de Zuaza/Tahona llevan
 *  sufijo para no chocar entre proveedores; la app quita ese sufijo al mostrarlo. */
function nombreDbPan(pan, idActual) {
  const sufijo = pan.grupo === 'zuaza' ? ' Zuaza' : pan.grupo === 'tahona' ? ' Tahona' : '';
  let base = String(pan.nombre || '').trim();
  if (sufijo && !base.toLocaleLowerCase('es').endsWith(sufijo.trim().toLocaleLowerCase('es'))) {
    base += sufijo;
  }
  let nombre = base.slice(0, 80);
  let n = 2;
  while (db.prepare('SELECT id FROM products WHERE name = ? AND id <> ?').get(nombre, idActual || 0)) {
    nombre = (base.slice(0, 75) + ' ' + n).slice(0, 80);
    n++;
  }
  return nombre;
}

/** Sincroniza el catálogo de panes que manda MalatoGestión.
 *  Se busca por `clave`; nunca se borra un producto: si desaparece, se desactiva.
 *  El precio que se guarda es el PVP; el coste se queda en MalatoGestión. */
function syncPanes(panes) {
  if (!Array.isArray(panes)) throw new Error('Catálogo no válido.');
  const limpios = [];
  for (const p of panes) {
    const clave = String(p && p.clave || '').trim();
    const nombre = String(p && p.nombre || '').trim();
    const grupo = ['zuaza', 'tahona', 'panmalato'].includes(p && p.grupo) ? p.grupo : 'panmalato';
    const precio = Number(p && p.pvp);
    const activo = p && p.activo === false ? 0 : 1;
    if (!/^[a-z0-9_]{2,40}$/.test(clave)) continue;
    if (!nombre || !Number.isFinite(precio) || precio < 0) continue;
    limpios.push({ clave, nombre, grupo, precio, activo });
  }
  if (!limpios.length) throw new Error('El catálogo no tiene panes válidos.');

  let actualizados = 0;
  let creados = 0;
  let desactivados = 0;
  tx(() => {
    const vistos = [];
    for (const p of limpios) {
      const row = db.prepare('SELECT id FROM products WHERE clave = ?').get(p.clave);
      if (row) {
        db.prepare('UPDATE products SET name = ?, price = ?, grupo = ?, activo = ? WHERE id = ?')
          .run(nombreDbPan(p, row.id), p.precio, p.grupo, p.activo, row.id);
        actualizados++;
      } else {
        db.prepare(
          'INSERT INTO products (name, price, category, grupo, clave, activo) VALUES (?, ?, ?, ?, ?, ?)'
        ).run(nombreDbPan(p, 0), p.precio, 'panaderia', p.grupo, p.clave, p.activo);
        creados++;
      }
      vistos.push(p.clave);
    }
    const marcas = vistos.map(() => '?').join(',');
    const info = db.prepare(
      `UPDATE products SET activo = 0 WHERE category = 'panaderia' AND clave IS NOT NULL AND clave NOT IN (${marcas})`
    ).run(...vistos);
    desactivados = Number(info.changes) || 0;
  });
  return { actualizados, creados, desactivados, total: limpios.length };
}

/** Añade un producto nuevo al catálogo. category: 'asador' | 'panaderia'. */
function addProduct(name, price, category) {
  const cleanName = String(name || '').trim();
  if (!cleanName) throw new Error('El nombre del producto es obligatorio.');
  const cleanPrice = Number(price);
  if (!Number.isFinite(cleanPrice) || cleanPrice < 0) throw new Error('Precio no válido.');
  const cat = ['asador', 'panaderia'].includes(category) ? category : 'asador';
  // Los productos del Asador nacen con stock mínimo 2 (los panes no llevan stock).
  const minimo = cat === 'asador' ? 2 : 0;
  try {
    const info = db.prepare('INSERT INTO products (name, price, category, min_stock) VALUES (?, ?, ?, ?)').run(cleanName, cleanPrice, cat, minimo);
    return Number(info.lastInsertRowid);
  } catch (e) {
    if (String(e.message).includes('UNIQUE')) throw new Error('Ya existe un producto con ese nombre.');
    throw e;
  }
}

/** Edita un producto existente (nombre, precio y/o categoría). */
function updateProduct(id, name, price, category) {
  const cleanName = String(name || '').trim();
  if (!cleanName) throw new Error('El nombre del producto es obligatorio.');
  const cleanPrice = Number(price);
  if (!Number.isFinite(cleanPrice) || cleanPrice < 0) throw new Error('Precio no válido.');
  const cat = ['asador', 'panaderia'].includes(category) ? category : 'asador';
  // Si el producto cambia de grupo, se ajusta su stock mínimo al del grupo nuevo
  // (los panes no llevan mínimo; los del Asador, 2 por defecto).
  const anterior = productById(Number(id));
  const cambiaGrupo = anterior && anterior.category !== cat;
  try {
    const info = cambiaGrupo
      ? db.prepare('UPDATE products SET name = ?, price = ?, category = ?, min_stock = ? WHERE id = ?')
        .run(cleanName, cleanPrice, cat, cat === 'asador' ? 2 : 0, Number(id))
      : db.prepare('UPDATE products SET name = ?, price = ?, category = ? WHERE id = ?')
        .run(cleanName, cleanPrice, cat, Number(id));
    if (info.changes === 0) throw new Error('Producto no encontrado.');
  } catch (e) {
    if (String(e.message).includes('UNIQUE')) throw new Error('Ya existe un producto con ese nombre.');
    throw e;
  }
  return productById(Number(id));
}

/** Actualiza el máximo por 15 min de varios productos. max15: [{ product_id, qty }] */
/** Guarda el stock MÍNIMO de cada producto (lo que hace saltar el aviso naranja). */
function setMinStock(entries) {
  if (!Array.isArray(entries)) throw new Error('Datos no válidos.');
  const upd = db.prepare('UPDATE products SET min_stock = ? WHERE id = ?');
  tx(() => {
    for (const e of entries) {
      const id = Number(e.product_id);
      const qty = Number(e.qty);
      if (!Number.isInteger(id)) throw new Error('Producto no válido.');
      if (!Number.isInteger(qty) || qty < 0) throw new Error('Cantidad no válida.');
      const info = upd.run(qty, id);
      if (info.changes === 0) throw new Error(`Producto no encontrado (id ${id}).`);
    }
  });
  return getProducts();
}

function setMax15(entries) {
  if (!Array.isArray(entries)) throw new Error('Datos no válidos.');
  const upd = db.prepare('UPDATE products SET max_per_15min = ? WHERE id = ?');
  tx(() => {
    for (const e of entries) {
      const id = Number(e.product_id);
      const qty = Number(e.qty);
      if (!Number.isInteger(id)) throw new Error('Producto no válido.');
      if (!Number.isInteger(qty) || qty < 0) throw new Error('Cantidad no válida.');
      const info = upd.run(qty, id);
      if (info.changes === 0) throw new Error(`Producto no encontrado (id ${id}).`);
    }
  });
  return getProducts();
}

/** Borra un pedido y devuelve su stock (solo Asador) al día correspondiente. */
function removeOrder(id) {
  const o = db.prepare('SELECT id, day_id FROM orders WHERE id = ?').get(Number(id));
  if (!o) throw new Error('Pedido no encontrado.');
  const items = db.prepare(
    `SELECT oi.product_id, oi.qty, p.category
       FROM order_items oi JOIN products p ON p.id = oi.product_id
      WHERE oi.order_id = ?`
  ).all(o.id);
  tx(() => {
    const dec = db.prepare('UPDATE day_stock SET remaining_qty = remaining_qty + ? WHERE day_id = ? AND product_id = ?');
    for (const it of items) {
      if (it.category !== 'panaderia') dec.run(it.qty, o.day_id, it.product_id);
    }
    db.prepare('DELETE FROM order_items WHERE order_id = ?').run(o.id);
    db.prepare('DELETE FROM orders WHERE id = ?').run(o.id);
  });
}

/** Quita un producto del catálogo (solo si no aparece en ningún pedido). */
function removeProduct(id) {
  // Solo se bloquea si el producto está en pedidos: borrarlo dejaría esos
  // tickets sin el artículo (el historial quedaría roto).
  const usedOrders = db.prepare('SELECT COUNT(*) AS c FROM order_items WHERE product_id = ?').get(id).c;
  if (usedOrders > 0) throw new Error('No se puede quitar: el producto tiene pedidos asociados.');
  return tx(() => {
    // Se limpia también de las jornadas y del stock por defecto. Antes bastaba
    // con que tuviera una fila de stock (aunque fuera 0) para no poder borrarlo,
    // lo que impedía corregir el catálogo.
    db.prepare('DELETE FROM day_stock WHERE product_id = ?').run(id);
    quitarDeStockPorDefecto(id);
    const info = db.prepare('DELETE FROM products WHERE id = ?').run(id);
    if (info.changes === 0) throw new Error('Producto no encontrado.');
  });
}

/** Quita un producto del stock por defecto (sábado, domingo y el ajuste antiguo). */
function quitarDeStockPorDefecto(id) {
  for (const key of ['default_stock', 'default_stock_sat', 'default_stock_sun']) {
    const raw = getSetting(key);
    if (!raw) continue;
    try {
      const map = JSON.parse(raw);
      if (map && Object.prototype.hasOwnProperty.call(map, String(id))) {
        delete map[String(id)];
        setSetting(key, JSON.stringify(map));
      }
    } catch (e) {
      // Ajuste ilegible: se deja tal cual (no es motivo para no borrar).
    }
  }
}

/** Stock por defecto para un escenario: 'sat' (sábado) o 'sun' (domingo/festivo). */
function getDefaultStock(kind) {
  const key = kind === 'sun' ? 'default_stock_sun' : 'default_stock_sat';
  let map = {};
  const raw = getSetting(key);
  if (raw) {
    try { map = JSON.parse(raw) || {}; } catch (e) { map = {}; }
  }
  // Se devuelven TODOS los productos del Asador, con 0 los que no estén
  // guardados: al añadir un producto nuevo aparece solo en el stock por defecto.
  return db.prepare("SELECT id FROM products WHERE category = 'asador' ORDER BY id").all()
    .map((p) => ({ product_id: p.id, qty: Number(map[String(p.id)]) || 0 }));
}

/** Guarda el stock por defecto de un escenario. stock: [{ product_id, qty }] */
function setDefaultStock(kind, stock) {
  if (!Array.isArray(stock) || stock.length === 0) throw new Error('Debes enviar el stock por defecto.');
  const map = {};
  tx(() => {
    for (const s of stock) {
      const id = Number(s.product_id);
      const qty = Number(s.qty);
      if (!Number.isInteger(id)) throw new Error('Producto no válido.');
      if (!Number.isInteger(qty) || qty < 0) throw new Error('Cantidad no válida.');
      const p = db.prepare('SELECT id FROM products WHERE id = ?').get(id);
      if (!p) throw new Error(`Producto no encontrado (id ${id}).`);
      map[id] = qty;
    }
  });
  setSetting(kind === 'sun' ? 'default_stock_sun' : 'default_stock_sat', JSON.stringify(map));
  return getDefaultStock(kind === 'sun' ? 'sun' : 'sat');
}

/**
 * Comparativas para Administración: esta semana contra la anterior y este año
 * contra el mismo tramo del año pasado (siempre con el reparto web/mostrador).
 *
 * La semana va de lunes a domingo, así el fin de semana (que es cuando se trabaja)
 * cae entero en la misma semana. El año se compara «hasta hoy»: del 1 de enero a
 * hoy, contra del 1 de enero a la misma fecha del año pasado.
 */
function getComparativa(ahora = new Date()) {
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  const hoy = iso(ahora);

  const dow = (ahora.getDay() + 6) % 7;             // 0 = lunes
  const lunes = new Date(ahora.getFullYear(), ahora.getMonth(), ahora.getDate() - dow);
  const domingo = new Date(lunes.getFullYear(), lunes.getMonth(), lunes.getDate() + 6);
  const lunesAnt = new Date(lunes.getFullYear(), lunes.getMonth(), lunes.getDate() - 7);
  const domingoAnt = new Date(lunesAnt.getFullYear(), lunesAnt.getMonth(), lunesAnt.getDate() + 6);

  const resumen = (from, to) => {
    const st = getStats(from, to);
    return {
      from, to,
      orders: st.summary.orders,
      revenue: st.summary.revenue,
      avg_order: st.summary.avg_order,
      canales: st.canales,
    };
  };
  // Variación en % (null = el periodo anterior no tenía nada con lo que comparar).
  const variacion = (actual, anterior) => {
    if (!anterior) return actual ? null : 0;
    return Math.round(((actual - anterior) / anterior) * 1000) / 10;
  };
  const compara = (a, b) => ({
    actual: a,
    anterior: b,
    variacion: { orders: variacion(a.orders, b.orders), revenue: variacion(a.revenue, b.revenue) },
  });

  return {
    hoy,
    semana: {
      etiqueta: 'Esta semana (lunes a domingo)',
      ...compara(resumen(iso(lunes), iso(domingo)), resumen(iso(lunesAnt), iso(domingoAnt))),
    },
    anio: {
      etiqueta: `Este año (1 de enero – ${hoy})`,
      ...compara(
        resumen(`${ahora.getFullYear()}-01-01`, hoy),
        resumen(`${ahora.getFullYear() - 1}-01-01`, `${ahora.getFullYear() - 1}${hoy.slice(4)}`)
      ),
    },
  };
}

// ---------- Copias de seguridad ----------
const COPIAS_DIR = path.join(DATA_DIR, 'backups');
// Copias normales (2026-09-22_033012) y las de seguridad que se hacen justo antes
// de restaurar (antes-de-restaurar-2026-09-22_101500). Se aceptan también las copias
// antiguas, que se guardaban sin los segundos (2026-09-11_1917), para que no haya
// ninguna copia válida que no se pueda restaurar.
const RE_COPIA = /^(\d{4}-\d{2}-\d{2}_\d{4}(\d{2})?(-\d+)?|antes-de-restaurar-\d{4}-\d{2}-\d{2}_\d{4}(\d{2})?(-\d+)?)$/;

/** Marca de tiempo ordenable: 2026-09-22_101500 */
function stamp() {
  const d = new Date();
  const p2 = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}_${p2(d.getHours())}${p2(d.getMinutes())}${p2(d.getSeconds())}`;
}

/** Copias disponibles en data/backups (las más nuevas primero). */
function listarCopias() {
  try {
    if (!fs.existsSync(COPIAS_DIR)) return [];
    return fs.readdirSync(COPIAS_DIR)
      .filter((n) => RE_COPIA.test(n))
      .map((n) => {
        const fichero = path.join(COPIAS_DIR, n, 'app.db');
        let bytes = 0;
        let fecha = null;
        try {
          const st = fs.statSync(fichero);
          bytes = st.size;
          fecha = st.mtime.toISOString();
        } catch (e) { /* copia sin base de datos */ }
        let pedidos = null;
        if (bytes > 0) {
          try {
            const c = new DatabaseSync(fichero, { readOnly: true });
            try { pedidos = c.prepare('SELECT COUNT(*) AS c FROM orders').get().c; } finally { c.close(); }
          } catch (e) { pedidos = null; }
        }
        return { nombre: n, bytes, fecha, pedidos, seguridad: n.startsWith('antes-de-restaurar-'), tiene_db: bytes > 0 };
      })
      .sort((a, b) => (a.nombre < b.nombre ? 1 : -1));
  } catch (e) {
    return [];   // si la carpeta no se puede leer, no hay copias que ofrecer
  }
}

/** Crea una copia consistente de la base actual (VACUUM INTO, sin parar la app). */
function crearCopia(nombre) {
  if (!RE_COPIA.test(String(nombre || ''))) throw new Error('Nombre de copia no válido.');
  // Si ya existe una copia con ese nombre (dos en el mismo segundo), se añade -1, -2…
  let usado = String(nombre);
  for (let n = 1; fs.existsSync(path.join(COPIAS_DIR, usado, 'app.db')); n++) {
    usado = `${nombre}-${n}`;
  }
  const dir = path.join(COPIAS_DIR, usado);
  fs.mkdirSync(dir, { recursive: true });
  const destino = path.join(dir, 'app.db');
  // VACUUM INTO no acepta parámetros: se escapan las comillas de la ruta.
  db.exec(`VACUUM INTO '${destino.replace(/'/g, "''")}'`);
  return { nombre: usado, fichero: destino, bytes: fs.statSync(destino).size };
}

/**
 * Restaura una copia: sustituye los datos actuales por los de esa copia.
 *
 * Por qué es seguro:
 *   · Se comprueba ANTES que la copia se puede leer y pasa el control de integridad.
 *   · Se guarda una copia de lo que hay ahora (por si se restaura por error).
 *   · Se copian las tablas dentro de una transacción y solo las columnas que existen
 *     en las dos bases (así una copia antigua sigue valiendo si se añaden columnas).
 */
function restaurarCopia(nombre) {
  const limpio = String(nombre || '');
  if (!RE_COPIA.test(limpio)) throw new Error('Copia no válida.');
  const fichero = path.join(COPIAS_DIR, limpio, 'app.db');
  if (!fs.existsSync(fichero)) throw new Error('Esa copia no tiene base de datos.');

  // 1) Comprobar la copia ANTES de tocar nada.
  let tablasCopia = [];
  const prueba = new DatabaseSync(fichero, { readOnly: true });
  try {
    const integridad = prueba.prepare('PRAGMA integrity_check').get().integrity_check;
    if (integridad !== 'ok') throw new Error('La copia está dañada: no pasa el control de integridad.');
    tablasCopia = prueba.prepare("SELECT name FROM sqlite_master WHERE type = 'table'").all().map((r) => r.name);
  } finally {
    prueba.close();
  }
  if (!tablasCopia.includes('orders')) throw new Error('Esa copia no parece de esta aplicación.');

  // 2) Copia de seguridad de lo actual.
  const seguridad = crearCopia(`antes-de-restaurar-${stamp()}`).nombre;

  // 3) Restaurar tabla a tabla.
  const tablas = db.prepare(
    "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
  ).all().map((r) => r.name);

  const copiadas = {};
  db.exec('PRAGMA foreign_keys = OFF');
  try {
    db.prepare('ATTACH DATABASE ? AS copia').run(fichero);
    try {
      tx(() => {
        for (const tabla of tablas) {
          if (!tablasCopia.includes(tabla)) continue;
          const colsVivas = db.prepare(`PRAGMA table_info(${tabla})`).all().map((c) => c.name);
          const colsCopia = db.prepare(`PRAGMA copia.table_info(${tabla})`).all().map((c) => c.name);
          const cols = colsVivas.filter((c) => colsCopia.includes(c));
          if (cols.length === 0) continue;
          db.exec(`DELETE FROM ${tabla}`);
          const info = db.prepare(
            `INSERT INTO ${tabla} (${cols.join(', ')}) SELECT ${cols.join(', ')} FROM copia.${tabla}`
          ).run();
          copiadas[tabla] = Number(info.changes);
        }
      });
    } finally {
      db.exec('DETACH DATABASE copia');
    }
  } finally {
    db.exec('PRAGMA foreign_keys = ON');
  }

  return { restaurado: limpio, copia_de_seguridad: seguridad, pedidos: copiadas.orders || 0, tablas: copiadas };
}

// ---------- Copia de datos en CSV (ligera, para el móvil) ----------
// Formato: cada línea empieza por el nombre de lo que es (productos, pedidos…) y los
// campos van separados por «;» (que es lo que espera Excel en castellano). Las líneas
// que empiezan por «#» son la cabecera con los nombres de los campos de cada bloque,
// así el fichero se puede leer y también volver a cargar.
//
// OJO: en el CSV NO van los secretos (las claves de administración ni el token de
// Telegram): el fichero se manda por WhatsApp y no debe llevarlos.

const CSV_SECRETOS = new Set(['admin_key_hash', 'super_key_hash', 'aviso_telegram_token']);

/** Un campo de CSV: se entrecomilla si lleva «;», comillas o saltos de línea. */
function csvCampo(valor) {
  const t = valor === null || valor === undefined ? '' : String(valor);
  return /[";\n\r]/.test(t) ? '"' + t.replace(/"/g, '""') + '"' : t;
}

const csvLinea = (campos) => campos.map(csvCampo).join(';');

/** Cabecera con la hora local en formato «YYYY-MM-DD HH:MM:SS». */
function selloLocal() {
  const d = new Date();
  const p2 = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())} ` +
    `${p2(d.getHours())}:${p2(d.getMinutes())}:${p2(d.getSeconds())}`;
}

/**
 * Todos los pedidos en un CSV sencillo (una línea por pedido), pensado para abrirlo
 * en Excel o mirarlo en el móvil: fecha, hora, número, cliente, teléfono, operadora,
 * estado, canal, observaciones, los productos, el total y si está pagado/entregado.
 * Lleva una fila de cabecera con el nombre de cada columna.
 */
function exportarPedidosCSV() {
  const filas = [csvLinea(['Fecha', 'Hora', 'Nº pedido', 'Cliente', 'Teléfono', 'Operadora',
    'Estado', 'Canal', 'Observaciones', 'Productos', 'Total €', 'Pagado', 'Entregado', 'Creado'])];

  const pedidos = db.prepare(
    `SELECT o.*, d.date AS dia FROM orders o JOIN day d ON d.id = o.day_id
      ORDER BY d.date, o.pickup_time, o.id`
  ).all();
  const itemsDe = db.prepare(
    `SELECT p.name AS producto, oi.qty, oi.delivered
       FROM order_items oi JOIN products p ON p.id = oi.product_id
      WHERE oi.order_id = ? ORDER BY oi.id`
  );
  const entregadoDe = db.prepare('SELECT COUNT(*) AS total, SUM(oi.delivered) AS entregadas FROM order_items oi WHERE oi.order_id = ?');

  for (const o of pedidos) {
    const items = itemsDe.all(o.id);
    const productos = items.map((i) => `${i.qty} ${i.producto}`).join(' + ');
    const e = entregadoDe.get(o.id);
    // Entregado si el pedido está en estado ENTREGADO o si lo están todas sus líneas
    // (los pedidos antiguos no tienen marcadas las líneas una a una).
    const todoEntregado = o.state === 'ENTREGADO'
      || (Number(e.total) > 0 && Number(e.entregadas) === Number(e.total));
    filas.push(csvLinea([
      o.pickup_date || o.dia, o.pickup_time, o.order_number, o.name, o.phone, o.operator_name,
      o.state, o.channel === 'web' ? 'web' : 'mostrador', o.observation || '', productos,
      Number(o.total).toFixed(2), o.paid_at || '', todoEntregado ? 'Sí' : 'No', o.created_at || '',
    ]));
  }
  return filas.join('\n') + '\n';
}

/** Copia de los datos en CSV (texto). Ligera: unos pocos KB. */
function exportarCSV() {
  const lineas = [];
  lineas.push(`# MALATO · copia de datos · v1 · ${selloLocal()}`);
  lineas.push('# Formato: cada línea empieza por lo que es (productos, pedidos, ...) y');
  lineas.push('# los campos van separados por «;». Las líneas «# ...» dicen los campos.');

  lineas.push('# productos: nombre;precio;categoria;max_por_tanda;stock_minimo');
  getProducts().forEach((p) => {
    lineas.push(csvLinea(['productos', p.name, p.price, p.category, p.max_per_15min || 0, p.min_stock || 0]));
  });

  lineas.push('# operadoras: nombre');
  getOperators().forEach((o) => lineas.push(csvLinea(['operadoras', o.name])));

  lineas.push('# festivos: fecha;nombre');
  getHolidays().forEach((h) => lineas.push(csvLinea(['festivos', h.date, h.name])));

  lineas.push('# stock_por_defecto: escenario;producto;cantidad');
  for (const escenario of ['sat', 'sun']) {
    const nombre = escenario === 'sat' ? 'sabados' : 'domingos_festivos';
    for (const s of getDefaultStock(escenario)) {
      const p = productById(s.product_id);
      if (p && s.qty) lineas.push(csvLinea(['stock_por_defecto', nombre, p.name, s.qty]));
    }
  }

  lineas.push('# ajustes: clave;valor');
  db.prepare('SELECT key, value FROM settings ORDER BY key').all()
    .filter((r) => !CSV_SECRETOS.has(r.key))
    .forEach((r) => lineas.push(csvLinea(['ajustes', r.key, r.value])));

  lineas.push('# pedidos: ref;numero;fecha;hora;cliente;telefono;operadora;estado;canal;observaciones;total;creado;pagado;privacidad');
  lineas.push('# lineas: ref_pedido;producto;cantidad;precio;entregado');
  lineas.push('# (la «ref» es solo un número para emparejar cada pedido con sus líneas)');
  const pedidos = db.prepare(
    `SELECT o.*, d.date AS dia FROM orders o JOIN day d ON d.id = o.day_id
      ORDER BY d.date, o.pickup_time, o.id`
  ).all();
  const lineasDe = db.prepare(
    `SELECT p.name AS producto, oi.qty, oi.unit_price, oi.delivered
       FROM order_items oi JOIN products p ON p.id = oi.product_id
      WHERE oi.order_id = ? ORDER BY oi.id`
  );
  let ref = 0;
  for (const o of pedidos) {
    ref++;
    lineas.push(csvLinea(['pedidos', ref, o.order_number, o.pickup_date || o.dia, o.pickup_time, o.name,
      o.phone, o.operator_name, o.state, o.channel || 'mostrador', o.observation || '',
      Number(o.total).toFixed(2), o.created_at || '', o.paid_at || '', o.terms_at || '']));
    for (const l of lineasDe.all(o.id)) {
      lineas.push(csvLinea(['lineas', ref, l.producto, l.qty, l.unit_price, l.delivered ? 1 : 0]));
    }
  }

  lineas.push('# stock_dia: fecha;producto;inicial;disponible');
  db.prepare(
    `SELECT d.date AS dia, p.name AS producto, s.initial_qty, s.remaining_qty
       FROM day_stock s JOIN day d ON d.id = s.day_id JOIN products p ON p.id = s.product_id
      ORDER BY d.date, p.id`
  ).all().forEach((r) => lineas.push(csvLinea(['stock_dia', r.dia, r.producto, r.initial_qty, r.remaining_qty])));

  return lineas.join('\n') + '\n';
}

/** Parte una línea de CSV respetando las comillas. */
function csvPartir(linea) {
  const campos = [];
  let actual = '';
  let entreComillas = false;
  for (let i = 0; i < linea.length; i++) {
    const c = linea[i];
    if (entreComillas) {
      if (c === '"' && linea[i + 1] === '"') { actual += '"'; i++; }
      else if (c === '"') entreComillas = false;
      else actual += c;
    } else if (c === '"') entreComillas = true;
    else if (c === ';') { campos.push(actual); actual = ''; }
    else actual += c;
  }
  campos.push(actual);
  return campos;
}

/**
 * Restaura los datos desde un CSV hecho con `exportarCSV`.
 *
 * Es una restauración completa: sustituye catálogo, operadoras, festivos, ajustes,
 * pedidos y stock por lo que traiga el fichero. Antes guarda una copia de seguridad
 * de lo que hay ahora (igual que la restauración de una copia normal) y NO toca las
 * claves de administración ni el token de Telegram (no viajan en el CSV).
 */
function importarCSV(texto) {
  const texto_ = String(texto || '');
  if (/^\s*#\s*MALATO\s*·\s*copia de datos/.test(texto_) === false && !/^productos;|^# productos:/.test(texto_)) {
    throw new Error('Ese fichero no parece una copia de datos de MALATO.');
  }
  const bloques = { productos: [], operadoras: [], festivos: [], stock_por_defecto: [], ajustes: [], pedidos: [], lineas: [], stock_dia: [] };
  let desconocidas = 0;
  for (const linea of texto_.split('\n')) {
    const limpia = linea.trim();
    if (!limpia || limpia.startsWith('#')) continue;
    const campos = csvPartir(limpia);
    const tipo = campos.shift();
    if (!bloques[tipo]) { desconocidas++; continue; }
    bloques[tipo].push(campos);
  }
  if (bloques.productos.length === 0) throw new Error('La copia no trae productos: no se puede restaurar.');
  if (bloques.pedidos.length === 0) throw new Error('La copia no trae pedidos: no se puede restaurar.');

  // Copia de seguridad de lo actual antes de tocar nada.
  const seguridad = crearCopia(`antes-de-restaurar-${stamp()}`).nombre;

  const resumen = {};
  const num = (v) => Number(String(v).replace(',', '.')) || 0;
  const entero = (v) => Math.max(0, Math.round(Number(String(v)) || 0));

  tx(() => {
    // Catálogo: se vacía y se vuelve a crear (los pedidos se recargan después).
    const prodPorNombre = {};
    db.exec('DELETE FROM order_items');
    db.exec('DELETE FROM orders');
    db.exec('DELETE FROM day_stock');
    db.exec('DELETE FROM day');
    db.exec('DELETE FROM products');
    db.exec('DELETE FROM operators');
    db.exec('DELETE FROM holidays');
    // Se reinician los contadores de identificadores: así una copia restaurada queda
    // siempre igual (los identificadores vuelven a empezar por 1, en el orden del CSV).
    try {
      db.exec("DELETE FROM sqlite_sequence WHERE name IN ('products','operators','holidays','day','day_stock','orders','order_items')");
    } catch (e) { /* la tabla sqlite_sequence solo existe si hay AUTOINCREMENT */ }

    const insProd = db.prepare('INSERT INTO products (name, price, category, max_per_15min, min_stock) VALUES (?, ?, ?, ?, ?)');
    for (const [nombre, precio, categoria, maxTanda, minimo] of bloques.productos) {
      if (!String(nombre || '').trim()) continue;
      const info = insProd.run(String(nombre).trim(), num(precio),
        categoria === 'panaderia' ? 'panaderia' : 'asador', entero(maxTanda), entero(minimo));
      prodPorNombre[String(nombre).trim()] = Number(info.lastInsertRowid);
    }
    resumen.productos = Object.keys(prodPorNombre).length;

    for (const [nombre] of bloques.operadoras) {
      if (String(nombre || '').trim()) db.prepare('INSERT OR IGNORE INTO operators (name) VALUES (?)').run(String(nombre).trim());
    }
    resumen.operadoras = getOperators().length;

    for (const [fecha, nombre] of bloques.festivos) {
      if (/^\d{4}-\d{2}-\d{2}$/.test(String(fecha || ''))) {
        db.prepare('INSERT OR IGNORE INTO holidays (date, name) VALUES (?, ?)').run(fecha, String(nombre || 'Festivo'));
      }
    }
    resumen.festivos = getHolidays().length;

    const porDefecto = { sat: {}, sun: {} };
    for (const [escenario, producto, cantidad] of bloques.stock_por_defecto) {
      const clave = escenario === 'domingos_festivos' || escenario === 'sun' ? 'sun' : 'sat';
      const id = prodPorNombre[String(producto).trim()];
      if (id) porDefecto[clave][id] = entero(cantidad);
    }
    // Se guarda directamente el JSON del stock por defecto: `setDefaultStock` abre
    // su propia transacción y aquí ya estamos dentro de una.
    setSetting('default_stock_sat', JSON.stringify(porDefecto.sat));
    setSetting('default_stock_sun', JSON.stringify(porDefecto.sun));

    for (const [clave, valor] of bloques.ajustes) {
      if (CSV_SECRETOS.has(clave)) continue;         // los secretos no se importan
      if (String(clave || '').trim() === 'active_day') continue;
      setSetting(String(clave), String(valor));
    }
    resumen.ajustes = bloques.ajustes.length;

    // Pedidos: se recrean las jornadas necesarias y el stock que traiga la copia.
    const insDia = db.prepare('INSERT OR IGNORE INTO day (date, next_order_number) VALUES (?, ?)');
    for (const [fecha] of bloques.stock_dia) insDia.run(String(fecha), FIRST_ORDER_NUMBER);
    for (const [, , , fecha] of bloques.pedidos) insDia.run(String(fecha), FIRST_ORDER_NUMBER);

    const insStock = db.prepare('INSERT INTO day_stock (day_id, product_id, initial_qty, remaining_qty) VALUES (?, ?, ?, ?)');
    for (const [fecha, producto, inicial, disponible] of bloques.stock_dia) {
      const dia = db.prepare('SELECT id FROM day WHERE date = ?').get(String(fecha));
      const id = prodPorNombre[String(producto).trim()];
      if (dia && id) insStock.run(dia.id, id, entero(inicial), entero(disponible));
    }
    // Los productos que no vengan en stock_dia se crean a 0 para que la jornada esté completa.
    for (const fecha of db.prepare('SELECT date FROM day').all()) {
      for (const [nombre, id] of Object.entries(prodPorNombre)) {
        const esAsador = db.prepare('SELECT category FROM products WHERE id = ?').get(id).category === 'asador';
        if (!esAsador) continue;
        db.prepare('INSERT OR IGNORE INTO day_stock (day_id, product_id, initial_qty, remaining_qty) VALUES (?, ?, 0, 0)').run(
          db.prepare('SELECT id FROM day WHERE date = ?').get(fecha.date).id, id);
      }
    }

    const insPedido = db.prepare(
      `INSERT INTO orders (order_number, day_id, name, phone, pickup_time, pickup_date, operator_name,
                           observation, total, state, paid_at, channel, terms_at, created_at)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`
    );
    const idsPedido = {};
    for (const [refPedido, numero, fecha, hora, cliente, telefono, operadora, estado, canal, observaciones, total, creado, pagado, privacidad] of bloques.pedidos) {
      const dia = db.prepare('SELECT id FROM day WHERE date = ?').get(String(fecha));
      if (!dia) continue;
      const info = insPedido.run(String(numero), dia.id, String(cliente || ''), String(telefono || ''),
        String(hora || ''), String(fecha), String(operadora || ''), String(observaciones || ''),
        num(total), String(estado || 'ENCARGADO'), pagado || null,
        canal === 'web' ? 'web' : 'mostrador', privacidad || null, creado || selloLocal());
      // La «ref» del fichero empareja cada pedido con sus líneas, sin depender de
      // que el número de pedido sea único (se repite entre jornadas).
      idsPedido[String(refPedido)] = Number(info.lastInsertRowid);
    }
    resumen.pedidos = Object.keys(idsPedido).length;

    const insLinea = db.prepare('INSERT INTO order_items (order_id, product_id, qty, unit_price, delivered) VALUES (?, ?, ?, ?, ?)');
    let lineasImportadas = 0;
    for (const [refPedido, producto, cantidad, precio, entregado] of bloques.lineas) {
      const idPedido = idsPedido[String(refPedido)];
      const idProd = prodPorNombre[String(producto).trim()];
      if (!idPedido || !idProd) continue;
      insLinea.run(idPedido, idProd, entero(cantidad), num(precio), String(entregado) === '1' ? 1 : 0);
      lineasImportadas++;
    }
    resumen.lineas = lineasImportadas;

    // El contador de cada jornada, para que el siguiente pedido no repita número.
    for (const fila of db.prepare('SELECT day_id, MAX(CAST(substr(order_number, 10) AS INTEGER)) AS ultimo FROM orders GROUP BY day_id').all()) {
      const siguiente = Number(fila.ultimo) + 1;
      db.prepare('UPDATE day SET next_order_number = ? WHERE id = ?').run(siguiente, fila.day_id);
    }
  });

  resumen.copia_de_seguridad = seguridad;
  resumen.desconocidas = desconocidas;
  return resumen;
}

// ---------- Panadería (panes reservados del día) ----------
/**
 * Panes de un día: [{ name, reservados, entregados, pendientes }].
 * «Reservados» son todas las unidades pedidas; «entregados» las ya marcadas como
 * entregadas; «pendientes» la diferencia. Se ordena por lo que queda por entregar.
 */
/** Suma días a una fecha ISO (sin líos de zonas horarias). */
function sumarDias(fecha, dias) {
  const d = aFecha(fecha);
  d.setDate(d.getDate() + dias);
  return isoDia(d);
}

function panaderiaDelDia(fecha) {
  const f = String(fecha || localDate()).slice(0, 10);
  const filas = db.prepare(
    `SELECT p.name AS name,
            SUM(oi.qty) AS reservados,
            SUM(CASE WHEN oi.delivered = 1 THEN oi.qty ELSE 0 END) AS entregados
       FROM order_items oi
       JOIN orders o   ON o.id = oi.order_id
       JOIN products p ON p.id = oi.product_id
      WHERE o.pickup_date = ? AND p.category = 'panaderia'
      GROUP BY p.name`
  ).all(f);
  return filas
    .map((r) => ({
      name: r.name,
      reservados: r.reservados,
      entregados: r.entregados,
      pendientes: r.reservados - r.entregados,
    }))
    .sort((a, b) => b.pendientes - a.pendientes || b.reservados - a.reservados || a.name.localeCompare(b.name));
}

// ---------- Histórico de jornadas (2007-2026, del Excel del asador) ----------
// Una fila por jornada (festivo, sábado o domingo) con los tres productos que se
// quieren seguir: pollos, costilla y codillo. Viene del libro VentasAsador*.xls.
function crearTablaHistorico() {
  db.exec(`CREATE TABLE IF NOT EXISTS historico_jornadas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    anio INTEGER NOT NULL,
    mes INTEGER NOT NULL,
    semana INTEGER NOT NULL,
    tipo TEXT NOT NULL,
    dia INTEGER,
    letra TEXT,
    fecha TEXT,
    fecha_ok INTEGER NOT NULL DEFAULT 1,
    pollos INTEGER NOT NULL DEFAULT 0,
    costilla INTEGER NOT NULL DEFAULT 0,
    codillo INTEGER NOT NULL DEFAULT 0
  )`);
  db.exec('CREATE INDEX IF NOT EXISTS idx_hist_fecha ON historico_jornadas(fecha)');
  db.exec('CREATE INDEX IF NOT EXISTS idx_hist_anio_mes ON historico_jornadas(anio, mes)');
}
crearTablaHistorico();

/** Sustituye el histórico completo por la lista dada (importación). */
function importarHistorico(lista) {
  if (!Array.isArray(lista)) throw new Error('El histórico debe ser una lista de jornadas.');
  tx(() => {
    db.prepare('DELETE FROM historico_jornadas').run();
    const ins = db.prepare(
      `INSERT INTO historico_jornadas (anio, mes, semana, tipo, dia, letra, fecha, fecha_ok, pollos, costilla, codillo)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`
    );
    for (const j of lista) {
      ins.run(
        Number(j.anio) || 0, Number(j.mes) || 0, Number(j.semana) || 0, String(j.tipo || ''),
        j.dia === undefined || j.dia === null ? null : Number(j.dia),
        j.letra ? String(j.letra) : null, j.fecha ? String(j.fecha) : null,
        j.fecha_ok === false || j.fecha_ok === 0 ? 0 : 1,
        Number(j.pollos) || 0, Number(j.costilla) || 0, Number(j.codillo) || 0
      );
    }
  });
  return historicoResumen();
}

/** Jornadas del histórico, con filtros opcionales. */
function historicoJornadas({ desde, hasta, tipo, anio } = {}) {
  const cond = [];
  const args = [];
  if (desde) { cond.push('fecha >= ?'); args.push(desde); }
  if (hasta) { cond.push('fecha <= ?'); args.push(hasta); }
  if (tipo) { cond.push('tipo = ?'); args.push(tipo); }
  if (anio) { cond.push('anio = ?'); args.push(Number(anio)); }
  const where = cond.length ? ' WHERE ' + cond.join(' AND ') : '';
  return db.prepare(
    `SELECT anio, mes, semana, tipo, dia, letra, fecha, fecha_ok, pollos, costilla, codillo
       FROM historico_jornadas${where}
      ORDER BY anio, mes, semana, tipo`
  ).all(...args);
}

/** Recuentos del histórico: totales, por año y por tipo de jornada. */
function historicoResumen() {
  const q = (r, ...a) => db.prepare(r).get(...a);
  const total = q(`SELECT COUNT(*) jornadas, COALESCE(SUM(pollos),0) pollos,
                          COALESCE(SUM(costilla),0) costilla, COALESCE(SUM(codillo),0) codillo
                     FROM historico_jornadas`);
  const porAnio = db.prepare(
    `SELECT anio, COUNT(*) jornadas, SUM(pollos) pollos, SUM(costilla) costilla, SUM(codillo) codillo
       FROM historico_jornadas GROUP BY anio ORDER BY anio`
  ).all();
  const porTipo = db.prepare(
    `SELECT tipo, COUNT(*) jornadas, SUM(pollos) pollos, SUM(costilla) costilla, SUM(codillo) codillo
       FROM historico_jornadas GROUP BY tipo ORDER BY tipo`
  ).all();
  return { total, porAnio, porTipo, desde: q('SELECT MIN(fecha) f FROM historico_jornadas').f, hasta: q('SELECT MAX(fecha) f FROM historico_jornadas').f };
}

// ---------- Propuesta de compra (próximas semanas) ----------
/** Lunes/miércoles de la semana de gestión: de MIÉRCOLES a MARTES.
 *  Así un festivo en lunes cuenta con el finde anterior y uno en miércoles/jueves con el siguiente. */
function miercolesDe(fecha) {
  const [y, m, d] = String(fecha).slice(0, 10).split('-').map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d));
  const atras = (dt.getUTCDay() + 4) % 7;   // 0 si ya es miércoles
  dt.setUTCDate(dt.getUTCDate() - atras);
  return dt.toISOString().slice(0, 10);
}
// Reglas: recomendado = media de las 3 últimas semanas equivalentes; mínimo = el valor
// más bajo de esas 3; máximo = el pico de las últimas 5. Se excluyen 2020-2021 (COVID).
const ANIOS_EXCLUIDOS = new Set([2020, 2021]);

function propuestaCompra(fecha) {
  const miercoles = miercolesDe(fecha || localDate());
  const posicion = Math.ceil(Number(miercoles.slice(8, 10)) / 7);
  const mes = Number(miercoles.slice(5, 7));
  const anio = Number(miercoles.slice(0, 4));
  // Nivel de cada año: pollos por jornada (la "altura" de la curva de ese año).
  const anios = db.prepare(
    `SELECT anio, COUNT(*) j, SUM(pollos) pollos
       FROM historico_jornadas WHERE anio <= ? AND anio NOT IN (2020, 2021)
      GROUP BY anio ORDER BY anio`
  ).all(HIST_HASTA);
  const nivel = {};
  for (const a of anios) if (a.j) nivel[a.anio] = a.pollos / a.j;
  // Peso de cada tipo de jornada (el domingo vale ~3,6 veces un sábado).
  const pesos = {};
  const porTipo = db.prepare(
    `SELECT tipo, COUNT(*) n, SUM(pollos) p FROM historico_jornadas WHERE anio NOT IN (2020, 2021) GROUP BY tipo`
  ).all();
  if (porTipo.length) {
    const mediaTipo = porTipo.reduce((s2, x) => s2 + x.p / x.n, 0) / porTipo.length;
    for (const x of porTipo) pesos[x.tipo] = Math.round((x.p / x.n / mediaTipo) * 100) / 100;
  }
  const nivelDe = (y) => nivel[y] || null;
  // Nivel del año: MEDIANA (robusta, un pico de 200 pollos no la distorsiona).
  const mediana = (arr) => {
    const b = arr.slice().sort((x, y) => x - y);
    if (!b.length) return 0;
    return b.length % 2 ? b[(b.length - 1) / 2] : (b[b.length / 2 - 1] + b[b.length / 2]) / 2;
  };
  // 1) Los PEDIDOS REALES de la app (últimas 8 jornadas de fin de semana o festivo): el dato bueno.
  const appJor = db.prepare(
    `SELECT o.pickup_date d, SUM(CASE WHEN p.name = 'Pollo' THEN oi.qty ELSE 0 END) pollos
       FROM orders o
       JOIN order_items oi ON oi.order_id = o.id
       JOIN products p ON p.id = oi.product_id
      WHERE o.pickup_date IS NOT NULL AND o.pickup_date <= ?
        AND (CAST(strftime('%w', o.pickup_date) AS INTEGER) IN (0, 6)
             OR o.pickup_date IN (SELECT date FROM holidays))
      GROUP BY o.pickup_date ORDER BY o.pickup_date DESC LIMIT 8`
  ).all(sumarDias(miercoles, -1));
  const appNivel = appJor.map((x) => x.pollos).filter((v) => v > 0);
  // 2) Si aún no hay, el histórico del año en curso (mediana de las semanas ya pasadas) y luego el año anterior.
  const semanasPrev = db.prepare(
    `SELECT SUM(pollos) p, COUNT(*) j FROM historico_jornadas
      WHERE anio = ? AND (mes < ? OR (mes = ? AND semana < ?)) GROUP BY mes, semana`
  ).all(anio, mes, mes, posicion).filter((x) => x.j);
  let nivelActual;
  if (appNivel.length >= 4) nivelActual = mediana(appNivel);
  else if (semanasPrev.length >= 3) nivelActual = mediana(semanasPrev.map((x) => x.p / x.j));
  else nivelActual = nivelDe(anio - 1) || nivelDe(anio - 2) || 10;
  const origenNivel = appNivel.length >= 4 ? 'app' : (semanasPrev.length >= 3 ? 'historico' : 'año anterior');
  const hist = db.prepare(
    `SELECT anio, mes, semana, tipo, COUNT(*) jornadas, SUM(pollos) pollos, SUM(costilla) costilla, SUM(codillo) codillo
       FROM (
         SELECT CAST(substr(ws, 1, 4) AS INTEGER) anio, CAST(substr(ws, 6, 2) AS INTEGER) mes,
                CAST((CAST(substr(ws, 9, 2) AS INTEGER) + 6) / 7 AS INTEGER) semana, tipo, pollos, costilla, codillo
           FROM (
             SELECT date(fecha, '-' || ((CAST(strftime('%w', fecha) AS INTEGER) + 4) % 7) || ' days') ws,
                    tipo, pollos, costilla, codillo
               FROM historico_jornadas
              WHERE fecha IS NOT NULL AND fecha_ok = 1 AND fecha <= ?
           )
       )
      WHERE mes = ? AND semana = ? AND anio <= ?
      GROUP BY anio, tipo ORDER BY anio`
  ).all(miercoles, mes, posicion, HIST_HASTA);
  const finSemana = sumarDias(miercoles, 6);   // del miércoles al martes siguiente
  const festivosSemana = db.prepare('SELECT date, name FROM holidays WHERE date BETWEEN ? AND ?')
    .all(miercoles, finSemana)
    .filter((f) => f.date >= miercoles && f.date <= finSemana);
  const pesoJornada = (tipo) => pesos[tipo] || 1;
  const sabado = sumarDias(miercoles, 3);
  const domingo = sumarDias(miercoles, 4);
  const jornadasSemana = Math.max(1, 2 + festivosSemana.length);
  const pesoSemana = pesoJornada('sabado') + pesoJornada('domingo') + festivosSemana.length * pesoJornada('festivo');
  // Detalle por jornada: el sábado y el domingo (y los festivos de toda la semana) no valen lo mismo.
  const dias = [
    ...festivosSemana.filter((f) => f.date < sabado).map((f) => ({ tipo: 'festivo', fecha: f.date, etiqueta: f.name || 'Festivo' })),
    { tipo: 'sabado', fecha: sabado, etiqueta: 'Sábado' },
    { tipo: 'domingo', fecha: domingo, etiqueta: 'Domingo' },
    ...festivosSemana.filter((f) => f.date > domingo).map((f) => ({ tipo: 'festivo', fecha: f.date, etiqueta: f.name || 'Festivo' })),
  ];
  const productos = PRODUCTOS_STOCK.map(([clave, nombre]) => {
    const filas = hist.filter((h) => h.jornadas > 0 && nivelDe(h.anio));
    const u5 = filas.slice(-5);
    // índice estacional: cuánto se aparta esta semana de la media de su año
    const valores = u5.map((h) => (h[clave] || 0) / h.jornadas / nivelDe(h.anio));
    const indice = valores.length ? valores.reduce((s2, x) => s2 + x, 0) / valores.length : 1;
    // desglose por jornada: nivel del año × peso del tipo × índice de esa jornada
    const porJornada = dias.map((dd) => {
      const fj = hist.filter((h) => h.tipo === dd.tipo && h.jornadas > 0 && nivelDe(h.anio));
      const v5 = fj.slice(-5).map((h) => (h[clave] || 0) / h.jornadas / (nivelDe(h.anio) * pesoJornada(dd.tipo)));
      const idx = v5.length ? v5.reduce((s2, x) => s2 + x, 0) / v5.length : 1;
      const base = nivelActual * pesoJornada(dd.tipo) * idx;
      return {
        ...dd, indice: Math.round(idx * 100) / 100,
        valor: Math.max(0, Math.round(base)),
        minimo: v5.length ? Math.max(0, Math.round(nivelActual * pesoJornada(dd.tipo) * Math.min(...v5))) : Math.round(base),
        maximo: v5.length ? Math.round(nivelActual * pesoJornada(dd.tipo) * Math.max(...v5)) : Math.round(base),
      };
    });
    // El total es la SUMA de las jornadas (el desglose siempre cuadra con la cabecera).
    const recomendado = porJornada.reduce((s2, j) => s2 + j.valor, 0);
    const minimo = porJornada.reduce((s2, j) => s2 + j.minimo, 0);
    const maximo = Math.max(porJornada.reduce((s2, j) => s2 + j.maximo, 0), Math.ceil(recomendado * 1.1));
    const u3 = filas.slice(-3);
    const mediaTotal = u5.length ? u5.reduce((s2, h) => s2 + (h[clave] || 0) / h.jornadas, 0) / u5.length : 0;
    const mediaReciente = u3.length ? u3.reduce((s2, h) => s2 + (h[clave] || 0) / h.jornadas, 0) / u3.length : 0;
    return {
      clave, name: nombre, minimo, recomendado, maximo,
      tendencia: mediaTotal ? Math.round((mediaReciente / mediaTotal - 1) * 100) : 0,
      mediaTotal: Math.round(mediaTotal * 10) / 10,
      anos: filas.length,
      ultimos: u5.map((h) => h.anio + ':' + (h[clave] || 0)),
      porJornada,
      indice: Math.round(indice * 100) / 100,
      nivel: Math.round(nivelActual * 10) / 10,
    };
  });
  return {
    semana: {
      desde: miercoles, hasta: finSemana, anio, mes, posicion, jornadas: jornadasSemana,
      etiqueta: `${ORDINALES[posicion - 1] || posicion + 'ª'} semana de ${MESES_LARGOS[mes - 1]} de ${anio} (miércoles a martes)`,
    },
    productos, festivos: festivosSemana, excluidos: [...ANIOS_EXCLUIDOS],
    pesos, jornadasPeso: Math.round(pesoSemana * 100) / 100, origenNivel,
  };
}

// ---------- Comparativa de stock con el histórico (2007-2026) ----------
// Solo interesan tres productos para el stock: pollos, costilla y codillo.
const PRODUCTOS_STOCK = [['pollos', 'Pollo'], ['costilla', 'Costilla'], ['codillo', 'Codillo']];
// El libro de Excel llega hasta 2025; desde 2026 los datos buenos son los de la app.
const HIST_HASTA = 2025;

/**
 * La semana elegida (misma posición del mes) en cada año con datos: unidades de
 * pollos, costilla y codillo. Hasta 2025 del histórico del Excel; 2026 de la app.
 */
function comparativaHistorica(fecha) {
  /* Las semanas de comparación con el histórico van de JUEVES a miércoles.
     El día elegido pertenece a la semana de su jueves. */
  const jueves = juevesDe(fecha || localDate());
  const posicion = posicionSemanaJueves(jueves);
  const mes = Number(jueves.slice(5, 7));
  const anioElegido = Number(jueves.slice(0, 4));
  const h = db.prepare('SELECT MIN(anio) a, MAX(anio) b FROM historico_jornadas').get();
  const a = db.prepare("SELECT MIN(substr(pickup_date,1,4)) a, MAX(substr(pickup_date,1,4)) b FROM orders WHERE pickup_date IS NOT NULL").get();
  const desde = Math.min(Number(h.a || 9999), Number(a.a || 9999), anioElegido);
  const hasta = Math.max(Number(h.b || 0), Number(a.b || 0), anioElegido);
  /* Cada jornada del histórico se agrupa por el jueves de su semana (calculado
     desde su fecha), no por la semana de la hoja del Excel. */
  const consultaJueves = db.prepare(
    `SELECT COALESCE(SUM(pollos),0) pollos, COALESCE(SUM(costilla),0) costilla, COALESCE(SUM(codillo),0) codillo
       FROM (
         SELECT CAST(substr(j, 1, 4) AS INTEGER) anio, CAST(substr(j, 6, 2) AS INTEGER) mes,
                CAST((CAST(substr(j, 9, 2) AS INTEGER) + 6) / 7 AS INTEGER) semana,
                pollos, costilla, codillo
           FROM (
             SELECT date(fecha, '-' || ((CAST(strftime('%w', fecha) AS INTEGER) + 3) % 7) || ' days') j,
                    pollos, costilla, codillo
               FROM historico_jornadas
              WHERE fecha IS NOT NULL AND fecha_ok = 1
           )
       )
      WHERE anio = ? AND mes = ? AND semana = ?`
  );
  const anios = [];
  for (let y = desde; y <= hasta; y++) {
    let productos = { pollos: 0, costilla: 0, codillo: 0 };
    let origen = null;
    if (y <= HIST_HASTA) {
      const r = consultaJueves.get(y, mes, posicion);
      if (r) { productos = { pollos: r.pollos, costilla: r.costilla, codillo: r.codillo }; origen = 'excel'; }
    } else {
      const d = semanaDePosicionJueves(y, mes, posicion);
      if (d) {
        const u = unidadesEntre(d, sumarDias(d, 6));
        productos = { pollos: u['Pollo'] || 0, costilla: u['Costilla'] || 0, codillo: u['Codillo'] || 0 };
        origen = 'app';
      }
    }
    const total = productos.pollos + productos.costilla + productos.codillo;
    anios.push({ anio: y, origen, conDatos: total > 0, ...productos });
  }
  return {
    semana: {
      desde: jueves, hasta: sumarDias(jueves, 6), anio: anioElegido, mes, posicion,
      etiqueta: `${ORDINALES[posicion - 1] || posicion + 'ª'} semana de ${MESES_LARGOS[mes - 1]} de ${anioElegido} (jueves a miércoles)`,
      futura: !anios.some((x) => x.anio === anioElegido && x.conDatos),
    },
    productos: PRODUCTOS_STOCK.map(([clave, nombre]) => ({
      clave, name: nombre,
      porAnio: Object.fromEntries(anios.map((x) => [x.anio, x[clave]])),
      total: anios.reduce((s2, x) => s2 + x[clave], 0),
    })),
    anios,
    confianza: {
      anios: anios.filter((x) => x.conDatos).length,
      nivel: anios.filter((x) => x.conDatos).length >= 8 ? 'alta' : anios.filter((x) => x.conDatos).length >= 4 ? 'media' : 'baja',
    },
  };
}

/**
 * Tabla dinámica: unidades por MES y AÑO de los tres productos del stock.
 * Devuelve { anios: [...], productos: [{clave, name, datos: {anio: [12 meses]}}] }.
 */
function comparativaMensual() {
  const anios = new Set();
  // Del histórico del Excel solo hasta HIST_HASTA: desde 2026 manda la app (si no, se
  // contarían dos veces los mismos meses).
  const hist = db.prepare(
    `SELECT anio, mes, SUM(pollos) pollos, SUM(costilla) costilla, SUM(codillo) codillo
       FROM historico_jornadas WHERE anio <= ? GROUP BY anio, mes`
  ).all(HIST_HASTA);
  const app = db.prepare(
    `SELECT CAST(substr(o.pickup_date,1,4) AS INTEGER) anio, CAST(substr(o.pickup_date,6,2) AS INTEGER) mes,
            p.name n, SUM(oi.qty) u
       FROM order_items oi
       JOIN orders o   ON o.id = oi.order_id
       JOIN products p ON p.id = oi.product_id
      WHERE p.category = 'asador' AND o.pickup_date >= '2026-01-01'
      GROUP BY anio, mes, n`
  ).all();
  const mapa = new Map();   // anio → mes → clave → unidades
  const poner = (anio, mes, clave, u) => {
    if (!anio || !mes) return;
    anios.add(anio);
    if (!mapa.has(anio)) mapa.set(anio, new Map());
    const m = mapa.get(anio);
    if (!m.has(mes)) m.set(mes, { pollos: 0, costilla: 0, codillo: 0 });
    m.get(mes)[clave] += Number(u) || 0;
  };
  for (const r of hist) {
    poner(r.anio, r.mes, 'pollos', r.pollos);
    poner(r.anio, r.mes, 'costilla', r.costilla);
    poner(r.anio, r.mes, 'codillo', r.codillo);
  }
  const nombreAClave = { Pollo: 'pollos', Costilla: 'costilla', Codillo: 'codillo' };
  for (const r of app) {
    const clave = nombreAClave[r.n];
    if (clave) poner(r.anio, r.mes, clave, r.u);
  }
  const listaAnios = [...anios].sort((x, y) => x - y);
  return {
    anios: listaAnios,
    productos: PRODUCTOS_STOCK.map(([clave, nombre]) => ({
      clave, name: nombre,
      datos: Object.fromEntries(listaAnios.map((y) => {
        const m = mapa.get(y);
        return [y, Array.from({ length: 12 }, (_, i) => (m && m.get(i + 1) ? m.get(i + 1)[clave] : 0))];
      })),
    })),
  };
}

// ---------- Previsión por semanas (la misma semana de otros años) ----------
// Una «semana» va de lunes a domingo (así entran los festivos de entre semana).
// Su posición en el mes es la del lunes: 1..5. Dos semanas son comparables si
// caen en la misma posición del mismo mes en años distintos.
const isoDia = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const aFecha = (fecha) => new Date(String(fecha).slice(0, 10) + 'T12:00:00');

/** Lunes de la semana que contiene esa fecha. */
function lunesDe(fecha) {
  const d = aFecha(fecha);
  d.setDate(d.getDate() - ((d.getDay() + 6) % 7));
  return isoDia(d);
}

/** Posición de la semana dentro de su mes, según el lunes (1..5). */
function posicionSemana(lunes) {
  return Math.ceil(aFecha(lunes).getDate() / 7);
}

/** Jueves de la semana que contiene esa fecha. Las semanas de COMPARACIÓN con el
 *  histórico van de jueves a miércoles (así el fin de semana cae dentro). */
function juevesDe(fecha) {
  const d = aFecha(fecha);
  d.setDate(d.getDate() - ((d.getDay() + 3) % 7));
  return isoDia(d);
}

/** Posición de la semana dentro de su mes, según su jueves (1..5). */
function posicionSemanaJueves(jueves) {
  return Math.ceil(aFecha(jueves).getDate() / 7);
}

/** El jueves de la semana en la posición `posicion` del mes `mes` de `anio`, o null. */
function semanaDePosicionJueves(anio, mes, posicion) {
  const ultimoDia = new Date(anio, mes, 0).getDate();
  for (let dia = 1; dia <= ultimoDia; dia++) {
    const d = new Date(anio, mes - 1, dia, 12);
    if (d.getDay() === 4 && Math.ceil(d.getDate() / 7) === posicion) return isoDia(d); // jueves del mes
  }
  return null;
}

/** El lunes de la semana en la posición `posicion` del mes `mes` de `anio`, o null. */
function semanaDePosicion(anio, mes, posicion) {
  const ultimoDia = new Date(anio, mes, 0).getDate();
  for (let dia = 1; dia <= ultimoDia; dia++) {
    const d = new Date(anio, mes - 1, dia, 12);
    if (d.getDay() === 1 && Math.ceil(d.getDate() / 7) === posicion) return isoDia(d); // lunes del mes
  }
  return null;
}

const ORDINALES = ['1ª', '2ª', '3ª', '4ª', '5ª'];
const MESES_LARGOS = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio',
  'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];

/**
 * Unidades (o euros) por producto del ASADOR entre dos fechas (inclusive).
 * La panadería no entra. Con metrica='euros' se suma cantidad × precio; con
 * 'unidades' (por defecto), las unidades.
 */
function unidadesEntre(desde, hasta, metrica = 'unidades') {
  const expr = metrica === 'euros' ? 'SUM(oi.qty * oi.unit_price)' : 'SUM(oi.qty)';
  const filas = db.prepare(
    `SELECT p.name n, ${expr} u
       FROM order_items oi
       JOIN orders o   ON o.id = oi.order_id
       JOIN products p ON p.id = oi.product_id
      WHERE o.pickup_date BETWEEN ? AND ? AND p.category = 'asador'
      GROUP BY p.name`
  ).all(desde, hasta);
  const valores = {};
  for (const f of filas) valores[f.n] = metrica === 'euros' ? Math.round(f.u * 100) / 100 : f.u;
  return valores;
}

/**
 * Previsión para la semana que contiene `fecha`: las unidades de cada producto en esa
 * misma semana (posición del mes) de cada año con datos, y la previsión por producto
 * (media de los años anteriores a la semana elegida).
 */
function previsionSemana(fecha, metrica = 'unidades') {
  const lunes = lunesDe(fecha || localDate());
  const posicion = posicionSemana(lunes);
  const anioElegido = Number(lunes.slice(0, 4));
  const mes = Number(lunes.slice(5, 7));
  const rango = db.prepare('SELECT MIN(substr(pickup_date, 1, 4)) a, MAX(substr(pickup_date, 1, 4)) b FROM orders WHERE pickup_date IS NOT NULL').get();
  const primero = Number(rango.a || anioElegido);
  const ultimo = Math.max(Number(rango.b || anioElegido), anioElegido);
  const anios = [];
  for (let y = primero; y <= ultimo; y++) {
    const desde = semanaDePosicion(y, mes, posicion);
    if (!desde) continue;
    const hasta = sumarDias(desde, 6);
    const pedidos = db.prepare('SELECT COUNT(*) c FROM orders WHERE pickup_date BETWEEN ? AND ?').get(desde, hasta).c;
    anios.push({
      anio: y,
      desde,
      hasta,
      pedidos,
      conDatos: pedidos > 0,
      productos: unidadesEntre(desde, hasta, metrica),
      festivos: db.prepare('SELECT date, name FROM holidays WHERE date BETWEEN ? AND ? ORDER BY date').all(desde, hasta),
    });
  }
  // Tabla por producto: unidades en cada año + previsión (media de los años anteriores).
  const nombres = new Set();
  const SOLO_STOCK = new Set(['Pollo', 'Costilla', 'Codillo']);
  for (const a of anios) for (const n of Object.keys(a.productos)) if (SOLO_STOCK.has(n)) nombres.add(n);
  const productos = [...nombres].map((name) => {
    const porAnio = {};
    let suma = 0, cuentan = 0;
    for (const a of anios) {
      const u = a.productos[name] || 0;
      porAnio[a.anio] = u;
      if (a.anio < anioElegido && a.conDatos) { suma += u; cuentan += 1; }
    }
    return {
      name,
      porAnio,
      previsto: cuentan ? Math.round((suma / cuentan) * 10) / 10 : null,
      anos: cuentan,
    };
  }).sort((x, y) => {
    const total = (p) => Object.values(p.porAnio).reduce((s, n) => s + (n || 0), 0);
    return total(y) - total(x) || x.name.localeCompare(y.name);
  });
  // Las 8 semanas ANTERIORES a la elegida, alineadas por posición en cada año: así se ve
  // la tendencia de las semanas previas del año en curso y de los años anteriores.
  const previas = anios.map((a) => {
    const lunesFin = semanaDePosicion(a.anio, mes, posicion) || a.desde;
    const lunesInicio = sumarDias(lunesFin, -7 * 7);
    const hasta = sumarDias(lunesFin, 6);
    // Unidades (o euros) por DÍA y producto de toda la ventana (los días con pedidos = jornadas)
    const exprDia = metrica === 'euros' ? 'SUM(oi.qty * oi.unit_price)' : 'SUM(oi.qty)';
    const filas = db.prepare(
      `SELECT o.pickup_date d, p.name n, ${exprDia} u
         FROM order_items oi
         JOIN orders o   ON o.id = oi.order_id
         JOIN products p ON p.id = oi.product_id
        WHERE o.pickup_date BETWEEN ? AND ? AND p.category = 'asador'
        GROUP BY d, n`
    ).all(lunesInicio, hasta);
    const porDia = new Map();
    for (const f of filas) {
      const m = porDia.get(f.d) || {};
      m[f.n] = metrica === 'euros' ? Math.round(f.u * 100) / 100 : f.u;
      porDia.set(f.d, m);
    }
    const semanas = [];
    for (let i = 0; i < 8; i++) {
      const desde = sumarDias(lunesInicio, 7 * i);
      const fin = sumarDias(desde, 6);
      const dias = [];
      for (let k = 0; k < 7; k++) {
        const fecha = sumarDias(desde, k);
        if (porDia.has(fecha)) dias.push({ fecha, unidades: porDia.get(fecha) });
      }
      const productos = {};
      for (const dia of dias) {
        for (const [n, u] of Object.entries(dia.unidades)) productos[n] = (productos[n] || 0) + u;
      }
      semanas.push({ desde, hasta: fin, productos, dias });
    }
    return { anio: a.anio, semanas };
  });

  const elegida = anios.find((a) => a.anio === anioElegido) || null;
  const semanasConDatos = anios.filter((a) => a.conDatos && a.anio < anioElegido).length;
  return {
    semana: {
      desde: lunes,
      hasta: sumarDias(lunes, 6),
      anio: anioElegido,
      mes,
      posicion,
      etiqueta: `${ORDINALES[posicion - 1] || posicion + 'ª'} semana de ${MESES_LARGOS[mes - 1]} de ${anioElegido}`,
      festivos: elegida ? elegida.festivos : [],
      futura: !(elegida && elegida.conDatos),
    },
    anios,
    productos,
    previas,
    confianza: { semanas: semanasConDatos, nivel: semanasConDatos >= 3 ? 'alta' : semanasConDatos >= 2 ? 'media' : 'baja' },
  };
}

// ---------- Visitas al formulario on-line ----------
/** Guarda una visita. El identificador de visitante cambia cada día (no sigue a nadie). */
function registrarVisita(idioma, ip, navegador) {
  const fecha = localDate();
  const idiomaLimpio = String(idioma || '').toLowerCase().startsWith('eu') ? 'eu' : 'es';
  const visitante = crypto.createHash('sha256')
    .update(`${fecha}|${ip || ''}|${navegador || ''}`).digest('hex').slice(0, 16);
  const hora = new Date().getHours();
  db.prepare('INSERT INTO web_visits (fecha, hora, idioma, visitante) VALUES (?, ?, ?, ?)')
    .run(fecha, hora, idiomaLimpio, visitante);
  // Se guardan 13 meses y se van borrando las más viejas (no hace falta más).
  db.prepare("DELETE FROM web_visits WHERE fecha < date('now', '-400 days')").run();
}

/**
 * Visitas al formulario, mes a mes (los últimos `meses`), con los pedidos web de cada
 * mes y la conversión (de cada 100 visitas, cuántas acaban en pedido).
 */
function visitasMensuales(meses = 12) {
  const filas = db.prepare(
    `SELECT substr(fecha, 1, 7) AS mes,
            COUNT(*) AS visitas,
            COUNT(DISTINCT visitante) AS unicos
       FROM web_visits
      WHERE fecha >= date('now', ?)
      GROUP BY mes ORDER BY mes`
  ).all(`-${Number(meses) * 31} days`);
  const pedidos = db.prepare(
    `SELECT substr(created_at, 1, 7) AS mes, COUNT(*) AS pedidos, COALESCE(SUM(total), 0) AS euros
       FROM orders WHERE channel = 'web' AND created_at IS NOT NULL
      GROUP BY mes ORDER BY mes`
  ).all();
  const porMes = new Map();
  for (const f of filas) porMes.set(f.mes, { mes: f.mes, visitas: f.visitas, unicos: f.unicos, pedidos: 0, euros: 0 });
  // La serie ARRANCA EN LA PRIMERA VISITA: el contador no existía antes, así que no se
  // enseñan meses vacíos anteriores (las visitas on-line empiezan en octubre de 2026).
  // Si algún día se piden más meses de los que hay, se rellena hasta ese mes como mucho.
  const primera = db.prepare('SELECT MIN(fecha) AS desde FROM web_visits').get();
  const hoy = new Date();
  const mesActualClave = `${hoy.getFullYear()}-${String(hoy.getMonth() + 1).padStart(2, '0')}`;
  const limite = new Date(hoy.getFullYear(), hoy.getMonth() - (Number(meses) - 1), 1);
  const limiteClave = `${limite.getFullYear()}-${String(limite.getMonth() + 1).padStart(2, '0')}`;
  let desde = (primera && primera.desde) ? primera.desde.slice(0, 7) : mesActualClave;
  if (desde < limiteClave) desde = limiteClave;
  let [anio, mes] = desde.split('-').map(Number);
  while (true) {
    const clave = `${anio}-${String(mes).padStart(2, '0')}`;
    if (!porMes.has(clave)) porMes.set(clave, { mes: clave, visitas: 0, unicos: 0, pedidos: 0, euros: 0 });
    if (clave >= mesActualClave) break;
    mes += 1;
    if (mes > 12) { mes = 1; anio += 1; }
  }
  for (const p of pedidos) {
    if (!porMes.has(p.mes)) continue;
    const m = porMes.get(p.mes);
    m.pedidos = p.pedidos;
    m.euros = Number(p.euros) || 0;
  }
  const lista = [...porMes.values()].sort((a, b) => a.mes.localeCompare(b.mes)).map((m) => ({
    ...m,
    euros: Math.round(m.euros * 100) / 100,
    conversion: m.visitas ? Math.round((1000 * m.pedidos) / m.visitas) / 10 : null,
  }));
  const mesActual = localDate().slice(0, 7);
  const actual = lista.find((m) => m.mes === mesActual) || { visitas: 0, unicos: 0, pedidos: 0, euros: 0, conversion: null };
  const porIdioma = db.prepare(
    `SELECT idioma, COUNT(*) AS visitas FROM web_visits
      WHERE substr(fecha, 1, 7) = ? GROUP BY idioma`
  ).all(mesActual);
  const porHora = db.prepare(
    `SELECT hora, COUNT(*) AS visitas FROM web_visits
      WHERE substr(fecha, 1, 7) = ? GROUP BY hora ORDER BY hora`
  ).all(mesActual);
  return { meses: lista, actual: { ...actual, mes: mesActual }, porIdioma, porHora, hoy: localDate() };
}

// ---------- Estadísticas ----------
// El rango se refiere a la fecha de entrega (pickup_date / jornada del pedido).
// from / to: 'YYYY-MM-DD' (por defecto, todo el mes en curso).
function getStats(from, to) {
  from = String(from || '').trim();
  to = String(to || '').trim();
  if (!/^\d{4}-\d{2}-\d{2}$/.test(from)) from = localDate().slice(0, 8) + '01';
  if (!/^\d{4}-\d{2}-\d{2}$/.test(to)) to = localDate();
  if (from > to) throw new Error('La fecha "desde" no puede ser posterior a "hasta".');

  const summaryRow = db.prepare(
    `SELECT COUNT(*) AS orders, COALESCE(SUM(o.total), 0) AS revenue
       FROM orders o JOIN day d ON d.id = o.day_id
      WHERE d.date BETWEEN ? AND ?`
  ).get(from, to);

  const byDay = db.prepare(
    `SELECT d.date, COUNT(*) AS orders, COALESCE(SUM(o.total), 0) AS revenue
       FROM orders o JOIN day d ON d.id = o.day_id
      WHERE d.date BETWEEN ? AND ?
      GROUP BY d.date ORDER BY d.date`
  ).all(from, to).map((r) => ({
    ...r,
    day_name: WEEKDAY_NAMES[new Date(r.date + 'T00:00:00').getDay()],
  }));

  const products = db.prepare(
    `SELECT p.name, SUM(oi.qty) AS units, SUM(oi.qty * oi.unit_price) AS revenue
       FROM order_items oi
       JOIN orders o ON o.id = oi.order_id
       JOIN day d ON d.id = o.day_id
       JOIN products p ON p.id = oi.product_id
      WHERE d.date BETWEEN ? AND ?
      GROUP BY p.id, p.name
      ORDER BY units DESC`
  ).all(from, to);

  // Moda: la combinación de productos que más se repite (agrupando por pedido).
  const itemRows = db.prepare(
    `SELECT o.id, oi.product_id, oi.qty, p.name
       FROM order_items oi
       JOIN orders o ON o.id = oi.order_id
       JOIN day d ON d.id = o.day_id
       JOIN products p ON p.id = oi.product_id
      WHERE d.date BETWEEN ? AND ?
      ORDER BY o.id, oi.product_id`
  ).all(from, to);
  const byOrder = new Map();
  for (const r of itemRows) {
    if (!byOrder.has(r.id)) byOrder.set(r.id, []);
    byOrder.get(r.id).push(r);
  }
  const freq = new Map(); // firma -> { count, label }
  for (const items of byOrder.values()) {
    const sorted = items.slice().sort((a, b) => a.product_id - b.product_id);
    const signature = sorted.map((i) => `${i.product_id}:${i.qty}`).join(',');
    const label = sorted.map((i) => `${i.qty} x ${i.name}`).join(' + ');
    if (!freq.has(signature)) freq.set(signature, { count: 0, label });
    freq.get(signature).count++;
  }
  let mode = null;
  let maxCount = 0;
  for (const v of freq.values()) {
    if (v.count > maxCount) {
      maxCount = v.count;
      mode = v;
    }
  }
  const totalOrders = summaryRow.orders || 0;
  const modeResult = mode
    ? { label: mode.label, count: mode.count, share: totalOrders ? Math.round((mode.count / totalOrders) * 100) : 0 }
    : null;

  const pickupTimes = db.prepare(
    `SELECT o.pickup_time, COUNT(*) AS count
       FROM orders o JOIN day d ON d.id = o.day_id
      WHERE d.date BETWEEN ? AND ? AND o.pickup_time IS NOT NULL
      GROUP BY o.pickup_time ORDER BY count DESC`
  ).all(from, to).map((r) => ({ label: PICKUP_LABELS[r.pickup_time] || r.pickup_time, count: r.count }));

  const weekend = db.prepare(
    `SELECT strftime('%w', d.date) AS dow, COUNT(*) AS orders, COALESCE(SUM(o.total), 0) AS revenue
       FROM orders o JOIN day d ON d.id = o.day_id
      WHERE d.date BETWEEN ? AND ?
      GROUP BY dow`
  ).all(from, to).map((r) => ({
    label: WEEKDAY_NAMES[Number(r.dow)],
    orders: r.orders,
    revenue: r.revenue,
  })).sort((a, b) => {
    const rank = (l) => (l === 'sábado' ? 0 : l === 'domingo' ? 1 : 2);
    return rank(a.label) - rank(b.label);
  });

  const customers = db.prepare(
    `SELECT TRIM(COALESCE(NULLIF(o.phone, ''), o.name)) AS who, COUNT(*) AS orders, COALESCE(SUM(o.total), 0) AS revenue
       FROM orders o JOIN day d ON d.id = o.day_id
      WHERE d.date BETWEEN ? AND ?
      GROUP BY who ORDER BY orders DESC LIMIT 10`
  ).all(from, to);

  const operators = db.prepare(
    `SELECT TRIM(COALESCE(NULLIF(o.operator_name, ''), '—')) AS operator_label, COUNT(*) AS orders, COALESCE(SUM(o.total), 0) AS revenue
       FROM orders o JOIN day d ON d.id = o.day_id
      WHERE d.date BETWEEN ? AND ?
      GROUP BY operator_label ORDER BY orders DESC`
  ).all(from, to).map((r) => ({ name: r.operator_label, orders: r.orders, revenue: r.revenue }));

  // Por dónde ha entrado cada pedido (web o mostrador).
  const canales = db.prepare(
    `SELECT COALESCE(NULLIF(o.channel, ''), 'mostrador') AS channel,
            COUNT(*) AS orders, COALESCE(SUM(o.total), 0) AS revenue
       FROM orders o JOIN day d ON d.id = o.day_id
      WHERE d.date BETWEEN ? AND ?
      GROUP BY channel ORDER BY orders DESC`
  ).all(from, to).map((r) => ({
    channel: r.channel,
    orders: r.orders,
    revenue: r.revenue,
    share: summaryRow.orders ? Math.round((r.orders / summaryRow.orders) * 100) : 0,
  }));

  return {
    from,
    to,
    summary: {
      orders: summaryRow.orders,
      revenue: summaryRow.revenue,
      avg_order: summaryRow.orders ? +(summaryRow.revenue / summaryRow.orders).toFixed(2) : 0,
    },
    canales,
    by_day: byDay,
    products,
    mode: modeResult,
    pickup_times: pickupTimes,
    weekend,
    customers,
    operators,
  };
}

// ---------- Administración: claves y operadoras ----------
function hashKey(key) {
  const salt = crypto.randomBytes(16).toString('hex');
  const hash = crypto.scryptSync(String(key), salt, 32).toString('hex');
  return `${salt}:${hash}`;
}

function verifyKeyHash(key, stored) {
  if (!stored) return false;
  const [salt, hash] = String(stored).split(':');
  if (!salt || !hash) return false;
  const calc = crypto.scryptSync(String(key), salt, 32).toString('hex');
  return crypto.timingSafeEqual(Buffer.from(calc, 'hex'), Buffer.from(hash, 'hex'));
}

/** Ajustes de los pedidos online (con sus valores por defecto).
 *  La antelación por defecto es 0: lo que decide si un pedido se puede hacer es el
 *  stock del día y el cupo de esa franja (y, claro, que la hora no haya pasado). */
const WEB_DEFAULTS = {
  web_activo: '0',
  web_horas_minimas: '0',
  web_hora_maxima: '14:15',
  web_operadora: 'WEB',
  web_whatsapp: '',
  web_aviso_stock: '2',   // a partir de cuántas unidades se avisa en la web («quedan N»)
  web_max_por_telefono: '4',
  web_url: '',
};

function getWebConfig() {
  const cfg = {};
  for (const [k, v] of Object.entries(WEB_DEFAULTS)) {
    const val = getSetting(k);
    cfg[k] = val === null || val === undefined ? v : val;
  }
  return {
    activo: cfg.web_activo === '1',
    horasMinimas: Math.max(0, Number(cfg.web_horas_minimas) || 0),
    horaMaxima: String(cfg.web_hora_maxima || '14:15').trim() || '14:15',
    operadora: String(cfg.web_operadora || 'WEB').trim() || 'WEB',
    whatsapp: String(cfg.web_whatsapp || '').trim(),
    // El único teléfono del comercio es el del WhatsApp (también para llamar).
    telefono: String(cfg.web_whatsapp || '').trim(),
    // Umbral del aviso «quedan N» en la web (0 = no avisar nunca).
    avisoStock: Math.max(0, Number(cfg.web_aviso_stock) || 0),
    maxPorTelefono: Math.max(0, Number(cfg.web_max_por_telefono) || 0),
    url: String(cfg.web_url || '').trim(),
  };
}

function setWebConfig({ activo, horasMinimas, horaMaxima, operadora, whatsapp, avisoStock, maxPorTelefono, url }) {
  if (activo !== undefined) setSetting('web_activo', activo ? '1' : '0');
  if (horasMinimas !== undefined) setSetting('web_horas_minimas', String(Math.max(0, Number(horasMinimas) || 0)));
  if (horaMaxima !== undefined && TRAMOS.includes(String(horaMaxima))) setSetting('web_hora_maxima', String(horaMaxima));
  if (operadora !== undefined) setSetting('web_operadora', String(operadora || '').trim());
  if (whatsapp !== undefined) setSetting('web_whatsapp', String(whatsapp || '').replace(/\D/g, ''));
  if (avisoStock !== undefined) setSetting('web_aviso_stock', String(Math.max(0, Number(avisoStock) || 0)));
  if (maxPorTelefono !== undefined) setSetting('web_max_por_telefono', String(Math.max(0, Number(maxPorTelefono) || 0)));
  if (url !== undefined) setSetting('web_url', String(url || '').trim());
  return getWebConfig();
}

/** Ajustes de los avisos al móvil (canales: ntfy y/o Telegram). */
const AVISOS_DEFAULTS = {
  aviso_telefono: '656779533',        // el móvil del dueño (referencia: a quién se avisa)
  aviso_ntfy: '',                     // tema de ntfy.sh (app «ntfy» en el móvil)
  aviso_telegram_token: '',           // token del bot de Telegram
  aviso_telegram_chat: '',            // chat del móvil que recibe los avisos
};

function getAvisosConfig() {
  const cfg = {};
  for (const [k, v] of Object.entries(AVISOS_DEFAULTS)) {
    const val = getSetting(k);
    cfg[k] = val === null || val === undefined ? v : val;
  }
  return {
    telefono: String(cfg.aviso_telefono || '').replace(/\D/g, ''),
    ntfy: String(cfg.aviso_ntfy || '').trim(),
    telegramToken: String(cfg.aviso_telegram_token || '').trim(),
    telegramChat: String(cfg.aviso_telegram_chat || '').trim(),
  };
}

/** Tema de ntfy nuevo (nombre difícil de adivinar: los temas de ntfy son públicos). */
function temaNtfyNuevo() {
  return 'malato-avisos-' + crypto.randomBytes(3).toString('hex');
}

/**
 * Tema de ntfy listo para usar: si todavía no hay ninguno, se inventa y se guarda
 * (así solo hay que instalar la app «ntfy» en el móvil y suscribirse a ese nombre).
 * Se llama al abrir Administración.
 */
function asegurarTemaNtfy() {
  const cfg = getAvisosConfig();
  if (cfg.ntfy) return cfg.ntfy;
  return setAvisosConfig({ ntfy: temaNtfyNuevo() }).ntfy;
}

function setAvisosConfig({ telefono, ntfy, telegramToken, telegramChat } = {}) {
  if (telefono !== undefined) setSetting('aviso_telefono', String(telefono || '').replace(/\D/g, ''));
  if (ntfy !== undefined) setSetting('aviso_ntfy', String(ntfy || '').trim());
  if (telegramToken !== undefined) setSetting('aviso_telegram_token', String(telegramToken || '').trim());
  if (telegramChat !== undefined) setSetting('aviso_telegram_chat', String(telegramChat || '').trim());
  return getAvisosConfig();
}

/** Pedidos hechos por un mismo teléfono para una fecha (control anti-abuso). */
function pedidosDelTelefono(phone, date) {
  const r = db.prepare(
    'SELECT COUNT(*) AS c FROM orders WHERE phone = ? AND pickup_date = ?'
  ).get(String(phone || ''), String(date || ''));
  return r ? Number(r.c) : 0;
}

function getSetting(key) {
  const r = db.prepare('SELECT value FROM settings WHERE key = ?').get(key);
  return r ? r.value : null;
}

function setSetting(key, value) {
  db.prepare(
    'INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value'
  ).run(key, value);
}

/**
 * Comprueba una clave contra las dos del panel.
 * Devuelve 'super' | 'admin' | null (null si no coincide con ninguna).
 */
function verifyKey(key) {
  if (verifyKeyHash(key, getSetting('super_key_hash'))) return 'super';
  if (verifyKeyHash(key, getSetting('admin_key_hash'))) return 'admin';
  return null;
}

/** Cambia la clave de acceso ('admin') o la de superusuario ('super'). */
function setKey(level, newKey) {
  const clean = String(newKey || '').trim();
  if (clean.length < 4) throw new Error('La clave debe tener al menos 4 caracteres.');
  setSetting(level === 'super' ? 'super_key_hash' : 'admin_key_hash', hashKey(clean));
}

function getOperators() {
  return db.prepare('SELECT id, name FROM operators ORDER BY id').all();
}

function addOperator(name) {
  const clean = String(name || '').trim();
  if (!clean) throw new Error('El nombre de la operadora es obligatorio.');
  try {
    const info = db.prepare('INSERT INTO operators (name) VALUES (?)').run(clean);
    return Number(info.lastInsertRowid);
  } catch (e) {
    if (String(e.message).includes('UNIQUE')) throw new Error('Ya existe una operadora con ese nombre.');
    throw e;
  }
}

function removeOperator(id) {
  const info = db.prepare('DELETE FROM operators WHERE id = ?').run(id);
  if (info.changes === 0) throw new Error('Operadora no encontrada.');
}

// ---------- Cocina (solo productos del Asador) ----------
/** Datos de la página Cocina para una fecha: stock y líneas de pedido asador. */
function getKitchen(date) {
  date = date || currentDayDate();
  const day = ensureDay(date);
  const stock = getStock(day.id); // incluye 'category'; el frontend filtra 'asador'
  const lines = db.prepare(
    `SELECT oi.id AS line_id, oi.qty, oi.delivered,
            o.id AS order_id, o.order_number, o.name AS client_name,
            o.pickup_date, o.pickup_time, o.operator_name, o.observation,
            o.state AS order_state,
            o.channel,
            o.paid_at,
            p.id AS product_id, p.name AS product_name
       FROM order_items oi
       JOIN orders o ON o.id = oi.order_id
       JOIN products p ON p.id = oi.product_id
      WHERE o.day_id = ? AND p.category = 'asador'
      ORDER BY o.pickup_date DESC, o.pickup_time ASC, o.id ASC`
  ).all(day.id);
  return { date, day_id: day.id, stock, lines };
}

/** Marca/desmarca como entregada una línea de pedido (producto de un pedido). */
function setOrderItemDelivered(lineId, delivered) {
  const id = Number(lineId);
  db.prepare('UPDATE order_items SET delivered = ? WHERE id = ?').run(delivered ? 1 : 0, id);
  if (!db.prepare('SELECT id FROM order_items WHERE id = ?').get(id)) {
    throw new Error('Línea de pedido no encontrada.');
  }
}

/** Marca/desmarca como entregado TODO un pedido (solo sus líneas del Asador). */
function setOrderDelivered(orderId, delivered) {
  const id = Number(orderId);
  const val = delivered ? 1 : 0;
  db.prepare(
    `UPDATE order_items SET delivered = ?
      WHERE order_id = ? AND product_id IN (SELECT id FROM products WHERE category = 'asador')`
  ).run(val, id);
  // Si el pedido no existe es un error real; si existe pero no había nada que
  // cambiar (ya estaba así), no pasa nada.
  if (!db.prepare('SELECT id FROM orders WHERE id = ?').get(id)) {
    throw new Error('Pedido no encontrado.');
  }
}

// ---------- Festivos y tipo de día ----------
function getHolidays() {
  return db.prepare('SELECT id, date, name FROM holidays ORDER BY date').all();
}

function isHoliday(date) {
  return !!db.prepare('SELECT id FROM holidays WHERE date = ?').get(String(date || ''));
}

/** 'sun' si es domingo o festivo; 'sat' en otro caso (sábado). */
function kindForDate(date) {
  const dow = new Date(String(date) + 'T00:00:00').getDay(); // 0 = domingo
  if (dow === 0) return 'sun';
  if (isHoliday(date)) return 'sun';
  return 'sat';
}

function addHoliday(date, name) {
  const clean = String(name || '').trim();
  if (!clean) throw new Error('El nombre del festivo es obligatorio.');
  const d = String(date || '');
  if (!/^\d{4}-\d{2}-\d{2}$/.test(d)) throw new Error('Fecha no válida.');
  try {
    const info = db.prepare('INSERT INTO holidays (date, name) VALUES (?, ?)').run(d, clean);
    return Number(info.lastInsertRowid);
  } catch (e) {
    if (String(e.message).includes('UNIQUE')) throw new Error('Ya existe un festivo en esa fecha.');
    throw e;
  }
}

function updateHoliday(id, date, name) {
  const clean = String(name || '').trim();
  if (!clean) throw new Error('El nombre del festivo es obligatorio.');
  const d = String(date || '');
  if (!/^\d{4}-\d{2}-\d{2}$/.test(d)) throw new Error('Fecha no válida.');
  const info = db.prepare('UPDATE holidays SET date = ?, name = ? WHERE id = ?').run(d, clean, Number(id));
  if (info.changes === 0) throw new Error('Festivo no encontrado.');
}

function removeHoliday(id) {
  const info = db.prepare('DELETE FROM holidays WHERE id = ?').run(Number(id));
  if (info.changes === 0) throw new Error('Festivo no encontrado.');
}

// ---------- Estado del pedido ----------
const ORDER_STATES = ['ENCARGADO', 'COBRADO', 'ENTREGADO'];

function getOrderState(orderId) {
  const o = db.prepare('SELECT state FROM orders WHERE id = ?').get(Number(orderId));
  return o ? o.state : null;
}

function setOrderState(orderId, to) {
  if (!ORDER_STATES.includes(to)) throw new Error('Estado no válido.');
  const id = Number(orderId);
  const o = db.prepare('SELECT state, paid_at FROM orders WHERE id = ?').get(id);
  if (!o) throw new Error('Pedido no encontrado.');

  if (to === 'ENCARGADO') {
    // Vuelve a la cola de pendientes: se olvida el cobro. Si se vuelve a cobrar,
    // cuenta como un cobro nuevo (y se ordenará por ese momento).
    db.prepare('UPDATE orders SET state = ?, paid_at = NULL WHERE id = ?').run(to, id);
  } else if (to === 'COBRADO') {
    // Se anota CUÁNDO se cobró, pero solo la primera vez: si ya constaba (estaba
    // cobrado o entregado), se conserva el momento original.
    const yaConstaba = !!o.paid_at && (o.state === 'COBRADO' || o.state === 'ENTREGADO');
    if (yaConstaba) {
      db.prepare('UPDATE orders SET state = ? WHERE id = ?').run(to, id);
    } else {
      db.prepare("UPDATE orders SET state = ?, paid_at = datetime('now','localtime') WHERE id = ?").run(to, id);
    }
  } else {
    // ENTREGADO: si no constaba el cobro, se anota ahora (no se queda sin hora).
    db.prepare(
      "UPDATE orders SET state = ?, paid_at = COALESCE(paid_at, datetime('now','localtime')) WHERE id = ?"
    ).run(to, id);
  }
  return to;
}

/**
 * Edita un pedido que NO está entregado (estado ENCARGADO o COBRADO):
 * productos/cantidades, hora de recogida (mismo día) y observaciones.
 * Devuelve el stock asador antiguo al día, valida y descuenta el nuevo, y
 * recalcula el total. Si el pedido estaba COBRADO y cambia el total, vuelve a
 * ENCARGADO (hay que volver a cobrar). El nº de pedido no cambia.
 */
function updateOrder(orderId, { pickup_time, observation, items } = {}) {
  const id = Number(orderId);
  return tx(() => {
    const o = db.prepare(
      `SELECT o.id, o.order_number, o.day_id, o.state, o.pickup_date, d.date AS dia
         FROM orders o JOIN day d ON d.id = o.day_id
        WHERE o.id = ?`
    ).get(id);
    if (!o) throw new Error('Pedido no encontrado.');
    // 'PENDING' era el estado por defecto en bases antiguas: se trata igual que ENCARGADO.
    if (o.state === 'PENDING') o.state = 'ENCARGADO';
    if (o.state !== 'ENCARGADO' && o.state !== 'COBRADO') {
      throw new Error('Este pedido ya está entregado: no se puede editar.');
    }

    // Hora de recogida (opcional; si no llega se mantiene la actual).
    let pt = db.prepare('SELECT pickup_time FROM orders WHERE id = ?').get(id).pickup_time;
    if (pickup_time !== undefined && pickup_time !== null && String(pickup_time).trim() !== '') {
      const TIME_MAP = { '1pm': '13:00', '2pm': '14:00', '3pm': '15:00' };
      const t = TIME_MAP[pickup_time] || String(pickup_time).trim();
      const mh = /^(\d{2}):(\d{2})$/.exec(t);
      if (!mh) throw new Error('Hora de recogida no válida.');
      const hh = Number(mh[1]);
      if (hh < 11 || hh > 14 || !['00', '15', '30', '45'].includes(mh[2])) {
        throw new Error('Hora de recogida fuera de rango (11:00–14:45).');
      }
      pt = t;
    }

    if (!Array.isArray(items) || items.length === 0) throw new Error('El pedido no tiene productos.');

    const wasPaid = o.state === 'COBRADO';
    const oldTotal = db.prepare('SELECT total FROM orders WHERE id = ?').get(id).total;

    // Líneas antiguas del pedido (para devolver stock y conservar precios).
    const oldLines = db.prepare(
      `SELECT oi.product_id, oi.qty, oi.unit_price, p.category
         FROM order_items oi JOIN products p ON p.id = oi.product_id
        WHERE oi.order_id = ?`
    ).all(id);
    const oldQty = {};   // product_id -> qty actual en el pedido
    const oldPrice = {}; // product_id -> unit_price original
    for (const l of oldLines) {
      oldQty[l.product_id] = (oldQty[l.product_id] || 0) + l.qty;
      if (!(l.product_id in oldPrice)) oldPrice[l.product_id] = l.unit_price;
    }

    // Devolver al día el stock (Asador) de las líneas antiguas.
    const addStock = db.prepare(
      'UPDATE day_stock SET remaining_qty = remaining_qty + ? WHERE day_id = ? AND product_id = ?'
    );
    for (const l of oldLines) {
      if (l.category !== 'panaderia') addStock.run(l.qty, o.day_id, l.product_id);
    }

    // Validar y montar las nuevas líneas, descontando el stock del Asador.
    const insItem = db.prepare(
      'INSERT INTO order_items (order_id, product_id, qty, unit_price, delivered) VALUES (?, ?, ?, ?, 0)'
    );
    // D-429: los panes nuevos que se añadan al editar se cobran a la tarifa de la
    // fecha de recogida del pedido. Las líneas que ya estaban conservan su precio
    // original (no se tocan los pedidos ya creados).
    const fechaTarifa = o.pickup_date || o.dia || localDate();
    const newLines = [];
    let total = 0;
    for (const it of items) {
      const qty = Number(it.qty);
      if (!Number.isInteger(qty) || qty < 0) throw new Error('Cantidad no válida para un producto.');
      if (qty === 0) continue;
      const prod = productById(it.product_id);
      if (!prod) throw new Error('Producto no encontrado.');
      if (prod.category === 'asador') {
        const row = db.prepare(
          'SELECT remaining_qty FROM day_stock WHERE day_id = ? AND product_id = ?'
        ).get(o.day_id, prod.id);
        if (!row) throw new Error(`Producto sin stock configurado para el día de recogida.`);
        if (row.remaining_qty < qty) {
          throw new Error(`Stock insuficiente para "${prod.name}" (disponible: ${row.remaining_qty}).`);
        }
        db.prepare('UPDATE day_stock SET remaining_qty = remaining_qty - ? WHERE day_id = ? AND product_id = ?')
          .run(qty, o.day_id, prod.id);
      }
      // Conserva el precio original si el producto ya estaba en el pedido;
      // si es nuevo, usa la tarifa del pan para la fecha de recogida (D-429)
      // o, para lo que no es pan con tarifa, el precio actual del catálogo.
      const unit = prod.id in oldPrice ? oldPrice[prod.id] : precioVentaProducto(prod, fechaTarifa);
      const subtotal = unit * qty;
      total += subtotal;
      newLines.push({ product_id: prod.id, name: prod.name, qty, unit_price: unit, subtotal });
    }
    if (newLines.length === 0) throw new Error('El pedido debe tener al menos un producto.');
    total = +total.toFixed(2);

    // Sustituir las líneas y actualizar pedido (nº de pedido intacto).
    db.prepare('DELETE FROM order_items WHERE order_id = ?').run(id);
    for (const li of newLines) insItem.run(id, li.product_id, li.qty, li.unit_price);
    const obs = String(observation ?? '').trim();
    // Si estaba Pagado y cambia el total -> vuelve a Pedido (hay que recobrar).
    const finalState = wasPaid && oldTotal !== total ? 'ENCARGADO' : o.state;
    if (finalState === 'ENCARGADO') {
      // Al volver a la cola de pendientes se olvida el momento del cobro.
      db.prepare('UPDATE orders SET pickup_time = ?, observation = ?, total = ?, state = ?, paid_at = NULL WHERE id = ?')
        .run(pt, obs, total, finalState, id);
    } else {
      db.prepare('UPDATE orders SET pickup_time = ?, observation = ?, total = ?, state = ? WHERE id = ?')
        .run(pt, obs, total, finalState, id);
    }

    return getOrderById(id);
  });
}

module.exports = {
  db,
  getProducts,
  productosConTarifas,
  catalogoConTarifas,
  productoConTarifas,
  precioVentaProducto,
  productById,
  updateProductPrices,
  syncPanes,
  addProduct,
  updateProduct,
  removeProduct,
  localDate,
  initDb,
  startDay,
  getStock,
  getCurrentDay,
  adjustDayStock,
  stockAudit,
  createOrder,
  getOrderById,
  getOrdersByDate,
  getSummary,
  getKitchen,
  setOrderItemDelivered,
  setOrderDelivered,
  getOrderState,
  setOrderState,
  updateOrder,
  setMax15,
  removeOrder,
  getOperators,
  addOperator,
  removeOperator,
  verifyKey,
  setKey,
  getDefaultStock,
  setDefaultStock,
  getHolidays,
  addHoliday,
  updateHoliday,
  removeHoliday,
  kindForDate,
  getStats,
  getComparativa,
  listarCopias,
  crearCopia,
  restaurarCopia,
  TRAMOS,
  cupoOcupado,
  huecosDelDia,
  minutosHasta,
  getWebConfig,
  setWebConfig,
  setMinStock,
  exportarCSV,
  exportarPedidosCSV,
  registrarVisita,
  visitasMensuales,
  panaderiaDelDia,
  importarHistorico,
  historicoJornadas,
  historicoResumen,
  comparativaHistorica,
  juevesDe,
  posicionSemanaJueves,
  semanaDePosicionJueves,
  comparativaMensual,
  propuestaCompra,
  previsionSemana,
  lunesDe,
  posicionSemana,
  semanaDePosicion,
  importarCSV,
  getAvisosConfig,
  setAvisosConfig,
  temaNtfyNuevo,
  asegurarTemaNtfy,
  pedidosDelTelefono,
  DATA_DIR,
};
