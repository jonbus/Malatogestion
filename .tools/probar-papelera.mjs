/* La papelera de encargos (D-333): crear, borrar, ver en la papelera y recuperar.
   Solo contra el servidor local. */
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

const NOMBRE = 'PRUEBA-PAPELERA-' + Date.now();

/* 1 · crear */
const creado = await post('/api/encargo-fecha', {
  quien: 'co1', que: NOMBRE, cliente: 'Prueba', tipo: 'dia',
  desde: '2026-12-20', hasta: '2026-12-20', dias: [], antelacion: 0,
  quienPide: 'coordinacion', quienRecibe: 'coordinacion'
});
if (!creado.ok) mal('no se pudo crear: ' + JSON.stringify(creado.d));
const id = creado.d.encargo && creado.d.encargo.id;
console.log('  creado ' + id);

/* 2 · borrar */
const borrado = await post('/api/encargo-fecha-borrar', { id: id, quien: 'co1' });
if (!borrado.ok) mal('no se pudo borrar');
const trasBorrar = await estado();
if ((trasBorrar.encargosFecha || []).some(x => x.id === id)) mal('sigue en los encargos después de borrarlo');
const papelera = (trasBorrar.borrados || []);
const enPapelera = papelera.find(x => x.id === id);
if (!enPapelera) mal('no aparece en la papelera');
else {
  console.log('  en la papelera: ' + enPapelera.que + ' · borrado el ' + enPapelera.borradoEl + ' por ' + enPapelera.borradoPor);
  if (enPapelera.borradoPor !== 'co1') mal('no guarda quién lo borró');
  if (!enPapelera.borradoEl) mal('no guarda cuándo se borró');
}

/* 3 · al borrar otro, el más reciente va primero */
const otro = await post('/api/encargo-fecha', {
  quien: 'co1', que: NOMBRE + '-2', cliente: 'Prueba', tipo: 'dia',
  desde: '2026-12-21', hasta: '2026-12-21', dias: [], antelacion: 0,
  quienPide: 'coordinacion', quienRecibe: 'coordinacion'
});
const id2 = otro.d.encargo.id;
await post('/api/encargo-fecha-borrar', { id: id2, quien: 'co1' });
const e2 = await estado();
if ((e2.borrados || [])[0].id !== id2) mal('el borrado más reciente no sale el primero');

/* 4 · recuperar el primero */
const vuelta = await post('/api/encargo-fecha-recuperar', { id: id, quien: 'co1' });
if (!vuelta.ok) mal('no se pudo recuperar: ' + JSON.stringify(vuelta.d));
const e3 = await estado();
if (!(e3.encargosFecha || []).some(x => x.id === id)) mal('no vuelve a los encargos');
if ((e3.borrados || []).some(x => x.id === id)) mal('sigue en la papelera después de recuperarlo');
if (e3.encargosFecha.find(x => x.id === id).borradoPor) mal('se queda la marca de borrado al recuperarlo');

/* 5 · recuperar algo que no está */
const nada = await post('/api/encargo-fecha-recuperar', { id: 'no-existe' });
if (nada.status !== 404) mal('recuperar algo que no existe no da 404');

/* limpieza: se dejan fuera los dos de prueba */
await post('/api/encargo-fecha-borrar', { id: id, quien: 'co1' });
await post('/api/encargo-fecha-borrar', { id: id2, quien: 'co1' });
const fin = await estado();
console.log('  papelera: ' + (fin.borrados || []).length + ' encargo(s)');
console.log(fallos ? '  FALLOS: ' + fallos : '  TODO BIEN');
process.exit(fallos ? 1 : 0);
