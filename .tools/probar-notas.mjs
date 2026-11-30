/* Las notas del calendario: las siete pruebas de docs/NOTAS.md, de verdad,
   contra el servidor local y contra el index.html que se sirve.

   Uso (con el servidor local ya levantado):
     node docs/nube/servidor-local.mjs 8099      (en otra ventana)
     node .tools/probar-notas.mjs

   No toca las notas que ya hubiera: las de prueba llevan MARCA y se borran.
*/
const BASE = process.env.BASE || 'http://127.0.0.1:8099';
const MARCA = 'PRUEBA-NOTAS-' + Math.random().toString(36).slice(2, 6).toUpperCase();

let fallos = 0;
const ok = (n, c, extra) => {
  console.log(`   ${c ? 'OK  ' : 'FALLO'}  ${n}${!c && extra !== undefined ? '  -> ' + JSON.stringify(extra) : ''}`);
  if (!c) fallos++;
};

const pedir = (ruta, opciones) => fetch(BASE + ruta, Object.assign({ cache: 'no-store' }, opciones || {}));
const post = (ruta, cuerpo) => pedir(ruta, {
  method: 'POST', headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(cuerpo ?? {})
}).then(async r => ({ status: r.status, body: await r.json().catch(() => ({})) }));
const estado = () => pedir('/api/estado').then(r => r.json());

/* ------------------------------------------------------------------ fechas */
const sumar = (f, n) => {
  const [a, m, d] = f.split('-').map(Number);
  const x = new Date(a, m - 1, d);
  x.setDate(x.getDate() + n);
  return x.toLocaleDateString('en-CA');
};

/* ------------------------------------------- sacar las funciones del index.html
   Se prueban LAS DE VERDAD, las que se sirven: no una copia de la idea. */
function sacarFuncion(src, nombre) {
  const ini = src.indexOf('function ' + nombre + '(');
  if (ini < 0) throw new Error('no está la función ' + nombre);
  let nivel = 0;
  for (let k = src.indexOf('{', ini); k < src.length; k++) {
    if (src[k] === '{') nivel++;
    else if (src[k] === '}') { nivel--; if (nivel === 0) return src.slice(ini, k + 1); }
  }
  throw new Error('no se cierra la función ' + nombre);
}

function montarRender(html) {
  const guion = html.split('<script>').pop().split('</script>')[0];
  const DIAS = eval('(' + guion.match(/const DIAS = (\[[\s\S]*?\]);/)[1] + ')');
  const MESES = eval('(' + guion.match(/const MESES = (\[[\s\S]*?\]);/)[1] + ')');
  const PUESTOS = eval('(' + guion.match(/const NOMBRE_DE_PUESTO = (\{[\s\S]*?\});/)[1] + ')');
  const GENTE_NOTAS = eval('(' + guion.match(/const GENTE_NOTAS = (\[[\s\S]*?\]);/)[1] + ')');
  const nombres = ['fechaBuena', 'semanaDe', 'bonito', 'nombreDe', 'escapaTexto',
    'notaEsMia', 'notaVisible', 'notaTickeable', 'notaBorable', 'fechaCorta',
    'notasDeTipo', 'notasPendientesTipo', 'notasHechasTipo',
    'filaNota', 'formNotaHtml', 'bloqueElegirNotas', 'bloqueNotas'];
  const fuente = nombres.map(n => sacarFuncion(guion, n)).join('\n');
  return new Function(
    'notas', 'quien', 'fechaSel', 'DIA', 'DIAS', 'MESES', 'NOMBRE_DE_PUESTO',
    'formNota', 'notasTipo', 'notasVista', 'paraNota', 'textoNota', 'GENTE_NOTAS',
    fuente + '\nreturn { bloqueNotas, formNotaHtml };'
  );
}

const quien = (puesto, id) => ({ puesto, numero: 1, id });
const CO = quien('coordinacion', 'co2');
const TIENDA = quien('tienda', 'op1');
const JEFA = quien('gerencia', 'ge1');

