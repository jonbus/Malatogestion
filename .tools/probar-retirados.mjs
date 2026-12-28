/* «Retirados / Caducados»: prueba del servidor (docs/nube/netlify/functions/nucleo.js).
   Usa crearManejador directamente con un almacén falso en memoria que imita el
   fichero de verdad ({ estado: { ... } }). Así NO toca docs/nube/.datos/estado.json
   ni el servidor del puerto 8099, y se puede lanzar en cualquier momento:

     node .tools/probar-retirados.mjs
*/
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const nucleo = require('../docs/nube/netlify/functions/nucleo.js');
const {
  MOTIVOS_RETIRADO, DESTINOS_RETIRADO,
  RETIRADO_FOTO_MAX_BYTES, RETIRADO_ESTADO_MAX
} = nucleo;

let fallos = 0;
const ok = (nombre, cond, extra) => {
  console.log(`   ${cond ? 'OK  ' : 'FALLO'}  ${nombre}` +
    (!cond && extra !== undefined ? '  -> ' + JSON.stringify(extra) : ''));
  if (!cond) fallos++;
};

/* Almacén falso: el "fichero" guardado es { estado: {...} }, como el del
   servidor local. Cada setJSON fusiona por clave, igual que el de verdad. */
function almacenFalso(inicial) {
  let bruto = JSON.stringify({ estado: inicial });
  let nEscrituras = 0;
  return {
    async get(clave, opciones) {
      const todo = JSON.parse(bruto);
      const v = todo[clave];
      if (v === undefined) return null;
      return opciones && opciones.type === 'json' ? v : JSON.stringify(v);
    },
    async setJSON(clave, valor) {
      const todo = JSON.parse(bruto);
      todo[clave] = JSON.parse(JSON.stringify(valor));
      bruto = JSON.stringify(todo);
      nEscrituras++;
    },
    bruto: () => bruto,
    escrituras: () => nEscrituras
  };
}

const llamar = (manejar, metodo, ruta, cuerpo) =>
  manejar({ metodo, ruta, cuerpo: cuerpo === undefined ? null : JSON.stringify(cuerpo) });
const post = (m, ruta, cuerpo) => llamar(m, 'POST', ruta, cuerpo);
const get = (m, ruta) => llamar(m, 'GET', ruta);

const HOY = nucleo.hoyISO('Europe/Madrid');
const haceDias = (n) => {
  const d = new Date();
  d.setDate(d.getDate() - n);
  return d.toLocaleDateString('en-CA', { timeZone: 'Europe/Madrid' });
};
const esHora = (x) => /^\d{2}:\d{2}$/.test(String(x || ''));
const esISO = (x) => /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(String(x || ''));

/* Un estado "de verdad", con de todo, para comprobar que los retirados no
   rompen ni pisan nada de lo que ya había. */
const CAMPOS_DE_SIEMPRE = [
  'marcas', 'estados', 'avisos', 'traslados', 'notas', 'encargos', 'fichajes',
  'recuentos', 'tahona', 'zuaza', 'encargosFecha', 'cascadas', 'nombres',
  'proveedores', 'plantilla', 'borrados', 'ventanas'
];
function estadoExistente() {
  return {
    version: 7,
    marcas: { [HOY + '|md0.1']: { q: 'op1', h: '10:00' } },
    estados: { [HOY + '|t1']: { estado: 'encurso', motivo: 'a medias', q: 'co1', h: '10:05' } },
    avisos: { [HOY + '|t2']: { hora: '12:00', repetir: 5, activo: true, q: 'ge1', h: '10:06' } },
    traslados: { [HOY + '|op|td1']: { f: HOY } },
    notas: [{ id: 'n1', texto: 'Nota de siempre', fecha: HOY, tipo: 'general',
              quien: 'ge1', para: null, hecha: false, hora: '09:00' }],
    encargos: [{ id: 'e1', t: 'Tarea de siempre', p: 'tienda', q: 'co1', h: '09:00',
                 hecho: false, f: HOY, tipo: 'extra', diario: false }],
    fichajes: [{ q: 'op1', p: 'tienda', e: '09:00', s: null, dia: HOY }],
    recuentos: { [HOY]: { pollos: 1, codillos: 2, patatas: 3, bravas: 4,
                           q: 'co1', h: '09:00', aprobado: true, qAprueba: 'co1' } },
    tahona: { [HOY]: { entrada: { txapata: 10, txapatita: 5, barra: 3, cuarto: 2, txoripan: 1 },
                       q: 'op1', h: '09:00' } },
    zuaza: { [HOY]: { devolucion: { casero: 1, barra_casera: 0, molde: 0, integral: 0,
                                    cereales: 0, maiz: 0, pasas_nueces: 0, txoripan: 0 },
                      q: 'op1', h: '18:00' } },
    encargosFecha: [{ id: 'ef1', que: 'Pan', producto: 'Casero', cantidad: 2, tipo: 'dia',
                      desde: HOY, hasta: HOY, dias: [], antelacion: 0,
                      quienPide: 'coordinacion', quienRecibe: 'coordinacion', q: 'co1', h: '09:00',
                      pedidos: {}, recibidos: {}, entregados: {} }],
    cascadas: {},
    nombres: ['Tarea de siempre'],
    proveedores: [{ n: 'Zuaza', cs: [{ p: 'Patxi', t: '34635739926' }] }],
    plantilla: { 'tarea x': { t: 'Texto de siempre', n: null, q: 'ge1', h: '09:00' } },
    borrados: [],
    ventanas: { [HOY.slice(0, 7) + '|tahona']: { q: 'co1', h: '09:00', dia: HOY + ' 09:00', hasta: null } }
  };
}

/* Un alta válida de base; cada prueba cambia lo que necesita. */
const altaBase = {
  producto: 'Yogur natural', ci: '12345', cantidad: 3,
  motivo: 'caducado', destino: 'camara', obs: 'Caducó ayer'
};
const alta = (quien, extra) => Object.assign({}, altaBase, { quien: quien }, extra || {});

/* Una foto PNG de 1x1 de verdad, pequeñita. */
const PNG = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==';
const FOTO_GRANDE = 'data:image/jpeg;base64,' + Buffer.alloc(RETIRADO_FOTO_MAX_BYTES + 1024).toString('base64');
const FOTO_JUSTA = 'data:image/jpeg;base64,' + Buffer.alloc(RETIRADO_FOTO_MAX_BYTES).toString('base64');

console.log(`\n   === Retirados / Caducados · ${HOY} ===\n`);

/* ============================================================ 1 · de partida */
console.log('   1) el estado de siempre sigue entero');
const base = estadoExistente();
const store = almacenFalso(base);
const m = nucleo.crearManejador({ store });
const e0 = await get(m, '/api/estado');
ok('GET /api/estado responde 200', e0.status === 200 && e0.body.ok === true, e0.body && e0.body.error);
ok('trae TODOS los campos de siempre',
  CAMPOS_DE_SIEMPRE.every(k => e0.body[k] !== undefined),
  CAMPOS_DE_SIEMPRE.filter(k => e0.body[k] === undefined));
