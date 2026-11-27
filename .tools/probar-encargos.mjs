/* Los encargos: un día, una serie, el aviso de pedir... y VARIOS PRODUCTOS
   en el mismo encargo.

   Uso (con el servidor local levantado):
     node docs/nube/servidor-local.mjs 8099
     node .tools/probar-encargos.mjs

   Crea encargos de prueba con un cliente marcado y los borra al terminar.
   NO se lanza contra la app de la Pi: crearía y borraría cosas de verdad.
*/
const BASE = process.env.BASE || 'http://127.0.0.1:8099';
if (/100\.120\.34\.2|orangepi4pro|supermalato\.(es|workers\.dev)/.test(BASE) && !process.env.A_PROPOSITO) {
  console.log('\n   Esta prueba crea y borra encargos: solo contra el servidor local.');
  console.log('   Si de verdad quieres lanzarla contra ' + BASE + ', pon A_PROPOSITO=1\n');
  process.exit(2);
}

const MARCA = 'PRUEBA-ENCARGOS-' + Math.random().toString(36).slice(2, 6).toUpperCase();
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

const hoy = new Date().toLocaleDateString('en-CA');
const manana = (() => {
  const d = new Date();
  return new Date(d.getFullYear(), d.getMonth(), d.getDate() + 1).toLocaleDateString('en-CA');
})();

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

console.log(`\n   === ${BASE} ===\n   marca de prueba: ${MARCA}\n`);

/* ------------------------------------------------- un día, serie y semana */
console.log('   1) un día suelto');
const a = await post('/api/encargo-fecha', {
  quien: 'ge1', que: '1 pan molde Zuaza y 2 pasas', cliente: `${MARCA} Ana`,
  tipo: 'dia', desde: '2099-03-10', antelacion: 1, quienPide: 'coordinacion'
});
ok('se crea', a.status === 200 && a.body.ok === true, a.body);
const ea = (a.body.encargosFecha || []).find(x => x.cliente === `${MARCA} Ana`);
ok('guarda el cliente', ea && ea.cliente === `${MARCA} Ana`);
ok('guarda la antelación', ea && ea.antelacion === 1, ea && ea.antelacion);

console.log('\n   2) una serie entre fechas');
const b = await post('/api/encargo-fecha', {
  quien: 'co1', que: '1 txapata', cliente: `${MARCA} Carmen`,
  tipo: 'rango', desde: '2099-04-05', hasta: '2099-04-09', antelacion: 1
});
ok('se crea la serie', b.body.ok === true, b.body);
const eb = (b.body.encargosFecha || []).find(x => x.cliente === `${MARCA} Carmen`);
ok('guarda desde y hasta', eb && eb.desde === '2099-04-05' && eb.hasta === '2099-04-09',
  eb && { d: eb.desde, h: eb.hasta });

console.log('\n   3) varios días de la semana');
const c = await post('/api/encargo-fecha', {
  quien: 'ge1', que: '1 pan casero', cliente: `${MARCA} Juan`,
  tipo: 'semana', desde: '2099-05-04', hasta: '2099-05-31', dias: [2, 4]
});
ok('se crea', c.body.ok === true, c.body);
const ec = (c.body.encargosFecha || []).find(x => x.cliente === `${MARCA} Juan`);
ok('guarda los días', ec && ec.dias.join() === '2,4', ec && ec.dias);

console.log('\n   4) una serie sin días, se rechaza');
ok('se rechaza con 400',
  (await post('/api/encargo-fecha', {
    quien: 'ge1', que: 'x', tipo: 'semana', desde: '2099-05-04', dias: []
  })).status === 400);

console.log('\n   5) se marca pedido y recibido');
const m1 = await post('/api/encargo-fecha-hecho', {
  id: ea.id, cual: 'pedido', fecha: '2099-03-10', quien: 'co1' });
