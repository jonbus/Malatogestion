'use strict';

// ---------- Estado ----------
let products = [];
let operators = [];
let webConfig = { activo: false, horasMinimas: 2, horaMaxima: '14:15', operadora: 'WEB', whatsapp: '', avisoStock: 2, maxPorTelefono: 4, url: '' };
let day = { open: false, date: '', stock: [], orders: [] };        // día activo (Administración)
let orderDay = { open: false, date: '', stock: [], orders: [] };   // día cuyo stock muestra "Nuevo pedido"
let pickupProducts = [];                                            // catálogo con el precio de la fecha de recogida (D-429)
let pickupProductsDate = '';                                        // fecha con la que se cargó pickupProducts
let adminViewDate = '';                                            // día seleccionado para ver en Administración
let defaultStock = {};                                             // stock por defecto {product_id: qty}
let defaultStockTab = 'sat';                                       // escenario activo: sat | sun
let holidays = [];                                                 // festivos [{ id, date, name }]
let catAdminTab = 'asador';                                        // pestaña activa del catálogo (admin)
let panLines = [];                                                 // reservas de panadería del pedido actual
let panGrupo = 'zuaza';                                            // pestaña de panadería activa
let panDraft = {};                                                 // cantidades pendientes de añadir a la reserva
let resultTimer = null;

const GRUPOS_PAN = ['zuaza', 'tahona', 'panmalato'];
const NOMBRE_GRUPO_PAN = { zuaza: 'Zuaza', tahona: 'Tahona', panmalato: 'PanMalato' };
const ORDEN_PAN = {
  zuaza: ['Casero Zuaza', 'Pasas/Nueces Zuaza', 'Integral Zuaza', 'Txoripan Zuaza',
          'Molde Zuaza', 'Barra Casera Zuaza', 'Cereales Zuaza', 'Maíz Zuaza'],
  tahona: ['Txapata Tahona', 'Txapatita Tahona', 'Barra', 'Cuarto Tahona', 'Txoripan Tahona'],
  panmalato: ['Mediterránea', 'Premiere', 'Baguette', 'Txapata Leña',
           'Trainera Cereales', 'Trainera Maíz', 'Hogaza Trigo Sartaceno']
};

// Sesión de Administración (token + nivel), persistida en el navegador.
let admin = {
  token: localStorage.getItem('malato_admin_token') || null,
  level: localStorage.getItem('malato_admin_level') || null,
};

// Tras confirmar, el ticket de pantalla queda en blanco pasado este tiempo
// (la app queda lista para un nuevo pedido). Ajusta aquí si lo prefieres.
const TICKET_CLEAR_MS = 6000;

// ---------- Utilidades ----------
const $ = (sel) => document.querySelector(sel);

async function api(path, opts) {
  opts = opts || {};
  const headers = Object.assign({}, opts.headers || {});
  if (admin.token) headers['Authorization'] = 'Bearer ' + admin.token;
  const res = await fetch(path, Object.assign({}, opts, { headers }));
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    // Sesión de administración caducada o inválida.
    if (res.status === 401 && admin.token) {
      clearAdminSession();
      showAdminLogin();
      throw new Error(data.error || 'Sesión caducada. Vuelve a identificarte.');
    }
    throw new Error(data.error || 'Error de la API');
  }
  return data;
}

function fmtEuro(n) {
  return Number(n).toFixed(2).replace('.', ',') + ' €';
}

/** Precio base del catálogo (el que se edita en Administración). La API manda
 *  `price_base` = products.price y `price` = el precio de venta para la fecha. */
function precioBase(p) {
  if (!p) return 0;
  return Number(p.price_base !== undefined && p.price_base !== null ? p.price_base : p.price);
}

/**
 * Catálogo que usa el formulario de "Nuevo pedido": el de la FECHA DE RECOGIDA
 * elegida (D-429), no el de hoy. Mientras carga se usa el general como respaldo.
 */
function catalogoPedido() {
  return pickupProducts.length ? pickupProducts : products;
}

function productoPedido(id) {
  return catalogoPedido().find((x) => x.id === Number(id));
}

// Hora de recogida en formato hh:mm (igual que en el ticket).
const PICKUP_LABELS = { '1pm': '13:00', '2pm': '14:00', '3pm': '15:00' };

// 'YYYY-MM-DD' -> 'dd/mm/aaaa' (vacío si no hay fecha).
function fmtDate(iso) {
  if (!iso) return '';
  const [y, m, d] = String(iso).split('-');
  return `${Number(d)}/${Number(m)}/${y}`;
}

// Fecha y hora LOCALES de un instante en formato ISO (el que devuelve el servidor en
// UTC): '22/9/2026 03:30'. Sin esto, una copia de las 03:30 saldría como las 01:30.
function fmtFechaHora(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  if (isNaN(d.getTime())) return '';
  const p2 = (n) => String(n).padStart(2, '0');
  return `${d.getDate()}/${d.getMonth() + 1}/${d.getFullYear()} ${p2(d.getHours())}:${p2(d.getMinutes())}`;
}

// Fecha + hora de recogida legibles: '27/8/2026 14:00'.
function fmtPickup(iso, time) {
  return `${fmtDate(iso)} ${PICKUP_LABELS[time] || time}`;
}

// Nombre del día de la semana para una fecha 'YYYY-MM-DD' (p. ej. 'sábado').
function fmtDayName(iso) {
  if (!iso) return '';
  return new Date(iso + 'T00:00:00').toLocaleDateString('es-ES', { weekday: 'long' });
}

// ¿La fecha cae en sábado o domingo?
/** Festivo/evento de una fecha (o null). Vale también sábado y domingo: se usan
 *  para etiquetar días señalados (fiestas del pueblo, eventos…). */
function holidayOf(iso) {
  return holidays.find((h) => h.date === iso) || null;
}

/** Texto de un festivo en el listado: '2026-10-03 (sábado) · Fiestas del pueblo'. */
function etiquetaFestivo(h) {
  if (!h) return '';
  return `${h.date} (${fmtDayName(h.date)}) · ${h.name}`;
}

function isWeekend(iso) {
  if (!iso) return false;
  const dow = new Date(iso + 'T00:00:00').getDay(); // 0 = domingo, 6 = sábado
  return dow === 0 || dow === 6;
}

function escapeHtml(s) {
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function toast(msg, isError) {
  const el = $('#toast');
  el.textContent = msg;
  el.className = 'toast show' + (isError ? ' error' : '');
  clearTimeout(toast._t);
  toast._t = setTimeout(() => (el.className = 'toast'), 2800);
}

// ---------- Carga inicial ----------
async function loadAll() {
  try {
    products = (await api('/api/products')).products;
    operators = (await api('/api/operators')).operators;
    // Ajustes de pedidos online (para el formulario público y la operadora WEB).
    try { webConfig = (await api('/api/admin/web')).web; } catch (e) { /* sin sesión de admin */ }
    holidays = (await api('/api/holidays')).holidays;
    renderProductsAdmin();
    renderOperatorSelect();
    await refreshDay();
    ['admin-view-date', 'kitchen-date', 'cobro-date', 'orders-date'].forEach(attachCalendar);
    // El formulario arranca con la primera fecha válida (sábado/domingo/festivo).
    initCalendar();
    await loadOrderDay(pickupViewDate);
    if (admin.token) await loadDefaultStock();
  } catch (e) {
    toast(e.message, true);
    showErr('loadAll: ' + e.message);
  }
}

/** Carga el stock por defecto de un escenario ('sat' | 'sun'). */
async function loadDefaultStock(kind) {
  kind = kind || defaultStockTab;
  try {
    const data = await api('/api/admin/default-stock?kind=' + kind);
    defaultStock = {};
    (data.stock || []).forEach((s) => (defaultStock[s.product_id] = s.qty));
    renderDefaultStock();
  } catch (e) {
    // Sin sesión de administración no se carga; no es un error para el usuario.
  }
}

async function refreshDay() {
  day = await api('/api/day/current');
  // El panel de Administración solo se pinta si hay sesión; las operadoras
  // no tienen acceso y no deben recibir el aviso de permisos.
  if (admin.token) renderAdmin();
}

// Refresca TODAS las vistas que dependen del catálogo o del stock del día.
// Se llama tras cualquier cambio hecho desde Administración (precios, stock,
// añadir/editar/quitar productos, máximos por tanda…) para que los valores se
// actualicen al momento, sin tener que recargar la página.
//
// `catalogo` indica si ha cambiado la lista de productos: entonces también se
// repinta el stock por defecto (que lista el catálogo). Al guardar solo precios
// se deja como está, para no borrar cantidades a medio escribir.
async function refrescarTrasCambio(catalogo = true) {
  renderProductsAdmin();                 // catálogo y precios (Administración)
  if (catalogo) renderDefaultStock();    // stock por defecto y máximos por tanda
  renderPedido();                        // formulario de Nuevo pedido
  await refreshDay();      // jornada (stock del día) y panel de Administración
  if ($('#view-pedido').classList.contains('active')) {
    await loadOrderDay($('#f-pickup-date').value || day.date);
  }
  if ($('#view-kitchen').classList.contains('active')) await renderKitchen();
  if ($('#view-cobro').classList.contains('active')) await renderCobro();
}

// ---------- Calendario de recogida (días no hábiles tachados) ----------
let pickupViewDate = '';
let pickupMonth = null;
const MESES = ['Enero','Febrero','Marzo','Abril','Mayo','Junio','Julio','Agosto','Septiembre','Octubre','Noviembre','Diciembre'];

function toISOLocal(d) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}
function validPickup(iso) {
  const d = new Date(iso + 'T00:00:00');
  const dow = d.getDay();
  return dow === 0 || dow === 6 || holidays.some((h) => h.date === iso);
}
// ¿La fecha es anterior al día de hoy? (comparación de cadenas YYYY-MM-DD).
function isPastDate(iso) {
  return String(iso) < todayISO();
}
function nextValidDate(fromISO) {
  const d = new Date(fromISO + 'T00:00:00');
  for (let i = 0; i < 200; i++) {
    const x = new Date(d.getFullYear(), d.getMonth(), d.getDate() + i);
    const iso = toISOLocal(x);
    if (validPickup(iso)) return iso;
  }
  return fromISO;
}
function updatePickupBtn() {
  const b = $('#pickup-date-btn');
  if (b) b.textContent = pickupViewDate ? `${fmtDayName(pickupViewDate)} ${fmtDate(pickupViewDate)}` : 'Elegir fecha';
}
function renderCalendar() {
  const grid = $('#date-grid');
  if (!grid) return;
  const m = pickupMonth || new Date();
  $('#date-month').textContent = `${MESES[m.getMonth()]} ${m.getFullYear()}`;
  const first = new Date(m.getFullYear(), m.getMonth(), 1);
  const startOffset = (first.getDay() + 6) % 7; // lunes = 0
  const daysInMonth = new Date(m.getFullYear(), m.getMonth() + 1, 0).getDate();
  let html = '';
  for (let i = 0; i < startOffset; i++) html += '<span></span>';
  for (let d = 1; d <= daysInMonth; d++) {
    const iso = toISOLocal(new Date(m.getFullYear(), m.getMonth(), d));
    const esPasado = isPastDate(iso);
    // Desde Administración también se pueden elegir días pasados (se registrarán
    // como pedidos ya entregados).
    const valid = validPickup(iso) && (!esPasado || !!admin.token);
    const sel = iso === pickupViewDate ? ' sel' : '';
    const extra = valid && esPasado ? ' pasado' : '';
    // Los festivos y eventos (fiestas del pueblo…) se marcan con un punto y su
    // nombre al pasar por encima.
    const fest = holidayOf(iso);
    const claseFest = fest ? ' festivo' : '';
    const tituloFest = fest ? ` title="${escapeHtml(fest.name)}"` : '';
    html += `<button type="button" class="day${valid ? sel : ' invalid'}${extra}${claseFest}" data-iso="${iso}"${tituloFest} ${valid ? '' : 'disabled'}>${d}</button>`;
  }
  grid.innerHTML = html;
  grid.querySelectorAll('button.day:not(.invalid)').forEach((b) => {
    b.addEventListener('click', () => {
      pickupViewDate = b.dataset.iso;
      $('#f-pickup-date').value = pickupViewDate;
      updatePickupBtn();
      $('#date-popup').classList.add('hidden');
      loadOrderDay(pickupViewDate);
    });
  });
}
function initCalendar() {
  pickupViewDate = nextValidDate(todayISO());
  $('#f-pickup-date').value = pickupViewDate;
  pickupMonth = new Date();
  updatePickupBtn();
  renderCalendar();
}

function refreshCalBtn(inputId) {
  const input = document.getElementById(inputId);
  const btn = input && input._calBtn;
  if (btn && input.value) btn.textContent = `${fmtDayName(input.value)} ${fmtDate(input.value)}`;
}

// Calendario genérico (días no hábiles tachados) para cualquier input de fecha.
function attachCalendar(inputId) {
  const input = document.getElementById(inputId);
  if (!input || input.dataset.cal) return;
  input.dataset.cal = '1';
  const wrap = document.createElement('span');
  wrap.className = 'date-picker';
  input.parentNode.insertBefore(wrap, input);
  wrap.appendChild(input);
  input.type = 'hidden';

  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'date-btn';
  wrap.appendChild(btn);

  const popup = document.createElement('div');
  popup.className = 'date-popup hidden';
  popup.innerHTML = `
    <div class="date-head"><button type="button" class="date-nav dp-prev">‹</button><span class="date-month"></span><button type="button" class="date-nav dp-next">›</button></div>
    <div class="date-weekdays"><span>L</span><span>M</span><span>X</span><span>J</span><span>V</span><span>S</span><span>D</span></div>
    <div class="date-grid"></div>`;
  wrap.appendChild(popup);

  const monthEl = popup.querySelector('.date-month');
  const grid = popup.querySelector('.date-grid');
  const state = { month: new Date(), value: input.value || todayISO() };
  input.value = state.value;
  input._calBtn = btn;

  function fmtBtn() { btn.textContent = state.value ? `${fmtDayName(state.value)} ${fmtDate(state.value)}` : 'Elegir fecha'; }

  function render() {
    state.value = input.value || state.value;
    monthEl.textContent = `${MESES[state.month.getMonth()]} ${state.month.getFullYear()}`;
    const first = new Date(state.month.getFullYear(), state.month.getMonth(), 1);
    const startOffset = (first.getDay() + 6) % 7;
    const dim = new Date(state.month.getFullYear(), state.month.getMonth() + 1, 0).getDate();
    let html = '';
    for (let i = 0; i < startOffset; i++) html += '<span></span>';
    for (let d = 1; d <= dim; d++) {
      const iso = toISOLocal(new Date(state.month.getFullYear(), state.month.getMonth(), d));
      const valid = validPickup(iso);
      const sel = iso === state.value ? ' sel' : '';
      html += `<button type="button" class="day${valid ? sel : ' invalid'}" data-iso="${iso}" ${valid ? '' : 'disabled'}>${d}</button>`;
    }
    grid.innerHTML = html;
    grid.querySelectorAll('button.day:not(.invalid)').forEach((b) => b.addEventListener('click', () => {
      state.value = b.dataset.iso;
      input.value = state.value;
      fmtBtn();
      popup.classList.add('hidden');
      input.dispatchEvent(new Event('change', { bubbles: true }));
    }));
  }

  btn.addEventListener('click', () => { popup.classList.toggle('hidden'); render(); fitDatePopup(popup); });
  popup.querySelector('.dp-prev').addEventListener('click', () => { state.month = new Date(state.month.getFullYear(), state.month.getMonth() - 1, 1); render(); });
  popup.querySelector('.dp-next').addEventListener('click', () => { state.month = new Date(state.month.getFullYear(), state.month.getMonth() + 1, 1); render(); });
  fmtBtn();
}

/**
 * Evita que el calendario desplegable se salga por la derecha de la pantalla:
 * si no cabe hacia la derecha, se alinea pegado al borde derecho del campo.
 */
function fitDatePopup(popup) {
  if (!popup || popup.classList.contains('hidden')) return;
  popup.style.left = '';
  popup.style.right = '';
  const r = popup.getBoundingClientRect();
  const vw = document.documentElement.clientWidth || window.innerWidth || 0;
  if (vw && r.right > vw - 8) {
    popup.style.left = 'auto';
    popup.style.right = '0';
  }
}

/** Carga el estado (stock) de una fecha concreta para el formulario de pedido. */
// Franjas de las tablas de tramos ("Recogidas por tramo" y "Pendiente de entrega
// por tramo" de Cocina): de 12:00 a 14:30, cada 15 minutos.
const SLOTS_HHMM = (() => {
  const a = [];
  for (let h = 12; h <= 14; h++) {
    for (const m of ['00', '15', '30', '45']) {
      if (h === 14 && m === '45') continue; // el último tramo es 14:30
      a.push(`${String(h).padStart(2, '0')}:${m}`);
    }
  }
  return a;
})();

/**
 * Nombre del producto para las cabeceras de las tablas de tramos: una palabra por
 * línea. Así la columna ocupa solo lo que mida la palabra más ancha («Patatas
 * Fritas» se ve en dos líneas) y la tabla entra mucho mejor en el móvil.
 */
function nombreEnLineas(nombre) {
  return String(nombre == null ? '' : nombre)
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .map((palabra) => escapeHtml(palabra))
    .join('<br>');
}

// Tabla de "Recogidas por tramo": filas = franjas horarias, columnas = TODOS los
// productos del Asador. En cada celda, las unidades que quedan libres en esa
// franja; si el producto no tiene máximo configurado se muestra lo ya pedido.
// Es una función pura (sin DOM) para poder probarla.
function tablaCapacidad(asador, occ) {
  let html = '<table class="cap-table"><thead><tr><th>Franja</th>';
  asador.forEach((p) => { html += `<th class="cap-th-prod">${nombreEnLineas(p.name)}</th>`; });
  html += '</tr></thead><tbody>';
  SLOTS_HHMM.forEach((t) => {
    html += `<tr><td class="mono">${t}</td>`;
    asador.forEach((p) => {
      const max = p.max_per_15min || 0;
      const used = (occ[t] && occ[t][p.id]) || 0;
      if (max === 0) {
        // Sin máximo por tramo: no hay límite, así que se enseña lo pedido.
        html += `<td><div class="cap-cell cap-sinmax" title="Sin máximo por tramo · ${used} en esta franja"><span>${used}</span></div></td>`;
        return;
      }
      const free = Math.max(0, max - used);
      const pct = Math.min(100, (used / max) * 100);
      const cls = pct >= 100 ? 'cap-red' : pct >= 60 ? 'cap-amber' : 'cap-green';
      html += `<td><div class="cap-cell" title="${used} de ${max}"><div class="cap-fill ${cls}" style="width:${pct}%"></div><span>${free}</span></div></td>`;
    });
    html += '</tr>';
  });
  html += '</tbody></table>';
  return html;
}

// Gráfico de productos libres por tramo horario (15 min).
async function loadCapacity(date) {
  const box = $('#capacity-box');
  const chart = $('#capacity-chart');
  if (!box || !chart) return;
  // TODOS los productos del Asador (antes solo los que tenían máximo por tramo).
  const asador = products.filter((p) => p.category === 'asador');
  if (asador.length === 0) { box.classList.add('hidden'); return; }

  let data;
  try { data = await api('/api/orders?date=' + date); }
  catch (e) { box.classList.add('hidden'); return; }

  const occ = {};
  SLOTS_HHMM.forEach((t) => (occ[t] = {}));
  (data.orders || []).forEach((o) => {
    const t = PICKUP_LABELS[o.pickup_time] || o.pickup_time;
    if (!occ[t]) occ[t] = {};
    (o.items || []).forEach((i) => { occ[t][i.product_id] = (occ[t][i.product_id] || 0) + i.qty; });
  });

  chart.innerHTML = tablaCapacidad(asador, occ);
  box.classList.remove('hidden');
}

let orderDaySeq = 0;   // evita que la respuesta de una fecha antigua pise a la nueva
async function loadOrderDay(date) {
  const seq = ++orderDaySeq;
  // El stock/recogidas y el catálogo se piden juntos, para la MISMA fecha: el
  // precio de los panes es el de la fecha de recogida (D-429).
  const [dia, catalogo] = await Promise.all([
    api('/api/day/current?date=' + encodeURIComponent(date)),
    api('/api/products?date=' + encodeURIComponent(date)),
  ]);
  if (seq !== orderDaySeq) return;   // mientras tanto se ha elegido otra fecha
  orderDay = dia;
  pickupProducts = catalogo.products || [];
  pickupProductsDate = catalogo.date || orderDay.date;
  // Si ya había panes elegidos (borrador o reserva), pasan a la tarifa de la
  // nueva fecha: lo que se ve coincide con lo que el servidor va a cobrar.
  panLines.forEach((l) => {
    const p = pickupProducts.find((x) => x.id === l.product_id);
    if (p) { l.unit_price = p.price; l.name = p.name; }
  });
  const d = $('#f-pickup-date');
  if (d) d.value = orderDay.date;
  pickupViewDate = orderDay.date;
  updatePickupBtn();
  renderPedido();
  loadCapacity(orderDay.date);
}

// ---------- Vistas / pestañas ----------
function setupTabs() {
  document.querySelectorAll('.tab').forEach((tab) => {
    tab.addEventListener('click', () => {
      document.querySelectorAll('.tab').forEach((t) => t.classList.remove('active'));
      tab.classList.add('active');
      document.querySelectorAll('.view').forEach((v) => v.classList.remove('active'));
      $('#view-' + tab.dataset.view).classList.add('active');
      if (tab.dataset.view === 'panaderia') renderPanaderia();
      if (tab.dataset.view === 'pedido') {
        // Al pulsar "Nuevo pedido" se muestra el stock de la fecha elegida
        // (por defecto la fecha actual) y se limpia el ticket.
        const target = $('#f-pickup-date').value || todayISO();
        resetPedidoForm();
        clearResult();
        loadOrderDay(target);
      } else if (tab.dataset.view === 'cobro') {
        renderCobro();
      } else if (tab.dataset.view === 'kitchen') {
        renderKitchen();
      } else if (tab.dataset.view === 'admin') {
        openAdmin();
      }
    });
  });
}