ok('y ahora también retirados, como lista vacía',
  Array.isArray(e0.body.retirados) && e0.body.retirados.length === 0, e0.body.retirados);

/* ================================================================= 2 · altas */
console.log('\n   2) alta: la apunta cualquier puesto (tienda, coordinación, jefa)');
const r1 = await post(m, '/api/retirado', alta('op1'));
ok('tienda (op1) apunta: 201 y ok', r1.status === 201 && r1.body.ok === true,
  { status: r1.status, body: r1.body });
ok('devuelve { retirados: [...] } con el nuevo', Array.isArray(r1.body.retirados) &&
  r1.body.retirados.length === 1 && r1.body.retirado &&
  r1.body.retirados[0].id === r1.body.retirado.id, r1.body.retirados && r1.body.retirados.length);
const id1 = r1.body.retirado && r1.body.retirado.id;
const rec1 = r1.body.retirado || {};
ok('id único con prefijo ret-', /^ret-[a-z0-9]+-[a-z0-9]+$/.test(String(id1)), id1);
ok('guarda producto, ci, cantidad, motivo, destino y obs',
  rec1.producto === 'Yogur natural' && rec1.ci === '12345' && rec1.cantidad === 3 &&
  rec1.motivo === 'caducado' && rec1.destino === 'camara' && rec1.obs === 'Caducó ayer', rec1);
ok('guarda quién lo apuntó (quien = op1)', rec1.quien === 'op1', rec1.quien);
ok('fecha y hora automáticas de hoy', rec1.fecha === HOY && esHora(rec1.hora),
  { fecha: rec1.fecha, hora: rec1.hora });
ok('y el momento exacto (creadoEl ISO)', esISO(rec1.creadoEl), rec1.creadoEl);
ok('sin foto si no se manda', !('foto' in rec1), Object.keys(rec1));

const r2 = await post(m, '/api/retirado', alta('co1', {
  producto: 'Queso curado', ci: 'Q-77', cantidad: 1, motivo: 'roto', destino: 'fregadera', obs: ''
}));
ok('coordinación (co1) apunta: 201', r2.status === 201 && r2.body.ok === true, r2.body);
ok('acepta motivo roto y destino fregadera', r2.body.retirado &&
  r2.body.retirado.motivo === 'roto' && r2.body.retirado.destino === 'fregadera', r2.body.retirado);

const r3 = await post(m, '/api/retirado', alta('ge1', {
  producto: 'Embutido proveedor', cantidad: 2.5, motivo: 'proveedor', destino: 'basura',
  proveedor: '  Digasa  ', costeUnitario: 4.2
}));
ok('la Jefa (ge1) apunta: 201', r3.status === 201 && r3.body.ok === true, r3.body);
ok('acepta motivo proveedor, destino basura y cantidad decimal', r3.body.retirado &&
  r3.body.retirado.motivo === 'proveedor' && r3.body.retirado.destino === 'basura' &&
  r3.body.retirado.cantidad === 2.5, r3.body.retirado);
ok('D-427: guarda proveedor (sin espacios) y coste unitario en el alta',
  r3.body.retirado && r3.body.retirado.proveedor === 'Digasa' &&
  r3.body.retirado.costeUnitario === 4.2, r3.body.retirado);

const r4 = await post(m, '/api/retirado', {
  quien: 'op2', producto: 'Pan duro', cantidad: 4, motivo: 'otro', destino: 'camara'
});
ok('tienda (op2) con lo mínimo (sin ci ni obs): 201', r4.status === 201 && r4.body.ok === true, r4.body);
ok('ci y obs quedan como texto vacío (no undefined)',
  r4.body.retirado && r4.body.retirado.ci === '' && r4.body.retirado.obs === '', r4.body.retirado);
ok('D-427: sin proveedor ni coste, quedan como texto vacío y SIN costeUnitario',
  r4.body.retirado && r4.body.retirado.proveedor === '' && !('costeUnitario' in r4.body.retirado),
  r4.body.retirado);

const r5 = await post(m, '/api/retirado', {
  quien: 'op3', producto: '  Plátanos  ', ci: '  F-9  ', cantidad: '1.234',
  motivo: 'otro', destino: 'basura', obs: '  con manchas  '
});
ok('op3 también puede apuntar: 201', r5.status === 201 && r5.body.ok === true, r5.body);
ok('recorta espacios y redondea la cantidad a 2 decimales',
  r5.body.retirado && r5.body.retirado.producto === 'Plátanos' &&
  r5.body.retirado.ci === 'F-9' && r5.body.retirado.cantidad === 1.23 &&
  r5.body.retirado.obs === 'con manchas', r5.body.retirado);

const ids = [r1, r2, r3, r4, r5].map(r => r.body.retirado && r.body.retirado.id);
ok('el orden es del MÁS VIEJO al MÁS NUEVO (el nuevo, al final)',
  JSON.stringify(r5.body.retirados.map(x => x.id)) === JSON.stringify(ids),
  r5.body.retirados.map(x => x.id));
const id2 = ids[1], id3 = ids[2], id4 = ids[3], id5 = ids[4];

/* D-427 · proveedor y coste unitario: valores límite en el alta */
const rCero = await post(m, '/api/retirado', {
  quien: 'op1', producto: 'Coste cero', cantidad: 2, motivo: 'otro', destino: 'basura',
  costeUnitario: 0
});
ok('D-427: costeUnitario 0 es válido y se guarda (no se confunde con «sin coste»)',
  rCero.status === 201 && rCero.body.retirado && rCero.body.retirado.costeUnitario === 0,
  rCero.body && (rCero.body.error || rCero.body.retirado));
const rCosteTexto = await post(m, '/api/retirado', {
  quien: 'op1', producto: 'Coste con coma', cantidad: 1, motivo: 'otro', destino: 'basura',
  costeUnitario: '1,237', proveedor: '  P  '
});
ok('D-427: acepta coste como texto con coma y lo redondea a 2 decimales',
  rCosteTexto.status === 201 && rCosteTexto.body.retirado &&
  rCosteTexto.body.retirado.costeUnitario === 1.24 &&
  rCosteTexto.body.retirado.proveedor === 'P', rCosteTexto.body && (rCosteTexto.body.error || rCosteTexto.body.retirado));
const rProvLargo = await post(m, '/api/retirado', {
  quien: 'op1', producto: 'Proveedor largo', cantidad: 1, motivo: 'otro', destino: 'basura',
  proveedor: 'X'.repeat(100)
});
ok('D-427: el proveedor se corta a 60 caracteres',
  rProvLargo.status === 201 && rProvLargo.body.retirado &&
  rProvLargo.body.retirado.proveedor === 'X'.repeat(60), rProvLargo.body && rProvLargo.body.retirado);
/* se quitan estos tres de prueba para no cambiar los recuentos de después */
for (const rr of [rCero, rCosteTexto, rProvLargo]) {
  const borrar = await post(m, '/api/retirado-borrar', { id: rr.body.retirado.id, quien: 'ge1' });
  ok('(limpieza del alta de prueba: ' + rr.body.retirado.producto + ')', borrar.status === 200, borrar.body);
}

