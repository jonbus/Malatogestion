/* Deshacer «recibido» y «entregado» de un encargo (D-334). Solo en local. */
const BASE = process.env.BASE || 'http://127.0.0.1:8099';
let fallos = 0;
const mal = (t) => { console.log('  FALLO: ' + t); fallos++; };

async function post(ruta, cuerpo) {
  const r = await fetch(BASE + ruta, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(cuerpo)
  });
  return { ok: r.ok, status: r.status, d: await r.json().catch(() => ({})) };
}
const estado = async () => (await (await fetch(BASE + '/api/estado')).json());

const NOMBRE = 'PRUEBA-DESHACER-' + Date.now();
const creado = await post('/api/encargo-fecha', {
  quien: 'co1', que: NOMBRE, cliente: 'Prueba', tipo: 'dia',
  desde: '2026-12-20', hasta: '2026-12-20', dias: [], antelacion: 0,
  quienPide: 'coordinacion', quienRecibe: 'coordinacion'
});
if (!creado.ok) mal('no se pudo crear');
const id = creado.d.encargo.id;

const leer = async () => {
  const e = (await estado()).encargosFecha.find(x => x.id === id) || {};
  return { recibido: (e.recibidos || {})['2026-12-20'] || null,
           entregado: (e.entregados || {})['2026-12-20'] || null };
};

/* marcar recibido y entregado */
await post('/api/encargo-fecha-hecho', { id, cual: 'recibido', fecha: '2026-12-20', valor: true, quien: 'co1' });
await post('/api/encargo-fecha-hecho', { id, cual: 'entregado', fecha: '2026-12-20', valor: true, quien: 'co1' });
let m = await leer();
if (m.recibido !== 'co1' || m.entregado !== 'co1') mal('no se marcaron recibido y entregado');

/* deshacer el entregado */
const d1 = await post('/api/encargo-fecha-hecho', { id, cual: 'entregado', fecha: '2026-12-20', valor: false, quien: 'co1' });
if (!d1.ok) mal('no se pudo deshacer el entregado');
m = await leer();
if (m.entregado) mal('el entregado sigue marcado después de deshacerlo');
if (m.recibido !== 'co1') mal('al deshacer el entregado se ha perdido el recibido');

/* deshacer el recibido */
const d2 = await post('/api/encargo-fecha-hecho', { id, cual: 'recibido', fecha: '2026-12-20', valor: false, quien: 'co1' });
if (!d2.ok) mal('no se pudo deshacer el recibido');
m = await leer();
if (m.recibido) mal('el recibido sigue marcado después de deshacerlo');

/* y se puede volver a marcar */
await post('/api/encargo-fecha-hecho', { id, cual: 'recibido', fecha: '2026-12-20', valor: true, quien: 'co1' });
m = await leer();
if (m.recibido !== 'co1') mal('no se puede volver a marcar después de deshacer');

/* limpieza */
await post('/api/encargo-fecha-borrar', { id, quien: 'co1' });
console.log(fallos ? '  FALLOS: ' + fallos : '  TODO BIEN');
process.exit(fallos ? 1 : 0);
