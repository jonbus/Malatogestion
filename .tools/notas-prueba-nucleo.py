# -*- coding: utf-8 -*-
"""Las pruebas del núcleo, puestas al día con las notas nuevas.

Sustituye las secciones 15 a 18 de docs/nube/prueba-nucleo.mjs por:
  15 · crear (con la lista y el formato viejo)
  16 · tickear (no borra: cambia `hecha`)
  17 · borrar (quien la escribió o la Jefa)
  18 · la poda (las pendientes no caducan)
"""
import sys

sys.stdout.reconfigure(encoding="utf-8")

RUTA = r"docs\nube\prueba-nucleo.mjs"
t = open(RUTA, encoding="utf-8").read()

INI = "/* ------------------------------------------------------------------ 15 */"
FIN = "/* ------------------------------------------------------------------ 19 */"

i = t.find(INI)
j = t.find(FIN)
if i < 0 or j < 0 or j <= i:
    print("  NO ENCUENTRO las secciones 15-18")
    sys.exit(1)

trozo = t[i:j]
if "nota-borrar" not in trozo or "las notas futuras NO se podan" not in trozo:
    print("  El trozo no es el que creía; no toco nada")
    sys.exit(1)

NUEVO = r"""/* ------------------------------------------------------------------ 15 */
{
  console.log('\n 15) las notas del calendario: crear');
  const store = almacenFalso();
  const m = nucleo.crearManejador({ store });
  const f = haceDias(-5);            /* un día futuro (haceDias con negativo) */

  const g = await llamar(m, 'POST', '/api/nota',
    { quien: 'co1', fecha: f, texto: 'Cierra a las 14:00', tipo: 'general' });
  comprobar('guarda una general', g.status === 200 && !!g.body.nota, g.body);
  comprobar('con su texto', g.body.nota.texto === 'Cierra a las 14:00', g.body.nota);
  comprobar('con la fecha del día en que se pone', g.body.nota.fecha === f, g.body.nota);
  comprobar('de tipo general', g.body.nota.tipo === 'general', g.body.nota);
  comprobar('sin destinatario', g.body.nota.para === null, g.body.nota);
  comprobar('sin hacer', g.body.nota.hecha === false, g.body.nota);
  comprobar('con quién la escribió', g.body.nota.quien === 'co1', g.body.nota);
  comprobar('con un id', typeof g.body.nota.id === 'string' && g.body.nota.id.length > 4,
    g.body.nota);

  const p = await llamar(m, 'POST', '/api/nota',
    { quien: 'ge1', fecha: f, texto: 'Pedir cambio de turno', tipo: 'personal',
      para: 'coordinacion' });
  comprobar('guarda una personal', p.body.nota.tipo === 'personal', p.body.nota);
  comprobar('con su puesto destinatario', p.body.nota.para === 'coordinacion', p.body.nota);

  const e = await llamar(m, 'GET', '/api/estado');
  comprobar('las notas son una LISTA', Array.isArray(e.body.notas), typeof e.body.notas);
  comprobar('las dos están', e.body.notas.length === 2, e.body.notas.length);

  /* una personal SIN destinatario no se guarda */
  const sin = await llamar(m, 'POST', '/api/nota',
    { quien: 'ge1', fecha: f, texto: 'Sin para', tipo: 'personal' });
  comprobar('personal sin puesto -> 400', sin.status === 400, sin.status);
  const malo = await llamar(m, 'POST', '/api/nota',
    { quien: 'ge1', fecha: f, texto: 'Puesto raro', tipo: 'personal', para: 'almacen' });
  comprobar('puesto inventado -> 400', malo.status === 400, malo.status);

  /* el formato viejo (un objeto por días) se lee y NO se pierde */
  const viejo = almacenFalso();
  await viejo.setJSON('estado', {
    version: 1, marcas: {}, fichajes: [], traslados: {},
    notas: { [f]: [{ id: 'v1', q: 'op1', t: 'la de antes', a: 'general', h: '10:00' },
                   { id: 'v2', q: 'co2', t: 'la personal de antes', a: 'personal' }] }
  });
  const mv = nucleo.crearManejador({ store: viejo });
  const ev = await llamar(mv, 'GET', '/api/estado');
  comprobar('el formato viejo se lee',
    Array.isArray(ev.body.notas) && ev.body.notas.length === 2, ev.body.notas);
  comprobar('con su fecha y su texto',
    ev.body.notas.some(n => n.fecha === f && n.texto === 'la de antes'), ev.body.notas);
  comprobar('y la personal vieja se queda con su puesto',
    ev.body.notas.some(n => n.tipo === 'personal' && n.para === 'coordinacion'),
    ev.body.notas);
}

/* ------------------------------------------------------------------ 16 */
{
  console.log('\n 16) tickear una nota: NO se borra, cambia `hecha`');
  const store = almacenFalso();
  const m = nucleo.crearManejador({ store });
  const f = DIAS;

  const g = await llamar(m, 'POST', '/api/nota',
    { quien: 'co1', fecha: f, texto: 'Una general', tipo: 'general' });
  const idGen = g.body.nota.id;

  const t1 = await llamar(m, 'POST', '/api/nota-hecha', { id: idGen, quien: 'op1' });
  comprobar('la tickea cualquiera', t1.status === 200 && t1.body.nota.hecha === true, t1.body);
  comprobar('y se apunta quién', t1.body.nota.qHecha === 'op1', t1.body.nota);
  const e1 = await llamar(m, 'GET', '/api/estado');
  comprobar('sigue en la lista, tachada',
    e1.body.notas.some(n => n.id === idGen && n.hecha === true), e1.body.notas);

  const t2 = await llamar(m, 'POST', '/api/nota-hecha', { id: idGen, quien: 'op1' });
  comprobar('y se puede destickear', t2.body.nota.hecha === false, t2.body.nota);
  const t3 = await llamar(m, 'POST', '/api/nota-hecha',
    { id: idGen, quien: 'ge1', hecha: true });
  comprobar('o dejarla puesta a mano', t3.body.nota.hecha === true, t3.body.nota);

  /* la personal: solo el puesto destinatario y la Jefa */
  const p = await llamar(m, 'POST', '/api/nota',
    { quien: 'ge1', fecha: f, texto: 'Una personal', tipo: 'personal', para: 'coordinacion' });
  const idPer = p.body.nota.id;
  const malTick = await llamar(m, 'POST', '/api/nota-hecha', { id: idPer, quien: 'op1' });
  comprobar('desde otro puesto -> 403', malTick.status === 403, malTick.status);
  const bienTick = await llamar(m, 'POST', '/api/nota-hecha', { id: idPer, quien: 'co2' });
  comprobar('desde su puesto sí',
    bienTick.status === 200 && bienTick.body.nota.hecha === true, bienTick.body.nota);
  const jefaTick = await llamar(m, 'POST', '/api/nota-hecha', { id: idPer, quien: 'ge1' });
  comprobar('y la Jefa también', jefaTick.status === 200, jefaTick.status);

  const nadie = await llamar(m, 'POST', '/api/nota-hecha', { id: 'no-existe', quien: 'ge1' });
  comprobar('una que no existe -> 404', nadie.status === 404, nadie.status);
  const sinId = await llamar(m, 'POST', '/api/nota-hecha', { quien: 'ge1' });
  comprobar('sin id -> 400', sinId.status === 400, sinId.status);
}

/* ------------------------------------------------------------------ 17 */
{
  console.log('\n 17) borrar una nota: quien la escribió o la Jefa');
  const store = almacenFalso();
  const m = nucleo.crearManejador({ store });
  const f = DIAS;
  const a = await llamar(m, 'POST', '/api/nota',
    { quien: 'op1', fecha: f, texto: 'Una', tipo: 'general' });
  const b = await llamar(m, 'POST', '/api/nota',
    { quien: 'op1', fecha: f, texto: 'Otra', tipo: 'general' });

  const noPuede = await llamar(m, 'POST', '/api/nota-borrar',
    { id: a.body.nota.id, quien: 'co1' });
  comprobar('desde otro puesto -> 403', noPuede.status === 403, noPuede.status);

  const si = await llamar(m, 'POST', '/api/nota-borrar',
    { id: a.body.nota.id, quien: 'op1' });
  comprobar('el que la escribió sí', si.status === 200 && si.body.borrada === 1, si.body);
  const e = await llamar(m, 'GET', '/api/estado');
  comprobar('queda la otra', e.body.notas.length === 1, e.body.notas.length);
  comprobar('y es la correcta', e.body.notas[0].id === b.body.nota.id, e.body.notas);

  const jefa = await llamar(m, 'POST', '/api/nota-borrar',
    { id: b.body.nota.id, quien: 'ge1' });
  comprobar('la Jefa puede con la de otro', jefa.status === 200, jefa.status);

  const sinId = await llamar(m, 'POST', '/api/nota-borrar', {});
  comprobar('borrar sin id -> 400', sinId.status === 400, sinId.status);
}

/* ------------------------------------------------------------------ 18 */
{
  console.log('\n 18) las notas: las PENDIENTES no caducan nunca');
  const futuro = new Date();
  futuro.setDate(futuro.getDate() + 20);
  const fFuturo = futuro.toLocaleDateString('en-CA', { timeZone: 'Europe/Madrid' });
  const estado = {
    version: 1, marcas: {}, fichajes: [], traslados: {},
    notas: [
      { id: 'a', texto: 'pendiente de hace un año', fecha: '2025-01-01',
        tipo: 'general', quien: 'op1', para: null, hecha: false },
      { id: 'b', texto: 'hecha de hace un año', fecha: '2025-01-01',
        tipo: 'general', quien: 'op1', para: null, hecha: true },
      { id: 'c', texto: 'dentro de 20 días', fecha: fFuturo,
        tipo: 'general', quien: 'op1', para: null, hecha: false }
    ]
  };
  const p = nucleo.podar(estado, 'Europe/Madrid');
  const ids = p.notas.map(n => n.id);
  comprobar('la pendiente vieja se queda (se arrastra sin límite)', ids.includes('a'), ids);
  comprobar('la hecha vieja se tira', !ids.includes('b'), ids);
  comprobar('y la futura se queda', ids.includes('c'), ids);
}

"""

t = t[:i] + NUEVO + t[j:]
open(RUTA, "w", encoding="utf-8").write(t)
print("  ok  las secciones 15-18, al día")