const e1 = await get(m, '/api/estado');
ok('GET /api/estado trae los 5 retirados', (e1.body.retirados || []).length === 5,
  (e1.body.retirados || []).length);
ok('con sus datos y en el mismo orden',
  JSON.stringify((e1.body.retirados || []).map(x => x.id)) === JSON.stringify(ids),
  (e1.body.retirados || []).map(x => x.id));
ok('lo de siempre sigue intacto tras las altas',
  CAMPOS_DE_SIEMPRE.every(k => JSON.stringify(e1.body[k]) === JSON.stringify(e0.body[k])),
  CAMPOS_DE_SIEMPRE.filter(k => JSON.stringify(e1.body[k]) !== JSON.stringify(e0.body[k])));
ok('no toca marcas ni recuentos (no descuenta stock)',
  JSON.stringify(e1.body.marcas) === JSON.stringify(e0.body.marcas) &&
  JSON.stringify(e1.body.recuentos) === JSON.stringify(e0.body.recuentos) &&
  e1.body.fichajes.length === e0.body.fichajes.length, { marcas: e1.body.marcas, recuentos: e1.body.recuentos });

/* ========================================================== 3 · validaciones */
console.log('\n   3) validaciones del alta: lo malo, 400 y sin guardar nada');
const malos = [
  ['producto vacío', { ...altaBase, quien: 'op1', producto: '' }, 'producto'],
  ['producto solo con espacios', { ...altaBase, quien: 'op1', producto: '   ' }, 'producto'],
  ['sin producto', { quien: 'op1', cantidad: 1, motivo: 'otro', destino: 'basura' }, 'producto'],
  ['cantidad 0', { ...altaBase, quien: 'op1', cantidad: 0 }, 'cantidad'],
  ['cantidad negativa', { ...altaBase, quien: 'op1', cantidad: -2 }, 'cantidad'],
  ['cantidad no numérica', { ...altaBase, quien: 'op1', cantidad: 'muchas' }, 'cantidad'],
  ['cantidad vacía', { ...altaBase, quien: 'op1', cantidad: '' }, 'cantidad'],
  ['cantidad booleana', { ...altaBase, quien: 'op1', cantidad: true }, 'cantidad'],
  ['sin cantidad', { quien: 'op1', producto: 'Algo', motivo: 'otro', destino: 'basura' }, 'cantidad'],
  ['motivo raro', { ...altaBase, quien: 'op1', motivo: 'porque sí' }, 'motivo'],
  ['sin motivo', { quien: 'op1', producto: 'Algo', cantidad: 1, destino: 'basura' }, 'motivo'],
  ['destino raro', { ...altaBase, quien: 'op1', destino: 'nevera' }, 'destino'],
  ['sin destino', { quien: 'op1', producto: 'Algo', cantidad: 1, motivo: 'otro' }, 'destino'],
  ['sin quién', { producto: 'Algo', cantidad: 1, motivo: 'otro', destino: 'basura' }, 'quién'],
  ['quién que no existe', { ...altaBase, quien: 'pepe' }, 'quién'],
  ['quién con forma rara', { ...altaBase, quien: 'co' }, 'quién'],
  ['coste unitario negativo', { ...altaBase, quien: 'op1', costeUnitario: -1 }, 'coste'],
  ['coste unitario no numérico', { ...altaBase, quien: 'op1', costeUnitario: 'caro' }, 'coste'],
  ['coste unitario booleano', { ...altaBase, quien: 'op1', costeUnitario: true }, 'coste'],
  ['coste unitario con dos comas', { ...altaBase, quien: 'op1', costeUnitario: '1,2,3' }, 'coste']
];
for (const [nombre, cuerpo, palabra] of malos) {
  const r = await post(m, '/api/retirado', cuerpo);
  const err = String((r.body && r.body.error) || '');
  ok(`${nombre} -> 400 con error claro`, r.status === 400 && r.body.ok === false &&
    err.toLowerCase().includes(palabra), { status: r.status, error: err });
}
const rVacio = await post(m, '/api/retirado', {});
ok('cuerpo vacío -> 400', rVacio.status === 400 && rVacio.body.ok === false, rVacio.body);
const rSinCuerpo = await llamar(m, 'POST', '/api/retirado', undefined);
ok('sin cuerpo -> 400', rSinCuerpo.status === 400 && rSinCuerpo.body.ok === false, rSinCuerpo.body);
const rTxt = await m({ metodo: 'POST', ruta: '/api/retirado', cuerpo: 'esto no es JSON' });
ok('cuerpo que no es JSON -> 400', rTxt.status === 400, rTxt.body);
const eVal = await get(m, '/api/estado');
ok('ninguna alta mala se ha guardado (siguen 5)', (eVal.body.retirados || []).length === 5,
  (eVal.body.retirados || []).length);
ok('los motivos permitidos son caducado/roto/proveedor/otro',
  JSON.stringify(MOTIVOS_RETIRADO) === JSON.stringify(['caducado', 'roto', 'proveedor', 'otro']),
  MOTIVOS_RETIRADO);
ok('los destinos permitidos son camara/fregadera/basura',
  JSON.stringify(DESTINOS_RETIRADO) === JSON.stringify(['camara', 'fregadera', 'basura']),
  DESTINOS_RETIRADO);

/* ==================================================== 4 · quién puede editar */
console.log('\n   4) editar y borrar: solo Jefa y coordinadoras; los demás, 403');
for (const q of ['op1', 'op2', 'op3']) {
  const r = await post(m, '/api/retirado-editar', { id: id1, quien: q, obs: 'NO DEBE GUARDARSE' });
  const err = String((r.body && r.body.error) || '');
  ok(`${q} no puede editar -> 403`, r.status === 403 && r.body.ok === false &&
    /Jefa/i.test(err) && /coordinador/i.test(err), { status: r.status, error: err });
  const b = await post(m, '/api/retirado-borrar', { id: id1, quien: q });
  const errB = String((b.body && b.body.error) || '');
  ok(`${q} no puede borrar -> 403`, b.status === 403 && b.body.ok === false &&
    /Jefa/i.test(errB) && /coordinador/i.test(errB), { status: b.status, error: errB });
}
const trasProhibidos = await get(m, '/api/estado');
const sigue1 = (trasProhibidos.body.retirados || []).find(x => x.id === id1);
ok('tras los intentos prohibidos, el registro sigue igual', !!sigue1 &&
  sigue1.obs === 'Caducó ayer' && (trasProhibidos.body.retirados || []).length === 5, sigue1);
ok('sin quién no se edita -> 400', (await post(m, '/api/retirado-editar', { id: id1, obs: 'x' })).status === 400);
ok('sin quién no se borra -> 400', (await post(m, '/api/retirado-borrar', { id: id1 })).status === 400);
ok('editar sin id -> 400', (await post(m, '/api/retirado-editar', { quien: 'co1', obs: 'x' })).status === 400);
ok('borrar sin id -> 400', (await post(m, '/api/retirado-borrar', { quien: 'co1' })).status === 400);