function todayISO() {
  const d = new Date();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${d.getFullYear()}-${m}-${day}`;
}

function openAdmin() {
  try {
    document.querySelectorAll('.tab').forEach((t) => t.classList.remove('active'));
    document.querySelectorAll('.view').forEach((v) => v.classList.remove('active'));
    $('#view-admin').classList.add('active');
    if (!admin.token) {
      showAdminLogin();
    } else {
      showAdminPanel();
      renderProductsAdmin();
    }
  } catch (e) { showErr('openAdmin: ' + e.message); }
}

// ---------- Acceso a Administración ----------
function showAdminLogin() {
  $('#admin-login').classList.remove('hidden');
  $('#admin-content').classList.add('hidden');
  $('#btn-logout').classList.add('hidden');
  $('#btn-stats').classList.add('hidden');
  $('#btn-visitas').classList.add('hidden');
  $('#btn-comparativas').classList.add('hidden');
  $('#btn-compra').classList.add('hidden');
  $('#btn-orders').classList.add('hidden');
}

function showAdminPanel() {
  $('#admin-login').classList.add('hidden');
  $('#admin-content').classList.remove('hidden');
  $('#btn-logout').classList.remove('hidden');
  $('#btn-stats').classList.remove('hidden');
  $('#btn-visitas').classList.remove('hidden');
  $('#btn-comparativas').classList.remove('hidden');
  $('#btn-compra').classList.remove('hidden');
  $('#btn-orders').classList.remove('hidden');
  // Las estadísticas solo se muestran al pulsar su botón.
  mostrarVistaAdmin('admin-main');
  // Las tarjetas de claves y de copias de seguridad son del superusuario.
  $('#keys-card').classList.toggle('hidden', admin.level !== 'super');
  $('#backups-card').classList.toggle('hidden', admin.level !== 'super');
  if (admin.level === 'super') renderCopias();
  renderOperators();
  renderInfoRed();          // dirección de la Pi para los terminales del local
  renderProductsAdmin();
  renderDefaultStock();
  renderAdmin();
  renderHolidays();
  renderWebConfig();
  renderAvisos();
  loadDefaultStock();
}

function clearAdminSession() {
  admin.token = null;
  admin.level = null;
  localStorage.removeItem('malato_admin_token');
  localStorage.removeItem('malato_admin_level');
}

async function adminLogin() {
  const key = $('#login-key').value;
  if (!key) return toast('Introduce la clave.', true);
  const errEl = $('#login-error');
  errEl.classList.add('hidden');
  try {
    const data = await api('/api/admin/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ key }),
    });
    admin.token = data.token;
    admin.level = data.level;
    localStorage.setItem('malato_admin_token', data.token);
    localStorage.setItem('malato_admin_level', data.level);
    $('#login-key').value = '';
    toast(data.level === 'super' ? 'Bienvenido, superusuario.' : 'Bienvenido.');
    showAdminPanel();
  } catch (e) {
    errEl.textContent = e.message;
    errEl.classList.remove('hidden');
  }
}

async function adminLogout() {
  try {
    await api('/api/admin/logout', { method: 'POST' });
  } catch (e) {
    // Da igual si falla: la sesión se cierra en el navegador igualmente.
  }
  clearAdminSession();
  toast('Sesión cerrada.');
  showAdminLogin();
}

async function changeKeys() {
  const adminKey = $('#key-admin-new').value.trim();
  const superKey = $('#key-super-new').value.trim();
  if (!adminKey && !superKey) return toast('Escribe al menos una clave nueva.', true);

  const body = {};
  if (adminKey) body.admin_key = adminKey;
  if (superKey) body.super_key = superKey;

  try {
    await api('/api/admin/change-password', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    $('#key-admin-new').value = '';
    $('#key-super-new').value = '';
    toast('Claves actualizadas.');
  } catch (e) {
    toast(e.message, true);
    showErr('loadAll: ' + e.message);
  }
}

// ---------- Operadoras ----------
function defaultOperatorName() {
  // Operadora por defecto: 'Malato' (si existe); si no, la primera.
  return (operators.find((o) => o.name === 'Malato') || operators[0] || {}).name || '';
}

function renderOperatorSelect() {
  const sel = $('#f-operator');
  if (!sel) return;
  sel.innerHTML = '';
  if (operators.length === 0) {
    const opt = document.createElement('option');
    opt.value = '';
    opt.disabled = true;
    opt.selected = true;
    opt.textContent = 'Sin operadoras (añade en Admin)';
    sel.appendChild(opt);
    return;
  }
  // La operadora de los pedidos online no se ofrece en el mostrador: esos
  // pedidos los pone el sistema. (Así nadie la elige por error.)
  operators
    .filter((op) => op.name !== webConfig.operadora)
    .forEach((op) => {
      const opt = document.createElement('option');
      opt.value = op.name;
      opt.textContent = op.name;
      sel.appendChild(opt);
    });
  // 'Malato' preseleccionada por defecto (sin intervención del usuario).
  sel.value = defaultOperatorName();
}

function renderOperators() {
  const list = $('#operators-list');
  if (!list) return;
  list.innerHTML = '';
  if (operators.length === 0) {
    list.innerHTML = '<p class="muted">Todavía no hay operadoras.</p>';
    return;
  }
  operators.forEach((op) => {
    const div = document.createElement('div');
    div.className = 'op-row';
    div.innerHTML = `
      <span class="op-name">${escapeHtml(op.name)}</span>
      <button class="btn ghost small" data-del-op="${op.id}">Quitar</button>`;
    list.appendChild(div);
  });
  list.querySelectorAll('[data-del-op]').forEach((btn) => {
    btn.addEventListener('click', () => removeOperator(Number(btn.dataset.delOp)));
  });
}

async function addOperator() {
  const name = $('#op-name').value.trim();
  if (!name) return toast('Escribe el nombre de la operadora.', true);
  try {
    const data = await api('/api/operators', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name }),
    });
    operators = data.operators;
    $('#op-name').value = '';
    renderOperators();
    renderOperatorSelect();
    toast('Operadora añadida.');
  } catch (e) {
    toast(e.message, true);
    showErr('loadAll: ' + e.message);
  }
}

async function removeOperator(id) {
  if (!confirm('¿Quitar esta operadora?')) return;
  try {
    const data = await api('/api/operators/' + id, { method: 'DELETE' });
    operators = data.operators;
    renderOperators();
    renderOperatorSelect();
    toast('Operadora quitada.');
  } catch (e) {
    toast(e.message, true);
    showErr('loadAll: ' + e.message);
  }
}

// ---------- VISTA: PEDIDO ----------
function renderPedido() {
  const closed = $('#pedido-closed');
  const form = $('#pedido-form');

  if (!orderDay.open) {
    closed.innerHTML = `No hay jornada abierta para el <strong>${fmtDayName(orderDay.date)} ${fmtDate(orderDay.date)}</strong>. Ve a <strong>Administración</strong> e inicia el stock de ese día.`;
    closed.classList.remove('hidden');
    form.classList.add('hidden');
    return;
  }
  closed.classList.add('hidden');
  form.classList.remove('hidden');

  // Aviso bajo el calendario: si la fecha es pasada, se guardará como entregada.
  const hint = $('#pedido-date-hint');
  if (hint) {
    const base = isPastDate(orderDay.date)
      ? '⚠ Fecha pasada: el pedido se guardará directamente como ENTREGADO.'
      : 'Al elegir la fecha se muestran el stock y las recogidas por tramo de ese día.';
    // Si el día es festivo o un evento (fiestas del pueblo…), se pone su etiqueta.
    const fest = holidayOf(orderDay.date);
    hint.textContent = fest ? `🎉 ${fest.name} · ${base}` : base;
  }

  // Disponibilidad por producto del Asador (del día de recogida).
  const byId = {};
  orderDay.stock.forEach((s) => (byId[s.product_id] = s));

  const tbody = $('#product-rows');
  tbody.innerHTML = '';
  catalogoPedido().filter((p) => p.category === 'asador').forEach((p) => {
    const s = byId[p.id] || { remaining_qty: 0 };
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td class="pname">${escapeHtml(p.name)}</td>
      <td class="num nowrap">${fmtEuro(p.price)}</td>
      <td class="${claseDisponible(s.remaining_qty)}" data-avail="${p.id}">${s.remaining_qty}</td>
      <td class="num"><input type="number" min="0" max="${s.remaining_qty}" step="1" value="" placeholder="0" inputmode="numeric" data-qty="${p.id}" ${s.remaining_qty <= 0 ? 'disabled' : ''}></td>
      <td class="num nowrap" data-sub="${p.id}">0,00 €</td>`;
    tbody.appendChild(tr);
  });

  tbody.querySelectorAll('input[data-qty]').forEach((inp) => {
    inp.addEventListener('input', () => recalc());
  });

  // Pestañas de panes (Panadería).
  renderPanForm();
  renderPanLines();

  recalc();
}

/** Clase de la casilla «Disponible» de Nuevo pedido: en rojo cuando no queda nada.
 *  Si no hay dato de unidades (NaN de verdad), se deja normal: el rojo es para el
 *  cero de verdad, no para una celda sin datos. */
function claseDisponible(cantidad) {
  const n = Number(cantidad);
  return Number.isFinite(n) && n <= 0 ? 'num cero' : 'num';
}

function recalc() {
  let totalAsador = 0;
  let totalPan = 0;

  document.querySelectorAll('input[data-qty]').forEach((inp) => {
    const qty = Math.max(0, parseInt(inp.value || '0', 10) || 0);
    const pid = Number(inp.dataset.qty);
    const p = productoPedido(pid);
    const sub = p ? qty * p.price : 0;
    totalAsador += sub;
    const subEl = document.querySelector(`[data-sub="${pid}"]`);
    if (subEl) subEl.textContent = fmtEuro(sub);
  });
  // Reservas de panadería (agrupadas por tipo de pan).
  const panMap = new Map();
  panLines.forEach((l) => {
    const p = productoPedido(l.product_id);
    totalPan += l.qty * (p ? p.price : l.unit_price);
    const nombre = nombrePanLimpio(p ? p.name : l.name);
    panMap.set(nombre, (panMap.get(nombre) || 0) + l.qty);
  });

  const elAs = $('#subtotal-asador');
  const elPan = $('#subtotal-panaderia');
  if (elAs) elAs.textContent = fmtEuro(totalAsador);
  if (elPan) elPan.textContent = fmtEuro(totalPan);
  $('#total').textContent = fmtEuro(totalAsador + totalPan);

  // Desglose de productos dentro de cada fila: "Asador (Pollo: 3 · Codillo: 5)"
  const asItems = [];
  document.querySelectorAll('input[data-qty]').forEach((inp) => {
    const qty = Math.max(0, parseInt(inp.value || '0', 10) || 0);
    const p = productoPedido(inp.dataset.qty);
    if (p && qty > 0) asItems.push(`${p.name}: ${qty}`);
  });
  const panItems = [];
  panMap.forEach((qty, name) => panItems.push(`${name}: ${qty}`));
  const elItemsAs = $('#items-asador');
  const elItemsPan = $('#items-panaderia');
  if (elItemsAs) elItemsAs.textContent = asItems.length ? `(${asItems.join(' · ')})` : '';
  if (elItemsPan) elItemsPan.textContent = panItems.length ? `(${panItems.join(' · ')})` : '';
}

function collectItems() {
  const items = [];
  document.querySelectorAll('input[data-qty]').forEach((inp) => {
    const qty = Math.max(0, parseInt(inp.value || '0', 10) || 0);
    if (qty > 0) items.push({ product_id: Number(inp.dataset.qty), qty });
  });
  // Reservas de panadería (cada línea un pan distinto con su cantidad).
  panLines.forEach((l) => items.push({ product_id: l.product_id, qty: l.qty }));
  return items;
}

// ---------- Panadería (reservas de pan en el pedido) ----------
function panesDeGrupo(grupo) {
  const orden = ORDEN_PAN[grupo] || [];
  return catalogoPedido()
    .filter((p) => p.category === 'panaderia' && (p.grupo || 'panmalato') === grupo && p.activo !== 0)
    .sort((a, b) => {
      const ia = orden.indexOf(a.name);
      const ib = orden.indexOf(b.name);
      return (ia < 0 ? 999 : ia) - (ib < 0 ? 999 : ib) || a.name.localeCompare(b.name);
    });
}

function nombrePanLimpio(nombre) {
  return String(nombre || '').replace(/\s+(Zuaza|Tahona)$/i, '').trim();
}

function totalDraftGrupo(grupo) {
  return Object.entries(panDraft).reduce((total, [id, qty]) => {
    const p = productoPedido(id);
    return total + (p && (p.grupo || 'panmalato') === grupo ? p.price * Number(qty) : 0);
  }, 0);
}

function renderPanForm() {
  const tabs = $('#pan-tabs');
  const caja = $('#pan-grupo');
  if (!tabs || !caja) return;

  const tieneDraft = (grupo) => Object.keys(panDraft).some((id) => {
    const p = productoPedido(id);
    return p && (p.grupo || 'panmalato') === grupo && panDraft[id] > 0;
  });

  tabs.innerHTML = GRUPOS_PAN.map((g) => {
    const activo = panGrupo === g;
    const n = panesDeGrupo(g).length;
    return `<button class="pan-tab${activo ? ' active' : ''}" type="button"
      data-grupo="${g}" role="tab" aria-selected="${activo ? 'true' : 'false'}">
      ${NOMBRE_GRUPO_PAN[g]} <span class="n">${n}</span>
      ${tieneDraft(g) ? '<span class="dot"></span>' : ''}
    </button>`;
  }).join('');

  const panes = panesDeGrupo(panGrupo);
  if (!panes.length) {
    caja.innerHTML = '<p class="muted" style="padding:14px">No hay panes en este grupo.</p>';
    renderPanDraft();
    return;
  }

  caja.innerHTML = `<div class="pan-grupo-head">
      <b>${NOMBRE_GRUPO_PAN[panGrupo].toUpperCase()}</b>
      <span>${panes.length} tipos</span>
      <span class="pan-grupo-total">${fmtEuro(totalDraftGrupo(panGrupo))}</span>
    </div>` +
    panes.map((p) => {
      const q = Number(panDraft[p.id] || 0);
      const nombre = escapeHtml(nombrePanLimpio(p.name));
      return `<div class="pan-row${q ? ' on' : ''}">
        <span class="pan-info">
          <span class="pan-name">${nombre}</span>
          <span class="pan-price">${fmtEuro(p.price)}</span>
        </span>
        <span class="pan-stepper">
          <button type="button" data-pan-menos="${p.id}" aria-label="Quitar ${nombre}">−</button>
          <span>${q}</span>
          <button type="button" data-pan-mas="${p.id}" aria-label="Añadir ${nombre}">+</button>
        </span>
      </div>`;
    }).join('');

  renderPanDraft();
}

function renderPanDraft() {
  const caja = $('#pan-draft');
  if (!caja) return;
  const lineas = Object.entries(panDraft)
    .map(([id, qty]) => ({ p: productoPedido(id), qty: Number(qty) }))
    .filter((x) => x.p && x.qty > 0);
  const unidades = lineas.reduce((s, x) => s + x.qty, 0);
  const total = lineas.reduce((s, x) => s + x.p.price * x.qty, 0);

  caja.classList.toggle('hidden', unidades === 0);
  if (!unidades) return;
  $('#pan-draft-count').textContent = unidades + (unidades === 1 ? ' pan' : ' panes');
  $('#pan-draft-detail').textContent = lineas
    .map((x) => `${nombrePanLimpio(x.p.name)}: ${x.qty}`).join(' · ');
  $('#pan-draft-total').textContent = fmtEuro(total);
}

function ajustarPan(id, delta) {
  const p = productoPedido(id);
  if (!p || p.category !== 'panaderia') return;
  const qty = Math.max(0, Number(panDraft[p.id] || 0) + delta);
  if (qty > 0) panDraft[p.id] = qty;
  else delete panDraft[p.id];
  renderPanForm();
}

function commitPanDraft(avisar = true) {
  const lineas = Object.entries(panDraft)
    .map(([id, qty]) => ({ p: productoPedido(id), qty: Number(qty) }))
    .filter((x) => x.p && x.qty > 0);
  if (!lineas.length) return false;

  lineas.forEach((x) => {
    const ya = panLines.find((l) => l.product_id === x.p.id);
    if (ya) { ya.qty += x.qty; ya.unit_price = x.p.price; }
    else panLines.push({ product_id: x.p.id, name: x.p.name, qty: x.qty, unit_price: x.p.price });
  });
  panDraft = {};
  renderPanForm();
  renderPanLines();
  recalc();
  if (avisar) toast('Panes añadidos a la reserva');
  return true;
}

function renderPanLines() {
  const box = $('#pan-lines');
  if (!box) return;
  box.innerHTML = '';
  if (panLines.length === 0) {
    box.innerHTML = '<p class="muted">Sin panes reservados en este pedido.</p>';
    return;
  }
  panLines.forEach((l, i) => {
    const p = productoPedido(l.product_id);
    const unit = p ? p.price : l.unit_price;
    const div = document.createElement('div');
    div.className = 'pan-line';
    div.innerHTML = `
      <span class="pl-name">${escapeHtml(nombrePanLimpio(p ? p.name : l.name))} × ${l.qty}</span>
      <span class="pl-sub">${fmtEuro(l.qty * unit)}</span>
      <button class="btn ghost small" data-remove-pan="${i}">Quitar</button>`;
    box.appendChild(div);
  });
  box.querySelectorAll('[data-remove-pan]').forEach((b) => {
    b.addEventListener('click', () => {
      panLines.splice(Number(b.dataset.removePan), 1);
      renderPanLines();
      recalc();
    });
  });
}

async function confirmOrder() {
  const operator_name = $('#f-operator').value;
  const name = $('#f-name').value.trim();
  const phone = $('#f-phone').value.replace(/\s+/g, '');
  const observation = $('#f-observation').value.trim();
  const pickup_date = $('#f-pickup-date').value;
  const pickup_time = $('#f-hour').value + ':' + $('#f-minute').value;
  // Si hay panes elegidos pero no se ha pulsado «Añadir a la reserva», se añaden
  // igualmente al confirmar: nunca se pierde lo que se ha marcado.
  if (Object.keys(panDraft).length) commitPanDraft(false);
  const items = collectItems();

  if (!operator_name) return toast('Selecciona la operadora que recibe el pedido.', true);
  if (!name) return toast('Introduce el nombre.', true);
  if (!pickup_date) return toast('Elige la fecha de recogida.', true);
  // Las fechas pasadas solo se admiten desde Administración (se guardan ya como
  // entregadas). Y valen sábado, domingo o festivo (aunque el festivo sea entre semana).
  const esPasada = isPastDate(pickup_date);
  if (esPasada && !admin.token) return toast('La fecha de recogida no puede ser anterior a hoy.', true);
  if (!validPickup(pickup_date)) return toast('La recogida solo puede ser sábado, domingo o festivo.', true);
  if (phone && !/^\d{9}$/.test(phone)) return toast('El teléfono debe tener 9 números, sin espacios.', true);
  if (items.length === 0) return toast('Selecciona al menos un producto.', true);

  const btn = $('#btn-confirm');
  btn.disabled = true;
  btn.textContent = 'Procesando…';

  const enviar = (forzarCupo) => api(esPasada ? '/api/admin/orders' : '/api/orders', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, phone, pickup_time, pickup_date, operator_name, observation, items, permitirExcesoCupo: forzarCupo === true }),
  });

  // Lo que se hace cuando el pedido ya está creado (con o sin forzar el cupo).
  const trasCrear = async (data) => {
    showResult(data);
    document.querySelectorAll('input[data-qty]').forEach((i) => (i.value = ''));
    // Se limpian los datos del cliente (incluidas las OBSERVACIONES: antes se
    // quedaban puestas y el pedido siguiente salía con el comentario del anterior).
    limpiarCliente();
    panLines = [];
    panDraft = {};
    panGrupo = 'zuaza';
    renderPanLines();
    renderPanForm();
    recalc();
    // Recargar el stock del día del pedido (ya descontado) y el día activo.
    await loadOrderDay(orderDay.date);
    await refreshDay();
  };
  const terminar = () => { btn.disabled = false; btn.textContent = 'Confirmar pedido'; };

  try {
    let data;
    try {
      data = await enviar(false);
    } catch (e) {
      // Si el pedido se pasa del máximo de la tanda se pregunta antes de
      // forzarlo: puede ser legítimo o un error de cantidad.
      if (!/No queda cupo/i.test(e.message)) throw e;
      terminar();
      showConfirm('Te pasas del máximo de esa tanda', [
        { label: 'Aviso', value: e.message },
        { label: 'Cliente', value: name },
        { label: 'Hora', value: pickup_time },
      ], async () => {
        btn.disabled = true;
        btn.textContent = 'Procesando…';
        try {
          await trasCrear(await enviar(true));
        } catch (err) {
          toast(err.message, true);
        } finally {
          terminar();
        }
      }, null, 'Continuar');
      return;
    }
    await trasCrear(data);
  } catch (e) {
    toast(e.message, true);
  } finally {
    terminar();
  }
}

function showResult(data) {
  const el = $('#pedido-result');
  const o = data.order;
  // Guardar el pedido para poder reenviarlo por WhatsApp.
  window.__orders[o.id] = o;
  // Los pedidos de fechas anteriores (se registran desde Administración) ya están
  // entregados: no se ofrece WhatsApp.
  const esPasada = !!(o.pickup_date && isPastDate(o.pickup_date));
  const waOk = puedeEnviarWhatsApp(o);
  // Si la instalación no tiene impresora, no se muestra ningún aviso.
  const noPrinter = !!data.print.disabled;
  const statusHtml = noPrinter
    ? ''
    : data.print.ok
      ? '<div class="print-status ok">✔ Enviado a la impresora</div>'
      : `<div class="print-status err">⚠ No se pudo imprimir: ${data.print.message || 'error'}</div>`;

  const itemsHtml = (o.items || [])
    .map((it) => `<div class="t-item"><span>${it.qty} x ${escapeHtml(it.name)}</span><span>${fmtEuro(it.subtotal)}</span></div>`)
    .join('');

  // Fecha y hora de recepción a partir de created_at ('YYYY-MM-DD HH:MM:SS').
  const created = (o.created_at || '').split(' ');
  const recvDate = fmtDate(created[0] || '');
  const recvTime = (created[1] || '').slice(0, 5) || '—';

  el.innerHTML = `
    <div class="ticket-head">PEDIDO CONFIRMADO</div>
    <div class="ticket-num">${escapeHtml(o.order_number)}</div>
    <div class="ticket-row"><span>Operadora</span><strong>${escapeHtml(o.operator_name || '—')}</strong></div>
    <div class="ticket-row"><span>Recepción · Recogida</span><span>${recvDate} ${recvTime} · ${escapeHtml(fmtPickup(o.pickup_date, o.pickup_time))}</span></div>
    <div class="ticket-row"><span>Cliente</span><strong>${escapeHtml(o.name)}${o.phone ? ' · ' + escapeHtml(o.phone) : ''}</strong></div>
    <div class="ticket-items">${itemsHtml}</div>
    <div class="ticket-total"><span>TOTAL</span><span>${fmtEuro(o.total)}</span></div>
    ${statusHtml}
    ${esPasada
      ? '<div class="print-status">📅 Pedido de fecha anterior: no se envía por WhatsApp.</div>'
      : (waOk ? '' : '<div class="print-status err">⚠ Sin teléfono: no se podrá enviar por WhatsApp</div>')}
    <div class="result-actions">
      ${waOk ? `<button class="btn ghost small" onclick="sendWhatsApp(${o.id})">Enviar por WhatsApp</button>` : ''}
      ${noPrinter ? '' : `<button class="btn ghost small" onclick="reprint(${o.id})">Reimprimir</button>`}
    </div>`;

  el.classList.remove('hidden');
  el.scrollIntoView({ behavior: 'smooth', block: 'nearest' });

  // Tras unos segundos, el ticket queda en blanco: la app está lista para el siguiente pedido.
  // Si la impresión falló, se deja visible para poder reimprimir.
  clearTimeout(resultTimer);
  if (data.print.ok || noPrinter) {
    resultTimer = setTimeout(clearResult, TICKET_CLEAR_MS);
  }
}

function clearResult() {
  clearTimeout(resultTimer);
  const el = $('#pedido-result');
  if (el) {
    el.innerHTML = '';
    el.classList.add('hidden');
  }
}

// Pone a cero los campos del formulario de pedido (mantiene la fecha elegida).
/**
 * Limpia los datos del cliente del formulario: nombre, teléfono y observaciones.
 * Está en un solo sitio para que no se olvide ninguno (las observaciones se
 * quedaban puestas de un pedido al siguiente).
 */
function limpiarCliente() {
  ['#f-name', '#f-phone', '#f-observation'].forEach((sel) => {
    const el = $(sel);
    if (el) el.value = '';
  });
}

function resetPedidoForm() {
  const op = $('#f-operator');
  if (op) op.value = defaultOperatorName(); // 'Malato' por defecto
  limpiarCliente();
  panLines = [];
  panDraft = {};
  panGrupo = 'zuaza';
  renderPanLines();
  renderPanForm();
  document.querySelectorAll('input[data-qty]').forEach((i) => (i.value = ''));
  recalc();
}

// ---------- Refresco de «Recogidas por tramo» ----------
// Los pedidos online (y los de otras tablets) van descontando cupo y stock. Mientras
// la pantalla de «Nuevo pedido» está abierta, la tabla de recogidas por tramo y las
// unidades disponibles se refrescan solas, para que el mostrador vea el hueco real.
const MS_REFRESCO_TRAMOS = 15000;
let tramosTimer = null;