ok('se marca pedido', m1.body.ok === true, m1.body);
const tra = (m1.body.encargosFecha || []).find(x => x.id === ea.id);
ok('queda apuntado', tra && tra.pedidos['2099-03-10']);
const m2 = await post('/api/encargo-fecha-hecho', {
  id: ea.id, cual: 'recibido', fecha: '2099-03-10' });
ok('se marca recibido', m2.body.ok === true);

/* ------------------------------------------------------- varios productos */
console.log('\n   6) un encargo con varios productos');
const tres = [
  { nombre: 'Casero', cantidad: 2, nota: 'sin sal' },
  { nombre: 'Txoripan', cantidad: 5 },
  { nombre: 'Molde', cantidad: 1, nota: 'cortado' }
];
const r1 = await post('/api/encargo-fecha', {
  quien: 'co2', que: 'Zuaza', cliente: `${MARCA} varios`, tipo: 'dia',
  desde: manana, hasta: manana, antelacion: 1, quienPide: 'coordinacion',
  productos: tres
});
ok('se guarda', r1.status === 200 && r1.body.ok === true, r1.body);
const e1 = (r1.body.encargosFecha || []).find(x => x.cliente === `${MARCA} varios`);
ok('con los tres productos', e1 && Array.isArray(e1.productos) && e1.productos.length === 3,
  e1 && e1.productos);
ok('cada uno con su nombre', e1 && e1.productos[0].nombre === 'Casero' && e1.productos[2].nombre === 'Molde');
ok('y con su cantidad', e1 && e1.productos[0].cantidad === 2 && e1.productos[1].cantidad === 5);
ok('el viejo «producto» se rellena con el primero', e1 && e1.producto === 'Casero' && e1.cantidad === 2);
ok('y «qué es» sigue siendo el proveedor', e1 && e1.que === 'Zuaza');
ok('también está en /api/estado',
  ((await estado()).encargosFecha || []).some(x => x.cliente === `${MARCA} varios`));

console.log('\n   7) los productos se limpian');
const r2 = await post('/api/encargo-fecha', {
  quien: 'co2', que: 'Tahona', cliente: `${MARCA} sucio`, desde: manana, hasta: manana,
  productos: [
    { nombre: '  ', cantidad: 3 },          /* sin nombre: fuera */
    { nombre: 'Barra', cantidad: '4' },     /* texto que es número: 4 */
    { nombre: 'Hogaza' },                   /* sin cantidad: null */
    { nombre: 'Bollo', cantidad: -5 },      /* negativa: 0 */
    { nombre: 'Torta', cantidad: 12345 },   /* demasiado: 9999 */
    { nombre: 'Pan', cantidad: 'mucho' }    /* no es número: null */
  ]
});
const e2 = (r2.body.encargosFecha || []).find(x => x.cliente === `${MARCA} sucio`);
ok('se guarda', r2.status === 200, r2.body);
ok('cinco, la vacía fuera', e2 && e2.productos.length === 5, e2 && e2.productos);
ok('la cantidad de texto se hace número', e2 && e2.productos[0].cantidad === 4);
ok('sin cantidad queda sin cantidad (null)', e2 && e2.productos[1].cantidad === null);
ok('la negativa pasa a 0', e2 && e2.productos[2].cantidad === 0);
ok('la enorme se topa en 9999', e2 && e2.productos[3].cantidad === 9999);
ok('la que no es número queda sin cantidad', e2 && e2.productos[4].cantidad === null);

console.log('\n   8) tope de veinte productos');
const r3 = await post('/api/encargo-fecha', {
  quien: 'co2', que: 'Zuaza', cliente: `${MARCA} muchos`, desde: manana, hasta: manana,
  productos: Array.from({ length: 25 }, (_, i) => ({ nombre: 'P' + i, cantidad: i }))
});
const e3 = (r3.body.encargosFecha || []).find(x => x.cliente === `${MARCA} muchos`);
ok('se guardan veinte, no veinticinco', e3 && e3.productos.length === 20, e3 && e3.productos.length);