/* co1: edición parcial (solo obs y ci) */
const ec1 = await post(m, '/api/retirado-editar', {
  id: id1, quien: 'co1', obs: 'Cambiado por co1', ci: '999',
  proveedor: '  Zuaza  ', costeUnitario: '1,50'
});
ok('co1 edita: 200 y ok', ec1.status === 200 && ec1.body.ok === true, { status: ec1.status, body: ec1.body && ec1.body.error });
ok('cambia solo lo que se manda; el resto se queda',
  ec1.body.retirado && ec1.body.retirado.obs === 'Cambiado por co1' && ec1.body.retirado.ci === '999' &&
  ec1.body.retirado.producto === 'Yogur natural' && ec1.body.retirado.cantidad === 3 &&
  ec1.body.retirado.motivo === 'caducado' && ec1.body.retirado.destino === 'camara',
  ec1.body.retirado);
ok('el autor original (quien = op1) NO cambia', ec1.body.retirado && ec1.body.retirado.quien === 'op1',
  ec1.body.retirado && ec1.body.retirado.quien);
ok('anota quién editó (qEdit = co1) y cuándo (hEdit, fEdit, editadoEl)',
  ec1.body.retirado && ec1.body.retirado.qEdit === 'co1' && esHora(ec1.body.retirado.hEdit) &&
  ec1.body.retirado.fEdit === HOY && esISO(ec1.body.retirado.editadoEl), ec1.body.retirado);
ok('no cambia la fecha/hora del apunte original',
  ec1.body.retirado && ec1.body.retirado.fecha === HOY && ec1.body.retirado.hora === rec1.hora,
  ec1.body.retirado && { fecha: ec1.body.retirado.fecha, hora: ec1.body.retirado.hora });
ok('devuelve la lista retirados actualizada', Array.isArray(ec1.body.retirados) &&
  ec1.body.retirados.some(x => x.id === id1 && x.obs === 'Cambiado por co1'), ec1.body.retirados && ec1.body.retirados.length);
ok('D-427: co1 rellena proveedor y coste unitario al editar (texto con coma, sin espacios)',
  ec1.body.retirado && ec1.body.retirado.proveedor === 'Zuaza' &&
  ec1.body.retirado.costeUnitario === 1.5, ec1.body.retirado);

/* co2: varios campos a la vez */
const ec2 = await post(m, '/api/retirado-editar', {
  id: id1, quien: 'co2', cantidad: 4.5, motivo: 'roto', destino: 'fregadera', producto: 'Yogur griego'
});
ok('co2 edita: 200', ec2.status === 200 && ec2.body.ok === true, { status: ec2.status, body: ec2.body && ec2.body.error });
ok('aplica producto, cantidad, motivo y destino',
  ec2.body.retirado && ec2.body.retirado.producto === 'Yogur griego' &&
  ec2.body.retirado.cantidad === 4.5 && ec2.body.retirado.motivo === 'roto' &&
  ec2.body.retirado.destino === 'fregadera', ec2.body.retirado);
ok('conserva lo que no se manda (obs y ci)',
  ec2.body.retirado && ec2.body.retirado.obs === 'Cambiado por co1' && ec2.body.retirado.ci === '999', ec2.body.retirado);
ok('D-427: conserva proveedor y coste unitario si no se mandan',
  ec2.body.retirado && ec2.body.retirado.proveedor === 'Zuaza' &&
  ec2.body.retirado.costeUnitario === 1.5, ec2.body.retirado);
ok('ahora qEdit = co2', ec2.body.retirado && ec2.body.retirado.qEdit === 'co2', ec2.body.retirado && ec2.body.retirado.qEdit);

/* D-427 · quitar el coste con null, conservar el proveedor; coste 0 vale */
const ec3 = await post(m, '/api/retirado-editar', { id: id3, quien: 'co1', costeUnitario: null });
ok('D-427: costeUnitario null lo quita al editar y el proveedor se conserva',
  ec3.status === 200 && ec3.body.retirado && !('costeUnitario' in ec3.body.retirado) &&
  ec3.body.retirado.proveedor === 'Digasa', ec3.body && (ec3.body.error || ec3.body.retirado));
const ec4 = await post(m, '/api/retirado-editar', { id: id4, quien: 'ge1', costeUnitario: 0, proveedor: 'PanMalato' });
ok('D-427: la Jefa puede poner coste 0 y proveedor al editar',
  ec4.status === 200 && ec4.body.retirado && ec4.body.retirado.costeUnitario === 0 &&
  ec4.body.retirado.proveedor === 'PanMalato', ec4.body && (ec4.body.error || ec4.body.retirado));
const ec5 = await post(m, '/api/retirado-editar', { id: id4, quien: 'ge1', costeUnitario: 3.456 });
ok('D-427: al editar redondea el coste a 2 decimales',
  ec5.status === 200 && ec5.body.retirado && ec5.body.retirado.costeUnitario === 3.46,
  ec5.body && (ec5.body.error || ec5.body.retirado));
const ec6 = await post(m, '/api/retirado-editar', { id: id4, quien: 'ge1', costeUnitario: '' });
ok('D-427: costeUnitario vacío en la edición también quita el coste',
  ec6.status === 200 && ec6.body.retirado && !('costeUnitario' in ec6.body.retirado),
  ec6.body && (ec6.body.error || ec6.body.retirado));

/* ge1: editar lo que apuntó op2 */
const eg = await post(m, '/api/retirado-editar', { id: id4, quien: 'ge1', producto: 'Pan del día anterior', obs: 'Editado por la Jefa' });
ok('la Jefa (ge1) edita: 200', eg.status === 200 && eg.body.ok === true &&
  eg.body.retirado && eg.body.retirado.producto === 'Pan del día anterior' &&
  eg.body.retirado.qEdit === 'ge1' && eg.body.retirado.quien === 'op2', eg.body.retirado);
/* co1 también puede editar lo que apuntó la jefa (ge1) */
const eg2 = await post(m, '/api/retirado-editar', { id: id3, quien: 'co1', obs: 'Revisado por co1' });
ok('co1 puede editar lo apuntado por ge1: 200', eg2.status === 200 && eg2.body.ok === true &&
  eg2.body.retirado && eg2.body.retirado.obs === 'Revisado por co1' && eg2.body.retirado.quien === 'ge1', eg2.body.retirado);

/* ediciones malas */
const malasEd = [
  ['producto vacío', { id: id1, quien: 'co1', producto: '' }, 'producto'],
  ['cantidad 0', { id: id1, quien: 'co1', cantidad: 0 }, 'cantidad'],
  ['cantidad no numérica', { id: id1, quien: 'co1', cantidad: 'muchas' }, 'cantidad'],
  ['motivo raro', { id: id1, quien: 'co1', motivo: 'raro' }, 'motivo'],
  ['destino raro', { id: id1, quien: 'co1', destino: 'nevera' }, 'destino'],
  ['coste unitario negativo', { id: id1, quien: 'co1', costeUnitario: -3 }, 'coste'],
  ['coste unitario no numérico', { id: id1, quien: 'co1', costeUnitario: 'mucho' }, 'coste'],
  ['coste unitario booleano', { id: id1, quien: 'co1', costeUnitario: false }, 'coste']
];
for (const [nombre, cuerpo, palabra] of malasEd) {
  const r = await post(m, '/api/retirado-editar', cuerpo);
  const err = String((r.body && r.body.error) || '');
  ok(`editar con ${nombre} -> 400`, r.status === 400 && r.body.ok === false &&
    err.toLowerCase().includes(palabra), { status: r.status, error: err });
}
ok('editar sin ningún campo editable -> 400',
  (await post(m, '/api/retirado-editar', { id: id1, quien: 'co1' })).status === 400);