console.log(`\n   === ${BASE} ===`);
console.log(`   marca de las notas de prueba: ${MARCA}\n`);

/* ---------------------------------------------------------------- 0 · en marcha */
const est0 = await estado();
if (!est0 || !est0.dia) {
  console.log('   El servidor no contesta. Levántalo antes:');
  console.log('     node docs/nube/servidor-local.mjs 8099\n');
  process.exit(1);
}
const HOY = est0.dia;
console.log(`   hoy ${HOY}\n`);

/* si quedó basura de una prueba anterior (o de una que se cortó), se tira */
const basura = (est0.notas || []).filter(n => String(n.texto).startsWith('PRUEBA-NOTAS-'));
for (const n of basura) await post('/api/nota-borrar', { id: n.id, quien: 'ge1' });
if (basura.length) console.log(`   (tiradas ${basura.length} notas de pruebas anteriores)\n`);

const creadas = [];

/* ---------------------------------------------------------------- 1 · crear general */
console.log('   1) crear una general');
const g = await post('/api/nota', {
  quien: 'co2', fecha: HOY, texto: `${MARCA} general`, tipo: 'general'
});
ok('se guarda', g.status === 200 && g.body.ok === true, g.body);
ok('con un id único', typeof (g.body.nota || {}).id === 'string' && g.body.nota.id.length > 4,
  g.body.nota);
ok('con fecha de hoy y sin cambiar', g.body.nota && g.body.nota.fecha === HOY, g.body.nota);
ok('de tipo general', g.body.nota && g.body.nota.tipo === 'general', g.body.nota);
ok('sin destinatario', g.body.nota && g.body.nota.para === null, g.body.nota);
ok('sin hacer', g.body.nota && g.body.nota.hecha === false, g.body.nota);
ok('y quien la escribió', g.body.nota && g.body.nota.quien === 'co2', g.body.nota);
const idGen = g.body.nota.id;
creadas.push(idGen);

const e1 = await estado();
ok('está en /api/estado', (e1.notas || []).some(n => n.id === idGen), (e1.notas || []).length);

/* las de antes (el estado venía con el formato viejo, por días) */
ok('las notas son una LISTA', Array.isArray(e1.notas), typeof e1.notas);
const viejas = (e1.notas || []).filter(n => n.texto === 'Prueba' || n.texto === 'Puerta entrada');
ok('las notas viejas no se han perdido al cambiar el formato', viejas.length === 2, viejas);
ok('y la personal vieja tiene su puesto',
  viejas.some(n => n.tipo === 'personal' && n.para === 'coordinacion'), viejas);

/* ---------------------------------------------------------------- 2 · crear personal */
console.log('\n   2) crear una personal de coordinación');
const p = await post('/api/nota', {
  quien: 'ge1', fecha: HOY, texto: `${MARCA} personal`, tipo: 'personal', para: 'coordinacion'
});
ok('se guarda', p.status === 200 && p.body.ok === true, p.body);
ok('con el puesto destinatario', p.body.nota && p.body.nota.para === 'coordinacion', p.body.nota);
ok('de tipo personal', p.body.nota && p.body.nota.tipo === 'personal', p.body.nota);
const idPer = p.body.nota.id;
creadas.push(idPer);

console.log('\n   · una personal SIN destinatario no se guarda');
const sinPara = await post('/api/nota', {
  quien: 'ge1', fecha: HOY, texto: `${MARCA} sin para`, tipo: 'personal'
});
ok('la rechaza (400)', sinPara.status === 400, sinPara);
ok('y no la guarda', !(await estado()).notas.some(n => n.texto === `${MARCA} sin para`));

console.log('\n   · y con basura tampoco');
ok('texto vacío -> 400', (await post('/api/nota', { quien: 'op1', fecha: HOY, texto: '  ' })).status === 400);
ok('fecha mala -> 400', (await post('/api/nota', { quien: 'op1', fecha: 'mañana', texto: 'x' })).status === 400);
ok('sin quien -> 400', (await post('/api/nota', { fecha: HOY, texto: 'x' })).status === 400);
ok('puesto inventado -> 400', (await post('/api/nota',
  { quien: 'ge1', fecha: HOY, texto: 'x', tipo: 'personal', para: 'almacen' })).status === 400);