async function refrescarTramos() {
  const fecha = (orderDay && orderDay.date) || $('#f-pickup-date').value;
  if (!fecha) return;
  // 1) La tabla «Recogidas por tramo».
  await loadCapacity(fecha);
  // 2) Las unidades disponibles de la tabla de productos. No se toca lo que la
  //    operadora haya escrito: solo el número y el máximo del campo.
  try {
    const d = await api('/api/day/current?date=' + fecha);
    if (!d || !d.stock) return;
    const porId = {};
    d.stock.forEach((s) => { porId[s.product_id] = s; });
    document.querySelectorAll('[data-avail]').forEach((td) => {
      const s = porId[td.dataset.avail];
      if (!s) return;
      td.textContent = s.remaining_qty;
      // Se vuelve a poner la clase: si se queda a 0, sale en rojo.
      td.className = claseDisponible(s.remaining_qty);
      const inp = td.parentElement ? td.parentElement.querySelector('input[data-qty]') : null;
      if (inp) inp.max = s.remaining_qty;
    });
  } catch (e) { /* sin conexión: se queda como estaba */ }
}

/** Refresca solo si la pantalla de Nuevo pedido está a la vista. */
function startTramosPolling() {
  if (tramosTimer) clearInterval(tramosTimer);
  tramosTimer = setInterval(() => {
    if (typeof document !== 'undefined' && document.hidden) return;
    const vista = $('#view-pedido');
    if (!vista || !vista.classList.contains('active')) return;
    refrescarTramos();
  }, MS_REFRESCO_TRAMOS);
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') {
      const vista = $('#view-pedido');
      if (vista && vista.classList.contains('active')) refrescarTramos();
    }
  });
}

// ---------- WhatsApp ----------
const WA_COUNTRY_CODE = '34'; // prefijo de España; cambia si el negocio está en otro país

// Guarda los pedidos recientes para poder reenviarlos por WhatsApp.
window.__orders = {};

/** Normaliza un teléfono a formato internacional (sin '+'). */
function waPhone(phone) {
  let d = String(phone || '').replace(/\D/g, '');
  if (d.startsWith('00')) d = d.slice(2);
  if (d.startsWith(WA_COUNTRY_CODE) && d.length > 9) return d; // ya tiene prefijo
  if (d.length === 9) return WA_COUNTRY_CODE + d;              // nacional -> +34
  return d;
}

// Nombres de producto en euskera (si no está en la lista, se mantiene el original).
const PRODUCT_EU = {
  // --- Carnes y platos preparados ---
  'Pollo': 'Oilaskoa',
  'Codillo': 'Txerri ukondoa',
  'Costilla': 'Saiheskia',
  'Brocheta Pollo Cajún 3ud': 'Oilasko Cajún brotxeta 3 ale',
  'Delicias ibéricas (10ud)': 'Iberiar deliziak (10 ale)',
  // --- Patatas ---
  'Patatas': 'Patatak',
  'Patatas Fritas': 'Patata frijituak',
  'Patatas Bravas': 'Patata bravak',
  // --- Pan (catálogo real, tal como está en la aplicación) ---
  'Barra': 'Ogi-barra',
  'Barra Casera Zuaza': 'Zuaza ogi-barra etxekoa',
  'Baguette': 'Bageta',
  'Chapata': 'Txapata',
  'Txapata Leña': 'Txapata egur-labekoa',
  'Txapata Tahona': 'Txapata Tahona',
  'Hogaza Trigo Sartaceno': 'Sartaceno gari-ogia',
  'Integral Zuaza': 'Zuaza ogi integrala',
  'Maíz Zuaza': 'Zuaza arto-ogia',
  'Cereales Zuaza': 'Zuaza zereal-ogia',
  'Casero Zuaza': 'Zuaza etxekoa',
  'Pasas/Nueces Zuaza': 'Zuaza mahaspasak eta intxaurrak',
  'Mediterránea': 'Mediterraneoa',
  'Premiere': 'Premiere',
  'Trainera Cereales': 'Trainera zereal-ogia',
  'Trainera Maíz': 'Trainera arto-ogia',
  // --- Nombres que ya no están en el catálogo, pero se quedan: si se reenvía el
  //     mensaje de un pedido antiguo, el euskera sigue saliendo bien ---
  'Pasas Y Nueces': 'Mahaspasak eta intxaurrak',
  'Croquetas (ración)': 'Kroketak (anoa)',
  'Ogia bonito cesta': 'Ogia saskian',
};

function euName(name) { return PRODUCT_EU[name] || name; }

/** Texto del mensaje de WhatsApp: primero en español, luego en euskera. */
function waMessage(o) {
  const itemsEs = (o.items || []).map((it) => `• ${it.qty} x ${it.name} — ${fmtEuro(it.subtotal)}`).join('\n');
  const itemsEu = (o.items || []).map((it) => `• ${it.qty} x ${euName(it.name)} — ${fmtEuro(it.subtotal)}`).join('\n');
  const recogida = o.pickup_date ? fmtPickup(o.pickup_date, o.pickup_time) : (PICKUP_LABELS[o.pickup_time] || o.pickup_time);
  const obsEs = (o.observation || '').trim() ? `📝 Observaciones: ${String(o.observation).trim()}` : null;
  const obsEu = (o.observation || '').trim() ? `📝 Oharrak: ${String(o.observation).trim()}` : null;

  const es = [
    `🍗 *MALATO · Pedido ${o.order_number}*`,
    '',
    `Hola ${o.name}, te confirmamos tu pedido:`,
    '',
    itemsEs,
    '',
    `💰 *TOTAL: ${fmtEuro(o.total)}*`,
    `📅 Recogida: ${recogida}`,
    obsEs,
    '',
    '¡Gracias!',
    '',
    'Pedidos on-line en: supermalato.es/asador',
  ].filter((l) => l !== null).join('\n');

  const eu = [
    `🍗 *MALATO · Eskaera ${o.order_number}*`,
    '',
    `Kaixo ${o.name}, zure eskaera baieztatu dugu:`,
    '',
    itemsEu,
    '',
    `💰 *GUZTIRA: ${fmtEuro(o.total)}*`,
    `📅 Jasotzeko: ${recogida}`,
    obsEu,
    '',
    'Eskerrik asko!',
    '',
    'On-line eskaerak egiteko: supermalato.es/erretegia',
  ].filter((l) => l !== null).join('\n');

  return es + '\n\n----------------------\n\n' + eu;
}

// ¿Se puede ofrecer (y enviar) el WhatsApp de este pedido? Hace falta teléfono y
// que NO sea de una fecha anterior: los pedidos antiguos se registran ya como
// entregados, así que no se avisa al cliente por WhatsApp.
function puedeEnviarWhatsApp(o) {
  if (!o || !o.phone || !String(o.phone).trim()) return false;
  if (o.pickup_date && isPastDate(o.pickup_date)) return false;
  return true;
}

/** Abre WhatsApp con el mensaje del pedido listo para enviar (idioma: 'es'|'eu'). */
async function sendWhatsApp(orderId) {
  let o = (window.__orders || {})[orderId];
  try {
    // Desde la lista de Administración el pedido puede venir sin desglose:
    // se recupera completo de la API.
    if (!o || !o.items) {
      const data = await api('/api/orders/' + orderId);
      o = data.order;
      window.__orders[orderId] = o;
    }
  } catch (e) {
    return toast(e.message, true);
  }
  if (!o) return toast('Pedido no disponible.', true);
  if (!puedeEnviarWhatsApp(o)) {
    if (o.pickup_date && isPastDate(o.pickup_date)) {
      return toast('Los pedidos de fechas anteriores no se envían por WhatsApp.', true);
    }
    return toast('Este pedido no tiene teléfono para enviar por WhatsApp.', true);
  }
  const url = 'https://wa.me/' + waPhone(o.phone) + '?text=' + encodeURIComponent(waMessage(o));
  window.open(url, '_blank');
}
window.sendWhatsApp = sendWhatsApp;

async function reprint(orderId) {
  try {
    const data = await api('/api/print/' + orderId);
    if (data.print.disabled) toast('En esta instalación no hay impresora.');
    else if (data.print.ok) toast('Ticket reenviado a la impresora.');
    else toast('No se pudo imprimir: ' + data.print.message, true);
  } catch (e) {
    toast(e.message, true);
    showErr('loadAll: ' + e.message);
  }
}
window.reprint = reprint;

// ---------- VISTA: ADMIN ----------

// ---------- Stock por defecto (admin) ----------
function renderDefaultStock() {
  const tbody = $('#default-stock-rows');
  if (!tbody) return;
  const card = $('#default-stock-card');
  if (card) card.classList.toggle('sun-mode', defaultStockTab === 'sun');
  document.querySelectorAll('[data-dstock]').forEach((b) =>
    b.classList.toggle('active', b.dataset.dstock === defaultStockTab)
  );
  tbody.innerHTML = '';
  // Solo Asador: los panes no tienen stock por defecto.
  products.filter((p) => p.category === 'asador').forEach((p) => {
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td>${escapeHtml(p.name)}</td>
      <td class="num"><input type="number" min="0" step="1" value="${defaultStock[p.id] || 0}" data-default-stock="${p.id}"></td>
      <td class="num"><input type="number" min="0" step="1" value="${p.max_per_15min || 0}" data-max15="${p.id}"></td>`;
    tbody.appendChild(tr);
  });
}

async function saveMax15() {
  const max15 = [];
  document.querySelectorAll('input[data-max15]').forEach((inp) => {
    max15.push({ product_id: Number(inp.dataset.max15), qty: Math.max(0, parseInt(inp.value || '0', 10) || 0) });
  });
  const resumen = max15.map((s) => {
    const p = products.find((x) => x.id === s.product_id);
    return { label: p ? p.name : s.product_id, value: s.qty };
  });
  showConfirm('Guardar máximos por tanda', resumen, async () => {
    try {
      const data = await api('/api/admin/max15', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ max15 }),
      });
      products = data.products;
      await refrescarTrasCambio();
      toast('Máximos por tanda guardados.');
    } catch (e) { toast(e.message, true); }
  });
}

// ---------- Diálogo de confirmación con resumen de valores ----------
let pendingConfirm = null;
let pendingConfirmCancel = null;

function showConfirm(title, items, onOk, onCancel, okLabel) {
  pendingConfirm = onOk;
  pendingConfirmCancel = onCancel || null;
  $('#confirm-title').textContent = title;
  const okBtn = $('#confirm-ok');
  if (okBtn) okBtn.textContent = okLabel || 'Hacer cambios';
  const body = $('#confirm-body');
  body.innerHTML = items.length
    ? items.map((it) => `<div class="confirm-row"><span>${escapeHtml(it.label)}</span><strong>${escapeHtml(it.value)}</strong></div>`).join('')
    : '<p class="muted">No hay valores que guardar.</p>';
  $('#confirm-modal').classList.remove('hidden');
}
function closeConfirm() {
  pendingConfirm = null;
  pendingConfirmCancel = null;
  $('#confirm-modal').classList.add('hidden');
}

async function saveDefaultStock() {
  const stock = [];
  document.querySelectorAll('input[data-default-stock]').forEach((inp) => {
    stock.push({ product_id: Number(inp.dataset.defaultStock), qty: Math.max(0, parseInt(inp.value || '0', 10) || 0) });
  });
  const resumen = stock.map((s) => {
    const p = products.find((x) => x.id === s.product_id);
    return { label: p ? p.name : s.product_id, value: s.qty };
  });
  showConfirm(defaultStockTab === 'sun' ? 'Guardar stock de domingos/festivos' : 'Guardar stock de sábados', resumen, async () => {
    try {
      const data = await api('/api/admin/default-stock', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ kind: defaultStockTab, stock }),
      });
      defaultStock = {};
      (data.stock || []).forEach((s) => (defaultStock[s.product_id] = s.qty));
      await refrescarTrasCambio();
      toast('Stock por defecto guardado.');
    } catch (e) {
      toast(e.message, true);
    }
  });
}

// ---------- Festivos (admin) ----------
// ---------- Pedidos online (Administración) ----------
/** Pinta el bloque de pedidos online con los ajustes guardados. */
async function renderWebConfig() {
  const activo = $('#web-activo');
  if (!activo) return;
  try {
    webConfig = (await api('/api/admin/web')).web;
  } catch (e) {
    // Sin datos no se toca nada: se avisa y se bloquea el guardado, para no
    // borrar los ajustes (antelación, WhatsApp…) por un fallo de red.
    const estado = $('#web-estado');
    if (estado) {
      estado.textContent = 'No se han podido cargar los ajustes de pedidos online (vuelve a entrar en Administración).';
      estado.classList.add('off');
    }
    const btn = $('#btn-save-web');
    if (btn) btn.disabled = true;
    return;
  }
  const btnGuardar = $('#btn-save-web');
  if (btnGuardar) btnGuardar.disabled = false;
  activo.checked = !!webConfig.activo;
  $('#web-horas').value = webConfig.horasMinimas;
  // Hora máxima de recogida online (las mismas franjas del sistema de cupos).
  const selHora = $('#web-hora-maxima');
  selHora.innerHTML = SLOTS_HHMM.map((h) => `<option value="${h}">${h}</option>`).join('');
  selHora.value = webConfig.horaMaxima || '14:15';
  $('#web-whatsapp').value = webConfig.whatsapp || '';
  $('#web-aviso-stock').value = webConfig.avisoStock;
  $('#web-max').value = webConfig.maxPorTelefono;
  $('#web-url').value = webConfig.url || '';

  // Operadoras disponibles (la de la web se crea en el bloque de Operadoras).
  const sel = $('#web-operadora');
  sel.innerHTML = operators.map((op) => `<option value="${escapeHtml(op.name)}">${escapeHtml(op.name)}</option>`).join('');
  if (!operators.some((o) => o.name === webConfig.operadora)) {
    sel.innerHTML += `<option value="${escapeHtml(webConfig.operadora)}">${escapeHtml(webConfig.operadora)} (no existe)</option>`;
  }
  sel.value = webConfig.operadora;

  const estado = $('#web-estado');
  const url = (webConfig.url || '').trim();
  estado.classList.toggle('on', !!webConfig.activo);
  estado.classList.toggle('off', !webConfig.activo);
  estado.textContent = webConfig.activo
    ? `Activados · antelación ${webConfig.horasMinimas} h · hasta las ${webConfig.horaMaxima} · operadora ${webConfig.operadora}` +
      (url ? '' : ' · ⚠ falta la dirección pública')
    : 'Desactivados: el formulario público dirá que están cerrados.';
  const enlace = $('#link-web');
  if (enlace) {
    enlace.classList.toggle('hidden', !url);
    if (url) enlace.href = url;
  }
}

async function saveWebConfig() {
  // Los números se validan: un campo vacío no puede convertirse en 0 y borrar
  // el ajuste sin que nadie se entere (pasó con la antelación mínima).
  const horas = Number($('#web-horas').value);
  if (!Number.isFinite(horas) || horas < 0) return toast('Indica la antelación mínima en horas (0 o más).', true);
  const max = Number($('#web-max').value);
  if (!Number.isFinite(max) || max < 0) return toast('Indica el máximo de pedidos por teléfono y día (0 o más).', true);
  const aviso = Number($('#web-aviso-stock').value);
  if (!Number.isFinite(aviso) || aviso < 0) return toast('Indica a partir de cuántas unidades avisar (0 = no avisar).', true);

  const body = {
    activo: $('#web-activo').checked,
    horasMinimas: horas,
    horaMaxima: $('#web-hora-maxima').value,
    operadora: $('#web-operadora').value,
    whatsapp: ($('#web-whatsapp').value || '').replace(/\D/g, ''),
    maxPorTelefono: max,
    avisoStock: aviso,
    url: ($('#web-url').value || '').trim(),
  };
  if (body.whatsapp && !/^\d{9}$/.test(body.whatsapp)) {
    return toast('El WhatsApp del comercio debe tener 9 números.', true);
  }
  try {
    const data = await api('/api/admin/web', {
      method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    });
    webConfig = data.web;
    await renderWebConfig();
    renderOperatorSelect();
    toast('Ajustes de pedidos online guardados.');
  } catch (e) {
    toast(e.message, true);
  }
}

// ---------- Copias de seguridad (Administración, solo superusuario) ----------
// ---------- Modificar Mínimo (el aviso naranja de Cocina) ----------
// Igual que «Modificar Stock», pero con el stock mínimo: se abre un diálogo con una
// fila por producto del Asador, se ajusta con − y + y se guarda.
let modifyMinState = null;

/** Filas del diálogo «Modificar Mínimo»: una por producto del Asador. */
function filasModificarMin(stock) {
  return (stock || [])
    .filter((s) => s.category === 'asador')
    .map((s) => ({
      product_id: s.product_id,
      name: s.name,
      minimo: Number(s.min_stock) || 0,
      delta: 0,
    }));
}

async function openModifyMin() {
  const date = adminViewDate || day.date || todayISO();
  let cur;
  try {
    cur = await api('/api/day/current?date=' + date);
  } catch (e) {
    return toast(e.message, true);
  }
  modifyMinState = { date: cur.date, rows: filasModificarMin(cur.stock) };
  const etiqueta = $('#modify-min-date');
  if (etiqueta) etiqueta.textContent = 'Jornada · ' + fmtDayName(cur.date) + ' ' + fmtDate(cur.date);
  renderModifyMin();
  $('#modify-min').classList.remove('hidden');
}

function renderModifyMin() {
  const st = modifyMinState;
  const tbody = $('#modify-min-rows');
  tbody.innerHTML = '';
  st.rows.forEach((r, idx) => {
    const res = Math.max(0, r.minimo + r.delta);
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td>${escapeHtml(r.name)}</td>
      <td class="num modify-min-actual">${r.minimo}</td>
      <td class="num modify-adjust">
        <button type="button" class="btn ghost small" data-min-minus="${idx}" ${r.minimo + r.delta <= 0 ? 'disabled' : ''}>−</button>
        <span class="modify-delta">${r.delta > 0 ? '+' + r.delta : r.delta}</span>
        <button type="button" class="btn ghost small" data-min-plus="${idx}">+</button>
      </td>
      <td class="num modify-min-result">${res}</td>`;
    tbody.appendChild(tr);
  });
  tbody.querySelectorAll('[data-min-minus]').forEach((b) => {
    b.addEventListener('click', () => { modifyMinState.rows[Number(b.dataset.minMinus)].delta--; renderModifyMin(); });
  });
  tbody.querySelectorAll('[data-min-plus]').forEach((b) => {
    b.addEventListener('click', () => { modifyMinState.rows[Number(b.dataset.minPlus)].delta++; renderModifyMin(); });
  });
}

function closeModifyMin() {
  $('#modify-min').classList.add('hidden');
  modifyMinState = null;
}

/** Guarda los mínimos ajustados (con confirmación previa, como el stock). */
async function saveModifyMin() {
  const st = modifyMinState;
  if (!st) return;
  const cambios = st.rows.filter((r) => r.delta !== 0);
  if (cambios.length === 0) return toast('No has hecho ningún ajuste.', true);

  const resumen = cambios.map((r) => ({
    label: r.name,
    value: `${r.minimo} → ${Math.max(0, r.minimo + r.delta)}`,
  }));
  $('#modify-min').classList.add('hidden');
  showConfirm('Guardar stock mínimo', resumen, async () => {
    try {
      // Se mandan TODOS los productos con su mínimo final (los que no cambian, igual).
      const minimos = st.rows.map((r) => ({ product_id: r.product_id, qty: Math.max(0, r.minimo + r.delta) }));
      await api('/api/admin/min-stock', {
        method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ minimos }),
      });
      modifyMinState = null;
      toast(`Stock mínimo guardado (${cambios.length} producto${cambios.length === 1 ? '' : 's'})`);
      await renderAdmin();
      // El color de las etiquetas de Cocina, al día.
      if ($('#view-kitchen').classList.contains('active')) await renderKitchen();
    } catch (e) {
      toast(e.message, true);
      renderModifyMin();
      $('#modify-min').classList.remove('hidden');
    }
  });
}

/** Pinta la lista de copias disponibles en el desplegable. */
async function renderCopias() {
  const sel = $('#backup-select');
  if (!sel) return;
  try {
    const data = await api('/api/admin/copias');
    const copias = data.copias || [];
    if (copias.length === 0) {
      sel.innerHTML = '<option value="">(no hay copias todavía)</option>';
      $('#backups-estado').textContent = 'No hay copias guardadas en la Pi. Puedes hacer una ahora.';
      return;
    }
    sel.innerHTML = copias.map((c) => {
      const cuando = fmtFechaHora(c.fecha) || '—';
      const kb = Math.max(1, Math.round(c.bytes / 1024));
      const que = c.seguridad ? 'copia de seguridad (antes de restaurar)' : 'copia diaria';
      return `<option value="${escapeHtml(c.nombre)}">${escapeHtml(cuando)} · ${escapeHtml(que)}` +
        `${c.pedidos !== null ? ' · ' + c.pedidos + ' pedidos' : ''} · ${kb} KB</option>`;
    }).join('');
    $('#backups-estado').textContent = `${copias.length} copia(s) en la Pi. La más reciente: ` +
      `${fmtFechaHora(copias[0].fecha) || '—'}${copias[0].pedidos !== null ? ` (${copias[0].pedidos} pedidos)` : ''}.`;
  } catch (e) {
    $('#backups-estado').textContent = e.message;
  }
}

async function crearCopiaAhora() {
  try {
    const data = await api('/api/admin/copias', { method: 'POST' });
    toast('Copia hecha: ' + data.copia.nombre);
    await renderCopias();
  } catch (e) { toast(e.message, true); }
}

async function restaurarCopiaElegida() {
  const sel = $('#backup-select');
  const nombre = sel && sel.value;
  if (!nombre) return toast('Elige una copia de la lista.', true);
  const texto = sel.options[sel.selectedIndex].textContent;
  showConfirm('¿Restaurar esta copia?', [
    { label: 'Copia', value: texto },
    { label: 'Aviso', value: 'Se sustituyen TODOS los datos actuales (pedidos, stock, ajustes y claves).' },
    { label: 'Red de seguridad', value: 'Antes se guarda una copia de lo que hay ahora.' },
  ], async () => {
    try {
      const r = await api('/api/admin/restaurar', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ copia: nombre }),
      });
      toast(`Datos restaurados (${r.pedidos} pedidos). Lo anterior quedó en ${r.copia_de_seguridad}.`);
      await loadAll();        // productos, stock, festivos y ajustes vuelven a leerse
      await renderCopias();
    } catch (e) { toast(e.message, true); }
  }, null, 'Restaurar');
}

// ---------- Avisos al móvil (Administración) ----------
/** Rellena la tarjeta de avisos con lo que hay guardado. */
async function renderAvisos() {
  const estado = $('#avisos-estado');
  if (!estado) return;
  try {
    const data = await api('/api/admin/avisos');
    const a = data.avisos || {};
    if ($('#aviso-ntfy')) $('#aviso-ntfy').value = a.ntfy || '';
    if ($('#aviso-telefono')) $('#aviso-telefono').value = a.telefono || '';
    if ($('#aviso-telegram-token')) $('#aviso-telegram-token').value = a.telegramToken || '';
    if ($('#aviso-telegram-chat')) $('#aviso-telegram-chat').value = a.telegramChat || '';
    if ($('#aviso-telefono-ver')) $('#aviso-telefono-ver').textContent = a.telefono || '—';
    // El teléfono de la copia por WhatsApp arranca con el de los avisos.
    const telCopia = $('#copia-telefono');
    if (telCopia && !telCopia.value) telCopia.value = a.telefono || '';
    const canales = data.canales || [];
    estado.textContent = canales.length
      ? `Avisos activos por: ${canales.join(' y ')}.`
      : 'Todavía no hay ningún canal configurado.';
  } catch (e) {
    estado.textContent = e.message;
  }
}