const eNoExiste = await post(m, '/api/retirado-editar', { id: 'ret-no-existe', quien: 'ge1', obs: 'x' });
ok('editar un id que no existe -> 404', eNoExiste.status === 404 && eNoExiste.body.ok === false, eNoExiste.body);
const trasEdMalas = await get(m, '/api/estado');
const rec1Tras = (trasEdMalas.body.retirados || []).find(x => x.id === id1);
ok('las ediciones malas no han tocado el registro', !!rec1Tras &&
  rec1Tras.producto === 'Yogur griego' && rec1Tras.cantidad === 4.5 &&
  rec1Tras.motivo === 'roto' && rec1Tras.destino === 'fregadera', rec1Tras);
ok('D-427: y tampoco el proveedor ni el coste unitario',
  rec1Tras && rec1Tras.proveedor === 'Zuaza' && rec1Tras.costeUnitario === 1.5, rec1Tras);

/* ============================================================== 5 · la foto */
console.log('\n   5) la foto: se guarda dentro del registro, se quita con null y tiene tope');
const rf = await post(m, '/api/retirado', {
  quien: 'op2', producto: 'Leche', ci: 'L-1', cantidad: 2, motivo: 'caducado', destino: 'camara',
  obs: 'Con foto', foto: PNG
});
ok('alta con foto pequeña: 201', rf.status === 201 && rf.body.ok === true, { status: rf.status, body: rf.body && rf.body.error });
const idFoto = rf.body.retirado && rf.body.retirado.id;
ok('la foto viaja DENTRO del registro (campo foto)', rf.body.retirado && rf.body.retirado.foto === PNG,
  rf.body.retirado && String(rf.body.retirado.foto).slice(0, 40));
ok('y en la respuesta retirados', (rf.body.retirados || []).some(x => x.id === idFoto && x.foto === PNG));
const ef = await get(m, '/api/estado');
const enEstado = (ef.body.retirados || []).find(x => x.id === idFoto);
ok('GET /api/estado la trae entera', !!enEstado && enEstado.foto === PNG,
  enEstado && String(enEstado.foto).slice(0, 40));

/* añadir foto a un registro que no tenía */
const ea = await post(m, '/api/retirado-editar', { id: id5, quien: 'co2', foto: PNG });
ok('editar añade una foto: 200 y queda guardada', ea.status === 200 && ea.body.ok === true &&
  ea.body.retirado && ea.body.retirado.foto === PNG, ea.body && (ea.body.error || ea.body.retirado));
const ea2 = await post(m, '/api/retirado-editar', { id: id5, quien: 'co2', obs: 'con foto, sin tocar la foto' });
ok('editar sin mandar foto conserva la que había', ea2.status === 200 && ea2.body.retirado &&
  ea2.body.retirado.foto === PNG && ea2.body.retirado.obs === 'con foto, sin tocar la foto', ea2.body.retirado);
const eq = await post(m, '/api/retirado-editar', { id: id5, quien: 'ge1', foto: null });
ok('foto: null quita la foto: 200 y el campo desaparece', eq.status === 200 && eq.body.ok === true &&
  eq.body.retirado && !('foto' in eq.body.retirado), eq.body && (eq.body.error || eq.body.retirado));
const eqEstado = await get(m, '/api/estado');
const sinFoto = (eqEstado.body.retirados || []).find(x => x.id === id5);
ok('y en GET /api/estado ya no está', !!sinFoto && !('foto' in sinFoto), sinFoto);

/* fotos malas */
const fotosMalas = [
  ['dataURL que no es imagen', 'data:text/plain;base64,aG9sYQ=='],
  ['una URL normal', 'https://ejemplo.com/foto.jpg'],
  ['base64 con caracteres raros', 'data:image/jpeg;base64,@@@'],
  ['un número en vez de foto', 123],
  ['una foto vacía', 'data:image/jpeg;base64,']
];
for (const [nombre, foto] of fotosMalas) {
  const r = await post(m, '/api/retirado', { ...altaBase, quien: 'op1', producto: 'Foto mala', foto });
  ok(`foto inválida (${nombre}) -> 400 y no se guarda`, r.status === 400 && r.body.ok === false,
    { status: r.status, error: r.body.error });
}
const rFotoGigante = await post(m, '/api/retirado', { ...altaBase, quien: 'op1', producto: 'Foto gigante', foto: FOTO_GRANDE });
ok('foto que pasa de 1,5 MB -> 413 con error claro',
  rFotoGigante.status === 413 && rFotoGigante.body.ok === false &&
  /foto/i.test(String(rFotoGigante.body.error)) && /grande/i.test(String(rFotoGigante.body.error)),
  { status: rFotoGigante.status, error: rFotoGigante.body.error });
const rFotoEnorme = await post(m, '/api/retirado', {
  ...altaBase, quien: 'op1', producto: 'Foto enorme', foto: 'data:image/jpeg;base64,' + 'A'.repeat(3 * 1024 * 1024)
});
ok('foto de 3 MB de texto -> 413', rFotoEnorme.status === 413 && rFotoEnorme.body.ok === false,
  { status: rFotoEnorme.status, error: rFotoEnorme.body.error });
const rEditarFotoGigante = await post(m, '/api/retirado-editar', { id: id1, quien: 'co1', foto: FOTO_GRANDE });
ok('editar con foto que pasa de 1,5 MB -> 413', rEditarFotoGigante.status === 413 &&
  rEditarFotoGigante.body.ok === false, { status: rEditarFotoGigante.status, error: rEditarFotoGigante.body.error });
const rFotoJusta = await post(m, '/api/retirado', {
  ...altaBase, quien: 'op3', producto: 'Foto justa', foto: FOTO_JUSTA
});
ok('foto de justo 1,5 MB: se acepta (201)', rFotoJusta.status === 201 && rFotoJusta.body.ok === true,
  { status: rFotoJusta.status, error: rFotoJusta.body.error });
ok('y se guarda entera', rFotoJusta.body.retirado && rFotoJusta.body.retirado.foto === FOTO_JUSTA,
  rFotoJusta.body.retirado && rFotoJusta.body.retirado.foto && rFotoJusta.body.retirado.foto.length);
const idJusta = rFotoJusta.body.retirado && rFotoJusta.body.retirado.id;
const rBorrarJusta = await post(m, '/api/retirado-borrar', { id: idJusta, quien: 'ge1' });
ok('(se quita el registro de la foto justa para no cargar la prueba)', rBorrarJusta.status === 200 &&
  !(rBorrarJusta.body.retirados || []).some(x => x.id === idJusta), rBorrarJusta.body && rBorrarJusta.body.error);