console.log('\n   9) el encargo de antes (un producto) sigue valiendo');
const r4 = await post('/api/encargo-fecha', {
  quien: 'co2', que: 'Zuaza', cliente: `${MARCA} viejo`, desde: manana, hasta: manana,
  producto: 'Integral', cantidad: 3
});
const e4 = (r4.body.encargosFecha || []).find(x => x.cliente === `${MARCA} viejo`);
ok('se guarda', r4.status === 200 && !!e4, r4.status);
ok('sin lista de productos', e4 && e4.productos === undefined, e4 && e4.productos);
ok('con su producto y su cantidad', e4 && e4.producto === 'Integral' && e4.cantidad === 3);

console.log('\n   9b) la nota de cada producto');
const rn = await post('/api/encargo-fecha', {
  quien: 'co2', que: 'Zuaza', cliente: `${MARCA} connota`, desde: manana, hasta: manana,
  productos: [
    { nombre: 'Casero', cantidad: 2, nota: '  sin sal  ' },
    { nombre: 'Molde', cantidad: 1, nota: 'x'.repeat(250) },
    { nombre: 'Barra', cantidad: 3 }
  ]
});
const en = (rn.body.encargosFecha || []).find(x => x.cliente === `${MARCA} connota`);
ok('se guarda', rn.status === 200 && !!en, rn.status);
ok('la nota se guarda sin espacios de más', en && en.productos[0].nota === 'sin sal',
  en && en.productos[0]);
ok('se corta a 200', en && String(en.productos[1].nota || '').length === 200);
ok('sin nota, no hay nota', en && en.productos[2].nota === undefined, en && en.productos[2]);

/* ----------------------------------------------------------- la pantalla */
console.log('\n   10) la pantalla que se sirve');
const html = await (await pedir('/')).text();
for (const [n, s] of [
  ['la lista de productos en el formulario', 'class="enc-lineas"'],
  ['el botón de otro producto', '+ otro producto'],
  ['el estilo de cada línea', '.enc-linea{'],
  ['el botón de añadir', 'Añadir un encargo'],
  ['el aviso gordo', 'encargo-gordo'],
  ['dice PEDIR HOY', 'PEDIR HOY'],
  ['los tres tipos', 'Un día'],
  ['la función que lee los productos', 'function productosDeE'],
  ['el texto con varios productos', 'function textoProductosEnc'],
  ['el texto para la pantalla', 'function textoProductosHtml'],
  ['el texto del pedido', 'function textoPedidoProveedor'],
  ['la lista nueva del calendario', 'function filaEncargoCal'],
  ['el estado del encargo', 'function estadoEncargo'],
  ['el botón de modificar', 'abrirEncargoEditar'],
  ['el botón de entregado', "'entregado'"]
]) ok(n, html.includes(s));

/* ------------------------------------------- modificar un encargo y entregarlo */
console.log('\n   9c) modificar un encargo sin perder lo apuntado');
const cr = await post('/api/encargo-fecha', {
  quien: 'co2', que: 'Zuaza', cliente: `${MARCA} modi`, tipo: 'dia',
  desde: manana, hasta: manana, antelacion: 1, productos: tres
});
const em = (cr.body.encargosFecha || []).find(x => x.cliente === `${MARCA} modi`);
ok('se crea', !!em, cr.status);
await post('/api/encargo-fecha-hecho', { id: em.id, cual: 'pedido', fecha: manana, quien: 'co2' });
await post('/api/encargo-fecha-hecho', { id: em.id, cual: 'recibido', fecha: manana, quien: 'op1' });
const ed = await post('/api/encargo-fecha-editar', {
  id: em.id, quien: 'ge1', que: 'Tahona', cliente: `${MARCA} modi-2`, tipo: 'dia',
  desde: manana, hasta: manana, antelacion: 0,
  productos: [{ nombre: 'Barra', cantidad: 4, nota: 'de pueblo' }]
});
const em2 = (ed.body.encargosFecha || []).find(x => x.id === em.id);
ok('se modifica', ed.status === 200 && !!em2, ed.status);
ok('con los campos nuevos', em2 && em2.que === 'Tahona' && em2.cliente === `${MARCA} modi-2`);
ok('y los productos nuevos', em2 && em2.productos.length === 1 &&
  em2.productos[0].nombre === 'Barra' && em2.productos[0].cantidad === 4 &&
  em2.productos[0].nota === 'de pueblo', em2 && em2.productos);