/* ---------------------------------------- una personal para UNA PERSONA (D-319) */
console.log('\n   · una personal para una persona concreta (tienda 2)');
const paraMi = await post('/api/nota', { quien: 'co2', fecha: HOY,
  texto: `${MARCA} para tienda 2`, tipo: 'personal', para: 'op2' });
ok('se guarda con la persona', paraMi.status === 200 &&
  paraMi.body.nota && paraMi.body.nota.para === 'op2', paraMi.body && paraMi.body.nota);
const idOp2 = paraMi.body.nota && paraMi.body.nota.id;
ok('con un destinatario inventado no', (await post('/api/nota', { quien: 'co2', fecha: HOY,
  texto: 'x', tipo: 'personal', para: 'almacen' })).status === 400);
const tOp2 = await post('/api/nota-hecha', { id: idOp2, quien: 'co2' });
ok('coordinación NO la puede tickear', tOp2.status === 403, tOp2.status);
const tOp2b = await post('/api/nota-hecha', { id: idOp2, quien: 'op2' });
ok('tienda 2 sí la puede tickear', tOp2b.status === 200, tOp2b.status);
await post('/api/nota-hecha', { id: idOp2, quien: 'op2' });   /* se destickea */
if (idOp2) await post('/api/nota-borrar', { id: idOp2, quien: 'ge1' });
/* ---------------------------------------------------------------- la pantalla */
console.log('\n   · la pantalla: el bloque «Notas» y sus funciones');
const html = await (await pedir('/')).text();
for (const [n, s] of [
  ['el bloque «Notas» está en el calendario', 'function bloqueNotas'],
  ['el cálculo del arrastre', 'function notasDelDia'],
  ['el formulario', 'function formNotaHtml'],
  ['el formulario', 'function formNotaHtml'],
  ['la casilla', 'function tickNota'],
  ['los dos tipos: Personal y General', 'bloqueElegirNotas'],
  ['los tres botones: Crear, Ver e Histórico', 'Ver notas ('],
  ['la fecha delante de cada nota', 'nota-fecha'],
  ['la fecha del tickeo (para el histórico)', 'n.fHecha'],
]) ok(n, html.includes(s));

  ['la versión 101', 'v-2026-10-27-101']

const render = montarRender(html);
const guionHtml = html.split('<script>').pop().split('</script>')[0];
const DIAS = eval('(' + guionHtml.match(/const DIAS = (\[[\s\S]*?\]);/)[1] + ')');
const MESES = eval('(' + guionHtml.match(/const MESES = (\[[\s\S]*?\]);/)[1] + ')');
const PUESTOS = eval('(' + guionHtml.match(/const NOMBRE_DE_PUESTO = (\{[\s\S]*?\});/)[1] + ')');
const GENTE_NOTAS = eval('(' + guionHtml.match(/const GENTE_NOTAS = (\[[\s\S]*?\]);/)[1] + ')');

/* pinta el bloque «Notas» con esas notas y ese puesto delante */
const ver = (lista, q, extra) => {
  const o = Object.assign({
    formNota: false, notasTipo: '', notasVista: '', paraNota: '', textoNota: ''
  }, extra || {});
  return render(lista, q, HOY, HOY, DIAS, MESES, PUESTOS,
    o.formNota, o.notasTipo, o.notasVista, o.paraNota, o.textoNota, GENTE_NOTAS).bloqueNotas();
};
const VER = (tipo) => ({ notasTipo: tipo, notasVista: 'ver' });
const HIST = (tipo) => ({ notasTipo: tipo, notasVista: 'historico' });

const notas = (await estado()).notas;

/* 1 · lo primero: elegir Personal o General */
console.log('\n   1) ...y en pantalla: primero Personal o General');
const hElegir = ver(notas, CO);
ok('salen las dos opciones', hElegir.includes('Personal') && hElegir.includes('General'));
ok('y no sale ninguna lista todavía', !hElegir.includes('nota-fila'));