const eTrasFotos = await get(m, '/api/estado');
ok('las fotos malas no se han guardado', (eTrasFotos.body.retirados || []).every(x =>
  x.producto !== 'Foto mala' && x.producto !== 'Foto gigante' && x.producto !== 'Foto enorme' &&
  x.producto !== 'Foto justa'), (eTrasFotos.body.retirados || []).map(x => x.producto));

/* =========================================================== 6 · borrar bien */
console.log('\n   6) borrar: Jefa y coordinadoras; 404 si no existe');
const b1 = await post(m, '/api/retirado-borrar', { id: id2, quien: 'co1' });
ok('co1 borra: 200, ok y borrados: 1', b1.status === 200 && b1.body.ok === true && b1.body.borrados === 1,
  { status: b1.status, body: b1.body && b1.body.error });
ok('desaparece de retirados de la respuesta', !(b1.body.retirados || []).some(x => x.id === id2),
  (b1.body.retirados || []).map(x => x.id));
const b2 = await post(m, '/api/retirado-borrar', { id: id3, quien: 'co2' });
ok('co2 borra: 200', b2.status === 200 && b2.body.ok === true &&
  !(b2.body.retirados || []).some(x => x.id === id3), b2.body && b2.body.error);
const b3 = await post(m, '/api/retirado-borrar', { id: idFoto, quien: 'ge1' });
ok('la Jefa (ge1) borra: 200', b3.status === 200 && b3.body.ok === true &&
  !(b3.body.retirados || []).some(x => x.id === idFoto), b3.body && b3.body.error);
const bNo = await post(m, '/api/retirado-borrar', { id: 'ret-no-existe', quien: 'ge1' });
ok('borrar un id que no existe -> 404', bNo.status === 404 && bNo.body.ok === false, bNo.body);
const bDos = await post(m, '/api/retirado-borrar', { id: id2, quien: 'ge1' });
ok('borrar dos veces el mismo -> 404', bDos.status === 404, bDos.body);
const eB = await get(m, '/api/estado');
const idsFinal = (eB.body.retirados || []).map(x => x.id);
ok('GET /api/estado ya no trae los borrados',
  !idsFinal.includes(id2) && !idsFinal.includes(id3) && !idsFinal.includes(idFoto), idsFinal);
ok('y sí trae los que quedan (id1, id4, id5)', idsFinal.includes(id1) && idsFinal.includes(id4) && idsFinal.includes(id5), idsFinal);

/* ============================================== 7 · lo guardado y lo de siempre */
console.log('\n   7) el fichero: forma {estado:{...}} y nada de lo de siempre roto');
const bruto = JSON.parse(store.bruto());
ok('el fichero guarda la forma {estado:{...}}', bruto && typeof bruto.estado === 'object' &&
  Array.isArray(bruto.estado.retirados), Object.keys(bruto));
ok('los retirados van DENTRO de estado (no en la raíz)', !('retirados' in bruto) &&
  Array.isArray(bruto.estado.retirados), Object.keys(bruto));
ok('y las claves de siempre siguen en estado',
  CAMPOS_DE_SIEMPRE.every(k => bruto.estado[k] !== undefined),
  CAMPOS_DE_SIEMPRE.filter(k => bruto.estado[k] === undefined));
ok('la versión sube con cada escritura (7 + escrituras = versión)',
  bruto.estado.version === 7 + store.escrituras(), { version: bruto.estado.version, escrituras: store.escrituras() });
const eFin = await get(m, '/api/estado');
ok('GET /api/estado sigue trayendo todos los campos de siempre',
  CAMPOS_DE_SIEMPRE.every(k => eFin.body[k] !== undefined),
  CAMPOS_DE_SIEMPRE.filter(k => eFin.body[k] === undefined));
const distintos = CAMPOS_DE_SIEMPRE.filter(k => JSON.stringify(eFin.body[k]) !== JSON.stringify(e0.body[k]));
ok('lo de siempre tiene EXACTAMENTE el mismo contenido que al principio', distintos.length === 0,
  distintos.map(k => ({ campo: k, antes: e0.body[k], ahora: eFin.body[k] })));
ok('marcas y recuentos siguen igual (no descuenta stock ni toca el recuento)',
  JSON.stringify(eFin.body.marcas) === JSON.stringify(e0.body.marcas) &&
  JSON.stringify(eFin.body.recuentos) === JSON.stringify(e0.body.recuentos) &&
  JSON.stringify(eFin.body.tahona) === JSON.stringify(e0.body.tahona) &&
  JSON.stringify(eFin.body.zuaza) === JSON.stringify(e0.body.zuaza), null);
ok('y la lista final de retirados es la esperada, en orden',
  JSON.stringify(eFin.body.retirados.map(x => x.id)) === JSON.stringify([id1, id4, id5]),
  eFin.body.retirados.map(x => x.id));
/* D-427: los campos nuevos están en el fichero y sobreviven a las ediciones */
const fin1 = eFin.body.retirados.find(x => x.id === id1) || {};
const fin4 = eFin.body.retirados.find(x => x.id === id4) || {};
ok('D-427: el proveedor y el coste unitario quedan guardados en el fichero',
  fin1.proveedor === 'Zuaza' && fin1.costeUnitario === 1.5 &&
  fin4.proveedor === 'PanMalato' && !('costeUnitario' in fin4), { fin1, fin4 });
const enFichero1 = (JSON.parse(store.bruto()).estado.retirados || []).find(x => x.id === id1) || {};
ok('D-427: y también en el estado escrito (no solo en la respuesta)',
  enFichero1.proveedor === 'Zuaza' && enFichero1.costeUnitario === 1.5, enFichero1);

/* =============================================== 8 · poda: 400 días y 500 */
console.log('\n   8) poda de retirados: 400 días y como mucho los últimos 500');
const antiguo = (id, fecha) => ({
  id, producto: 'Producto ' + id, ci: '', cantidad: 1, motivo: 'otro', destino: 'basura',
  obs: '', quien: 'op1', fecha, hora: '10:00', creadoEl: new Date().toISOString()
});
const storePoda = almacenFalso({
  version: 1,
  retirados: [
    antiguo('ret-401', haceDias(401)),
    antiguo('ret-400', haceDias(400)),
    { ...antiguo('ret-399', haceDias(399)), proveedor: 'Zuaza', costeUnitario: 2.25 },
    { ...antiguo('ret-hoy', HOY), proveedor: 'X'.repeat(100), costeUnitario: 'no-es-numero' }
  ]
});
const mPoda = nucleo.crearManejador({ store: storePoda });
const ePoda = await get(mPoda, '/api/estado');
const idsPoda = (ePoda.body.retirados || []).map(x => x.id);
ok('tira el de hace 401 días', !idsPoda.includes('ret-401'), idsPoda);
ok('conserva el de hace 400 días (el límite es >=)', idsPoda.includes('ret-400'), idsPoda);
ok('conserva el de hace 399 días y el de hoy', idsPoda.includes('ret-399') && idsPoda.includes('ret-hoy'), idsPoda);
ok('y no toca el resto del estado', ePoda.status === 200 && Array.isArray(ePoda.body.notas), ePoda.status);
const p399 = (ePoda.body.retirados || []).find(x => x.id === 'ret-399') || {};
ok('D-427: la poda conserva proveedor y coste unitario',
  p399.proveedor === 'Zuaza' && p399.costeUnitario === 2.25, p399);
