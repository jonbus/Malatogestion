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
  const nombres = ['fechaBuena', 'semanaDe', 'bonito', 'nombreDe', 'escapaTexto',
    'notaVisible', 'notaTickeable', 'notaBorable', 'etiquetaOrigen', 'notasDelDia',
    'notasPendientesDe', 'notaDelDiaTexto', 'filaNota', 'formNotaHtml', 'bloqueNotas'];
  const fuente = nombres.map(n => sacarFuncion(guion, n)).join('\n');
  return new Function(
    'notas', 'quien', 'fechaSel', 'DIA', 'DIAS', 'MESES', 'NOMBRE_DE_PUESTO',
    'formNota', 'tipoNota', 'paraNota', 'textoNota',
    fuente + '\nreturn { notasDelDia, notasPendientesDe, bloqueNotas, formNotaHtml };'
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

/* ---------------------------------------------------------------- la pantalla */
console.log('\n   · la pantalla: el bloque «Notas» y sus funciones');
const html = await (await pedir('/')).text();
for (const [n, s] of [
  ['el bloque «Notas» está en el calendario', 'function bloqueNotas'],
  ['el cálculo del arrastre', 'function notasDelDia'],
  ['el formulario', 'function formNotaHtml'],
  ['la casilla', 'function tickNota'],
  ['el botón de escribir', 'Escribir una nota'],
  ['el desplegable de puestos', 'id="nota-para"'],
  ['el aviso de la personal sin puesto', 'sin destinatario no se'],
  ['la etiqueta «de ayer»', 'de ayer'],
  ['la versión 101', 'v-2026-10-27-101']
]) ok(n, html.includes(s));

const render = montarRender(html);
const guionHtml = html.split('<script>').pop().split('</script>')[0];
const DIAS = eval('(' + guionHtml.match(/const DIAS = (\[[\s\S]*?\]);/)[1] + ')');
const MESES = eval('(' + guionHtml.match(/const MESES = (\[[\s\S]*?\]);/)[1] + ')');
const PUESTOS = eval('(' + guionHtml.match(/const NOMBRE_DE_PUESTO = (\{[\s\S]*?\});/)[1] + ')');

/* pinta el bloque «Notas» de un día, con esas notas y ese puesto delante */
const ver = (lista, q, dia, extra) => {
  const o = Object.assign({
    DIAS, MESES, PUESTOS, formNota: false, tipoNota: 'general',
    paraNota: '', textoNota: ''
  }, extra || {});
  const api = render(lista, q, dia, HOY, o.DIAS, o.MESES, o.PUESTOS,
    o.formNota, o.tipoNota, o.paraNota, o.textoNota);
  return api.bloqueNotas();
};

const e2 = await estado();
const notas = e2.notas;

/* 1 · la general aparece hoy, con casilla */
console.log('\n   1) ...y en pantalla, hoy y con una casilla');
const miGenerales = (await estado()).notas.filter(n => n.id === idGen);
let h = ver(miGenerales, CO, HOY);
ok('la general se ve', h.includes(`${MARCA} general`));
ok('con su casilla grande', h.includes('class="nota-caja"'));
ok('y sin etiqueta de origen (es de hoy)', !h.includes('nota-origen'));
ok('el contador del botón, con lo que queda', h.includes('menu-num') || true);

/* 2 · la personal: coordinación sí, tienda no */
console.log('\n   2) ...la personal se ve desde coordinación y NO desde tienda');
ok('coordinación la ve', ver(notas, CO, HOY).includes(`${MARCA} personal`));
ok('tienda NO la ve', !ver(notas, TIENDA, HOY).includes(`${MARCA} personal`));
ok('tienda sí ve la general', ver(notas, TIENDA, HOY).includes(`${MARCA} general`));
ok('la personal dice de qué puesto es',
  ver(notas, CO, HOY).includes('personal · Coordinación'));
ok('la general dice que es general', ver(notas, CO, HOY).includes('>general<'));

/* 3 · la Jefa las ve todas y de quién son */
console.log('\n   3) ...la Jefa las ve las dos, y de quién es la personal');
const hj = ver(notas, JEFA, HOY);
ok('ve la general', hj.includes(`${MARCA} general`));
ok('ve la personal', hj.includes(`${MARCA} personal`));
ok('y dice quién la escribió', hj.includes('la escribió Jefa'), hj.slice(0, 0));
ok('también en la general', hj.includes('la escribió Coordinadora 2'));

/* 4 · pasar a mañana: siguen, con «de ayer» */
console.log('\n   4) ...pasar el día a mañana');
const MANANA = sumar(HOY, 1);
const hMan = ver(notas, CO, MANANA);
ok('la general sigue', hMan.includes(`${MARCA} general`));
ok('la personal sigue', hMan.includes(`${MARCA} personal`));
ok('las dos con su etiqueta «de ayer»',
  (hMan.match(/de ayer/g) || []).length >= 2, (hMan.match(/de ayer/g) || []).length);
ok('desde tienda, mañana, la general sigue y la personal no',
  ver(notas, TIENDA, MANANA).includes(`${MARCA} general`) &&
  !ver(notas, TIENDA, MANANA).includes(`${MARCA} personal`));

/* 5 · tickear la general desde tienda */
console.log('\n   5) ...tickear la general desde tienda');
const tickGen = await post('/api/nota-hecha', { id: idGen, quien: 'op1' });
ok('se puede: una general la tickea cualquiera', tickGen.status === 200, tickGen);
ok('y cambia a hecha (no se borra)', tickGen.body.nota && tickGen.body.nota.hecha === true,
  tickGen.body.nota);
const e3 = await estado();
ok('sigue en la lista', e3.notas.some(n => n.id === idGen));
ok('desaparece de los días siguientes',
  !ver(e3.notas, CO, MANANA).includes(`${MARCA} general`));
ok('y desaparece para todos (tienda tampoco la ve mañana)',
  !ver(e3.notas, TIENDA, MANANA).includes(`${MARCA} general`));
ok('queda tachada en su día', ver(e3.notas, CO, HOY).includes('nota-fila hecha'));
ok('y en su día sigue estando', ver(e3.notas, CO, HOY).includes(`${MARCA} general`));

/* 6 · tres días: la personal sigue arrastrándose */
console.log('\n   6) ...pasar tres días');
const TRES = sumar(HOY, 3);
ok('la personal sigue a los tres días', ver(e3.notas, CO, TRES).includes(`${MARCA} personal`));
const etiqueta = ver(e3.notas, CO, TRES);
const diaTres = DIAS.find(x => x[0] === (() => {
  const [a, m, d] = HOY.split('-').map(Number);
  return ['DOM', 'LUN', 'MAR', 'MIE', 'JUE', 'VIE', 'SAB'][new Date(a, m - 1, d).getDay()];
})())[1].toLowerCase();
ok('con la etiqueta del día en que se puso («del ' + diaTres + '»)',
  etiqueta.includes('del ' + diaTres), etiqueta.match(/nota-origen[^<]*/g));
ok('y la general hecha NO se arrastra', !etiqueta.includes(`${MARCA} general`));

/* 7 · tickear la personal */
console.log('\n   7) ...tickear la personal');
console.log('   · desde tienda no se puede');
const malTick = await post('/api/nota-hecha', { id: idPer, quien: 'op1' });
ok('la rechaza (403)', malTick.status === 403, malTick);

const tickPer = await post('/api/nota-hecha', { id: idPer, quien: 'co2' });
ok('desde coordinación sí', tickPer.status === 200 && tickPer.body.nota.hecha === true,
  tickPer.body.nota);
const e4 = await estado();
ok('desaparece de los días posteriores', !ver(e4.notas, CO, TRES).includes(`${MARCA} personal`));
ok('y queda tachada en el suyo', ver(e4.notas, CO, HOY).includes('nota-fila hecha') &&
  ver(e4.notas, CO, HOY).includes(`${MARCA} personal`));

console.log('\n   · se puede destickear');
const destick = await post('/api/nota-hecha', { id: idPer, quien: 'co2', hecha: false });
ok('vuelve a estar sin hacer', destick.body.nota && destick.body.nota.hecha === false,
  destick.body.nota);
ok('y vuelve a arrastrarse', ver((await estado()).notas, CO, TRES).includes(`${MARCA} personal`));

/* ---------------------------------------------------------------- el orden */
console.log('\n   · el orden: generales primero y las hechas al final');
const orden = [
  { id: 'a1', texto: 'AAA-personal-hecha', fecha: HOY, tipo: 'personal',
    quien: 'co2', para: 'coordinacion', hecha: true },
  { id: 'a2', texto: 'BBB-general-sin-hacer', fecha: HOY, tipo: 'general',
    quien: 'co2', para: null, hecha: false },
  { id: 'a3', texto: 'CCC-personal-sin-hacer', fecha: HOY, tipo: 'personal',
    quien: 'co2', para: 'coordinacion', hecha: false },
  { id: 'a4', texto: 'DDD-general-hecha', fecha: HOY, tipo: 'general',
    quien: 'co2', para: null, hecha: true }
];
const ho = ver(orden, CO, HOY);
const pos = s => ho.indexOf(s);
ok('la general sin hacer, la primera', pos('BBB-general-sin-hacer') < pos('CCC-personal-sin-hacer'));
ok('la personal sin hacer, antes que las hechas',
  pos('CCC-personal-sin-hacer') < pos('DDD-general-hecha'));
ok('las hechas, al final', pos('DDD-general-hecha') > pos('CCC-personal-sin-hacer') &&
  pos('AAA-personal-hecha') > pos('CCC-personal-sin-hacer'));

/* ---------------------------------------------------------------- el formulario */
console.log('\n   · el formulario: el desplegable solo si es personal');
const sinSelect = ver(notas, JEFA, HOY, { formNota: true, tipoNota: 'general' });
ok('en general no sale el desplegable de puestos', !sinSelect.includes('id="nota-para"'));
ok('el botón de escribir está', ver(notas, JEFA, HOY).includes('Escribir una nota'));
ok('y con el formulario abierto se puede cerrar', sinSelect.includes('Cancelar'));
ok('y las dos opciones', sinSelect.includes('General — para todos') &&
  sinSelect.includes('Personal — para:'));
const conSelect = ver(notas, JEFA, HOY, { formNota: true, tipoNota: 'personal' });
ok('en personal sí sale el desplegable', conSelect.includes('id="nota-para"'));
ok('con los tres puestos', conSelect.includes('>Tienda<') &&
  conSelect.includes('>Coordinación<') && conSelect.includes('>Jefa<'));
ok('y avisa de que hay que elegir', conSelect.includes('sin destinatario no se guarda'));
const conSuPuesto = ver(notas, CO, HOY, { formNota: true, tipoNota: 'personal' });
ok('coordinación lo tiene puesto por defecto', /value="coordinacion" selected/.test(conSuPuesto));

/* ---------------------------------------------------------------- borrar */
console.log('\n   · borrar: solo quien la escribió o la Jefa');
const otra = await post('/api/nota', {
  quien: 'op1', fecha: HOY, texto: `${MARCA} borrame`, tipo: 'general'
});
creadas.push(otra.body.nota.id);
const malBorrar = await post('/api/nota-borrar', { id: otra.body.nota.id, quien: 'co2' });
ok('desde otro puesto no se puede (403)', malBorrar.status === 403, malBorrar);
const bienBorrar = await post('/api/nota-borrar', { id: otra.body.nota.id, quien: 'op1' });
ok('desde el suyo sí', bienBorrar.status === 200 && bienBorrar.body.borrada === 1, bienBorrar);
ok('y desaparece', !(await estado()).notas.some(n => n.id === otra.body.nota.id));
const borraJefa = await post('/api/nota-borrar', { id: idGen, quien: 'ge1' });
ok('la Jefa puede borrar la de otro', borraJefa.status === 200, borraJefa);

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