/* 2 · Ver notas: las pendientes, con la fecha delante */
console.log('\n   2) ...Ver notas: las que quedan, con su fecha delante');
const hVer = ver(notas, CO, VER('general'));
ok('la general de la prueba sale', hVer.includes(`${MARCA} general`));
ok('con la fecha delante', hVer.includes('nota-fecha'));
ok('y su casilla para tickear', hVer.includes('class="nota-caja"'));
ok('los tres botones', hVer.includes('Crear nota') && hVer.includes('Ver notas (') &&
  hVer.includes('Histórico ('));

/* 3 · la personal: coordinación sí, tienda no, la Jefa sí */
console.log('\n   3) ...la personal: cada puesto la suya');
ok('coordinación la ve', ver(notas, CO, VER('personal')).includes(`${MARCA} personal`));
ok('tienda NO la ve', !ver(notas, TIENDA, VER('personal')).includes(`${MARCA} personal`));
ok('la Jefa la ve, y sabe de quién es',
  ver(notas, JEFA, VER('personal')).includes(`${MARCA} personal`) &&
  ver(notas, JEFA, VER('personal')).includes('la escribió'));

/* 4 · el histórico: las hechas, con las dos fechas, la más reciente arriba */
console.log('\n   4) ...el histórico: creada y tickeada, la más reciente arriba');
const hist = [
  { id: 'h1', texto: 'VIEJA-hecha', fecha: '2026-11-01', tipo: 'general', quien: 'co2',
    para: null, hecha: true, fHecha: '2026-11-02' },
  { id: 'h2', texto: 'RECIENTE-hecha', fecha: '2026-11-20', tipo: 'general', quien: 'co2',
    para: null, hecha: true, fHecha: '2026-11-25' }
];
const hH = ver(hist, CO, HIST('general'));
ok('salen las dos', hH.includes('VIEJA-hecha') && hH.includes('RECIENTE-hecha'));
ok('con las dos fechas', hH.includes('20/11') && hH.includes('tickada el 25/11'));
ok('la más reciente, primero', hH.indexOf('RECIENTE-hecha') < hH.indexOf('VIEJA-hecha'));
ok('y un botón para deshacer (volver a pendientes)', hH.includes('nota-deshacer'));

/* 5 · el formulario: el tipo ya está elegido y la Jefa escoge el puesto */
console.log('\n   5) ...el formulario de la nota');
const fGen = ver(notas, CO, { notasTipo: 'general', formNota: true });
ok('sale el formulario', fGen.includes('id="nota-txt"'));
ok('sin desplegable de puestos (no es la Jefa)', !fGen.includes('id="nota-para"'));
const fPers = ver(notas, CO, { notasTipo: 'personal', formNota: true });
ok('en las personales sale el desplegable de personas', fPers.includes('id="nota-para"'));
ok('y trae a la gente (Tienda 2, Coordinadora 1, Jefa)',
  fPers.includes('Tienda 2') && fPers.includes('Coordinadora 1') && fPers.includes('Jefa'));
ok('con la persona por defecto (uno mismo)', fPers.includes('value="co2"'));
/* ---------------------------------------------------------------- limpieza */
console.log('\n   · limpieza');
for (const id of creadas) {
  await post('/api/nota-borrar', { id, quien: 'ge1' });
}
const fin = await estado();
const sobran = fin.notas.filter(n => String(n.texto).startsWith(MARCA));
ok('no queda ninguna de prueba', sobran.length === 0, sobran.map(n => n.texto));
ok('y las de antes siguen ahí',
  ['Prueba', 'Puerta entrada'].every(t2 => fin.notas.some(n => n.texto === t2)),
  fin.notas.length);

/* ---------------------------------------------------------------- resumen */
console.log(`\n   ${fallos === 0 ? 'TODO BIEN' : 'FALLOS: ' + fallos}`);
process.exit(fallos === 0 ? 0 : 1);