const pHoy = (ePoda.body.retirados || []).find(x => x.id === 'ret-hoy') || {};
ok('D-427: la poda limpia un coste no válido (no borra el registro) y corta el proveedor a 60',
  pHoy.id === 'ret-hoy' && !('costeUnitario' in pHoy) &&
  pHoy.proveedor === 'X'.repeat(60), pHoy);

const muchos = [];
for (let i = 0; i < 505; i++) muchos.push(antiguo('ret-r' + String(i).padStart(3, '0'), HOY));
const store500 = almacenFalso({ version: 1, retirados: muchos });
const m500 = nucleo.crearManejador({ store: store500 });
const e500 = await get(m500, '/api/estado');
const ids500 = (e500.body.retirados || []).map(x => x.id);
ok('con 505 registros se queda con 500', ids500.length === 500, ids500.length);
ok('tira los 5 más viejos', !ids500.includes('ret-r000') && !ids500.includes('ret-r004') &&
  ids500[0] === 'ret-r005', ids500.slice(0, 3));
ok('conserva el más nuevo al final', ids500[ids500.length - 1] === 'ret-r504', ids500.slice(-1));
/* una alta con 500 dentro: entra la nueva y sale la más vieja de las 500 */
const storeLleno = almacenFalso({ version: 1, retirados: muchos.map(x => JSON.parse(JSON.stringify(x))) });
const mLleno = nucleo.crearManejador({ store: storeLleno });
const rLleno = await post(mLleno, '/api/retirado', alta('op1', { producto: 'El más nuevo' }));
const idsLleno = (rLleno.body.retirados || []).map(x => x.id);
ok('con 505 guardados, un alta deja 500 y conserva el nuevo al final',
  rLleno.status === 201 && idsLleno.length === 500 && idsLleno[idsLleno.length - 1] === rLleno.body.retirado.id,
  { status: rLleno.status, largo: idsLleno.length, ultimo: idsLleno[idsLleno.length - 1] });
/* al entrar la nueva, la lista pasa a 501 y sale el más viejo de los 500 que
   ya había (r005; los r000..r004 ya habían caído al podar los 505) */
ok('y el que cae es el más viejo de los 500 que había', !idsLleno.includes('ret-r000') &&
  !idsLleno.includes('ret-r005') && idsLleno[0] === 'ret-r006', idsLleno.slice(0, 3));

/* ================================================ 9 · tope del estado: 25 MB */
console.log('\n   9) tope del estado (25 MB): no se tumba lo que ya hay');
const fotoGrande = 'data:image/jpeg;base64,' + Buffer.alloc(1.4 * 1024 * 1024).toString('base64');
const llenos = [];
for (let i = 0; i < 15; i++) {
  llenos.push({
    id: 'ret-g' + String(i).padStart(2, '0'), producto: 'Grande ' + i, ci: '', cantidad: 1,
    motivo: 'otro', destino: 'basura', obs: '', quien: 'op1', fecha: HOY, hora: '10:00',
    creadoEl: new Date().toISOString(), foto: fotoGrande
  });
}
const storeTope = almacenFalso({ version: 1, retirados: llenos });
const mTope = nucleo.crearManejador({ store: storeTope });
const bytesIniciales = Buffer.byteLength(storeTope.bruto(), 'utf8');
ok('el estado de prueba pasa de 25 MB', bytesIniciales > RETIRADO_ESTADO_MAX,
  { bytes: bytesIniciales, tope: RETIRADO_ESTADO_MAX });
const rTopeAlta = await post(mTope, '/api/retirado', alta('op1', { producto: 'Una más' }));
ok('un alta que pase de 25 MB -> 413 «demasiado grande»',
  rTopeAlta.status === 413 && rTopeAlta.body.ok === false &&
  /demasiado grande/i.test(String(rTopeAlta.body.error)),
  { status: rTopeAlta.status, error: rTopeAlta.body.error });
ok('y NO se ha guardado nada (ni una escritura, siguen 15)',
  storeTope.escrituras() === 0 &&
  JSON.parse(storeTope.bruto()).estado.retirados.length === 15,
  { escrituras: storeTope.escrituras(), largo: JSON.parse(storeTope.bruto()).estado.retirados.length });
const rTopeEd = await post(mTope, '/api/retirado-editar', { id: 'ret-g00', quien: 'co1', obs: 'una edición' });
ok('una edición que pase de 25 MB -> 413 «demasiado grande» y sin guardar',
  rTopeEd.status === 413 && /demasiado grande/i.test(String(rTopeEd.body.error)) &&
  storeTope.escrituras() === 0 && JSON.parse(storeTope.bruto()).estado.retirados[0].obs === '',
  { status: rTopeEd.status, error: rTopeEd.body.error, escrituras: storeTope.escrituras() });
const rTopeBorrar = await post(mTope, '/api/retirado-borrar', { id: 'ret-g00', quien: 'ge1' });
const trasBorrar = JSON.parse(storeTope.bruto()).estado;
ok('borrar SÍ se permite aunque el estado venga por encima del tope (así se recupera)',
  rTopeBorrar.status === 200 && rTopeBorrar.body.ok === true &&
  trasBorrar.retirados.length === 14 && storeTope.escrituras() === 1,
  { status: rTopeBorrar.status, error: rTopeBorrar.body.error, largo: trasBorrar.retirados.length });
ok('y el resto del estado sigue ahí, con la forma {estado:{...}}',
  !!trasBorrar && trasBorrar.version === 2 && Array.isArray(trasBorrar.retirados) &&
  trasBorrar.retirados.every(x => x.foto && x.foto.startsWith('data:image/jpeg;base64,')),
  { version: trasBorrar.version });

/* ====================================== 10 · trabajadores reales (opcional) */
console.log('\n   10) si se pasa la plantilla real de trabajadores, «existe» es estar en ella');
const mPlantilla = nucleo.crearManejador({
  store: almacenFalso({ version: 1 }),
  trabajadores: { op1: { ini: 'T.1' }, co1: { ini: 'S.M.' }, ge1: { ini: 'J' } }
});
const rP1 = await post(mPlantilla, '/api/retirado', alta('op2'));
ok('con plantilla {op1, co1, ge1}, op2 no existe -> 400', rP1.status === 400 &&
  /quién/i.test(String(rP1.body.error)), { status: rP1.status, error: rP1.body.error });
const rP2 = await post(mPlantilla, '/api/retirado', alta('op1'));
ok('y op1 (que sí está) apunta: 201', rP2.status === 201, { status: rP2.status, error: rP2.body.error });