/** Guarda la configuración de los avisos (y comprueba que el canal responde). */
async function saveAvisos() {
  const cuerpo = {
    ntfy: ($('#aviso-ntfy') || {}).value || '',
    telefono: ($('#aviso-telefono') || {}).value || '',
    telegramToken: ($('#aviso-telegram-token') || {}).value || '',
    telegramChat: ($('#aviso-telegram-chat') || {}).value || '',
  };
  const tel = String(cuerpo.telefono).replace(/\D/g, '');
  if (tel && tel.length !== 9) return toast('El teléfono tiene que tener 9 cifras.', true);
  if (cuerpo.telegramToken && !cuerpo.telegramChat) {
    return toast('Falta el móvil de Telegram: guarda el token y pulsa «Buscar mi móvil».', true);
  }
  try {
    const r = await api('/api/admin/avisos', {
      method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cuerpo),
    });
    toast('Avisos guardados' + ((r.canales || []).length ? ` (${r.canales.join(' y ')})` : ' (sin canal todavía)'));
    await renderAvisos();
  } catch (e) { toast(e.message, true); }
}

/** Manda un aviso de prueba y dice por dónde ha salido. */
async function probarAviso() {
  const btn = $('#btn-avisos-test');
  if (btn) btn.disabled = true;
  if ($('#avisos-estado')) $('#avisos-estado').textContent = 'Enviando el aviso de prueba…';
  try {
    const r = await api('/api/admin/avisos/probar', { method: 'POST' });
    if (r.ok) {
      toast(`Aviso de prueba enviado por ${(r.canales || []).join(' y ')}. Míralo en el móvil.`);
      $('#avisos-estado').textContent = 'Aviso de prueba enviado. Comprueba que te ha llegado al móvil.';
    } else if (r.motivo === 'sin-canales') {
      $('#avisos-estado').textContent = 'No se ha enviado: no hay ningún canal configurado (ntfy o Telegram).';
    } else {
      $('#avisos-estado').textContent = 'No se ha podido enviar: ' + ((r.errores || []).join(' · ') || 'error desconocido');
    }
  } catch (e) {
    $('#avisos-estado').textContent = e.message;
  } finally {
    if (btn) btn.disabled = false;
  }
}

/** Busca en Telegram el chat del móvil que haya escrito al bot. */
async function buscarChatTelegram() {
  const token = ($('#aviso-telegram-token') || {}).value || '';
  try {
    if (token) {
      await api('/api/admin/avisos', {
        method: 'PUT', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ telegramToken: token }),
      });
    }
    const r = await api('/api/admin/avisos/chat', { method: 'POST' });
    if ($('#aviso-telegram-chat')) $('#aviso-telegram-chat').value = r.chat;
    toast(`Móvil encontrado (${r.quien}): ${r.chat}`);
    await renderAvisos();
  } catch (e) { toast(e.message, true); }
}

// ---------- Copia ligera en CSV (descargar, WhatsApp y restaurar) ----------
/** Pide a la API un enlace temporal de descarga (de un solo uso, caduca en 1 min). */
async function enlaceDescarga(tipo) {
  return api('/api/admin/descarga', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ tipo }),
  });
}

/**
 * Descarga una URL del servidor sin salir de la página: se crea un enlace oculto, se
 * pulsa y se quita con calma (quitarlo al instante es lo que lía a algunos
 * navegadores). No se usan blobs: el fichero lo baja el navegador como una descarga
 * normal, que es lo que funciona igual en todas partes.
 */
function bajarURL(url, nombre) {
  const enlace = document.createElement('a');
  enlace.href = url;
  if (nombre) enlace.download = nombre;
  enlace.style.display = 'none';
  document.body.appendChild(enlace);
  enlace.click();
  setTimeout(() => enlace.remove(), 3000);
}

// Evita que dos toques seguidos lancen dos descargas.
let descargaEnCurso = false;

/**
 * Descarga TODOS los pedidos (de todos los días) en un CSV sencillo, con una línea
 * por pedido y sus productos, para abrirlo en Excel o mirarlo en el móvil.
 */
async function descargarPedidosCSV() {
  const estado = $('#csv-estado');
  if (descargaEnCurso) return;                      // ya hay una descarga en marcha
  descargaEnCurso = true;
  const boton = $('#btn-csv-pedidos');
  if (boton) boton.disabled = true;
  try {
    const info = await enlaceDescarga('pedidos');
    bajarURL(info.url, info.nombre);
    const kb = (info.bytes / 1024).toFixed(1);
    if (estado) estado.textContent = `Lista de pedidos descargada: ${info.nombre} (${info.pedidos} pedidos, ${kb} KB).`;
    toast(`Descargados ${info.pedidos} pedidos (${kb} KB)`);
  } catch (e) {
    if (estado) estado.textContent = e.message;
    toast(e.message, true);
  } finally {
    descargaEnCurso = false;
    if (boton) boton.disabled = false;
  }
}

/** Teléfono al que se manda la copia: el suyo o, si no, el de los avisos. */
function telefonoCopia() {
  const campo = $('#copia-telefono');
  const suyo = campo ? String(campo.value).replace(/\D/g, '') : '';
  return suyo || String((webConfig && webConfig.telefono) || '') || '656779533';
}

/** Descarga el CSV de la copia. Devuelve el nombre del fichero. */
async function descargarCopiaCSV(silencioso) {
  const estado = $('#csv-estado');
  if (descargaEnCurso) return null;                 // ya hay una descarga en marcha
  descargaEnCurso = true;
  const boton = $('#btn-csv-download');
  if (boton) boton.disabled = true;
  try {
    const info = await enlaceDescarga('datos');
    bajarURL(info.url, info.nombre);
    const kb = (info.bytes / 1024).toFixed(1);
    if (estado) {
      estado.textContent = `Copia creada: ${info.nombre} (${kb} KB). ` +
        'Se ha descargado en este dispositivo; desde WhatsApp hay que adjuntarla en el chat.';
    }
    if (!silencioso) toast(`Copia descargada (${kb} KB)`);
    return info.nombre;
  } catch (e) {
    if (estado) estado.textContent = e.message;
    toast(e.message, true);
    return null;
  } finally {
    descargaEnCurso = false;
    if (boton) boton.disabled = false;
  }
}

/**
 * Descarga la copia y abre WhatsApp con el teléfono de la administradora y el
 * mensaje escrito. WhatsApp no deja que una web adjunte ficheros sola: el fichero
 * acaba de descargarse y se adjunta con el clip (queda arriba, en «Recientes»).
 */
async function enviarCopiaWhatsApp() {
  if (descargaEnCurso) return;
  const nombre = await descargarCopiaCSV(true);
  if (!nombre) return;
  const tel = telefonoCopia();
  const texto = `Hola, aquí tienes la copia de seguridad de MALATO del ${fmtDate(todayISO())}. ` +
    `El fichero (${nombre}) se acaba de descargar en el dispositivo: lo adjunto en este chat.`;
  const url = `https://wa.me/34${tel}?text=${encodeURIComponent(texto)}`;
  window.open(url, '_blank');
  const estado = $('#csv-estado');
  if (estado) {
    estado.textContent = `Copia descargada como ${nombre}. Se ha abierto WhatsApp con el ${tel}: ` +
      'pulsa el clip 📎 y elige el fichero (está en «Recientes» o en Descargas).';
  }
  toast('Descargada. Adjúntala en WhatsApp con el clip 📎');
}

/** Restaura los datos desde un CSV elegido a mano (con confirmación). */
async function restaurarCopiaCSV() {
  const input = $('#csv-file');
  if (!input) return;
  input.value = '';
  input.click();
}

async function csvElegido() {
  const input = $('#csv-file');
  const estado = $('#csv-estado');
  const fichero = input && input.files && input.files[0];
  if (!fichero) return;
  if (fichero.size > 3 * 1024 * 1024) {
    if (estado) estado.textContent = 'Ese fichero es demasiado grande para una copia de datos.';
    return toast('Fichero demasiado grande.', true);
  }
  let texto = '';
  try { texto = await fichero.text(); }
  catch (e) { return toast('No se ha podido leer el fichero.', true); }

  const pedidos = (texto.match(/^pedidos;/gm) || []).length;
  const productos = (texto.match(/^productos;/gm) || []).length;
  const ajustes = (texto.match(/^ajustes;/gm) || []).length;
  if (pedidos === 0 || productos === 0) {
    if (estado) estado.textContent = 'Ese fichero no parece una copia de datos de MALATO.';
    return toast('Ese fichero no parece una copia de MALATO.', true);
  }
  showConfirm('¿Restaurar los datos desde este CSV?', [
    { label: 'Fichero', value: `${fichero.name} (${(fichero.size / 1024).toFixed(1)} KB)` },
    { label: 'Trae', value: `${pedidos} pedidos · ${productos} productos · ${ajustes} ajustes` },
    { label: 'Aviso', value: 'Se sustituyen TODOS los datos actuales (pedidos, catálogo y ajustes).' },
    { label: 'Red de seguridad', value: 'Antes se guarda una copia de lo que hay ahora.' },
  ], async () => {
    try {
      const r = await api('/api/admin/restaurar-csv', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ csv: texto }),
      });
      toast(`Datos restaurados: ${r.pedidos} pedidos y ${r.productos} productos.`);
      if (estado) {
        estado.textContent = `Restaurado desde ${fichero.name}: ${r.pedidos} pedidos, ${r.productos} productos, ` +
          `${r.lineas} líneas. Lo anterior quedó en ${r.copia_de_seguridad}.`;
      }
      await loadAll();
      await renderCopias();
    } catch (e) {
      if (estado) estado.textContent = e.message;
      toast(e.message, true);
    }
  }, null, 'Restaurar');
}

async function renderHolidays() {
  const list = $('#holidays-list');
  if (!list) return;
  list.innerHTML = '';
  if (holidays.length === 0) {
    list.innerHTML = '<p class="muted">Sin festivos registrados.</p>';
    return;
  }
  holidays.forEach((h) => {
    const div = document.createElement('div');
    div.className = 'op-row';
    div.innerHTML = `
      <span class="op-name">${escapeHtml(etiquetaFestivo(h))}</span>
      <span>
        <button class="btn ghost small" data-edit-holiday="${h.id}">Editar</button>
        <button class="btn ghost small" data-del-holiday="${h.id}">Quitar</button>
      </span>`;
    list.appendChild(div);
  });
  list.querySelectorAll('[data-del-holiday]').forEach((b) => b.addEventListener('click', () => removeHoliday(Number(b.dataset.delHoliday))));
  list.querySelectorAll('[data-edit-holiday]').forEach((b) => b.addEventListener('click', () => editHoliday(Number(b.dataset.editHoliday))));
}

async function addHoliday() {
  const date = $('#holiday-date').value;
  const name = $('#holiday-name').value.trim();
  if (!date || !name) return toast('Indica fecha y nombre del festivo.', true);
  try {
    const data = await api('/api/holidays', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ date, name }),
    });
    holidays = data.holidays;
    $('#holiday-name').value = '';
    renderHolidays();
    toast('Festivo añadido.');
  } catch (e) { toast(e.message, true); }
}

async function editHoliday(id) {
  const h = holidays.find((x) => x.id === id);
  if (!h) return;
  const name = prompt('Nombre del festivo:', h.name);
  if (name === null) return;
  const date = prompt('Fecha (YYYY-MM-DD):', h.date);
  if (date === null) return;
  try {
    const data = await api('/api/holidays/' + id, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ date, name: name.trim() }),
    });
    holidays = data.holidays;
    renderHolidays();
    toast('Festivo actualizado.');
  } catch (e) { toast(e.message, true); }
}

async function removeHoliday(id) {
  if (!confirm('¿Quitar este festivo?')) return;
  try {
    const data = await api('/api/holidays/' + id, { method: 'DELETE' });
    holidays = data.holidays;
    renderHolidays();
    toast('Festivo quitado.');
  } catch (e) { toast(e.message, true); }
}

// ---------- Estadísticas (admin) ----------
function barRow(label, value, max, fmt) {
  const pct = max > 0 ? Math.round((value / max) * 100) : 0;
  const valText = fmt ? fmt(value) : String(value);
  return `
    <div class="bar-row">
      <span class="bar-label" title="${escapeHtml(label)}">${escapeHtml(label)}</span>
      <div class="bar"><div class="bar-fill" style="width:${pct}%"></div></div>
      <span class="bar-val">${escapeHtml(valText)}</span>
    </div>`;
}

/** Flecha y porcentaje de una variación (null = no había con qué comparar). */
function marcaVariacion(pct) {
  if (pct === null || pct === undefined) return '<span class="var nueva">nuevo</span>';
  if (pct === 0) return '<span class="var igual">=</span>';
  const sube = pct > 0;
  const flecha = sube ? '▲' : '▼';
  const clase = sube ? 'sube' : 'baja';
  const signo = pct > 0 ? '+' : '';
  return `<span class="var ${clase}">${flecha} ${signo}${String(pct).replace('.', ',')} %</span>`;
}

function htmlCanales(canales) {
  const lista = Array.isArray(canales) ? canales : [];
  if (lista.length === 0) return '';
  const nombre = (c) => (c === 'web' ? '🌐 Web' : '🏪 Mostrador');
  const max = Math.max(1, ...lista.map((c) => c.orders));
  return `
    <h4>De dónde vienen los pedidos</h4>
    ${lista.map((c) => barRow(`${nombre(c.channel)} (${c.share} %)`, c.orders, max, (v) => `${v} pedidos · ${fmtEuro(c.revenue)}`)).join('')}`;
}

/**
 * Bloque «Visitas al formulario on-line» de Estadísticas: mes actual destacado y la
 * serie mensual (visitas, visitantes únicos, pedidos web y conversión).
 */
async function renderVisitas() {
  const caja = $('#stats-visitas');
  if (!caja) return;
  let v;
  try {
    v = await api('/api/admin/visitas?meses=12');
  } catch (e) {
    caja.innerHTML = '<p class="muted">No se han podido leer las visitas.</p>';
    return;
  }
  const mes = v.actual;
  const num0 = (n) => new Intl.NumberFormat('es-ES').format(Number(n) || 0);
  const MESES_ES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio',
    'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
  const nombreMes = (clave) => {
    const [a, m] = clave.split('-');
    return MESES_ES[Number(m) - 1] + ' ' + a;
  };
  const kpis = [
    { v: num0(mes.visitas), e: 'Visitas este mes', c: '' },
    { v: num0(mes.unicos), e: 'Visitantes únicos', c: 'azul' },
    { v: num0(mes.pedidos), e: 'Pedidos desde la web', c: 'verde' },
    { v: mes.conversion === null ? '—' : String(mes.conversion).replace('.', ',') + ' %', e: 'Conversión', c: 'ambar' },
  ].map((k) => `<div class="kpi ${k.c}"><span class="valor">${escapeHtml(k.v)}</span><span class="etiqueta">${escapeHtml(k.e)}</span></div>`).join('');

  const max = Math.max(1, ...v.meses.map((m) => m.visitas));
  const filas = v.meses.slice().reverse().map((m) => {
    const ancho = Math.round((m.visitas / max) * 100);
    const esActual = m.mes === v.actual.mes;
    return `<tr${esActual ? ' class="visitas-mes-actual"' : ''}>
      <td>${escapeHtml(nombreMes(m.mes))}${esActual ? ' <span class="muted">(en curso)</span>' : ''}</td>
      <td class="num">${num0(m.visitas)}</td>
      <td><span class="visitas-barra" style="width:${ancho}%"></span></td>
      <td class="num">${num0(m.unicos)}</td>
      <td class="num">${num0(m.pedidos)}</td>
      <td class="num">${m.conversion === null ? '—' : String(m.conversion).replace('.', ',') + ' %'}</td>
    </tr>`;
  }).join('');

  const idiomas = v.porIdioma.map((x) => `${x.idioma.toUpperCase()}: ${num0(x.visitas)}`).join(' · ') || '—';
  caja.innerHTML = `
    <div class="kpis">${kpis}</div>
    <div class="tabla-scroll">
      <table class="products">
        <thead><tr><th>Mes</th><th class="num">Visitas</th><th></th><th class="num">Únicos</th><th class="num">Pedidos web</th><th class="num">Conversión</th></tr></thead>
        <tbody>${filas}</tbody>
      </table>
    </div>
    <p class="muted">Idioma de las visitas de este mes · ${escapeHtml(idiomas)}</p>`;
}

async function renderStats() {
  const fromInput = $('#stats-from');
  const toInput = $('#stats-to');
  const body = $('#stats-body');
  if (!fromInput || !toInput || !body) return;
  if (!fromInput.value) fromInput.value = todayISO().slice(0, 8) + '01';
  if (!toInput.value) toInput.value = todayISO();
  const from = fromInput.value;
  const to = toInput.value;

  let st;
  try {
    st = await api(`/api/admin/stats?from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}`);
  } catch (e) {
    body.innerHTML = '<p class="muted">No hay datos disponibles para este rango.</p>';
    return;
  }
  if (!st.summary.orders) {
    body.innerHTML = '<p class="muted">Todavía no hay pedidos entre ' + escapeHtml(st.from) + ' y ' + escapeHtml(st.to) + '.</p>';
    return;
  }

  const maxUnits = Math.max(1, ...st.products.map((p) => p.units));
  const maxTime = Math.max(1, ...st.pickup_times.map((t) => t.count));
  const maxCust = Math.max(1, ...st.customers.map((c) => c.orders));

  // Ranking de días del mes por ventas (de más a menos).
  const ranking = st.by_day.slice().sort((a, b) => b.revenue - a.revenue);
  const maxRank = Math.max(1, ...ranking.map((d) => d.revenue));
  const rankHtml = ranking
    .map((d, i) => {
      const tag = i === 0 ? ' 🥇' : i === ranking.length - 1 && ranking.length > 1 ? ' 🥉' : '';
      return barRow(`${i + 1}. ${d.day_name} ${fmtDate(d.date)}${tag}`, d.revenue, maxRank, (v) => fmtEuro(v));
    })
    .join('');

  body.innerHTML = `
    <div class="stat-grid">
      <div class="stat"><span class="stat-val">${st.summary.orders}</span><span class="stat-lbl">Pedidos</span></div>
      <div class="stat"><span class="stat-val">${fmtEuro(st.summary.revenue)}</span><span class="stat-lbl">Facturación</span></div>
      <div class="stat"><span class="stat-val">${fmtEuro(st.summary.avg_order)}</span><span class="stat-lbl">Gasto medio / pedido</span></div>
    </div>
    ${htmlCanales(st.canales)}

    ${st.mode ? `
    <div class="stat mode-box">
      <span class="stat-lbl">Pedido más habitual (moda)</span>
      <div class="mode-label">${escapeHtml(st.mode.label)}</div>
      <span class="stat-lbl">${st.mode.count} pedido(s) · ${st.mode.share}% del total</span>
    </div>` : ''}

    <h4>Ranking de días por ventas 🥇 más · 🥉 menos</h4>
    ${rankHtml}

    <h4>Productos más vendidos</h4>
    ${st.products.map((p) => barRow(p.name, p.units, maxUnits, (v) => v + ' uds · ' + fmtEuro(p.revenue))).join('')}

    <h4>Horas de recogida</h4>
    ${st.pickup_times.map((t) => barRow(t.label, t.count, maxTime)).join('') || '<p class="muted">Sin datos.</p>'}

    <h4>Sábado vs domingo</h4>
    <div class="stat-grid">
      ${st.weekend.map((w) => `
        <div class="stat"><span class="stat-val">${w.orders}</span><span class="stat-lbl">${w.label} · ${fmtEuro(w.revenue)}</span></div>`).join('')}
    </div>

    <h4>Clientes más frecuentes</h4>
    ${st.customers.map((c) => barRow(c.who, c.orders, maxCust, (v) => v + ' · ' + fmtEuro(c.revenue))).join('')}

    <h4>Ranking de operadoras</h4>
    ${st.operators.map((o) => barRow(o.name, o.orders, maxCust, (v) => v + ' · ' + fmtEuro(o.revenue))).join('')}
  `;
}

// Muestra en Administración el resumen (stock y pedidos) del día seleccionado.
async function renderAdmin() {
  const adminCard = $('#admin-day');
  const date = adminViewDate || day.date || todayISO();
  const dateInput = $('#admin-view-date');
  if (dateInput) dateInput.value = date;
  // Si se cambia de día/vista mientras estaba abierto algún diálogo, se cierra.
  $('#modify-stock').classList.add('hidden');
  $('#modify-min').classList.add('hidden');
  modifyMinState = null;

  let summary;
  try {
    summary = await api('/api/admin/summary?date=' + date);
  } catch (e) {
    return toast(e.message, true);
  }

  // La jornada se crea automáticamente con el stock por defecto, así que
  // siempre hay resumen que mostrar.
  adminCard.classList.remove('hidden');

  $('#summary-title').textContent = 'Jornada · ' + fmtDayName(date) + ' ' + fmtDate(date);
  $('#summary-date').textContent = 'Fecha: ' + date;
  $('#stat-orders').textContent = summary.order_count;
  $('#stat-revenue').textContent = fmtEuro(summary.revenue);

  const tbody = $('#admin-stock');
  tbody.innerHTML = '';
  // Solo Asador en el stock de la jornada (los panes no tienen stock).
  summary.stock.filter((s) => s.category === 'asador').forEach((s) => {
    const sold = s.initial_qty - s.remaining_qty;
    const tr = document.createElement('tr');
    // La primera columna es el stock mínimo (informativa; se cambia en «Modificar Mínimo»).
    tr.innerHTML = `
      <td class="num min-cell" title="Stock mínimo: se cambia con el botón «Modificar Mínimo»">${Number(s.min_stock) || 0}</td>
      <td>${s.name}</td>
      <td class="num">${s.initial_qty}</td>
      <td class="num">${s.remaining_qty}</td>
      <td class="num">${sold}</td>`;
    tbody.appendChild(tr);
  });

}

// ---------- Modificar Stock (ajustar el disponible del día) ----------
let modifyStockState = null; // { date, rows: [{ product_id, name, real, delta }] }

// Abre el módulo "Modificar Stock". Se usa desde Administración y desde Cocina
// (sin clave de acceso). dateOverride permite abrir un día concreto (Cocina).
// Filas del diálogo "Modificar Stock": nombre, stock inicial (con el que empezó la
// jornada: el stock por defecto de esa fecha), stock real disponible y el ajuste.
function filasModificarStock(stock) {
  return (stock || [])
    .filter((s) => s.category === 'asador')
    .map((s) => ({
      product_id: s.product_id,
      name: s.name,
      inicial: s.initial_qty,
      real: s.remaining_qty,
      delta: 0,
    }));
}

/** Ajustes que dejan un producto a 0 (agotado). Se piden confirmar aparte. */
function ajustesQueDejanA0(rows) {
  return (rows || []).filter((r) =>
    Number(r.delta) !== 0 && Number(r.real) + Number(r.delta) === 0 && Number(r.real) > 0);
}

/** Operadora por defecto para el modal de stock (sin depender de otras funciones). */
function operadoraStockPorDefecto() {
  try {
    if (typeof operadoraPorDefecto === 'function') {
      const n = operadoraPorDefecto();
      if (n) return n;
    }
  } catch (e) { /* si no existe, se usa el respaldo */ }
  return (operators && operators[0] && operators[0].name) || '';
}

/** Rellena el desplegable «Lo ajusta» del modal de stock. */
function pintarOperadoraStock() {
  const sel = $('#modify-stock-op');
  if (!sel) return;
  let guardada = '';
  try { guardada = localStorage.getItem('malato-op-stock') || ''; } catch (e) { /* sin almacén */ }
  sel.innerHTML = (operators || [])
    .map((o) => `<option value="${escapeHtml(o.name)}">${escapeHtml(o.name)}</option>`).join('')
    || '<option value="">(sin operadoras)</option>';
  const existe = (operators || []).some((o) => o.name === guardada);
  const def = existe ? guardada : operadoraStockPorDefecto();
  if (def) sel.value = def;
  sel.onchange = () => { try { localStorage.setItem('malato-op-stock', sel.value); } catch (e) { /* nada */ } };
}