ok('sin perder lo apuntado', em2 && em2.pedidos[manana] && em2.recibidos[manana], em2 &&
  { p: em2.pedidos, r: em2.recibidos });
ok('y queda quién lo modificó', em2 && em2.qEdit === 'ge1');
ok('modificar sin id -> 400', (await post('/api/encargo-fecha-editar', { que: 'x', desde: manana })).status === 400);
ok('modificar uno que no está -> 404',
  (await post('/api/encargo-fecha-editar', { id: 'no-existe', que: 'x', desde: manana })).status === 404);

console.log('\n   9d) entregado: quién se lo llevó y quién no');
const en2 = await post('/api/encargo-fecha-hecho', {
  id: em.id, cual: 'entregado', fecha: manana, quien: 'co2' });
const em3 = (en2.body.encargosFecha || []).find(x => x.id === em.id);
ok('se marca el entregado', en2.status === 200 && em3.entregados[manana] === 'co2',
  em3 && em3.entregados);
ok('y el recibido sigue', em3 && em3.recibidos[manana] === 'op1');
const en3 = await post('/api/encargo-fecha-hecho', {
  id: em.id, cual: 'entregado', fecha: manana, quien: 'co2', valor: false });
const em4 = (en3.body.encargosFecha || []).find(x => x.id === em.id);
ok('se puede deshacer', em4 && !em4.entregados[manana], em4 && em4.entregados);

const guion = html.split('<script>').pop().split('</script>')[0];
const fuente = ['escapaTexto', 'productosDeE', 'cantidadTexto', 'textoProductosEnc',
  'textoProductosHtml', 'textoEncargo', 'diaDeManana', 'textoPedidoProveedor']
  .map(n => sacarFuncion(guion, n)).join('\n');
