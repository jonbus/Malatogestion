#!/usr/bin/env node
/* Prueba del estado central de turnos: borrador, publicación e historial. */
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const nucleo = require('./netlify/functions/nucleo.js');

const guardado = new Map();
const store = {
  async get(clave, opciones) {
    if (!guardado.has(clave)) return null;
    const valor = guardado.get(clave);
    return opciones && opciones.type === 'json' ? JSON.parse(valor) : valor;
  },
  async setJSON(clave, valor) { guardado.set(clave, JSON.stringify(valor)); }
};
const manejar = nucleo.crearManejador({ store, pinGerencia: 'clave-prueba' });
const pedir = async (metodo, ruta, cuerpo) => manejar({
  metodo, ruta, cuerpo: cuerpo === undefined ? null : JSON.stringify(cuerpo)
});

const celda = (horas = 4) => ({ estado: 'turno', tramos: [{ ini: '17:30', fin: '21:30' }], horas, nota: '' });

let r = await pedir('GET', '/api/turnos');
assert.equal(r.status, 200);
assert.equal(r.body.version, 0);
assert.equal(r.body.publicado, null);
assert.equal(r.body.borrador, null);

const borrador1 = { '15/06-21/06': { 'OP 1': { '0': celda(4) } } };
r = await pedir('POST', '/api/turnos/borrador', { ediciones: borrador1, autor: 'Jefa' });
assert.equal(r.status, 200);
assert.equal(r.body.version, 1);
assert.equal(r.body.borrador.actualizadoPor, 'Jefa');
assert.deepEqual(r.body.borrador.ediciones, borrador1);
assert.equal(r.body.publicado, null);

r = await pedir('POST', '/api/turnos/publicar', {});
assert.equal(r.status, 400);
r = await pedir('POST', '/api/turnos/publicar', { confirmar: false });
assert.equal(r.status, 400);

r = await pedir('POST', '/api/turnos/publicar', { confirmar: true, autor: 'Jefa', anio: 2026 });
assert.equal(r.status, 200);
assert.equal(r.body.version, 2);
assert.equal(r.body.borrador, null);
assert.deepEqual(r.body.publicado.ediciones, borrador1);
assert.equal(r.body.publicado.publicadoPor, 'Jefa');
assert.equal(r.body.publicado.anio, 2026);
assert.equal(r.body.historial.length, 1);
assert.equal(r.body.historial[0].autor, 'Jefa');
assert.equal(r.body.historial[0].cambios, 1);
assert.equal(r.body.historial[0].ediciones, undefined);
assert.equal(r.body.historial[0].detalle.length, 1);

const borrador2 = { ...borrador1, '15/06-21/06': { 'OP 1': { '0': celda(5) }, 'OP 2': { '1': celda(3) } } };
r = await pedir('POST', '/api/turnos/borrador', { ediciones: borrador2, autor: 'Jefa' });
assert.equal(r.status, 200);
assert.equal(r.body.version, 3);
assert.deepEqual(r.body.publicado.ediciones, borrador1);

r = await pedir('GET', '/api/turnos');
assert.equal(r.body.publicado.version, 2);
assert.equal(r.body.borrador.ediciones['15/06-21/06']['OP 1']['0'].horas, 5);

r = await pedir('POST', '/api/turnos/publicar', { confirmar: true, autor: 'Jefa', anio: 2026 });
assert.equal(r.status, 200);
assert.equal(r.body.version, 4);
assert.equal(r.body.publicado.version, 4);
assert.deepEqual(r.body.publicado.ediciones, borrador2);
assert.equal(r.body.historial.length, 2);
assert.equal(r.body.historial[1].cambios, 2);
assert.equal(r.body.historial[1].detalle.some(c => c.persona === 'OP 2' && c.dia === 1), true);

/* Una celda inválida no se guarda. */
r = await pedir('POST', '/api/turnos/borrador', { ediciones: { 'semana': { 'OP 1': { '0': { estado: 'raro', horas: 4 } } } } });
assert.equal(r.status, 200);
assert.deepEqual(r.body.borrador.ediciones, {});

console.log('PRUEBA · turnos (borrador, publicación, historial): OK');