/** Muestra los últimos cambios de stock del día (auditoría del servidor). */
async function cargarAuditoriaStock(fecha) {
  const caja = $('#modify-stock-audit');
  if (!caja) return;
  caja.textContent = '';
  try {
    const r = await api('/api/admin/stock-audit?date=' + encodeURIComponent(fecha) + '&limit=8');
    const lista = (r && r.audit) || [];
    if (!lista.length) { caja.textContent = 'Sin cambios de stock registrados en este día.'; return; }
    caja.innerHTML = '<b>Últimos cambios de stock de este día</b>' + lista.map((a) =>
      '<div class="confirm-row"><span>' + escapeHtml(a.at + ' · ' + (a.producto || '') + ' · ' + (a.tipo || '')) +
      (a.operador ? ' · ' + escapeHtml(a.operador) : '') + '</span>' +
      '<strong>' + escapeHtml((a.antes === null || a.antes === undefined ? '—' : String(a.antes)) + ' → ' + String(a.despues)) +
      '</strong></div>').join('');
  } catch (e) { caja.textContent = ''; }
}

async function openModifyStock(dateOverride) {
  const date = dateOverride || adminViewDate || day.date || todayISO();
  let cur;
  try {
    cur = await api('/api/day/current?date=' + date);
  } catch (e) {
    return toast(e.message, true);
  }
  if (!cur.open) {
    return toast('Ese día no tiene la jornada iniciada. Iníciala antes de modificar el stock.', true);
  }
  modifyStockState = { date: cur.date, rows: filasModificarStock(cur.stock) };

  $('#modify-stock-date').textContent = 'Jornada · ' + fmtDayName(cur.date) + ' ' + fmtDate(cur.date);
  pintarOperadoraStock();
  renderModifyStock();
  $('#modify-stock').classList.remove('hidden');
  cargarAuditoriaStock(cur.date);
}