const montar = lista => new Function(
  'encargosFecha', 'DIA', 'escapaTexto',
  fuente + '\nreturn { productosDeE, textoProductosEnc, textoProductosHtml, textoEncargo, textoPedidoProveedor };'
)(lista, hoy, (x => String(x == null ? '' : x)
  .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
  .replace(/"/g, '&quot;')));

const api = montar([
  { desde: manana, que: 'Zuaza', cliente: `${MARCA} varios`, nota: 'para las 9', productos: tres },
  { desde: manana, que: 'Zuaza', cliente: '', producto: 'Integral', cantidad: 3 }
]);

console.log('\n   11) el texto de la pantalla');
const nuevo = api.textoProductosHtml({ productos: tres });
ok('los tres, con la cantidad en negrita y la nota de cada uno',
  nuevo === '<b>2</b> Casero <i>(sin sal)</i> · <b>5</b> Txoripan · <b>1</b> Molde <i>(cortado)</i>', nuevo);
ok('el de antes también sale',
  api.textoProductosHtml({ producto: 'Integral', cantidad: 3 }) === '<b>3</b> Integral');
ok('sin productos no sale nada', api.textoProductosHtml({ que: 'Varios' }) === '');
ok('la tarjeta lleva los productos y sus notas',
  api.textoEncargo({ que: 'Zuaza', productos: tres }) ===
  'Zuaza — <b>2</b> Casero <i>(sin sal)</i> · <b>5</b> Txoripan · <b>1</b> Molde <i>(cortado)</i>',
  api.textoEncargo({ que: 'Zuaza', productos: tres }));
ok('la tarjeta del encargo cualquiera, sin productos',
  api.textoEncargo({ que: '1 txapata' }) === '1 txapata');

console.log('\n   12) el pedido de WhatsApp');
const texto = api.textoPedidoProveedor('Zuaza');
ok('lleva los tres productos', ['2 Casero', '5 Txoripan', '1 Molde'].every(x => texto.includes(x)), texto);
ok('y el de antes', texto.includes('3 Integral'), texto);
ok('una línea por producto',
  texto.split('\n').filter(l => /\d+ (Casero|Txoripan|Molde|Integral)/.test(l)).length === 4, texto);
ok('cada producto lleva su nota',
  texto.includes('2 Casero (sin sal)') && texto.includes('1 Molde (cortado)'), texto);
ok('y la observación del encargo, aparte', texto.includes('(para las 9)'), texto);
ok('y sin los de otro proveedor', api.textoPedidoProveedor('Tahona') === '');

/* ------------------------------------------- la cadena: una tarea tras otra
   Tachar el primer paso crea el segundo, y NO el tercero. */
console.log('\n   13) la cadena de cascadas');
const P1 = MARCA + ' paso 1', P2 = MARCA + ' paso 2', P3 = MARCA + ' paso 3';
const cad = (a, b) => post('/api/cascada', { quien: 'co2', tarea: a,
  hijos: [{ que: b, p: 'coordinacion', turno: 'manana', cuando: 0 }] });
await cad(P1, P2);
await cad(P2, P3);
const c1 = await post('/api/encargo', { quien: 'co2', t: P1, p: 'coordinacion',
  f: hoy, turno: 'manana', tipo: 'extra' });
const t1 = (c1.body.encargos || []).find(x => x.t === P1 && !x.hecho);
ok('se crea el primer paso', !!t1, c1.status);
const h1 = await post('/api/encargo-hecho', { id: t1.id, quien: 'co2' });
const tras1 = h1.body.encargos || [];
ok('al tacharlo nace el segundo', tras1.some(x => x.t === P2 && !x.hecho),
  tras1.map(x => x.t));
ok('y NO nace el tercero', !tras1.some(x => x.t === P3 && !x.hecho));
const t2 = tras1.find(x => x.t === P2 && !x.hecho);
const h2 = t2 ? await post('/api/encargo-hecho', { id: t2.id, quien: 'co2' }) : {};
const tras2 = h2.body.encargos || [];
ok('al tachar el segundo nace el tercero', tras2.some(x => x.t === P3 && !x.hecho),
  tras2.map(x => x.t));

/* ---------------------------------------------------------- la limpieza */
console.log('\n   limpieza');
for (const e of (await estado()).encargos.filter(x => x.t && x.t.startsWith(MARCA))) {
  await post('/api/encargo-borrar', { id: e.id });
}
for (const k of [P1, P2]) {
  await post('/api/cascada', { quien: 'co2', tarea: k, hijos: [] });
}
ok('no queda nada de la cadena de prueba',
  !(await estado()).encargos.some(x => x.t && x.t.startsWith(MARCA)));
for (const e of (await estado()).encargosFecha.filter(x => String(x.cliente).startsWith(MARCA))) {
  await post('/api/encargo-fecha-borrar', { id: e.id, quien: 'co2' });
}
const sobran = (await estado()).encargosFecha.filter(x => String(x.cliente).startsWith(MARCA));
ok('no queda ninguno de prueba', sobran.length === 0, sobran.map(x => x.cliente));
ok('y los de verdad siguen', (await estado()).encargosFecha.length > 0);

console.log(`\n   ${fallos === 0 ? 'TODO BIEN' : 'FALLOS: ' + fallos}`);
process.exit(fallos === 0 ? 0 : 1);