/* ================================================= 11 · archivar (D-424) */
console.log('\n   11) archivar: deja de estar activo, apunta quién/cuándo y borra la foto');
const storeArch = almacenFalso(estadoExistente());
const mA = nucleo.crearManejador({ store: storeArch });
const a1 = await post(mA, '/api/retirado', alta('op1', { producto: 'Con foto', foto: PNG }));
const a2 = await post(mA, '/api/retirado', alta('co2', { producto: 'Sin foto' }));
const a3 = await post(mA, '/api/retirado', alta('ge1', { producto: 'Para borrar' }));
const idA1 = a1.body.retirado && a1.body.retirado.id;
const idA2 = a2.body.retirado && a2.body.retirado.id;
const idA3 = a3.body.retirado && a3.body.retirado.id;
ok('un alta nueva trae archivado:false por defecto',
  a1.body.retirado && a1.body.retirado.archivado === false, a1.body.retirado);
ok('la nueva con foto se guarda con su foto', !!(a1.body.retirado && a1.body.retirado.foto === PNG));

/* permisos: tienda no puede archivar */
const archOp = await post(mA, '/api/retirado-archivar', { id: idA1, quien: 'op1' });
ok('tienda (op1) NO puede archivar -> 403', archOp.status === 403 && archOp.body.ok === false, archOp.body);
const trasOp = await get(mA, '/api/estado');
const recTrasOp = (trasOp.body.retirados || []).find(x => x.id === idA1);
ok('el 403 no toca nada: sigue activo y con foto',
  recTrasOp && recTrasOp.archivado !== true && recTrasOp.foto === PNG, recTrasOp);

/* faltan datos / no existe */
const archSinId = await post(mA, '/api/retirado-archivar', { quien: 'co1' });
ok('archivar sin id -> 400', archSinId.status === 400 && archSinId.body.ok === false, archSinId.body);
const archSinQuien = await post(mA, '/api/retirado-archivar', { id: idA1 });
ok('archivar sin quién -> 400', archSinQuien.status === 400 && archSinQuien.body.ok === false, archSinQuien.body);
const archNo = await post(mA, '/api/retirado-archivar', { id: 'ret-no-existe', quien: 'co1' });
ok('archivar un id que no existe -> 404', archNo.status === 404 && archNo.body.ok === false, archNo.body);
const archSinCuerpo = await llamar(mA, 'POST', '/api/retirado-archivar', undefined);
ok('archivar sin cuerpo -> 400', archSinCuerpo.status === 400 && archSinCuerpo.body.ok === false, archSinCuerpo.body);

/* co1 archiva la que tiene foto */
const arch1 = await post(mA, '/api/retirado-archivar', { id: idA1, quien: 'co1' });
const recArch1 = arch1.body.retirado || {};
ok('co1 archiva: 200, ok y devuelve el retirado', arch1.status === 200 && arch1.body.ok === true &&
  recArch1.id === idA1, { status: arch1.status, body: arch1.body && arch1.body.error });
ok('queda archivado:true con qArchivo/hArchivo/fArchivo/archivadoEl',
  recArch1.archivado === true && recArch1.qArchivo === 'co1' && esHora(recArch1.hArchivo) &&
  recArch1.fArchivo === HOY && esISO(recArch1.archivadoEl), recArch1);
ok('al archivar se BORRA la foto (ni en la respuesta ni en el registro)',
  !('foto' in recArch1) && !recArch1.foto, recArch1.foto && recArch1.foto.slice(0, 40));
ok('sigue en retirados de la respuesta (no se borra el registro)',
  (arch1.body.retirados || []).some(x => x.id === idA1), (arch1.body.retirados || []).map(x => x.id));
ok('no cambia quién lo apuntó ni añade edición', recArch1.quien === 'op1' && !recArch1.qEdit, recArch1);
const eArch = await get(mA, '/api/estado');
const recEstado1 = (eArch.body.retirados || []).find(x => x.id === idA1);
ok('GET /api/estado trae el archivado con archivado:true y SIN foto',
  recEstado1 && recEstado1.archivado === true && recEstado1.qArchivo === 'co1' &&
  recEstado1.fArchivo === HOY && !('foto' in recEstado1),
  recEstado1 && { archivado: recEstado1.archivado, foto: !!recEstado1.foto });
ok('y los no archivados siguen sin archivado o con false',
  (eArch.body.retirados || []).filter(x => x.id === idA2 || x.id === idA3).every(x => x.archivado !== true),
  (eArch.body.retirados || []).map(x => [x.id, x.archivado]));
const guardadoArch = JSON.parse(storeArch.bruto()).estado.retirados.find(x => x.id === idA1);
ok('el fichero guardado tampoco tiene la foto del archivado',
  guardadoArch && guardadoArch.archivado === true && guardadoArch.foto === undefined,
  guardadoArch && Object.keys(guardadoArch));

/* la Jefa archiva la que no tiene foto; co2 también puede */
const arch2 = await post(mA, '/api/retirado-archivar', { id: idA2, quien: 'ge1' });
ok('la Jefa (ge1) archiva: 200 y archivado:true', arch2.status === 200 && arch2.body.retirado &&
  arch2.body.retirado.archivado === true && arch2.body.retirado.qArchivo === 'ge1', arch2.body && arch2.body.error);
const arch3 = await post(mA, '/api/retirado-archivar', { id: idA3, quien: 'co2' });
ok('co2 archiva: 200 y archivado:true', arch3.status === 200 && arch3.body.retirado &&
  arch3.body.retirado.archivado === true && arch3.body.retirado.qArchivo === 'co2', arch3.body && arch3.body.error);
/* archivar dos veces: no revienta; se actualiza el último archivo */
const archDos = await post(mA, '/api/retirado-archivar', { id: idA1, quien: 'ge1' });
ok('archivar dos veces: 200 y queda con el último qArchivo', archDos.status === 200 &&
  archDos.body.retirado && archDos.body.retirado.archivado === true &&
  archDos.body.retirado.qArchivo === 'ge1', archDos.body && archDos.body.error);
ok('y la lista sigue teniendo los 3 (los archivados no se borran)',
  (archDos.body.retirados || []).length === 3, (archDos.body.retirados || []).length);

/* borrar sigue funcionando sobre un archivado (se conserva /retirado-borrar) */
const borrarArch = await post(mA, '/api/retirado-borrar', { id: idA1, quien: 'ge1' });
ok('un archivado se puede borrar del todo con /retirado-borrar', borrarArch.status === 200 &&
  borrarArch.body.ok === true && !(borrarArch.body.retirados || []).some(x => x.id === idA1),
  borrarArch.body && borrarArch.body.error);

/* lo de siempre no se toca */
const eArchFin = await get(mA, '/api/estado');
const distintosArch = CAMPOS_DE_SIEMPRE.filter(k =>
  JSON.stringify(eArchFin.body[k]) !== JSON.stringify(e0.body[k]));
ok('archivar no toca marcas, notas, recuentos ni el resto de lo de siempre',
  distintosArch.length === 0, distintosArch);

/* =============================================================== resultado */
console.log(`\n   ${fallos === 0 ? 'TODO BIEN' : 'FALLOS: ' + fallos}\n`);
process.exit(fallos === 0 ? 0 : 1);
