/* Llamadas (D-341): el contacto de fuera se guarda, la respuesta se apunta al
   tacharla y queda para el historico. Solo contra el servidor local. */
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

const NOMBRE = 'Contacto Prueba ' + Date.now();
const TEL = '600' + String(Date.now()).slice(-6);

/* 1 - una llamada a alguien que no esta en la agenda */
const creada = await post('/api/encargo', {
  quien: 'co1', t: NOMBRE, p: 'coordinacion', f: '2026-12-01',
  tipo: 'llamada', motivo: 'pedir precio', tel: TEL,
  contactoNuevo: true, nombreContacto: NOMBRE
});
if (!creada.ok) mal('no se pudo crear la llamada');
const llamada = (creada.d.encargos || []).find(x => x.t === NOMBRE);
if (!llamada) mal('la llamada no esta en la lista');

/* 2 - el contacto se ha guardado en la agenda */
const e1 = await estado();
const prov = (e1.proveedores || []).find(p => p.n === NOMBRE);
if (!prov) mal('el contacto no se ha guardado en la agenda');
else if (!(prov.cs || []).some(c => String(c.t) === TEL)) mal('el contacto no lleva el telefono');
else console.log('  contacto guardado: ' + prov.n + ' - ' + TEL);

/* 3 - tacharla sin respuesta NO se bloquea (se pide despues) */
const hecha = await post('/api/encargo-hecho', { id: llamada.id, quien: 'co1' });
if (!hecha.ok) mal('no se pudo tachar la llamada');

/* 4 - la respuesta, despues */
const resp = await post('/api/encargo-respuesta',
  { id: llamada.id, respuesta: 'dice que 3,50', quien: 'co1' });
if (!resp.ok) mal('no se pudo guardar la respuesta');
const e2 = await estado();
const final = (e2.encargos || []).find(x => x.id === llamada.id);
if (!final) mal('la llamada ha desaparecido');
else {
  if (!final.hecho) mal('la llamada no esta hecha');
  if (String(final.respuesta || '') !== 'dice que 3,50') mal('la respuesta no se ha guardado');
  else console.log('  respuesta guardada: ' + final.respuesta);
}

/* limpieza */
await post('/api/encargo-borrar', { id: llamada.id });
console.log(fallos ? '  FALLOS: ' + fallos : '  TODO BIEN');
process.exit(fallos ? 1 : 0);
