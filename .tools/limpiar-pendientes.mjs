/* Limpia lo que quedó PENDIENTE hasta AYER en el estado de la Pi:
     · notas sin hacer, con fecha hasta ayer
     · encargos (tareas extra) sin hacer: los de hasta ayer y los que no tienen día
     · encargos con fecha (Zuaza/Tahona/Varios) que ya terminaron antes de hoy
     · traslados de días hasta ayer (la lista de «pasadas»)
   NO toca: lo hecho (marcas), el pan, los recuentos, los fichajes ni la plantilla.

   Se ejecuta EN la Pi, con el servicio parado:
     sudo systemctl stop malato-gestion
     node /tmp/limpiar-pendientes.mjs
     sudo systemctl start malato-gestion
     sudo systemctl start malato-workers-gateway   (se para con la app: Requires)
*/
import fs from 'node:fs';

const RUTA = '/opt/malato-gestion/.datos/estado.json';
const AHORA = new Date();
const hoy = AHORA.toLocaleDateString('en-CA', { timeZone: 'Europe/Madrid' });
const ayerDate = new Date(AHORA.getTime() - 86400000);
const ayer = ayerDate.toLocaleDateString('en-CA', { timeZone: 'Europe/Madrid' });

const todo = JSON.parse(fs.readFileSync(RUTA, 'utf8'));
const e = todo.estado || todo;
const antes = Object.assign({}, e);

const cuentas = {};
const tipo = x => Array.isArray(x) ? 'lista' : (x && typeof x === 'object' ? 'objeto' : 'nada');

/* 1 · notas sin hacer, hasta ayer (si no es lista, no se toca) */
if (!Array.isArray(e.notas)) { console.log('  !! notas viene como ' + tipo(e.notas) + ': no se toca'); }
if (Array.isArray(e.notas)) e.notas = e.notas.filter(n => {
  const quitar = n && n.hecha === false && String(n.fecha || '') <= ayer;
  if (quitar) cuentas.notas = (cuentas.notas || 0) + 1;
  return !quitar;
});

/* 2 · encargos (tareas extra) sin hacer: de hasta ayer, o sin día */
if (Array.isArray(e.encargos)) e.encargos = e.encargos.filter(x => {
  if (!x || x.hecho) return true;          /* lo hecho se queda */
  if (x.diario) return true;               /* lo que se repite a diario se queda */
  const sinDia = !x.f;
  const quitar = sinDia || String(x.f) <= ayer;
  if (quitar) cuentas.encargos = (cuentas.encargos || 0) + 1;
  return !quitar;
});

/* 3 · encargos con fecha que ya terminaron antes de hoy */
if (Array.isArray(e.encargosFecha)) e.encargosFecha = e.encargosFecha.filter(x => {
  if (!x) return true;
  const hasta = String(x.hasta || x.desde || '');
  const quitar = hasta < hoy;              /* la serie acabó antes de hoy */
  if (quitar) cuentas.encargosFecha = (cuentas.encargosFecha || 0) + 1;
  return !quitar;
});

/* 4 · traslados de días hasta ayer */
const traslados = {};
for (const k of Object.keys(e.traslados || {})) {
  const f = k.split('|')[0];
  if (f >= hoy) traslados[k] = e.traslados[k];
  else cuentas.traslados = (cuentas.traslados || 0) + 1;
}
e.traslados = traslados;

console.log('  hoy ' + hoy + ' · se quita lo pendiente hasta el ' + ayer);
console.log('  antes:');
console.log('    notas ' + (antes.notas || []).length +
            ' · encargos ' + (antes.encargos || []).length +
            ' · encargosFecha ' + (antes.encargosFecha || []).length +
            ' · traslados ' + Object.keys(antes.traslados || {}).length);
console.log('  se quitan: ' + JSON.stringify(cuentas));
console.log('  despues:');
console.log('    notas ' + (e.notas || []).length + ' · encargos ' + (e.encargos || []).length +
            ' · encargosFecha ' + (e.encargosFecha || []).length +
            ' · traslados ' + Object.keys(e.traslados).length +
            ' · marcas ' + Object.keys(e.marcas || {}).length);

/* copia antes de escribir */
const sello = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 14);
const copia = '/opt/malato-gestion/.datos/estado-antes-limpieza-' + sello + '.json';
fs.writeFileSync(copia, JSON.stringify(todo));
console.log('  copia: ' + copia);

fs.writeFileSync(RUTA, JSON.stringify(todo));
console.log('  escrito ' + RUTA);