function renderModifyStock() {
  const st = modifyStockState;
  const tbody = $('#modify-stock-rows');
  tbody.innerHTML = '';
  st.rows.forEach((r, idx) => {
    const res = r.real + r.delta;
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td>${escapeHtml(r.name)}</td>
      <td class="num modify-inicial">${Number.isFinite(r.inicial) ? r.inicial : '—'}</td>
      <td class="num modify-real">${r.real}</td>
      <td class="num modify-adjust">
        <button type="button" class="btn ghost small" data-minus="${idx}" ${r.delta <= -r.real ? 'disabled' : ''}>−</button>
        <span class="modify-delta">${r.delta > 0 ? '+' + r.delta : r.delta}</span>
        <button type="button" class="btn ghost small" data-plus="${idx}">+</button>
      </td>
      <td class="num modify-result">${res}</td>`;
    tbody.appendChild(tr);
  });
  tbody.querySelectorAll('[data-minus]').forEach((b) => {
    b.addEventListener('click', () => { modifyStockState.rows[Number(b.dataset.minus)].delta--; renderModifyStock(); });
  });
  tbody.querySelectorAll('[data-plus]').forEach((b) => {
    b.addEventListener('click', () => { modifyStockState.rows[Number(b.dataset.plus)].delta++; renderModifyStock(); });
  });
}

function closeModifyStock() {
  $('#modify-stock').classList.add('hidden');
  modifyStockState = null;
}

// Guarda los ajustes con confirmación previa.
async function saveModifyStock() {
  const st = modifyStockState;
  if (!st) return;
  const adjustments = st.rows.filter((r) => r.delta !== 0).map((r) => ({ product_id: r.product_id, delta: r.delta }));
  if (adjustments.length === 0) return toast('No has hecho ningún ajuste.', true);

  const resumen = st.rows.filter((r) => r.delta !== 0).map((r) => ({
    label: r.name,
    value: `${r.real} → ${r.real + r.delta} ${r.delta > 0 ? '(+' + r.delta + ')' : '(' + r.delta + ')'}`,
  }));
  const selOp = $('#modify-stock-op');
  const operador = (selOp && selOp.value) || operadoraStockPorDefecto();
  const ceros = ajustesQueDejanA0(st.rows);

  const guardar = async () => {
    try {
      await api('/api/day/stock', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ date: st.date, adjustments, operator_name: operador }),
      });
      modifyStockState = null;
      toast('Stock del día actualizado.');
      // Se refrescan todas las vistas afectadas (Cocina, Administración, pedido…).
      await refrescarTrasCambio();
    } catch (e) {
      toast(e.message, true);
    }
  };
  // Cancelar en cualquier paso: se recupera el modal con los ajustes que había.
  const restaurar = () => {
    if (modifyStockState) {
      renderModifyStock();
      $('#modify-stock').classList.remove('hidden');
    }
  };

  // Se oculta el modal de stock mientras se confirma (evita solapamiento).
  $('#modify-stock').classList.add('hidden');

  // Si algún producto se queda a 0 (agotado), se avisa y se confirma aparte
  // ANTES del resumen normal: dejar el pollo a 0 el sábado no es un ajuste más.
  if (ceros.length) {
    showConfirm('Vas a dejar productos a 0 (agotado)',
      ceros.map((r) => ({ label: r.name, value: `${r.real} → 0 disponibles` })),
      () => { showConfirm('Actualizar stock día', resumen, guardar, restaurar); },
      restaurar);
    return;
  }
  showConfirm('Actualizar stock día', resumen, guardar, restaurar);
}

// ---------- Dirección de la Pi en la red (Administración) ----------

// HTML con las direcciones de la Pi: la del comercio (para los terminales) y la
// de Tailscale (para entrar desde fuera). Función pura, para poder probarla.
function htmlDirecciones(info) {
  if (!info || !info.local) {
    return '<p class="muted">No se ha podido leer la dirección de red de la Pi.</p>';
  }
  const puerto = info.port || 8080;
  const donde = info.interfaz === 'eth0' ? 'cable' : 'WiFi';
  let html = `<div class="dir-linea">
      <span class="dir-etq">Terminales del local${info.interfaz ? ` (${donde})` : ''}</span>
      <code class="dir-ip">http://${escapeHtml(info.local)}:${puerto}</code>
    </div>`;
  if (info.tailscale) {
    html += `<div class="dir-linea">
      <span class="dir-etq">Desde fuera (Tailscale, no cambia)</span>
      <code class="dir-ip">http://${escapeHtml(info.tailscale)}:${puerto}</code>
    </div>`;
  }
  return html;
}

// Pinta el bloque con la dirección de la Pi (se llama al abrir Administración).
async function renderInfoRed() {
  const box = $('#admin-red');
  if (!box) return;
  try {
    box.innerHTML = htmlDirecciones(await api('/api/info'));
  } catch (e) {
    box.innerHTML = '<p class="muted">No se ha podido leer la dirección de red de la Pi.</p>';
  }
}

// ---------- Catálogo / precios (admin) ----------

// Fila del catálogo: nombre, precio y acciones. «Editar» está disponible en las
// DOS categorías (Asador y Panadería), igual que «Quitar».
function filaProductoAdmin(p) {
  return `
    <tr>
      <td>${escapeHtml(p.name)}</td>
      <td class="num nowrap">${fmtEuro(precioBase(p))}</td>
      <td class="num actions">
        <button class="btn ghost small" data-edit-product="${p.id}">Editar</button>
        <button class="btn ghost small" data-del-product="${p.id}">Quitar</button>
      </td>
    </tr>`;
}

function renderProductsAdmin() {
  const tbody = $('#products-rows');
  if (!tbody) return;
  const hint = $('#products-hint');
  if (hint) {
    hint.textContent = catAdminTab === 'panaderia'
      ? 'Productos de Panadería (independientes del Asador). Crear, editar nombre/precio base o quitar. El precio de venta de los panes con tarifa se calcula por la fecha de recogida (D-429); aquí se edita el precio base del catálogo.'
      : 'Productos del Asador. Añadir o quitar, y editar nombre/precio desde «Editar» (el precio no se cambia desde la lista). Un producto con pedidos no se puede quitar.';
  }
  // Estado visual de las pestañas.
  document.querySelectorAll('.cat-tab').forEach((b) => b.classList.toggle('active', b.dataset.cat === catAdminTab));

  tbody.innerHTML = products
    .filter((p) => p.category === catAdminTab)
    .map(filaProductoAdmin)
    .join('');

  tbody.querySelectorAll('[data-del-product]').forEach((btn) => {
    btn.addEventListener('click', () => removeProduct(Number(btn.dataset.delProduct)));
  });
  tbody.querySelectorAll('[data-edit-product]').forEach((btn) => {
    btn.addEventListener('click', () => editProduct(Number(btn.dataset.editProduct)));
  });
}

function switchCatTab(cat) {
  catAdminTab = cat === 'panaderia' ? 'panaderia' : 'asador';
  renderProductsAdmin();
}

async function editProduct(id) {
  const p = products.find((x) => x.id === id);
  if (!p) return;
  const name = prompt('Nombre del producto:', p.name);
  if (name === null) return;
  // Se edita el precio BASE (el de products.price). En los panes con tarifa, el
  // precio de venta que se cobra es el de la tarifa de la fecha de recogida.
  const priceRaw = prompt('Precio (€):', String(precioBase(p)));
  if (priceRaw === null) return;
  const price = Number(priceRaw);
  if (!name.trim()) return toast('El nombre es obligatorio.', true);
  if (!Number.isFinite(price) || price < 0) return toast('Precio no válido.', true);
  try {
    const data = await api('/api/products/' + id, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name: name.trim(), price, category: p.category }),
    });
    products = products.map((x) => (x.id === data.product.id ? data.product : x));
    await refrescarTrasCambio();
    toast('Producto actualizado.');
  } catch (e) {
    toast(e.message, true);
    showErr('loadAll: ' + e.message);
  }
}

async function addProduct() {
  const name = $('#new-product-name').value.trim();
  const price = Number($('#new-product-price').value);
  if (!name) return toast('Escribe el nombre del producto.', true);
  if (!Number.isFinite(price) || price < 0) return toast('Precio no válido.', true);
  try {
    const data = await api('/api/products', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, price, category: catAdminTab }),
    });
    products = data.products;
    $('#new-product-name').value = '';
    $('#new-product-price').value = '';
    await refrescarTrasCambio();
    toast('Producto añadido.');
  } catch (e) {
    toast(e.message, true);
    showErr('loadAll: ' + e.message);
  }
}

async function removeProduct(id) {
  if (!confirm('¿Quitar este producto del catálogo?')) return;
  try {
    const data = await api('/api/products/' + id, { method: 'DELETE' });
    products = data.products;
    await refrescarTrasCambio();
    toast('Producto quitado.');
  } catch (e) {
    toast(e.message, true);
    showErr('loadAll: ' + e.message);
  }
}


// ---------- Listado de pedidos (admin) ----------
const ORDER_STATES = ['ENCARGADO', 'COBRADO', 'ENTREGADO'];
const STATE_LABELS = { ENCARGADO: 'Pedido', COBRADO: 'Pagado', ENTREGADO: 'Entregado' };

async function removeOrder(id) {
  const o = (lastOrdersView || []).find((x) => x.id === id);
  const info = o ? `${o.order_number} · ${o.name}` : 'este pedido';
  if (!confirm(`¿Seguro que quieres borrar el pedido ${info}? Se devolverá su stock al día.`)) return;
  try {
    await api('/api/orders/' + id, { method: 'DELETE' });
    toast('Pedido borrado.');
    renderOrdersView();
    refreshDay();
  } catch (e) { toast(e.message, true); }
}

let lastOrdersView = [];

async function renderOrdersView() {
  const body = $('#orders-view-body');
  const dateInput = $('#orders-date');
  if (!body) return;
  const date = dateInput.value || adminViewDate || day.date || todayISO();
  dateInput.value = date;

  let data;
  try {
    data = await api('/api/orders?date=' + date);
  } catch (e) { body.innerHTML = '<p class="muted">No hay datos para este día.</p>'; return; }

  const orders = data.orders || [];
  lastOrdersView = orders;
  body.innerHTML = '';
  if (orders.length === 0) {
    body.innerHTML = '<p class="muted">No hay pedidos para este día.</p>';
    return;
  }
  orders.forEach((o) => {
    window.__orders[o.id] = o;
    const div = document.createElement('div');
    const cls = o.state === 'ENTREGADO' ? 'order order-green' : o.state === 'COBRADO' ? 'order order-orange' : 'order';
    div.className = cls;
    const items = (o.items || []).map((i) => `${i.qty} ${i.name}`).join(' / ');
    const opts = ORDER_STATES.map((st) => `<option value="${st}" ${o.state === st ? 'selected' : ''}>${STATE_LABELS[st]}</option>`).join('');
    div.innerHTML = `
      <div class="order-main">
        <div>
          <div class="onum">${o.order_number}</div>
          <div class="ometa">${escapeHtml(o.name)}${o.phone ? ' · ' + escapeHtml(o.phone) : ''} · ${escapeHtml(o.operator_name || '—')} · ${escapeHtml(fmtPickup(o.pickup_date, o.pickup_time))}${o.observation ? ' · 📝 ' + escapeHtml(o.observation) : ''}</div>
        </div>
        <div class="ototal">${fmtEuro(o.total)}</div>
        <div class="oactions">
          <select class="order-state" data-state-order="${o.id}">${opts}</select>
          <button class="btn ghost small danger" data-del-order="${o.id}">Borrar</button>
        </div>
      </div>
      <div class="order-items">${escapeHtml(items)}</div>`;
    body.appendChild(div);
  });
  body.querySelectorAll('[data-del-order]').forEach((b) => {
    b.addEventListener('click', () => removeOrder(Number(b.dataset.delOrder)));
  });
  body.querySelectorAll('[data-state-order]').forEach((sel) => {
    sel.addEventListener('change', async () => {
      try {
        await api('/api/orders/' + sel.dataset.stateOrder + '/state', {
          method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ to: sel.value }),
        });
        toast('Estado actualizado.');
        renderOrdersView();
      } catch (e) { toast(e.message, true); }
    });
  });
}

function printOrdersPdf() {
  const orders = lastOrdersView || [];
  if (orders.length === 0) return toast('No hay pedidos para imprimir.', true);
  const date = $('#orders-date').value || todayISO();
  const origin = window.location.origin;

  // Resumen
  const asador = products.filter((p) => p.category === 'asador');
  const entregadas = {};
  asador.forEach((p) => (entregadas[p.id] = 0));
  const totalCobrado = orders
    .filter((o) => o.state === 'COBRADO' || o.state === 'ENTREGADO')
    .reduce((a, o) => a + o.total, 0);
  orders.forEach((o) => {
    if (o.state === 'ENTREGADO') {
      (o.items || []).forEach((i) => {
        if (entregadas[i.product_id] !== undefined) entregadas[i.product_id] += i.qty;
      });
    }
  });
  const resumenEntregados = asador
    .map((p) => `${entregadas[p.id]} ${pluralProducto(p.name, entregadas[p.id])}`)
    .join(' / ');

  const rows = orders.map((o) => {
    const items = (o.items || []).map((i) => `${i.qty} ${i.name}`).join(' / ');
    return `<tr><td>${escapeHtml(o.order_number)}</td><td>${escapeHtml(o.name)}</td><td>${escapeHtml(o.pickup_time)}</td><td>${escapeHtml(items)}</td><td>${fmtEuro(o.total)}</td><td>${STATE_LABELS[o.state] || o.state}</td></tr>`;
  }).join('');

  const w = window.open('', '_blank');
  if (!w) return toast('Permite ventanas emergentes para el PDF.', true);
  w.document.write(`<!DOCTYPE html><html><head><meta charset="utf-8"><title>Pedidos ${date}</title>
  <style>
    @page { size: A4 landscape; margin: 10mm; }
    body { font-family: Arial, sans-serif; padding: 10px; }
    .header { display: flex; align-items: center; gap: 14px; margin-bottom: 12px; }
    .header img { height: 44px; }
    .header h2 { margin: 0; }
    .resumen { border: 1px solid #ccc; border-radius: 6px; padding: 10px; margin-bottom: 12px; font-size: 14px; }
    .resumen div { margin: 2px 0; }
    table { border-collapse: collapse; width: 100%; font-size: 13px; }
    th, td { border: 1px solid #999; padding: 6px; text-align: left; }
    th { background: #eee; }
  </style>
  </head><body>
    <div class="header">
      <img src="${origin}/logo.svg" alt="MALATO">
      <h2>Pedidos del día ${date}</h2>
    </div>
    <div class="resumen">
      <div><strong>Nº de pedidos:</strong> ${orders.length}</div>
      <div><strong>Total cobrado:</strong> ${fmtEuro(totalCobrado)}</div>
      <div><strong>Entregados:</strong> ${escapeHtml(resumenEntregados)}</div>
    </div>
    <table>
      <thead><tr><th>Nº</th><th>Cliente</th><th>Hora</th><th>Productos</th><th>Total</th><th>Estado</th></tr></thead>
      <tbody>${rows}</tbody>
    </table>
    <script>window.onload=function(){window.print();}</script>
  </body></html>`);
  w.document.close();
}

// ---------- Vistas de Administración ----------
// La principal, los «Pedidos del día» y las «Estadísticas» son tres bloques
// hermanos y solo se ve uno: si no se ocultan los otros, al abrir Estadísticas
// seguía a la vista la tabla de pedidos del día.
function mostrarVistaAdmin(cual) {
  ['admin-main', 'orders-view', 'stats-view', 'visitas-view', 'comparativas-view', 'compra-view'].forEach((id) => {
    const el = $('#' + id);
    if (el) el.classList.toggle('hidden', id !== cual);
  });
}

function openOrdersView() {
  mostrarVistaAdmin('orders-view');
  renderOrdersView();
}
function closeOrdersView() {
  mostrarVistaAdmin('admin-main');
}

// ---------- COBRO ----------
/**
 * Orden de los pedidos en la pantalla de Cobro: primero los que quedan por cobrar
 * (por hora de recogida) y al final los ya cobrados o entregados, que salen
 * tachados. Así lo que hay que cobrar está siempre arriba a la vista.
 */
function ordenCobro(pedidos) {
  const yaCobrado = (o) => (o.state === 'COBRADO' || o.state === 'ENTREGADO' ? 1 : 0);
  return (pedidos || []).slice().sort((a, b) => {
    const grupo = yaCobrado(a) - yaCobrado(b);
    if (grupo !== 0) return grupo;                      // pendientes primero
    return timeToMin(a.pickup_time) - timeToMin(b.pickup_time); // y por hora de recogida
  });
}

async function renderCobro() {
  const body = $('#cobro-body');
  const dateInput = $('#cobro-date');
  if (!body) return;
  const date = dateInput.value || day.date || todayISO();
  dateInput.value = date;
  refreshCalBtn('cobro-date');
  let data;
  try { data = await api('/api/orders?date=' + date); }
  catch (e) { body.innerHTML = '<p class="muted">No hay datos para este día.</p>'; return; }

  const orders = ordenCobro(data.orders);
  body.innerHTML = '';
  if (orders.length === 0) { body.innerHTML = '<p class="muted">No hay pedidos para este día.</p>'; return; }

  orders.forEach((o) => {
    const items = (o.items || []).map((i) => `${i.qty} ${i.name}`).join(' / ');
    const paid = o.state === 'COBRADO';
    const done = o.state === 'ENTREGADO';
    const editable = !done; // se pueden editar Pedido y Pagado; no los entregados
    const div = document.createElement('div');
    div.className = 'cobro-row' + (paid || done ? ' cobro-done' : '');
    div.innerHTML = `
      <input type="checkbox" data-paid="${o.id}" ${paid ? 'checked' : ''} ${done ? 'disabled' : ''}>
      <span class="cobro-num">${escapeHtml(String(o.order_number).split('-').pop())}</span>
      <span class="flex">
        <span class="cobro-main">${escapeHtml(o.name)}${o.phone ? ' · ' + escapeHtml(o.phone) : ''} <span class="muted">${escapeHtml(o.pickup_time)}</span> — ${escapeHtml(items)}</span>
        ${o.observation ? `<span class="cobro-obs">📝 ${escapeHtml(o.observation)}</span>` : ''}
      </span>
      <span class="cobro-total">${fmtEuro(o.total)}</span>
      ${o.channel === 'web' ? '<span class="badge-web" title="Pedido hecho en el formulario online">🌐 WEB</span>' : ''}
      ${editable ? `<button class="btn ghost small" data-edit-order="${o.id}">Cambiar</button>` : ''}
      <button class="btn ghost small" data-cancel-order="${o.id}" title="Anular el pedido (devuelve el stock)">Anular</button>`;
    body.appendChild(div);
  });
  body.querySelectorAll('[data-edit-order]').forEach((b) => {
    b.addEventListener('click', () => openEditOrder(Number(b.dataset.editOrder)));
  });
  // Anular un pedido (por ejemplo, un pedido web que el cliente cancela por
  // teléfono): se borra y se devuelve el stock, así el hueco queda libre otra vez.
  body.querySelectorAll('[data-cancel-order]').forEach((b) => {
    b.addEventListener('click', () => {
      const o = orders.find((x) => String(x.id) === b.dataset.cancelOrder);
      if (!o) return;
      showConfirm('¿Anular este pedido?', [
        { label: 'Cliente', value: o.name },
        { label: 'Pedido', value: o.order_number },
        { label: 'Recogida', value: fmtPickup(o.pickup_date, o.pickup_time) },
        { label: 'Total', value: fmtEuro(o.total) },
      ], async () => {
        try {
          await api('/api/orders/' + o.id, { method: 'DELETE' });
          toast('Pedido anulado. El stock vuelve a estar disponible.');
          renderCobro();
          refreshDay();
        } catch (e) { toast(e.message, true); }
      }, null, 'Anular pedido');
    });
  });
  body.querySelectorAll('[data-paid]').forEach((cb) => {
    cb.addEventListener('change', async () => {
      // Marcar cobrado o desactivar cobro (vuelve a ENCARGADO).
      if (!cb.checked) {
        if (!confirm('¿Seguro que quieres desactivar?')) { cb.checked = true; return; }
      }
      const to = cb.checked ? 'COBRADO' : 'ENCARGADO';
      try {
        await api('/api/orders/' + cb.dataset.paid + '/state', {
          method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ to }),
        });
        renderCobro();
      } catch (e) { toast(e.message, true); renderCobro(); }
    });
  });
}

// ---------- EDITAR PEDIDO (no pagado) desde Cobro ----------
let editingOrder = null;   // pedido completo que se está editando
let editingAvail = {};     // product_id -> unidades disponibles al editar
let editingProducts = [];  // catálogo con la tarifa de la fecha de recogida del pedido (D-429)
let editingUnit = {};      // product_id -> precio que ya tiene la línea (el servidor lo conserva)

function closeEditModal() {
  $('#edit-modal').classList.add('hidden');
  editingOrder = null;
  editingAvail = {};
  editingProducts = [];
  editingUnit = {};
}

async function openEditOrder(orderId) {
  let o;
  try {
    const data = await api('/api/orders/' + orderId);
    o = data.order;
  } catch (e) { return toast(e.message, true); }
  if (!o) return toast('Pedido no disponible.', true);
  // 'PENDING' era el estado por defecto en bases antiguas: equivale a ENCARGADO.
  if (o.state === 'PENDING') o.state = 'ENCARGADO';
  if (o.state !== 'ENCARGADO' && o.state !== 'COBRADO') {
    return toast('Este pedido ya está entregado: no se puede editar.', true);
  }
  editingOrder = o;
  editingAvail = {};

  // Stock restante del día (para poner límites al Asador). El pedido actual ya
  // descontó su stock, así que lo que se puede pedir = lo que queda + lo suyo.
  let stock = [];
  // Catálogo y stock de la FECHA DE RECOGIDA del pedido: los panes se muestran
  // con la tarifa de esa fecha (D-429), no con la de hoy.
  const fechaPedido = o.pickup_date || todayISO();
  try {
    const [cur, catalogo] = await Promise.all([
      api('/api/day/current?date=' + encodeURIComponent(fechaPedido)),
      api('/api/products?date=' + encodeURIComponent(fechaPedido)),
    ]);
    stock = cur.stock || [];
    editingProducts = catalogo.products || products.slice();
  } catch (e) {
    stock = [];
    editingProducts = products.slice();
  }
  // Las líneas que ya estaban en el pedido conservan su precio original; las
  // nuevas usan el de la fecha de recogida. Se refleja igual que el servidor.
  editingUnit = {};
  (o.items || []).forEach((i) => {
    if (!(i.product_id in editingUnit)) editingUnit[i.product_id] = Number(i.unit_price);
  });
  const qtyInOrder = {};
  (o.items || []).forEach((i) => { qtyInOrder[i.product_id] = (qtyInOrder[i.product_id] || 0) + i.qty; });
  stock.forEach((s) => {
    if (s.category !== 'asador') return;
    editingAvail[s.product_id] = (s.remaining_qty || 0) + (qtyInOrder[s.product_id] || 0);
  });

  // Hora actual del pedido (HH:MM) para precargar los selects.
  const [hh = '13', mm = '00'] = String(o.pickup_time || '13:00').split(':');
  const hours = [11, 12, 13, 14].map((h) => `<option value="${h}" ${String(h) === hh ? 'selected' : ''}>${h}</option>`).join('');
  const mins = ['00', '15', '30', '45'].map((m) => `<option value="${m}" ${m === mm ? 'selected' : ''}>${m}</option>`).join('');

  const asador = editingProducts.filter((p) => p.category === 'asador');
  const panaderia = editingProducts.filter((p) => p.category === 'panaderia');
  const row = (p) => {
    const cur = qtyInOrder[p.id] || 0;
    const precio = (p.id in editingUnit) ? editingUnit[p.id] : p.price;
    const avail = p.category === 'asador' ? (editingAvail[p.id] || 0) : '';
    const maxAttr = p.category === 'asador' ? `max="${editingAvail[p.id] || 0}"` : '';
    const disp = p.category === 'asador' ? (editingAvail[p.id] ?? 0) : '—';
    return `<tr>
      <td>${escapeHtml(p.name)}</td>
      <td class="num">${fmtEuro(precio)}</td>
      <td class="num">${p.category === 'asador' ? disp : '—'}</td>
      <td class="num"><input type="number" min="0" step="1" inputmode="numeric" value="${cur}" data-eqty="${p.id}" ${maxAttr} ${p.category === 'asador' && (editingAvail[p.id] || 0) <= 0 ? 'disabled' : ''}></td>
    </tr>`;
  };

  $('#edit-title').textContent = `Editar pedido ${o.order_number}`;
  $('#edit-sub').textContent = `${o.name}${o.phone ? ' · ' + o.phone : ''} · recogida ${fmtDayName(o.pickup_date)} ${fmtDate(o.pickup_date)}`;
  // Si el pedido ya está Pagado, se avisa de la regla del estado al cambiar el total.
  const paidNote = $('#edit-paid-note');
  if (paidNote) {
    if (o.state === 'COBRADO') {
      paidNote.textContent = 'Este pedido ya está Pagado. Si cambia el total, volverá a estado "Pedido" para volver a cobrarlo.';
      paidNote.classList.remove('hidden');
    } else paidNote.classList.add('hidden');
  }
  $('#edit-stock-warn').classList.add('hidden');
  $('#edit-body').innerHTML = `
    <label>Hora de recogida
      <div class="time-split">
        <select id="edit-hour">${hours}</select>
        <span>:</span>
        <select id="edit-minute">${mins}</select>
      </div>
    </label>
    <table class="products">
      <thead><tr><th>Producto</th><th class="num">Precio</th><th class="num">Disponible</th><th class="num">Cantidad</th></tr></thead>
      <tbody>
        ${asador.map(row).join('')}
        ${panaderia.length ? '<tr class="kt-group"><td colspan="4">Panadería</td></tr>' : ''}
        ${panaderia.map(row).join('')}
      </tbody>
    </table>
    <div class="obs-row">
      <input type="text" id="edit-observation" class="obs-input" placeholder="Observaciones" value="${escapeHtml(o.observation || '')}">
    </div>
    <div class="totals-grand">
      <span class="tg-label">Total</span>
      <span id="edit-total" class="total"></span>
    </div>`;

  $('#edit-body').querySelectorAll('input[data-eqty]').forEach((inp) => inp.addEventListener('input', recalcEdit));
  recalcEdit();
  // Empieza siempre en el paso 1 (formulario); el paso 2 (confirmación) aparece al pulsar Guardar.
  $('#edit-step-form').classList.remove('hidden');
  $('#edit-step-confirm').classList.add('hidden');
  $('#edit-modal').classList.remove('hidden');
}

function recalcEdit() {
  if (!editingOrder) return;
  let total = 0;
  const byId = {};
  editingProducts.forEach((p) => (byId[p.id] = p));
  products.forEach((p) => { if (!byId[p.id]) byId[p.id] = p; });
  const detail = [];
  document.querySelectorAll('#edit-body input[data-eqty]').forEach((inp) => {
    const qty = Math.max(0, parseInt(inp.value || '0', 10) || 0);
    const p = byId[Number(inp.dataset.eqty)];
    if (!p || qty <= 0) return;
    const unit = (p.id in editingUnit) ? editingUnit[p.id] : p.price;
    total += qty * unit;
    detail.push(`${qty} ${escapeHtml(p.name)}`);
  });
  const el = $('#edit-total');
  if (el) el.textContent = fmtEuro(total);
  const warn = $('#edit-stock-warn');
  // Aviso si se pide más Asador del disponible (el servidor también lo rechaza).
  let over = false;
  document.querySelectorAll('#edit-body input[data-eqty]').forEach((inp) => {
    const qty = Math.max(0, parseInt(inp.value || '0', 10) || 0);
    const pid = Number(inp.dataset.eqty);
    const p = byId[pid];
    if (!p || p.category !== 'asador') return;
    const avail = editingAvail[pid] || 0;
    if (qty > avail) { over = true; inp.style.outline = '2px solid var(--danger)'; }
    else inp.style.outline = '';
  });
  if (warn) {
    if (over) {
      warn.textContent = 'Has pedido más unidades de las disponibles para el Asador. Reduce las cantidades marcadas en rojo.';
      warn.classList.remove('hidden');
    } else warn.classList.add('hidden');
  }
}

// ---------- Paso 1 → 2: Guardar (previsualiza la confirmación) ----------
// Recoge los datos del formulario, valida y muestra la pestaña de confirmación.
function previewEditConfirm() {
  if (!editingOrder) return;
  const byId = {};
  editingProducts.forEach((p) => (byId[p.id] = p));
  products.forEach((p) => { if (!byId[p.id]) byId[p.id] = p; });
  const items = [];
  let total = 0;
  const detail = [];
  document.querySelectorAll('#edit-body input[data-eqty]').forEach((inp) => {
    const qty = Math.max(0, parseInt(inp.value || '0', 10) || 0);
    if (qty <= 0) return;
    const p = byId[Number(inp.dataset.eqty)];
    if (!p) return;
    items.push({ product_id: p.id, qty });
    const unit = (p.id in editingUnit) ? editingUnit[p.id] : p.price;
    total += qty * unit;
    detail.push(`${qty} x ${p.name}`);
  });
  if (items.length === 0) return toast('El pedido debe tener al menos un producto.', true);
  const hh = $('#edit-hour').value;
  const mm = $('#edit-minute').value;
  const obs = ($('#edit-observation').value || '').trim();

  // Guardar la futura edición en el estado para el paso 2.
  editingOrder._pending = { pickup_time: hh + ':' + mm, observation: obs, items };

  // Resumen "Antes → Después".
  const oldDetail = (editingOrder.items || []).map((i) => `${i.qty} x ${i.name}`).join(' + ') || '—';
  const newDetail = detail.join(' + ');
  const rows = [
    { label: 'Nº pedido', value: editingOrder.order_number },
    { label: 'Cliente', value: editingOrder.name },
    { label: 'Antes', value: oldDetail },
    { label: 'Después', value: newDetail },
    { label: 'Hora recogida', value: `${hh}:${mm}` },
  ];
  if (obs !== (editingOrder.observation || '').trim()) {
    rows.push({ label: 'Observaciones', value: obs || '(vacío)' });
  }
  rows.push({ label: 'Total nuevo', value: fmtEuro(total) + ' (lo calcula el servidor)' });
  if (editingOrder.state === 'COBRADO') {
    rows.push({ label: '⚠️ Estado', value: 'Volverá a "Pedido" si cambia el total (hay que volver a cobrar).' });
  }

  const summary = $('#edit-summary');
  summary.innerHTML = rows.length
    ? rows.map((it) => `<div class="confirm-row"><span>${escapeHtml(it.label)}</span><strong>${escapeHtml(it.value)}</strong></div>`).join('')
    : '<p class="muted">No hay cambios que guardar.</p>';

  // Ir al paso 2.
  $('#edit-step-form').classList.add('hidden');
  $('#edit-step-confirm').classList.remove('hidden');
}

function backToEditForm() {
  $('#edit-step-confirm').classList.add('hidden');
  $('#edit-step-form').classList.remove('hidden');
}

// ---------- Paso 2 → Guardar definitivamente (PUT) ----------
async function saveEditOrder() {
  if (!editingOrder || !editingOrder._pending) return;
  const pending = editingOrder._pending;
  const id = editingOrder.id;
  try {
    const data = await api('/api/orders/' + id, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(pending),
    });
    const order = data.order;
    window.__orders[order.id] = order; // caché con los datos ya actualizados
    closeEditModal();
    renderCobro();
    refreshDay();
    // No se envía solo: se pregunta antes de abrir WhatsApp. Los pedidos de una
    // fecha anterior no se envían (ya se entregaron).
    if (puedeEnviarWhatsApp(order)) {
      toast('Pedido actualizado: ' + order.order_number);
      showConfirm('¿Enviar el pedido por WhatsApp?', [
        { label: 'Cliente', value: order.name },
        { label: 'Teléfono', value: order.phone },
        { label: 'Pedido', value: order.order_number },
      ], () => sendWhatsApp(order.id), null, 'Enviar WhatsApp');
    } else if (order.pickup_date && isPastDate(order.pickup_date)) {
      toast('Pedido actualizado: ' + order.order_number + ' (fecha anterior: sin WhatsApp)');
    } else {
      toast('Pedido actualizado: ' + order.order_number + ' (sin WhatsApp: sin teléfono)');
    }
  } catch (e) {
    toast(e.message, true);
    backToEditForm();
  }
}

// ---------- PREVISIÓN (la misma semana de otros años) ----------
const MESES_LARGOS = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio',
  'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
/** Tabla: producto × año (unidades de esa misma semana) + previsión. */
// Red de seguridad: si un pintado revienta, se ve el error en vez de «Cargando…» eterno.
window.addEventListener('error', (e) => {
  document.querySelectorAll('.tabla-scroll, #comparativa-body').forEach((c) => {
    if (c && c.textContent.trim() === 'Cargando…') {
      c.innerHTML = '<p class="muted">Ha fallado algo al cargar esta tabla'
        + (e && e.message ? ' (' + escapeHtml(e.message) + ')' : '') + '. Prueba a recargar.</p>';
    }
  });
});

// ---------- COMPARATIVAS (stock y facturación) ----------
// Comparativas: solo unidades del stock (pollos, costilla, codillo). La facturación se
// descartó porque los precios han cambiado mucho en 19 años y no es comparable.
// El renderizador en euros de abajo queda reservado por si algún día se recupera.
const COMPARATIVA_NOTA = 'Unidades de pollos, costilla y codillo de la semana elegida, comparadas '
  + 'con la misma semana (de jueves a miércoles) de todos los años con datos '
  + '(hasta 2025 del histórico del Excel; 2026 de la app). '
  + 'Debajo, la gráfica por año y la tabla de ventas por mes y año.';
/** Pinta la comparativa: stock con el histórico de 20 años. */
// ---------- COMPRA (propuesta semanal) ----------
/** Propuesta de compra: mínimo, recomendado y máximo por producto, con su porqué. */
async function renderCompra() {
  const campo = $('#compra-date');
  const caja = $('#compra-body');
  if (!caja) return;
  if (campo && !campo.value) campo.value = todayISO();
  const fecha = (campo && campo.value) || todayISO();
  let d;
  try { d = await api('/api/compra?date=' + encodeURIComponent(fecha)); }
  catch (e) { caja.innerHTML = '<p class="muted">No se ha podido calcular la compra.</p>'; return; }
  const s = d.semana;
  const festivos = d.festivos.length
    ? '🎉 Festivos: ' + d.festivos.map((h) => fmtDate(h.date) + ' ' + h.name).join(' · ')
    : 'Sin festivos en la semana';
  const filas = d.productos.map((p) => {
    const just = 'nivel del año ' + p.nivel + ' (' + (d.origenNivel || '') + ') × índice ' + p.indice + ' × ' + s.jornadas
      + ' jornadas (peso ' + (d.jornadasPeso || s.jornadas) + ': domingo ' + (d.pesos ? d.pesos.domingo : '')
      + ', sábado ' + (d.pesos ? d.pesos.sabado : '') + ') · 3 últimas: ' + p.ultimos.join(', ');
    return '<tr><td>' + escapeHtml(p.name) + '</td>'
      + '<td class="num">' + p.minimo + '</td>'
      + '<td class="num" style="font-weight:700">' + p.recomendado + '</td>'
      + '<td class="num">' + p.maximo + '</td>'
      + '<td style="font-size:.85rem">' + escapeHtml(just) + (p.tendencia >= 15 ? ' ⬆️' : '') + '</td></tr>';
  }).join('');
  // Desglose por jornada (sábado, domingo y festivos) para pollo, costilla y codillo
  const diasCab = (d.productos[0] && d.productos[0].porJornada) ? d.productos[0].porJornada.map((j) => j) : [];
  const detalle = diasCab.length
    ? '<h4 style="margin-top:1.2rem">Desglose por jornada</h4>'
      + '<div class="tabla-scroll"><table class="products"><thead><tr><th>Jornada</th>'
      + diasCab.map((j) => '<th class="num">' + escapeHtml(j.etiqueta) + '</th>').join('')
      + '</tr></thead><tbody>'
      + d.productos.map((p) => '<tr><td>' + escapeHtml(p.name) + '</td>'
          + (p.porJornada || []).map((j) => '<td class="num"><strong>' + j.valor + '</strong><br><small>'
              + j.minimo + '–' + j.maximo + '</small></td>').join('')
          + '</tr>').join('')
      + '</tbody></table></div>'
    : '';
  caja.innerHTML = '<p class="muted"><strong>' + escapeHtml(s.etiqueta) + '</strong> · del '
    + escapeHtml(fmtDate(s.desde)) + ' al ' + escapeHtml(fmtDate(s.hasta)) + ' · ' + escapeHtml(festivos) + '</p>'
    + '<table class="products"><thead><tr><th>Producto</th><th class="num">Mínimo</th>'
    + '<th class="num">Recomendado</th><th class="num">Máximo</th><th>Por qué</th></tr></thead><tbody>'
    + filas + '</tbody></table>' + detalle;
}

async function renderComparativa() {
  const nota = $('#comparativa-nota');
  if (nota) nota.textContent = COMPARATIVA_NOTA;
  return renderStockHistorico();
}

let comparativaAnio = 0;        // 0 = el año más reciente con datos
let comparativaProducto = 'pollos';   // producto de la gráfica

/** Stock: 3 productos (pollos/costilla/codillo) comparados con 20 años de histórico. */
async function renderStockHistorico() {
  const campo = $('#comparativa-date');
  const caja = $('#comparativa-body');
  if (!caja) return;
  if (campo && !campo.value) campo.value = todayISO();
  const fecha = (campo && campo.value) || todayISO();
  let h, m;
  try {
    const dos = await Promise.all([
      api('/api/comparativa/historica?date=' + encodeURIComponent(fecha)),
      api('/api/comparativa/mensual'),
    ]);
    h = dos[0]; m = dos[1];
  } catch (e) {
    caja.innerHTML = '<p class="muted">No se ha podido cargar la comparativa del histórico.</p>';
    return;
  }
  const s = h.semana;
  const anios = h.anios.map((a) => a.anio);
  const COLS = { pollos: '#00897b', costilla: '#ef6c00', codillo: '#1565c0' };

  // 1) Tabla principal: 3 productos × todos los años
  const cab = anios.map((y) => '<th class="num">' + String(y).slice(2) + '</th>').join('');
  const filas = h.productos.map((p) => '<tr><td>' + escapeHtml(p.name) + '</td>'
    + anios.map((y) => '<td class="num' + (p.porAnio[y] ? '' : ' cero') + '">' + (p.porAnio[y] || 0) + '</td>').join('')
    + '</tr>').join('');
  const tabla = '<div class="tabla-scroll"><table class="products"><thead><tr><th>Producto</th>'
    + cab + '</tr></thead><tbody>' + filas + '</tbody></table></div>';

  // 2) Gráfica del producto elegido: barras con el valor encima y una línea que los une
  const prodGrafica = h.productos.find((p) => p.clave === comparativaProducto) || h.productos[0];
  const colorGrafica = COLS[prodGrafica.clave];
  const valores = anios.map((y) => prodGrafica.porAnio[y] || 0);
  const max = Math.max(1, ...valores);
  const ancho = Math.max(620, anios.length * 46), alto = 250, margen = 30, margenSup = 26;
  const altoUtil = alto - margen - margenSup;
  const paso = (ancho - margen * 2) / anios.length;
  const anchoBarra = Math.min(18, paso * 0.55);
  const barras = [];
  const puntos = [];
  h.anios.forEach((a, i) => {
    const v = prodGrafica.porAnio[a.anio] || 0;
    const x = margen + i * paso + paso / 2;
    const hh = Math.round((v / max) * altoUtil);
    const y = alto - margen - hh;
    barras.push('<rect x="' + (x - anchoBarra / 2).toFixed(1) + '" y="' + y + '" width="' + anchoBarra.toFixed(1)
      + '" height="' + hh + '" rx="2" fill="' + colorGrafica + '"><title>' + a.anio + ': ' + v + '</title></rect>');
    barras.push('<text x="' + x.toFixed(1) + '" y="' + (y - 4) + '" font-size="8" text-anchor="middle" fill="#37474f">' + v + '</text>');
    puntos.push(x.toFixed(1) + ',' + y.toFixed(1));
  });
  const linea = '<polyline points="' + puntos.join(' ') + '" fill="none" stroke="' + colorGrafica + '" stroke-width="2" stroke-linejoin="round" />';
  const puntosDib = puntos.map((pt) => { const xy = pt.split(','); return '<circle cx="' + xy[0] + '" cy="' + xy[1] + '" r="2.6" fill="#fff" stroke="' + colorGrafica + '" stroke-width="1.6" />'; }).join('');
  const etiquetasAnio = h.anios.map((a, i) => '<text x="' + (margen + i * paso + paso / 2).toFixed(1) + '" y="' + (alto - 10) + '" font-size="8" text-anchor="middle" fill="#546e7a">' + a.anio + '</text>').join('');
  const selectorGrafica = '<label class="inline-label">Producto <select id="comp-grafica">'
    + h.productos.map((p) => `<option value="${p.clave}"${p.clave === prodGrafica.clave ? ' selected' : ''}>${escapeHtml(p.name)}</option>`).join('')
    + '</select></label>';
  const grafica = '<h4>Ventas por año de la semana elegida · ' + escapeHtml(prodGrafica.name) + '</h4>'
    + '<p class="muted" style="margin-bottom:.3rem">' + selectorGrafica + '</p>'
    + '<div class="tabla-scroll"><svg viewBox="0 0 ' + ancho + ' ' + alto + '" width="' + ancho + '" height="' + alto + '" role="img" aria-label="Ventas por año">'
    + '<line x1="' + margen + '" y1="' + (alto - margen) + '" x2="' + (ancho - margen) + '" y2="' + (alto - margen) + '" stroke="#cfd8dc" />'
    + barras.join('') + linea + puntosDib + etiquetasAnio + '</svg></div>';

  // 3) Tabla del producto elegido: años en columnas y el mes AL FINAL (a la derecha),
  //    igual que en MalatoGestión · JEFA.
  const MESES_CORTOS = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic'];
  const RGB = { pollos: [0, 121, 107], costilla: [239, 108, 0], codillo: [21, 101, 192] };
  const prodTabla = m.productos.find((p) => p.clave === comparativaProducto) || m.productos[0];
  comparativaProducto = prodTabla.clave;
  const aniosM = m.anios;
  const maxT = Math.max(1, ...aniosM.flatMap((y) => prodTabla.datos[y] || []));
  const baseT = RGB[prodTabla.clave] || RGB.pollos;
  const colorT = (v) => {
    const f = Math.max(0, Math.min(1, v / maxT));
    return 'rgb(' + Math.round(255 - (255 - baseT[0]) * f) + ',' + Math.round(255 - (255 - baseT[1]) * f) + ',' + Math.round(255 - (255 - baseT[2]) * f) + ')';
  };
  const selector = '<label class="inline-label">Producto <select id="comp-tabla-prod">'
    + m.productos.map((p) => `<option value="${p.clave}"${p.clave === prodTabla.clave ? ' selected' : ''}>${escapeHtml(p.name)}</option>`).join('')
    + '</select></label>';
  const cabT = '<tr>' + aniosM.map((y) => '<th class="num">' + String(y).slice(2) + '</th>').join('') + '<th style="text-align:left">Mes</th></tr>';
  const filasT = MESES_CORTOS.map((nombre, i2) => '<tr>'
    + aniosM.map((y) => {
        const v = (prodTabla.datos[y] || [])[i2] || 0;
        const f = v / maxT;
        return '<td class="num" title="' + y + ' ' + nombre + ': ' + v + '" style="background:' + colorT(v)
          + (v ? ';color:' + (f > 0.55 ? '#fff' : '#263238') : '') + '">' + (v || '') + '</td>';
      }).join('')
    + '<td style="text-align:left;font-weight:600;white-space:nowrap">' + nombre + '</td></tr>').join('');
  const pieT = '<tr>' + aniosM.map((y) => '<th class="num">'
    + (prodTabla.datos[y] || []).reduce((a, b) => a + b, 0) + '</th>').join('')
    + '<th style="text-align:left">Total</th></tr>';
  const pivot = '<h4>Unidades por mes y año · ' + escapeHtml(prodTabla.name) + '</h4>'
    + '<p class="muted" style="margin-bottom:.4rem">' + selector + '</p>'
    + '<div class="tabla-scroll"><table class="products mapa-calor"><thead>' + cabT + '</thead><tbody>'
    + filasT + '</tbody><tfoot>' + pieT + '</tfoot></table></div>';

  caja.innerHTML = '<p class="muted"><strong>' + escapeHtml(s.etiqueta) + '</strong> · del '
    + escapeHtml(fmtDate(s.desde)) + ' al ' + escapeHtml(fmtDate(s.hasta))
    + (s.futura ? ' · <em>semana futura</em>' : '')
    + ' · Confianza: <strong>' + escapeHtml(h.confianza.nivel) + '</strong> (' + h.confianza.anios + ' años con datos)</p>'
    + '<h4>Misma semana del año, en cada año (unidades)</h4>' + tabla + grafica + pivot;
  // Que las tablas de los mapas de calor se abran por la derecha (los años más actuales)
  caja.querySelectorAll('.tabla-scroll').forEach((t) => { try { t.scrollLeft = t.scrollWidth; } catch (e) { /* nada */ } });
  const selGraf = $('#comp-grafica');
  if (selGraf) selGraf.addEventListener('change', () => { comparativaProducto = selGraf.value; renderStockHistorico(); });
  const selTabla = $('#comp-tabla-prod');
  if (selTabla) selTabla.addEventListener('change', () => { comparativaProducto = selTabla.value; renderStockHistorico(); });
}

/**
 * Pinta la tabla de comparativas: con unidades (stock) o con euros (facturación).
 * `mostrarTotales` añade la fila de total al pie (solo en facturación).
 */
async function renderPrevisionVista(prefijo, metrica, mostrarTotales = false) {
  const campo = $('#' + prefijo + '-date');
  const caja = $('#' + prefijo + '-body');
  if (!caja) return;
  if (campo && !campo.value) campo.value = todayISO();
  const fecha = (campo && campo.value) || todayISO();
  let d;
  try {
    d = await api('/api/prevision?date=' + encodeURIComponent(fecha) + '&metrica=' + metrica);
  } catch (e) {
    caja.innerHTML = '<p class="muted">No se ha podido calcular la previsión.</p>';
    return;
  }
  const s = d.semana;
  const esEuros = metrica === 'euros';
  const valor = (v) => (esEuros ? fmtEuro(Number(v) || 0) : (Number(v) || 0));
  const valorDia = (v) => (esEuros ? String(Math.round(Number(v) || 0)) : String(Number(v) || 0));
  const anios = d.anios.map((a) => a.anio);
  const cabecera = anios.map((y) => {
    const a = d.anios.find((x) => x.anio === y) || {};
    return '<th class="num">' + y + (a.conDatos ? '' : ' <span class="muted">(sin datos)</span>') + '</th>';
  }).join('');
  const filas = d.productos.map((p) => '<tr><td>' + escapeHtml(p.name) + '</td>'
    + anios.map((y) => '<td class="num' + (p.porAnio[y] ? '' : ' cero') + '">' + valor(p.porAnio[y]) + '</td>').join('')
    + '</tr>').join('');
  const festivos = s.festivos.length ? ' · 🎉 ' + s.festivos.map((h) => h.name).join(', ') : '';
  caja.innerHTML = '<p class="muted"><strong>' + escapeHtml(s.etiqueta) + '</strong> · del '
    + escapeHtml(fmtDate(s.desde)) + ' al ' + escapeHtml(fmtDate(s.hasta))
    + (s.futura ? ' · <em>semana futura</em>' : '') + escapeHtml(festivos) + '</p>'
    + '<p class="muted">Confianza: <strong>' + escapeHtml(d.confianza.nivel) + '</strong> · '
    + d.confianza.semanas + ' semana(s) comparable(s) de años anteriores.</p>'
    + '<div class="tabla-scroll"><table class="products"><thead><tr><th>Producto</th>'
    + cabecera + '</tr></thead><tbody>' + filas + '</tbody>'
    + (mostrarTotales ? '<tfoot><tr><th>Total</th>' + anios.map((y) => {
        const suma = d.productos.reduce((acc, p) => acc + (Number(p.porAnio[y]) || 0), 0);
        return '<th class="num">' + valor(suma) + '</th>';
      }).join('') + '</tr></tfoot>' : '')
    + '</table></div>';

  // Debajo, en azul: todas las semanas del mismo mes, para ver si la elegida es normal.
  const nombres = new Set(d.productos.map((p) => p.name));
  for (const m of d.previas) for (const s of m.semanas) for (const n of Object.keys(s.productos)) nombres.add(n);
  const lista = [...nombres];
  // Cabecera de semana a partir de la fecha ISO: dd/mm (sin recortes raros)
  const etiquetaSemana = (iso) => iso.slice(8, 10) + '/' + iso.slice(5, 7);
  // Iniciales de los días de la semana (L M X J V S D): los festivos de entre semana
  // aparecen con su letra (un miércoles festivo → «X»).
  const LETRAS_DIA = ['D', 'L', 'M', 'X', 'J', 'V', 'S'];
  const letrasDias = (s) => (s.dias || []).map((d) => LETRAS_DIA[new Date(d.fecha + 'T12:00:00').getDay()]).join('+');
  // El año en curso primero y los anteriores después
  const previasOrdenadas = d.previas.slice().sort((a, b) => b.anio - a.anio);
  const bloques = previasOrdenadas.map((m) => {
    if (!m.semanas.length) return '';
    const esElAnioElegido = m.anio === d.semana.anio;
    const claseAnio = esElAnioElegido ? 'verde' : 'negro';
    const cab = m.semanas.map((s) => '<th class="num">'
      + etiquetaSemana(s.desde) + (letrasDias(s) ? '<span class="sem-dias">' + letrasDias(s) + '</span>' : '') + '</th>').join('');
    const cuerpo = lista.map((name) => '<tr><td>' + escapeHtml(name) + '</td>'
      + m.semanas.map((s) => {
          const dias = s.dias || [];
          const valores = dias.map((d) => valorDia(d.unidades[name]));
          const texto = dias.length ? valores.join('+') : '0';
          const detalle = dias.map((d) => etiquetaSemana(d.fecha) + ': ' + (esEuros ? fmtEuro(Number(d.unidades[name]) || 0) : String(d.unidades[name] || 0))).join(' · ');
          return '<td class="num' + (texto === '0' ? ' cero' : '')
            + (detalle ? ' title="' + escapeHtml(detalle) + '"' : '') + '">' + escapeHtml(texto) + '</td>';
        }).join('')
      + '</tr>').join('');
    return '<div class="mes-bloque"><h4 class="mes-titulo ' + claseAnio + '">Semanas anteriores de ' + m.anio
      + (esElAnioElegido ? ' (año en curso)' : '') + '</h4>'
      + '<div class="tabla-scroll"><table class="products ' + claseAnio + '"><thead><tr><th>Producto</th>' + cab + '</tr></thead>'
      + '<tbody>' + cuerpo + '</tbody>'
      + (mostrarTotales ? '<tfoot><tr><th>Total</th>' + m.semanas.map((s) => {
          const suma = Object.values(s.productos || {}).reduce((acc, v) => acc + (Number(v) || 0), 0);
          return '<th class="num">' + valorDia(suma) + '</th>';
        }).join('') + '</tr></tfoot>' : '')
      + '</table></div></div>';
  }).join('');
  caja.innerHTML += '<h4 class="azul-titulo">Las 8 semanas anteriores · solo asador</h4>'
    + '<p class="muted">Las semanas previas a la elegida, alineadas por posición, en el año en curso y en los anteriores. La última columna azul es la semana elegida.</p>'
    + bloques;
}

// ---------- PANADERÍA (panes reservados del día) ----------
/** Tabla simple: nombre del pan y cuántos están reservados para ese día. */
async function renderPanaderia() {
  const campo = $('#panaderia-date');
  const caja = $('#panaderia-body');
  if (!caja) return;
  if (campo && !campo.value) campo.value = todayISO();
  const fecha = (campo && campo.value) || todayISO();
  let datos;
  try {
    datos = await api('/api/panaderia?date=' + encodeURIComponent(fecha));
  } catch (e) {
    caja.innerHTML = '<p class="muted">No se han podido leer los panes reservados.</p>';
    return;
  }
  const panes = datos.panes || [];
  if (!panes.length) {
    caja.innerHTML = '<p class="muted">Todavía no hay panes reservados para el ' + escapeHtml(fmtDate(fecha)) + '.</p>';
    return;
  }
  const suma = (campo) => panes.reduce((s, p) => s + Number(p[campo] || 0), 0);
  const filas = panes.map((p) => `<tr><td>${escapeHtml(nombrePanLimpio(p.name))}</td>`
    + `<td class="num">${Number(p.reservados)}</td>`
    + `<td class="num">${Number(p.entregados)}</td>`
    + `<td class="num pend${Number(p.pendientes) > 0 ? '' : ' cero'}">${Number(p.pendientes)}</td></tr>`).join('');
  caja.innerHTML = `
    <table class="products">
      <thead><tr><th>Pan</th><th class="num">Reservados</th><th class="num">Entregados</th><th class="num">Pendientes</th></tr></thead>
      <tbody>${filas}</tbody>
      <tfoot><tr><th>Total</th><th class="num">${suma('reservados')}</th><th class="num">${suma('entregados')}</th><th class="num pend${suma('pendientes') > 0 ? '' : ' cero'}">${suma('pendientes')}</th></tr></tfoot>
    </table>`;
}

// ---------- COCINA (solo Asador) ----------
let kitchenTimer = null;
let idsPagadosAvisados = null; // ids de pedidos ya pagados (para el aviso sonoro)
let idsWebAvisados = null;    // ids de pedidos web vistos (para el aviso sonoro)

// ---------- Aviso sonoro de la Cocina ----------
// Un timbre corto generado con la Web Audio API: no hace falta ningún fichero.
// Los navegadores exigen una interacción previa del usuario, así que el audio se
// "desbloquea" al primer toque en cualquier parte de la pantalla.
let audioCtx = null;

function desbloquearAudio() {
  const AC = window.AudioContext || window.webkitAudioContext;
  if (!AC) return;
  if (!audioCtx) {
    try { audioCtx = new AC(); } catch (e) { audioCtx = null; return; }
  }
  if (audioCtx.state === 'suspended') audioCtx.resume().catch(() => {});
}

function avisoSonoro() {
  // Vibración (si el aparato la tiene): en una cocina con ruido ayuda.
  if (typeof navigator !== 'undefined' && navigator.vibrate) {
    try { navigator.vibrate([200, 120, 200]); } catch (e) { /* sin vibración */ }
  }
  if (!audioCtx) return;
  if (audioCtx.state === 'suspended') audioCtx.resume().catch(() => {});

  const t0 = audioCtx.currentTime;
  // Volumen al MÁXIMO que permite la web: cada aviso lleva dos tonos (fundamental
  // y su octava) a 0.5, así el pico es 1.0 — el máximo sin distorsión. El volumen
  // del aparato lo controla la tablet con sus botones, no la página.
  const master = audioCtx.createGain();
  master.gain.value = 1;
  master.connect(audioCtx.destination);

  const AVISOS = [880, 1175, 880]; // tres toques seguidos, más difícil de ignorar
  AVISOS.forEach((freq, i) => {
    const t = t0 + i * 0.24;
    [1, 2].forEach((mult) => {
      const osc = audioCtx.createOscillator();
      const gan = audioCtx.createGain();
      osc.type = 'sine';
      osc.frequency.value = freq * mult;
      gan.gain.setValueAtTime(0.0001, t);
      gan.gain.exponentialRampToValueAtTime(0.5, t + 0.02);
      gan.gain.exponentialRampToValueAtTime(0.0001, t + 0.18);
      osc.connect(gan);
      gan.connect(master);
      osc.start(t);
      osc.stop(t + 0.2);
    });
  });
}

// ---------- Pantalla siempre encendida ----------
// En el terminal del comercio, la pantalla no debe apagarse mientras la app está
// abierta. Se usa la API estándar (Screen Wake Lock) cuando el navegador la
// permite (necesita https o localhost) y, si no, un vídeo mudo en bucle como
// plan B (funciona también por http, que es como se usa en el comercio).
let bloqueoPantalla = null;
let videoDespierto = null;
let timerPantalla = null;
const MS_REVISAR_PANTALLA = 15000; // cada cuánto se revisa que siga encendida
const VIDEO_DESPIERTO = 'data:video/mp4;base64,AAAAIGZ0eXBpc29tAAACAGlzb21pc28yYXZjMW1wNDEAAAN3bW9vdgAAAGxtdmhkAAAAAAAAAAAAAAAAAAAD6AAAA+gAAQAAAQAAAAAAAAAAAAAAAAEAAAAAAAAAAAAAAAAAAAABAAAAAAAAAAAAAAAAAABAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAgAAAqF0cmFrAAAAXHRraGQAAAADAAAAAAAAAAAAAAABAAAAAAAAA+gAAAAAAAAAAAAAAAAAAAAAAAEAAAAAAAAAAAAAAAAAAAABAAAAAAAAAAAAAAAAAABAAAAAAAQAAAAEAAAAAAAkZWR0cwAAABxlbHN0AAAAAAAAAAEAAAPoAAAQAAABAAAAAAIZbWRpYQAAACBtZGhkAAAAAAAAAAAAAAAAAAAoAAAAKABVxAAAAAAALWhkbHIAAAAAAAAAAHZpZGUAAAAAAAAAAAAAAABWaWRlb0hhbmRsZXIAAAABxG1pbmYAAAAUdm1oZAAAAAEAAAAAAAAAAAAAACRkaW5mAAAAHGRyZWYAAAAAAAAAAQAAAAx1cmwgAAAAAQAAAYRzdGJsAAAAwHN0c2QAAAAAAAAAAQAAALBhdmMxAAAAAAAAAAEAAAAAAAAAAAAAAAAAAAAAAAQABABIAAAASAAAAAAAAAABAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAGP//AAAANmF2Y0MBZAAK/+EAGWdkAAqs2V+efARAAAADAEAAAAMCg8SJZYABAAZo6+PLIsD9+PgAAAAAEHBhc3AAAAABAAAAAQAAABRidHJ0AAAAAAAAF6AAABegAAAAGHN0dHMAAAAAAAAAAQAAAAUAAAgAAAAAFHN0c3MAAAAAAAAAAQAAAAEAAAA4Y3R0cwAAAAAAAAAFAAAAAQAAEAAAAAABAAAoAAAAAAEAABAAAAAAAQAAAAAAAAABAAAIAAAAABxzdHNjAAAAAAAAAAEAAAABAAAABQAAAAEAAAAoc3RzegAAAAAAAAAAAAAABQAAAsQAAAAMAAAADAAAAAwAAAAMAAAAFHN0Y28AAAAAAAAAAQAAA6cAAABidWR0YQAAAFptZXRhAAAAAAAAACFoZGxyAAAAAAAAAABtZGlyYXBwbAAAAAAAAAAAAAAAAC1pbHN0AAAAJal0b28AAAAdZGF0YQAAAAEAAAAATGF2ZjU4Ljc2LjEwMAAAAAhmcmVlAAAC/G1kYXQAAAKtBgX//6ncRem95tlIt5Ys2CDZI+7veDI2NCAtIGNvcmUgMTYzIHIzMDYwIDVkYjZhYTYgLSBILjI2NC9NUEVHLTQgQVZDIGNvZGVjIC0gQ29weWxlZnQgMjAwMy0yMDIxIC0gaHR0cDovL3d3dy52aWRlb2xhbi5vcmcveDI2NC5odG1sIC0gb3B0aW9uczogY2FiYWM9MSByZWY9MyBkZWJsb2NrPTE6MDowIGFuYWx5c2U9MHgzOjB4MTEzIG1lPWhleCBzdWJtZT03IHBzeT0xIHBzeV9yZD0xLjAwOjAuMDAgbWl4ZWRfcmVmPTEgbWVfcmFuZ2U9MTYgY2hyb21hX21lPTEgdHJlbGxpcz0xIDh4OGRjdD0xIGNxbT0wIGRlYWR6b25lPTIxLDExIGZhc3RfcHNraXA9MSBjaHJvbWFfcXBfb2Zmc2V0PS0yIHRocmVhZHM9MSBsb29rYWhlYWRfdGhyZWFkcz0xIHNsaWNlZF90aHJlYWRzPTAgbnI9MCBkZWNpbWF0ZT0xIGludGVybGFjZWQ9MCBibHVyYXlfY29tcGF0PTAgY29uc3RyYWluZWRfaW50cmE9MCBiZnJhbWVzPTMgYl9weXJhbWlkPTIgYl9hZGFwdD0xIGJfYmlhcz0wIGRpcmVjdD0xIHdlaWdodGI9MSBvcGVuX2dvcD0wIHdlaWdodHA9MiBrZXlpbnQ9MjUwIGtleWludF9taW49NSBzY2VuZWN1dD00MCBpbnRyYV9yZWZyZXNoPTAgcmNfbG9va2FoZWFkPTQwIHJjPWNyZiBtYnRyZWU9MSBjcmY9MjMuMCBxY29tcD0wLjYwIHFwbWluPTAgcXBtYXg9NjkgcXBzdGVwPTQgaXBfcmF0aW89MS40MCBhcT0xOjEuMDAAgAAAAA9liIQAEv/+963fgU3DKz0AAAAIQZokbEP//uAAAAAIQZ5CeIIfq4EAAAAIAZ5hdEP/s4AAAAAIAZ5jakP/s4E=';

/** Qué está protegiendo la pantalla: 'ambos' | 'bloqueo' | 'video' | 'no'. */
function estadoPantallaActiva() {
  const conBloqueo = !!(bloqueoPantalla && !bloqueoPantalla.released);
  const conVideo = !!(videoDespierto && !videoDespierto.paused);
  if (conBloqueo && conVideo) return 'ambos';
  if (conBloqueo) return 'bloqueo';
  if (conVideo) return 'video';
  return 'no';
}

/**
 * Plan B: un vídeo mudo en bucle, que sí funciona por http (como se usa en el
 * comercio). Si ya existe y se ha quedado pausado, se vuelve a poner en marcha;
 * si el navegador exige un toque del usuario, se reintenta en la siguiente vuelta.
 */
async function asegurarVideoDespierto() {
  if (videoDespierto) {
    if (videoDespierto.paused) {
      try { await videoDespierto.play(); } catch (e) { return false; }
    }
    return !videoDespierto.paused;
  }
  try {
    const v = document.createElement('video');
    v.muted = true;
    v.loop = true;
    v.autoplay = true;
    v.setAttribute('playsinline', '');
    v.setAttribute('aria-hidden', 'true');
    v.style.cssText = 'position:fixed;left:-4px;bottom:-4px;width:2px;height:2px;opacity:0.01;pointer-events:none';
    v.src = VIDEO_DESPIERTO;
    document.body.appendChild(v);
    await v.play();
    videoDespierto = v;
    return !v.paused;
  } catch (e) {
    return false; // el navegador pide un toque: se reintenta en la siguiente vuelta
  }
}

/**
 * Mantiene la pantalla encendida. Primero la API estándar (Screen Wake Lock), que
 * solo funciona por https o localhost; si no está disponible (el caso del
 * comercio, que entra por http://IP) se usa el vídeo.
 */
async function pedirPantallaActiva() {
  if (typeof document === 'undefined' || document.visibilityState !== 'visible') return false;

  // 1) La API del navegador (funciona por https o localhost, que es como entran
  //    las tablets del comercio). Se vuelve a pedir si el sistema la ha soltado.
  let conBloqueo = false;
  if ('wakeLock' in navigator) {
    try {
      if (!bloqueoPantalla || bloqueoPantalla.released) {
        bloqueoPantalla = await navigator.wakeLock.request('screen');
        bloqueoPantalla.addEventListener('release', () => { bloqueoPantalla = null; });
      }
      conBloqueo = true;
    } catch (e) {
      bloqueoPantalla = null; // sin https/localhost, o sin permiso
    }
  }

  // 2) Y ADEMÁS el vídeo mudo: hay tablets en las que el bloqueo del navegador no
  //    basta (el sistema apaga la pantalla igual). Con las dos, más probabilidad.
  const conVideo = await asegurarVideoDespierto();
  return conBloqueo || conVideo;
}

/** Pinta el aviso de la cabecera de Cocina con el estado actual. */
function pintarEstadoPantalla() {
  const el = document.getElementById('screen-state');
  if (!el) return;
  const estado = estadoPantallaActiva();
  const activa = estado !== 'no';
  const por = estado === 'bloqueo' ? 'navegador' : estado === 'video' ? 'vídeo' : 'navegador + vídeo';
  el.textContent = activa
    ? `🔆 Pantalla siempre encendida (${por})`
    : '🔅 Tocar para que no se apague la pantalla';
  el.classList.toggle('screen-off', !activa);
}

/**
 * Revisa cada pocos segundos que la pantalla siga protegida: hay navegadores que
 * sueltan el bloqueo o pausan el vídeo (sobre todo al volver de segundo plano).
 */
function mantenerPantallaActiva() {
  pedirPantallaActiva().then(pintarEstadoPantalla);
  if (timerPantalla) clearInterval(timerPantalla);
  timerPantalla = setInterval(() => {
    pedirPantallaActiva().then(pintarEstadoPantalla);
  }, MS_REVISAR_PANTALLA);
}

const PLURALES = { 'Pollo': 'Pollos', 'Codillo': 'Codillos', 'Costilla': 'Costillas', 'Patatas': 'Patatas' };
function pluralProducto(name, qty) {
  if (qty === 1) return name;
  if (PLURALES[name]) return PLURALES[name];
  // Los nombres que ya acaban en "s" no se tocan: "Patatas Bravas", "Trainera
  // Cereales"… (antes salía "Patatas Bravass").
  return /s$/i.test(String(name).trim()) ? name : name + 's';
}

// Convierte la hora de entrega (HH:MM o 1pm/2pm/3pm) a minutos para ordenar.
function timeToMin(t) {
  if (/^\d{2}:\d{2}$/.test(String(t))) {
    const [h, m] = String(t).split(':').map(Number);
    return h * 60 + m;
  }
  const map = { '1pm': 13 * 60, '2pm': 14 * 60, '3pm': 15 * 60 };
  return map[t] ?? 0;
}

// Unidades PENDIENTES de entrega por franja (Cocina): lo pedido menos lo ya
// entregado. Devuelve { franja: { producto_id: unidades } }.
//
// OJO: la entrega se marca en el ESTADO DEL PEDIDO («Entregado» en Cocina), no
// en la marca de cada línea (esa es de versiones antiguas y está siempre a 0).
// Se tienen en cuenta las dos, por si algún pedido viejo la tuviera puesta.
function pendientesPorTramo(lines, franjas) {
  const pend = {};
  (franjas || SLOTS_HHMM).forEach((t) => (pend[t] = {}));
  (lines || []).forEach((l) => {
    const t = PICKUP_LABELS[l.pickup_time] || l.pickup_time;
    if (!pend[t]) pend[t] = {};
    const entregado = (l.order_state === 'ENTREGADO' || l.delivered) ? l.qty : 0;
    pend[t][l.product_id] = (pend[t][l.product_id] || 0) + (l.qty - entregado);
  });
  return pend;
}

// Tabla de "Pendiente de entrega por tramo" (Cocina): los mismos tramos que
// "Recogidas por tramo", con una columna de Total por franja.
function tablaPendientesCocina(asador, pend) {
  let html = '<table class="cap-table pend-table"><thead><tr><th>Franja</th>';
  asador.forEach((p) => { html += `<th class="cap-th-prod">${nombreEnLineas(p.name)}</th>`; });
  html += '<th>Total</th></tr></thead><tbody>';
  SLOTS_HHMM.forEach((t) => {
    const fila = pend[t] || {};
    const valores = asador.map((p) => Math.max(0, fila[p.id] || 0));
    const total = valores.reduce((s, n) => s + n, 0);
    html += `<tr${total ? ' class="pend-con-trabajo"' : ''}><td class="mono">${t}</td>`;
    valores.forEach((n) => {
      html += n > 0
        ? `<td><span class="pend-hay">${n}</span></td>`
        : '<td><span class="pend-cero">·</span></td>';
    });
    html += `<td><span class="${total ? 'pend-hay' : 'pend-cero'}">${total}</span></td></tr>`;
  });
  // Fila final: el TOTAL de cada producto sumando todas las franjas, y el total
  // general de la derecha.
  const totales = asador.map((p) => SLOTS_HHMM.reduce((suma, t) => suma + Math.max(0, (pend[t] || {})[p.id] || 0), 0));
  const granTotal = totales.reduce((suma, n) => suma + n, 0);
  html += '<tr class="pend-fila-total"><td class="mono">TOTAL</td>';
  totales.forEach((n) => { html += `<td><span class="${n ? 'pend-hay' : 'pend-total-cero'}">${n}</span></td>`; });
  html += `<td><span class="${granTotal ? 'pend-hay' : 'pend-total-cero'}">${granTotal}</span></td></tr>`;
  html += '</tbody></table>';
  return html;
}

// Productos de un pedido, uno por tipo: [{ id, name, qty }]. Solo los que están
// en `prods` (los del Asador), que son los que se preparan en Cocina.
function partesDePedido(lines, prods) {
  const qty = {};
  (lines || []).forEach((l) => { qty[l.product_id] = (qty[l.product_id] || 0) + l.qty; });
  return (prods || [])
    .filter((p) => (qty[p.id] || 0) > 0)
    .map((p) => ({ id: p.id, name: p.name, qty: qty[p.id] }));
}

// ¿Hay que avisar por sonido? Compara los pedidos pagados de ahora con los de la
// vuelta anterior. Avisa cuando APARECE un pedido en «Pagados», venga de la lista
// de pendientes o de la de entregados. La primera carga (al abrir la pantalla) no
// avisa nunca.
function nuevosPagados(idsPagados, anteriores) {
  const estado = new Set(idsPagados || []);
  if (!anteriores) return { nuevos: [], pagadosVistos: estado };
  const vistos = anteriores instanceof Set ? anteriores : new Set(anteriores);
  return {
    nuevos: [...estado].filter((id) => !vistos.has(id)),
    pagadosVistos: estado,
  };
}

// Separa los pedidos del día para la pantalla de Cocina: los que todavía NO se
// han cobrado (pendientes), los ya cobrados y los entregados. Los estados
// heredados (sin estado) cuentan como pendientes.
function clasificarPedidosCocina(orderList) {
  const lista = Array.isArray(orderList) ? orderList : [];
  return {
    pendientes: lista.filter((o) => o.state !== 'COBRADO' && o.state !== 'ENTREGADO'),
    pagados: lista.filter((o) => o.state === 'COBRADO'),
    entregados: lista.filter((o) => o.state === 'ENTREGADO'),
  };
}

// Ordena los pedidos ya pagados por la HORA DE PAGO: el primero que se cobró,
// primero (no por la hora de recogida). Los pedidos antiguos sin hora de pago
// anotada van al final, ordenados por hora de recogida.
function ordenarPagadosPorPago(lista) {
  const cuando = (o) => (o && o.paid_at ? String(o.paid_at) : '');
  return (Array.isArray(lista) ? lista.slice() : []).sort((a, b) => {
    const ca = cuando(a);
    const cb = cuando(b);
    if (ca && cb) return ca < cb ? -1 : ca > cb ? 1 : 0;
    if (ca) return -1;
    if (cb) return 1;
    return timeToMin(a.pickup_time) - timeToMin(b.pickup_time);
  });
}

/**
 * Resumen de un producto en Cocina: pedidos / entregados / pendientes / disponible.
 * «Pendientes» son los que todavía no han salido (pedidos - entregados) y van en
 * rojo, que es lo que hay que preparar.
 */
function lineaKpiProducto({ nombre, inicial = 0, pedidos = 0, entregados = 0, disponible = 0, minimo = 0 }) {
  const pendientes = Math.max(0, Number(pedidos) - Number(entregados));
  // Si lo que queda está en el mínimo (o por debajo), la etiqueta va en naranja.
  const tocaMinimo = Number(disponible) <= Number(minimo);
  const pista = `Stock inicial: ${inicial} · mínimo: ${minimo}`;
  return `<span class="kpi-chip${tocaMinimo ? ' kpi-min' : ''}" title="${escapeHtml(pista)}">` +
    `<b>${escapeHtml(nombre)}</b> ` +
    `<span class="kpi-pedidos">${pedidos}</span> / ` +
    `<span class="kpi-entregados">${entregados}</span> / ` +
    `<span class="kpi-pendientes">${pendientes}</span> / ` +
    `<span class="kpi-disponible">${disponible}</span></span>`;
}

async function renderKitchen() {
  const body = $('#kitchen-body');
  const dateInput = $('#kitchen-date');
  if (!body) return;
  const date = dateInput.value || day.date || todayISO();
  dateInput.value = date;
  refreshCalBtn('kitchen-date');

  // Etiqueta del día elegido, si es festivo o un evento (fiestas del pueblo…).
  const festivo = holidayOf(date);
  const etiquetaDia = $('#kitchen-holiday');
  if (etiquetaDia) {
    etiquetaDia.textContent = festivo ? `🎉 ${festivo.name}` : '';
    etiquetaDia.classList.toggle('hidden', !festivo);
  }

  let k;
  try { k = await api('/api/kitchen?date=' + date); }
  catch (e) { body.innerHTML = '<p class="muted">No hay datos para este día.</p>'; return; }

  const stocks = k.stock.filter((s) => s.category === 'asador');
  const prod = {};
  stocks.forEach((s) => (prod[s.product_id] = { name: s.name, initial: s.initial_qty, received: 0, delivered: 0 }));

  const orders = {};
  k.lines.forEach((l) => {
    if (!prod[l.product_id]) return; // solo Asador
    const st = l.order_state || 'ENCARGADO';
    prod[l.product_id].received += l.qty;
    if (st === 'ENTREGADO') prod[l.product_id].delivered += l.qty;
    if (!orders[l.order_id]) {
      orders[l.order_id] = {
        order_id: l.order_id, order_number: l.order_number, client_name: l.client_name,
        pickup_time: l.pickup_time, observation: l.observation || '', state: st,
        channel: l.channel || 'mostrador',   // los pedidos web se avisan aparte
        paid_at: l.paid_at || null, // para ordenar los pagados por hora de pago
        lines: [],
      };
    }
    orders[l.order_id].lines.push(l);
  });
  const orderList = Object.values(orders).sort((a, b) => timeToMin(a.pickup_time) - timeToMin(b.pickup_time));

  const statsHtml = `
    <div class="kpi-legend"><span class="kpi-pedidos">pedidos</span> / <span class="kpi-entregados">entregados</span> / <span class="kpi-pendientes">pendientes</span> / <span class="kpi-disponible">disponible</span></div>
    <div class="kpi-stats">${stocks
      .map((s) => {
        const r = prod[s.product_id].received || 0;
        const e = prod[s.product_id].delivered || 0;
        const disp = (typeof s.remaining_qty === 'number') ? s.remaining_qty : s.initial_qty;
        return lineaKpiProducto({ nombre: s.name, inicial: s.initial_qty, pedidos: r, entregados: e, disponible: disp, minimo: s.min_stock });
      })
      .join('') || '<p class="muted">Sin stock de Asador para este día.</p>'}</div>`;

  const asadorProds = stocks.map((s) => ({ id: s.product_id, name: s.name }));

  const kitchenRow = (o, conEntregado = true) => {
    // Cada producto en su propia línea dentro de la celda "Productos".
    const partsArr = partesDePedido(o.lines, asadorProds)
      .map((p) => `<div class="kt-part">${p.qty} ${escapeHtml(pluralProducto(p.name, p.qty))}</div>`);
    const parts = partsArr.length ? partsArr.join('') : '—';
    const numSolo = String(o.order_number).split('-').pop();
    const hora = PICKUP_LABELS[o.pickup_time] || o.pickup_time || '';
    const isPaid = o.state === 'COBRADO';
    const isDelivered = o.state === 'ENTREGADO';
    const rowCls = isDelivered ? 'done' : isPaid ? 'paid' : '';
    return `
      <tr class="${rowCls}">
        <td class="kt-who"><strong>${escapeHtml(o.client_name)}</strong> / ${escapeHtml(numSolo)} <span class="kc-hour">(${escapeHtml(hora)})</span>
          ${o.observation ? `<div class="kt-obs">📝 ${escapeHtml(o.observation)}</div>` : ''}
        </td>
        <td class="kt-parts">${parts}</td>
        ${conEntregado ? `<td class="kt-check"><input type="checkbox" data-order="${o.order_id}" ${isDelivered ? 'checked' : ''}></td>` : ''}
      </tr>`;
  };

  // Pedidos por una parte y pagados por otra (y los entregados, al final).
  // Los pagados van por HORA DE PAGO: el primero que se cobró, en primer lugar.
  const { pendientes, pagados, entregados } = clasificarPedidosCocina(orderList);
  const pagadosPorPago = ordenarPagadosPorPago(pagados);

  // Aviso sonoro: suena cuando un pedido entra en «Pagados», tanto si venía de la
  // lista de Pedidos como si se ha devuelto desde «Entregados». No suena al abrir
  // la pantalla ni al repintar.
  const { nuevos, pagadosVistos } = nuevosPagados(pagados.map((o) => o.order_id), idsPagadosAvisados);
  idsPagadosAvisados = pagadosVistos;
  if (nuevos.length > 0) avisoSonoro();

  // Los pedidos WEB entran pendientes (se pagan al recoger), así que el aviso de
  // «Pagados» no los vería: se avisa igual cuando aparece uno nuevo.
  const { nuevos: nuevosWeb, pagadosVistos: webVistos } =
    nuevosPagados(orderList.filter((o) => o.channel === 'web').map((o) => o.order_id), idsWebAvisados);
  idsWebAvisados = webVistos;
  if (nuevosWeb.length > 0) avisoSonoro();

  // Pendiente de entrega por tramo (pedidos - entregados), encima de los listados.
  const pendTramo = pendientesPorTramo(k.lines, SLOTS_HHMM);

  const tabla = (titulo, lista, vacio, conEntregado = true) => `
    <div class="card">
      <h3>${titulo}</h3>
      <table class="kitchen-table">
        <thead>
          <tr><th>Cliente / Pedido</th><th>Productos</th>${conEntregado ? '<th>Entregado</th>' : ''}</tr>
        </thead>
        <tbody>${lista.map((o) => kitchenRow(o, conEntregado)).join('') || `<tr><td colspan="${conEntregado ? 3 : 2}" class="muted">${vacio}</td></tr>`}</tbody>
      </table>
    </div>`;

  // Tabla de pendientes por tramo: va debajo de los contadores.
  const bloqueTramos = `
    <div class="card">
      <h3>Pendiente de entrega por tramo</h3>
      <div class="tabla-scroll">${tablaPendientesCocina(asadorProds, pendTramo)}</div>
    </div>`;

  body.innerHTML = `
    ${statsHtml}
    ${bloqueTramos}
    ${tabla('<span style="color:#d93025;font-weight:700;">Pagados</span>', pagadosPorPago, 'Sin pedidos pagados.', true)}
    ${tabla('Pedidos', pendientes, 'Sin pedidos pendientes.', false)}
    ${tabla('Entregados', entregados, 'Sin pedidos entregados.', true)}`;

  body.querySelectorAll('[data-order]').forEach((cb) => {
    cb.addEventListener('change', async () => {
      let to = 'ENTREGADO';
      if (!cb.checked) {
        if (!confirm('¿Seguro que quieres desactivar?')) { cb.checked = true; return; }
        to = 'COBRADO';
      }
      try {
        await api('/api/orders/' + cb.dataset.order + '/state', {
          method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ to }),
        });
        await renderKitchen();
      } catch (e) { toast(e.message, true); await renderKitchen(); }
    });
  });
}

function startKitchenPolling() {
  stopKitchenPolling();
  kitchenTimer = setInterval(() => { renderKitchen(); }, 5000);
}
function stopKitchenPolling() {
  if (kitchenTimer) { clearInterval(kitchenTimer); kitchenTimer = null; }
}

// ---------- Wire-up ----------
function setupEvents() {
  $('#brand-admin').addEventListener('click', openAdmin);
  $('#brand-admin').addEventListener('keydown', (e) => { if (e.key === 'Enter') openAdmin(); });
  $('#btn-confirm').addEventListener('click', confirmOrder);
  $('#btn-save-default-stock').addEventListener('click', saveDefaultStock);
  $('#btn-save-max15').addEventListener('click', saveMax15);
  $('#confirm-ok').addEventListener('click', () => {
    const fn = pendingConfirm;
    closeConfirm();
    if (fn) fn();
  });
  $('#confirm-cancel').addEventListener('click', () => {
    const onCancel = pendingConfirmCancel;
    closeConfirm();
    if (onCancel) onCancel();
  });
  // Edición de pedido desde Cobro.
  $('#edit-cancel').addEventListener('click', closeEditModal);
  $('#edit-next').addEventListener('click', previewEditConfirm);
  $('#edit-back').addEventListener('click', backToEditForm);
  $('#edit-save').addEventListener('click', saveEditOrder);
  // Pestañas de stock por defecto (sábados / domingos-festivos).
  document.querySelectorAll('[data-dstock]').forEach((btn) => {
    btn.addEventListener('click', () => {
      defaultStockTab = btn.dataset.dstock === 'sun' ? 'sun' : 'sat';
      loadDefaultStock(defaultStockTab);
    });
  });
  // Festivos.
  $('#btn-add-holiday').addEventListener('click', addHoliday);
  // Copias de seguridad
  const btnCopiaAhora = $('#btn-backup-now');
  if (btnCopiaAhora) btnCopiaAhora.addEventListener('click', crearCopiaAhora);
  const btnCopiaRefresh = $('#btn-backup-refresh');
  if (btnCopiaRefresh) btnCopiaRefresh.addEventListener('click', renderCopias);
  const btnCopiaRestaurar = $('#btn-backup-restore');
  if (btnCopiaRestaurar) btnCopiaRestaurar.addEventListener('click', restaurarCopiaElegida);

  const btnCsvDescargar = $('#btn-csv-download');
  if (btnCsvDescargar) btnCsvDescargar.addEventListener('click', () => descargarCopiaCSV(false));
  const btnCsvPedidos = $('#btn-csv-pedidos');
  if (btnCsvPedidos) btnCsvPedidos.addEventListener('click', descargarPedidosCSV);
  const btnCsvWhatsApp = $('#btn-csv-whatsapp');
  if (btnCsvWhatsApp) btnCsvWhatsApp.addEventListener('click', enviarCopiaWhatsApp);
  const btnCsvRestaurar = $('#btn-csv-restore');
  if (btnCsvRestaurar) btnCsvRestaurar.addEventListener('click', restaurarCopiaCSV);
  const inputCsv = $('#csv-file');
  if (inputCsv) inputCsv.addEventListener('change', csvElegido);

  const btnAvisosGuardar = $('#btn-avisos-save');
  if (btnAvisosGuardar) btnAvisosGuardar.addEventListener('click', saveAvisos);
  const btnAvisosProbar = $('#btn-avisos-test');
  if (btnAvisosProbar) btnAvisosProbar.addEventListener('click', probarAviso);
  const btnAvisosChat = $('#btn-avisos-chat');
  if (btnAvisosChat) btnAvisosChat.addEventListener('click', buscarChatTelegram);
  // Pedidos online
  const btnWeb = $('#btn-save-web');
  if (btnWeb) btnWeb.addEventListener('click', saveWebConfig);
  const btnCopiar = $('#btn-copy-web');
  if (btnCopiar) {
    btnCopiar.addEventListener('click', async () => {
      const url = ($('#web-url').value || '').trim();
      if (!url) return toast('Escribe primero la dirección pública del formulario.', true);
      try {
        await navigator.clipboard.writeText(url);
        toast('Dirección copiada: ' + url);
      } catch (e) {
        toast('Copia esta dirección: ' + url);
      }
    });
  }
  $('#holiday-name').addEventListener('keydown', (e) => { if (e.key === 'Enter') addHoliday(); });
  $('#panaderia-date').addEventListener('change', renderPanaderia);
  $('#stats-from').addEventListener('change', renderStats);
  $('#stats-to').addEventListener('change', renderStats);
  $('#kitchen-date').addEventListener('change', renderKitchen);
  $('#cobro-date').addEventListener('change', renderCobro);
  // Pestañas del catálogo (Administración).
  document.querySelectorAll('#products-card .cat-tab').forEach((btn) => {
    btn.addEventListener('click', () => switchCatTab(btn.dataset.cat));
  });
  // Sub-pestañas del formulario de pedido: Asador (visible) y Panadería (oculta).
  document.querySelectorAll('#pedido-cat-tabs .cat-tab').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('#pedido-cat-tabs .cat-tab').forEach((b) => b.classList.toggle('active', b === btn));
      const showPan = btn.dataset.ptab === 'panaderia';
      $('#ptab-asador').classList.toggle('hidden', showPan);
      $('#ptab-panaderia').classList.toggle('hidden', !showPan);
      // "Confirmar pedido" está siempre visible (también en Panadería).
      if (showPan) { renderPanForm(); renderPanLines(); }
    });
  });
  $('#pan-tabs').addEventListener('click', (e) => {
    const btn = e.target.closest('.pan-tab');
    if (!btn) return;
    panGrupo = btn.dataset.grupo;
    renderPanForm();
  });
  $('#pan-grupo').addEventListener('click', (e) => {
    const mas = e.target.closest('[data-pan-mas]');
    const menos = e.target.closest('[data-pan-menos]');
    if (mas) ajustarPan(mas.dataset.panMas, 1);
    if (menos) ajustarPan(menos.dataset.panMenos, -1);
  });
  $('#btn-pan-add').addEventListener('click', () => commitPanDraft(true));
  $('#btn-orders').addEventListener('click', openOrdersView);
  $('#btn-orders-back').addEventListener('click', closeOrdersView);
  $('#btn-print-pdf').addEventListener('click', printOrdersPdf);
  $('#orders-date').addEventListener('change', renderOrdersView);
  $('#btn-stats').addEventListener('click', () => {
    mostrarVistaAdmin('stats-view');
    renderStats();
  });
  $('#btn-stats-back').addEventListener('click', () => mostrarVistaAdmin('admin-main'));
  // Visitas al formulario on-line: pantalla propia, sin mezclarse con Estadísticas.
  $('#btn-visitas').addEventListener('click', () => { mostrarVistaAdmin('visitas-view'); renderVisitas(); });
  $('#btn-visitas-back').addEventListener('click', () => mostrarVistaAdmin('admin-main'));
  // Comparativas: una pantalla con dos pestañas (stock y facturación).
  $('#btn-comparativas').addEventListener('click', () => { mostrarVistaAdmin('comparativas-view'); renderComparativa(); });
  $('#btn-comparativas-back').addEventListener('click', () => mostrarVistaAdmin('admin-main'));
  // Propuesta de compra semanal.
  $('#btn-compra').addEventListener('click', () => { mostrarVistaAdmin('compra-view'); renderCompra(); });
  $('#btn-compra-back').addEventListener('click', () => mostrarVistaAdmin('admin-main'));
  $('#compra-date').addEventListener('change', renderCompra);
  $('#comparativa-date').addEventListener('change', renderComparativa);
  $('#btn-add-product').addEventListener('click', addProduct);
  $('#new-product-name').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') addProduct();
  });
  $('#new-product-price').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') addProduct();
  });
  $('#btn-reopen').addEventListener('click', () => openModifyStock());
  // «Modificar Mínimo»: el aviso naranja de Cocina, igual de fácil que el stock.
  $('#btn-modify-min').addEventListener('click', openModifyMin);
  $('#btn-modify-min-cancel').addEventListener('click', closeModifyMin);
  $('#btn-modify-min-save').addEventListener('click', saveModifyMin);
  $('#btn-kitchen-stock').addEventListener('click', () => openModifyStock($('#kitchen-date').value || day.date || todayISO()));
  // Probar el aviso sonoro de Cocina (y de paso desbloquear el audio del navegador).
  const btnSonido = $('#btn-kitchen-sound');
  if (btnSonido) btnSonido.addEventListener('click', () => { desbloquearAudio(); avisoSonoro(); });
  // Aviso de pantalla encendida: al tocarlo se vuelve a pedir y se repinta.
  const btnPantalla = $('#screen-state');
  if (btnPantalla) btnPantalla.addEventListener('click', () => pedirPantallaActiva().then(pintarEstadoPantalla));
  $('#btn-modify-cancel').addEventListener('click', closeModifyStock);
  $('#btn-modify-save').addEventListener('click', saveModifyStock);
  $('#admin-view-date').addEventListener('change', (e) => {
    if (e.target.value) {
      adminViewDate = e.target.value;
      renderAdmin();
    }
  });
  $('#pickup-date-btn').addEventListener('click', () => {
    $('#date-popup').classList.toggle('hidden');
    renderCalendar();
    fitDatePopup($('#date-popup'));
  });
  $('#date-prev').addEventListener('click', () => {
    const m = pickupMonth || new Date();
    pickupMonth = new Date(m.getFullYear(), m.getMonth() - 1, 1);
    renderCalendar();
  });
  $('#date-next').addEventListener('click', () => {
    const m = pickupMonth || new Date();
    pickupMonth = new Date(m.getFullYear(), m.getMonth() + 1, 1);
    renderCalendar();
  });
  // Teléfono: solo números, máximo 9 (sin espacios ni guiones).
  $('#f-phone').addEventListener('input', (e) => {
    e.target.value = e.target.value.replace(/\D/g, '').slice(0, 9);
  });
  $('#btn-admin-login').addEventListener('click', adminLogin);
  $('#login-key').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') adminLogin();
  });
  $('#btn-logout').addEventListener('click', adminLogout);
  $('#btn-add-operator').addEventListener('click', addOperator);
  $('#op-name').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') addOperator();
  });
  $('#btn-save-keys').addEventListener('click', changeKeys);
}

// Al tocar un campo numérico (móvil/tablet), selecciona el texto para que al
// escribir se sustituya el valor actual (evita tener que borrar el 0).
document.addEventListener('focusin', (e) => {
  if (e.target && e.target.matches && e.target.matches('input[type=number]')) e.target.select();
});

// ---------- Versión nueva: la aplicación se actualiza sola ----------
// Una tablet puede tener la aplicación abierta días enteros: el navegador sigue
// ejecutando el app.js que cargó y no ve las mejoras. Se compara la versión
// cargada con la que sirve el servidor y, si cambia, se avisa y se recarga sola
// (sin cortar a nadie que esté escribiendo).
const MS_COMPROBAR_VERSION = 120000;

/** Saca la versión (el número de `app.js?v=N`) del src del script. */
function versionDe(appJsSrc) {
  const m = String(appJsSrc || '').match(/app\.js\?v=(\d+)/);
  return m ? m[1] : null;
}

/** ¿La versión que sirve el servidor es distinta de la cargada? */
function hayVersionNueva(actual, servida) {
  if (!actual || !servida) return false;
  return String(actual) !== String(servida);
}

/** Versión que está ejecutando este navegador. */
function versionCargada() {
  const s = document.querySelector('script[src*="app.js"]');
  return versionDe(s && s.src ? s.src : '');
}

let versionTimer = null;

async function comprobarVersion() {
  try {
    const r = await fetch('/api/version', { cache: 'no-store' });
    if (!r.ok) return;
    const data = await r.json();
    if (hayVersionNueva(versionCargada(), data.version)) mostrarAvisoVersion();
  } catch (e) { /* sin conexión: se reintenta en la siguiente vuelta */ }
}

/** ¿Hay alguien escribiendo o un aviso abierto? (entonces no se recarga sola). */
function campoEnUso() {
  const a = document.activeElement;
  if (a && a.matches && a.matches('input, select, textarea')) return true;
  return !!document.querySelector('.modal:not(.hidden)');
}

function mostrarAvisoVersion() {
  const el = document.getElementById('aviso-version');
  if (!el || !el.classList.contains('hidden')) return; // ya está a la vista
  el.classList.remove('hidden');
  // Si nadie está escribiendo, se recarga sola en unos segundos.
  setTimeout(() => { if (!campoEnUso()) location.reload(); }, 20000);
}

function vigilarVersion() {
  comprobarVersion();
  if (versionTimer) clearInterval(versionTimer);
  versionTimer = setInterval(comprobarVersion, MS_COMPROBAR_VERSION);
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') comprobarVersion();
  });
  const b = document.getElementById('btn-version-actualizar');
  if (b) b.addEventListener('click', () => location.reload());
}

function showErr(msg) {
  const el = document.getElementById('debug-error');
  if (el) { el.textContent = 'ERROR: ' + msg; el.style.display = 'block'; }
}
window.onerror = (msg) => { showErr(msg); };
window.openAdmin = openAdmin;

setupTabs();
setupEvents();
loadAll();

// Asegurar que la aplicación abre en "Nuevo pedido".
document.querySelectorAll('.tab').forEach((t) => t.classList.toggle('active', t.dataset.view === 'pedido'));
document.querySelectorAll('.view').forEach((v) => v.classList.toggle('active', v.id === 'view-pedido'));
startKitchenPolling();
// La tabla de recogidas por tramo se refresca sola (los pedidos online descuentan cupo).
startTramosPolling();
// Si el servidor tiene una versión más nueva, avisar y recargar solo.
vigilarVersion();

// Pantalla siempre encendida mientras la app está abierta (terminal del comercio):
// se pide al arrancar y se revisa cada pocos segundos (mantenerPantallaActiva).
mantenerPantallaActiva();
// El aviso sonoro de Cocina necesita una interacción previa del usuario para sonar.
['click', 'touchstart', 'keydown'].forEach((ev) => {
  document.addEventListener(ev, () => {
    desbloquearAudio();
    pedirPantallaActiva().then(pintarEstadoPantalla); // el vídeo también necesita un toque
  }, { passive: true });
});
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible') pedirPantallaActiva().then(pintarEstadoPantalla);
});
