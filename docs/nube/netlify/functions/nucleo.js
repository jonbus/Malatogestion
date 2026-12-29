/* =========================================================================
   Tienda Malato · núcleo
   La lógica de guardar las marcas y los fichajes, SIN depender de Netlify.
   Se prueba en local y el adaptador (api.mjs) solo la enchufa.

   El almacén tiene que ofrecer:
     store.get(clave, { type: 'json' })  -> objeto o null
     store.setJSON(clave, objeto)        -> nada

   Forma de lo guardado:
     {
       version: 12,
       marcas:  { "2026-10-22|md0.1": { q: "op1", h: "17:03" } },
       fichajes: [ { q:"op1", p:"tienda", e:"16:58", s:null, dia:"2026-10-22" } ]
     }

   Las MARCAS son COMPARTIDAS por día: si una marca algo, las demás lo ven.
   El FICHAJE es de cada persona.
   ========================================================================= */
'use strict';

const CLAVE = 'estado';
const CLAVE_TURNOS = 'turnos';
const CLAVE_NOVEDADES = 'novedades';
const TURNOS_HISTORIAL_MAX = 24;
const DIAS_QUE_SE_GUARDAN = 30;

/* ---------------------------------------------------------------- utilidades */
function hoyISO(zona) {
  /* La fecha del día en la zona de la tienda, no la del servidor. */
  const f = new Date().toLocaleDateString('en-CA', { timeZone: zona || 'Europe/Madrid' });
  return f; // en-CA da AAAA-MM-DD
}

function horaLocal(zona) {
  return new Date().toLocaleTimeString('es-ES', {
    timeZone: zona || 'Europe/Madrid', hour: '2-digit', minute: '2-digit'
  });
}

function estadoVacio() {
  return { version: 0, marcas: {}, estados: {}, avisos: {}, fichajes: [], traslados: {}, notas: [],
             encargos: [], recuentos: {}, tahona: {}, zuaza: {}, encargosFecha: [], cascadas: {}, nombres: [], proveedores: [], plantilla: {}, borrados: [], ventanas: {}, retirados: [] };
}


/* ---------------------------------------------------------------- turnos
   La tabla de la Jefa se guarda aparte del estado diario:
     { version, borrador, publicado, historial }
   Tanto el borrador como lo publicado son SOLO ediciones sobre la base anual
   (la base no viaja aquí). Así el KV no duplica las 53 semanas y se puede
   auditar qué celdas cambian en cada publicación. */
function turnosVacio() {
  return { version: 0, borrador: null, publicado: null, historial: [], contratos: {} };
}

/* Horas de contrato por persona y año (las fija la gestoría). Se guardan
   dentro del estado de turnos, aparte del borrador/publicado, y solo la Jefa
   puede cambiarlas. Estructura: { '2026': { 'OP 1': 938.5, ..., 'YO': 2060 },
   '2027': { ... } }. Los años vacíos se conservan como {} para poder borrar
   todas las horas de un año. */
const CONTRATO_PERSONAS_TURNO = ['OP 1', 'OP 2', 'OP 3', 'COORD 1', 'COORD 2', 'YO'];
function normalizarContratosTurno(raw) {
  const salida = {};
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return salida;
  for (const anio of Object.keys(raw).slice(0, 4)) {
    if (!/^20\d{2}$/.test(anio)) continue;
    const y = raw[anio];
    if (!y || typeof y !== 'object' || Array.isArray(y)) continue;
    const horas = {};
    for (const persona of CONTRATO_PERSONAS_TURNO) {
      if (!Object.prototype.hasOwnProperty.call(y, persona)) continue;
      const v = y[persona];
      if (v === null || v === '' || v === undefined) continue;
      const n = Number(v);
      if (Number.isFinite(n) && n >= 0 && n <= 3000) horas[persona] = Math.round(n * 100) / 100;
    }
    salida[anio] = horas;
  }
  return salida;
}

function celdaTurnoNormalizada(raw) {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return null;
  if (!['turno', 'libre', 'vac', 'festivo'].includes(raw.estado)) return null;
  const horas = Number(raw.horas);
  if (!Number.isFinite(horas) || horas < 0 || horas > 16) return null;
  const nota = typeof raw.nota === 'string' ? raw.nota.slice(0, 60) : '';
  const tramos = [];
  if (Array.isArray(raw.tramos)) {
    for (const tramo of raw.tramos) {
      if (!tramo || typeof tramo !== 'object') continue;
      const ini = String(tramo.ini || ''), fin = String(tramo.fin || '');
      if (!/^\d{2}:\d{2}$/.test(ini) || !/^\d{2}:\d{2}$/.test(fin) || ini >= fin) continue;
      tramos.push({ ini, fin });
      if (tramos.length >= 2) break;
    }
  }
  if (raw.estado === 'libre' || raw.estado === 'vac') {
    return { estado: raw.estado, tramos: [], horas: 0, nota };
  }
  return { estado: raw.estado, tramos, horas: Math.round(horas * 100) / 100, nota };
}

function edicionesTurnoNormalizadas(raw) {
  const salida = {};
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return salida;
  for (const semana of Object.keys(raw).slice(0, 80)) {
    const porPersona = raw[semana];
    if (!porPersona || typeof porPersona !== 'object' || Array.isArray(porPersona)) continue;
    const personas = {};
    for (const persona of Object.keys(porPersona).slice(0, 12)) {
      const dias = porPersona[persona];
      if (!dias || typeof dias !== 'object' || Array.isArray(dias)) continue;
      const salidaDias = {};
      for (const dia of Object.keys(dias)) {
        if (!/^[0-6]$/.test(dia)) continue;
        const c = celdaTurnoNormalizada(dias[dia]);
        if (c) salidaDias[dia] = c;
      }
      if (Object.keys(salidaDias).length) personas[String(persona).slice(0, 20)] = salidaDias;
    }
    if (Object.keys(personas).length) salida[String(semana).slice(0, 60)] = personas;
  }
  return salida;
}

function turnosNormalizados(raw) {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return turnosVacio();
  const salida = turnosVacio();
  salida.version = Number(raw.version) || 0;
  if (raw.borrador && typeof raw.borrador === 'object' && !Array.isArray(raw.borrador)) {
    salida.borrador = {
      ediciones: edicionesTurnoNormalizadas(raw.borrador.ediciones),
      actualizadoEl: String(raw.borrador.actualizadoEl || ''),
      actualizadoPor: String(raw.borrador.actualizadoPor || 'Jefa').slice(0, 40)
    };
  }
  if (raw.publicado && typeof raw.publicado === 'object' && !Array.isArray(raw.publicado)) {
    salida.publicado = {
      version: Number(raw.publicado.version) || 0,
      ediciones: edicionesTurnoNormalizadas(raw.publicado.ediciones),
      publicadoEl: String(raw.publicado.publicadoEl || ''),
      publicadoPor: String(raw.publicado.publicadoPor || 'Jefa').slice(0, 40),
      anio: Number(raw.publicado.anio) || 2026
    };
  }
  salida.historial = Array.isArray(raw.historial)
    ? raw.historial.filter(x => x && typeof x === 'object').slice(-TURNOS_HISTORIAL_MAX)
    : [];
  salida.contratos = normalizarContratosTurno(raw.contratos);
  return salida;
}

function diffEdicionesTurno(antes, despues) {
  const cambios = [];
  const semanas = new Set([...Object.keys(antes || {}), ...Object.keys(despues || {})]);
  for (const semana of semanas) {
    const personas = new Set([
      ...Object.keys((antes && antes[semana]) || {}),
      ...Object.keys((despues && despues[semana]) || {})
    ]);
    for (const persona of personas) {
      for (let dia = 0; dia < 7; dia++) {
        const a = antes && antes[semana] && antes[semana][persona] && antes[semana][persona][dia] || null;
        const b = despues && despues[semana] && despues[semana][persona] && despues[semana][persona][dia] || null;
        if (JSON.stringify(a) !== JSON.stringify(b)) {
          cambios.push({ semana, persona, dia, antes: a, despues: b });
        }
      }
    }
  }
  return cambios;
}

function respuestaTurnos(t) {
  return {
    ok: true,
    version: t.version,
    borrador: t.borrador,
    publicado: t.publicado,
    contratos: t.contratos || {},
    historial: t.historial.slice(-12).map(h => {
      const copia = Object.assign({}, h);
      delete copia.ediciones;
      return copia;
    })
  };
}

/* ------------------------------------------------------------- las notas
   Una nota del calendario:
     { id, texto, fecha, tipo: 'general'|'personal', quien, para, hecha }
   · fecha es el día en que se puso y NO cambia nunca.
   · El ARRASTRE es VISUAL: no se copia nada de un día a otro. La pantalla
     enseña las del día y las pendientes de días anteriores.
   · Al tickear no se borran: cambia `hecha`.
   · `quien` es la persona que la escribió (op1, co1, ge1), como en todo lo
     demás; `para` es el PUESTO destinatario (tienda · coordinacion ·
     gerencia), igual que el `p` de los encargos. */
const PUESTOS_VALIDOS = ['tienda', 'coordinacion', 'gerencia', 'asador'];
/* una PERSONA concreta: op1, co2, ge1, as1 (D-319; el Asador usa as1, as2...) */
const esPersona = (x) => /^(op|co|ge|as)\d+$/.test(String(x || ''));

function puestoDeId(id) {
  const s = String(id || '');
  if (/^ge/.test(s)) return 'gerencia';
  if (/^co/.test(s)) return 'coordinacion';
  if (/^op/.test(s)) return 'tienda';
  if (/^as/.test(s)) return 'asador';
  return '';
}

function idNota() {
  return Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 7);
}

/* Lee las notas guardadas: la LISTA de ahora o el objeto por día que se
   guardaba antes (así las que ya hubiera no se pierden al cambiar). */
function normalizaNotas(x) {
  const salida = [];
  const meter = (n, fecha) => {
    if (!n || typeof n !== 'object') return;
    const f = String(fecha || n.fecha || '');
    if (!/^\d{4}-\d{2}-\d{2}$/.test(f)) return;
    const texto = String(n.texto || n.t || '').trim().slice(0, 500);
    if (!texto) return;
    const tipo = (n.tipo || n.a) === 'personal' ? 'personal' : 'general';
    let para = String(n.para || n.p || '').slice(0, 20);
    if (!PUESTOS_VALIDOS.includes(para) && !esPersona(para)) para = tipo === 'personal'
      ? puestoDeId(n.quien || n.q) : '';
    salida.push({
      id: String(n.id || idNota()).slice(0, 40),
      texto: texto,
      fecha: f,
      tipo: tipo,
      quien: String(n.quien || n.q || '').slice(0, 20),
      para: para || null,
      hecha: n.hecha === true,
      hora: String(n.hora || n.h || '').slice(0, 5),
      qHecha: n.qHecha ? String(n.qHecha).slice(0, 20) : undefined,
      hHecha: n.hHecha ? String(n.hHecha).slice(0, 5) : undefined,
      /* el DÍA en que se tickeó: lo pide el histórico (D-317) */
      fHecha: /^\d{4}-\d{2}-\d{2}$/.test(String(n.fHecha || '')) ? String(n.fHecha) : undefined
    });
  };
  if (Array.isArray(x)) {
    for (const n of x) meter(n);
  } else if (x && typeof x === 'object') {
    for (const f of Object.keys(x)) {
      for (const n of (Array.isArray(x[f]) ? x[f] : [])) meter(n, f);
    }
  }
  return salida;
}

/* ------------------------------------------------------------- retirados
   Un RETIRADO es un producto que se saca de la venta (caducado, roto,
   retirado por el proveedor...). Es SOLO un registro aparte: no descuenta
   stock y no toca marcas ni recuentos.

   Se guarda en estado.retirados, una LISTA ordenada del MÁS VIEJO al MÁS
   NUEVO (el alta hace push: el más reciente queda al final). Cada registro:
     {
       id:       'ret-...'            (texto, único)
       producto: 'Yogur natural'      (texto, hasta 120)
       ci:       '12345'              (C.I. / código interno, texto, hasta 40; puede ir vacío)
       cantidad: 3                    (número > 0, redondeado a 2 decimales)
       motivo:   'caducado'           ('caducado' | 'roto' | 'proveedor' | 'otro')
       destino:  'camara'             ('camara' | 'fregadera' | 'basura'; es un CÓDIGO)
       obs:      '...'                (observaciones, texto, hasta 500; puede ir vacío)
       proveedor: 'Zuaza'             (texto, hasta 60; opcional; puede ir vacío)
       costeUnitario: 1.5             (número >= 0, 2 decimales; OPCIONAL: si no
                                       viene, el registro no lleva coste. Lo
                                       normal es que lo rellene la Jefa o
                                       coordinación al editar; D-427)
       quien:    'op1'                (id del trabajador que lo APUNTÓ; no cambia al editar)
       fecha:    '2026-12-28'         (día de la tienda al apuntar, automático)
       hora:     '21:30'              (hora de la tienda al apuntar, automática)
       creadoEl: '2026-12-28T20:30:00.000Z' (momento exacto, automático)
       foto:     'data:image/jpeg;base64,...' (opcional; viaja dentro del registro)
       qEdit, hEdit, fEdit, editadoEl (solo si se ha editado: quién, hora, día y momento)
       reclamado: true                (marcado como reclamado; ausente = no)
       recFecha: '2026-12-29'         (fecha de la reclamación, la pone quien la apunta)
       recHechoPor: 'Jefa'            (quién realizó la reclamación; texto libre)
       recMotivo: '...'               (breve descripción del motivo)
       recRespuesta: '...'            (respuesta del proveedor; puede ir vacía)
       recPrevista: '2027-01-05'      (fecha prevista de cobro/devolución; puede ir vacía)
       recPor: 'co1'                  (id de quien apuntó la reclamación en la app)
       recDia, recHora, recEl         (cuándo se apuntó; automático)
       recEditadoPor, recEditadoEl    (si se cambió después: quién y momento)
     }

   · CUALQUIER trabajador puede apuntar un retirado (alta).
   · SOLO la Jefa (ge*) y las coordinadoras (co*) pueden editarlo o borrarlo.
     Se decide por `marca`, que es el `quien` del cuerpo de la petición (o el
     `quien` con el que se creó el manejador), igual que en /nota-borrar,
     /nota-hecha o /recuento: `puestoDeId(marca)` tiene que ser gerencia o
     coordinación. A los demás se les responde 403.
   · ARCHIVAR (D-424): `/api/retirado-archivar` marca `archivado: true`,
     apunta qArchivo/hArchivo/fArchivo/archivadoEl y BORRA la foto. El registro
     sigue en `retirados` (GET /api/estado los devuelve todos); el «Listado
     activo» de la app filtra los que no están archivados. Mismos permisos
       que editar/borrar.
   · RECLAMAR (D-428): `/api/retirado-reclamar` marca `reclamado: true` y
     guarda la ficha (fecha, quién la realizó, motivo, respuesta del
     proveedor y fecha prevista de cobro/devolución). La casilla «Reclamado»
     del Listado activo abre esa ficha; al guardarla, el retirado pasa a la
     pestaña «Reclamados». La reclamación es de gestión: solo la Jefa o
     coordinación pueden apuntarla, cambiarla o quitarla. Tienda solo apunta
     el retirado (alta), no ve la casilla Reclamado.
     `/api/retirado-desreclamar` la quita y devuelve el retirado al Listado
     activo (mismos permisos).
   · El `quien` del registro es quien lo apuntó y NO se toca al editar; las
     ediciones se anotan aparte en qEdit/hEdit/fEdit.
   · Se guardan 400 días y como mucho 500 registros (ver podar).
   · Para añadir motivos o sitios nuevos basta con añadirlos a las listas de
     abajo: el registro guarda el CÓDIGO, no la etiqueta que se ve en pantalla.
*/
const MOTIVOS_RETIRADO = ['caducado', 'roto', 'proveedor', 'otro'];
const DESTINOS_RETIRADO = ['camara', 'fregadera', 'basura'];
const RETIRADOS_MAX = 500;
const RETIRADO_PRODUCTO_MAX = 120;
const RETIRADO_CI_MAX = 40;
const RETIRADO_OBS_MAX = 500;
const RETIRADO_PROVEEDOR_MAX = 60;
const RETIRADO_REC_HECHO_POR_MAX = 80;
const RETIRADO_REC_MOTIVO_MAX = 300;
const RETIRADO_REC_RESPUESTA_MAX = 300;
/* Una foto se acepta si la imagen YA DECODIFICADA ocupa 1,5 MB o menos; en
   el dataURL en base64 eso son ~2 MB de texto. Por encima se rechaza (413). */
const RETIRADO_FOTO_MAX_BYTES = Math.floor(1.5 * 1024 * 1024);
const RETIRADO_FOTO_MAX_CADENA = Math.ceil(RETIRADO_FOTO_MAX_BYTES * 4 / 3) + 64;
/* Tope del estado completo: si apuntar o editar un retirado lo hiciera pasar
   de 25 MB, se responde 413 «demasiado grande» y NO se guarda nada. (Cloudflare
   KV admite 25 MiB por valor y el estado incluye marcas, notas, fotos...) */
const RETIRADO_ESTADO_MAX = 25 * 1024 * 1024;

/* Una cantidad válida: número (o texto numérico) mayor que 0, con dos
   decimales como mucho. Devuelve el número o null. */
function numeroRetirado(x) {
  if (typeof x !== 'number' && typeof x !== 'string') return null;
  if (typeof x === 'string' && !x.trim()) return null;
  const n = Number(x);
  if (!Number.isFinite(n) || n <= 0) return null;
  const r = Math.round(n * 100) / 100;
  return r > 0 ? r : null;
}

/* El coste unitario (D-427): número >= 0 (cero vale), con dos decimales como
   mucho. Devuelve { valor } si es válido, { vacio: true } si no viene o viene
   vacío (null, '', espacios) y { error: true } si no es un número o es
   negativo. Se usa en el alta, en la edición y al normalizar. */
function costeRetirado(x) {
  if (x === undefined || x === null) return { vacio: true };
  if (typeof x === 'string' && !x.trim()) return { vacio: true };
  if (typeof x !== 'number' && typeof x !== 'string') return { error: true };
  const s = String(x).trim().replace(',', '.');
  if (!/^\d+(\.\d+)?$/.test(s)) return { error: true };
  const n = Number(s);
  if (!Number.isFinite(n) || n < 0) return { error: true };
  return { valor: Math.round(n * 100) / 100 };
}

/* Una fecha AAAA-MM-DD de verdad (no vale 2026-13-40). Devuelve '' si no. */
function fechaRetiradoValida(x) {
  const s = String(x === undefined || x === null ? '' : x).trim();
  if (!/^\d{4}-\d{2}-\d{2}$/.test(s)) return '';
  const d = new Date(s + 'T12:00:00Z');
  if (Number.isNaN(d.getTime())) return '';
  if (d.toISOString().slice(0, 10) !== s) return '';
  return s;
}

/* Los campos de la ficha de reclamación (D-428): fecha, quién la realizó,
   motivo, respuesta del proveedor y fecha prevista de cobro/devolución.
   La fecha, quién y el motivo son obligatorios; la respuesta y la prevista
   pueden ir vacías (a veces el proveedor todavía no ha contestado). */
function camposReclamacion(c) {
  const fecha = fechaRetiradoValida(c.fecha);
  if (!fecha) return { error: 'la fecha de la reclamación no es válida' };
  const hechoPor = String(c.hechoPor === undefined || c.hechoPor === null ? '' : c.hechoPor)
    .trim().slice(0, RETIRADO_REC_HECHO_POR_MAX);
  if (!hechoPor) return { error: 'falta quién realizó la reclamación' };
  const motivo = String(c.motivo === undefined || c.motivo === null ? '' : c.motivo)
    .trim().slice(0, RETIRADO_REC_MOTIVO_MAX);
  if (!motivo) return { error: 'falta el motivo de la reclamación' };
  const respuesta = String(c.respuesta === undefined || c.respuesta === null ? '' : c.respuesta)
    .trim().slice(0, RETIRADO_REC_RESPUESTA_MAX);
  let prevista = '';
  if (c.prevista !== undefined && c.prevista !== null && String(c.prevista).trim() !== '') {
    prevista = fechaRetiradoValida(c.prevista);
    if (!prevista) return { error: 'la fecha prevista de cobro/devolución no es válida' };
  }
  return { campos: { fecha: fecha, hechoPor: hechoPor, motivo: motivo,
                     respuesta: respuesta, prevista: prevista } };
}

/* La foto que llega en el cuerpo: dataURL JPEG o PNG en base64. Devuelve
   { foto } o { error, status }. */
function fotoRetirado(valor) {
  if (typeof valor !== 'string') return { error: 'la foto no es válida', status: 400 };
  const foto = valor.trim();
  /* el tope de texto se mira antes que nada, para no procesar algo enorme */
  if (foto.length > RETIRADO_FOTO_MAX_CADENA) {
    return { error: 'la foto es demasiado grande (máximo 1,5 MB)', status: 413 };
  }
  const m = /^data:image\/(jpeg|jpg|png);base64,([A-Za-z0-9+/]+={0,2})$/i.exec(foto);
  if (!m) {
    return { error: 'la foto tiene que ser JPEG o PNG en base64 (dataURL)', status: 400 };
  }
  const b64 = m[2];
  if (b64.length % 4 === 1) return { error: 'la foto no es válida', status: 400 };
  const relleno = (b64.match(/=+$/) || [''])[0].length;
  const bytes = Math.floor(b64.length * 3 / 4) - relleno;
  if (bytes <= 0) return { error: 'la foto está vacía', status: 400 };
  if (bytes > RETIRADO_FOTO_MAX_BYTES) {
    return { error: 'la foto es demasiado grande (máximo 1,5 MB)', status: 413 };
  }
  return { foto: foto };
}

/* Los campos de un retirado, limpios. Con `parcial = false` (alta) producto,
   cantidad, motivo y destino son obligatorios; con `parcial = true` (edición)
   solo se miran los que vengan en el cuerpo. Devuelve { campos } o { error }. */
function camposRetirado(c, parcial) {
  const campos = {};
  if (!parcial || c.producto !== undefined) {
    const producto = String(c.producto === undefined || c.producto === null ? '' : c.producto)
      .trim().slice(0, RETIRADO_PRODUCTO_MAX);
    if (!producto) return { error: 'falta el producto' };
    campos.producto = producto;
  }
  if (!parcial || c.ci !== undefined) {
    campos.ci = String(c.ci === undefined || c.ci === null ? '' : c.ci)
      .trim().slice(0, RETIRADO_CI_MAX);
  }
  if (!parcial || c.cantidad !== undefined) {
    const cantidad = numeroRetirado(c.cantidad);
    if (cantidad === null) {
      return { error: 'la cantidad tiene que ser un número mayor que 0' };
    }
    campos.cantidad = cantidad;
  }
  if (!parcial || c.motivo !== undefined) {
    if (!MOTIVOS_RETIRADO.includes(c.motivo)) {
      return { error: 'motivo no válido (caducado, roto, proveedor u otro)' };
    }
    campos.motivo = c.motivo;
  }
  if (!parcial || c.destino !== undefined) {
    if (!DESTINOS_RETIRADO.includes(c.destino)) {
      return { error: 'destino no válido (camara, fregadera o basura)' };
    }
    campos.destino = c.destino;
  }
  if (!parcial || c.obs !== undefined) {
    campos.obs = String(c.obs === undefined || c.obs === null ? '' : c.obs)
      .trim().slice(0, RETIRADO_OBS_MAX);
  }
  /* D-427: proveedor (texto opcional) y coste unitario (número >= 0 opcional).
     El proveedor se guarda siempre como texto ('' si no viene). El coste
     unitario: null = sin coste (en el alta se omite y en la edición se borra);
     si no viene en una edición parcial, se conserva el que hubiera. */
  if (!parcial || c.proveedor !== undefined) {
    campos.proveedor = String(c.proveedor === undefined || c.proveedor === null ? '' : c.proveedor)
      .trim().slice(0, RETIRADO_PROVEEDOR_MAX);
  }
  if (!parcial || Object.prototype.hasOwnProperty.call(c, 'costeUnitario')) {
    const coste = costeRetirado(c.costeUnitario);
    if (coste.error) {
      return { error: 'el coste unitario tiene que ser un número mayor o igual que 0' };
    }
    campos.costeUnitario = coste.vacio ? null : coste.valor;
  }
  return { campos: campos };
}

/* Lee los retirados guardados y les da la forma de arriba. Tolerante: lo que
   no tenga id, producto o cantidad válida se ignora. */
function normalizaRetirados(x) {
  if (!Array.isArray(x)) return [];
  const salida = [];
  for (const r of x) {
    if (!r || typeof r !== 'object' || Array.isArray(r)) continue;
    const id = String(r.id || '').trim().slice(0, 40);
    const producto = String(r.producto || '').trim().slice(0, RETIRADO_PRODUCTO_MAX);
    if (!id || !producto) continue;
    const cantidad = numeroRetirado(r.cantidad);
    if (cantidad === null) continue;
    const limpio = {
      id: id,
      producto: producto,
      ci: String(r.ci || '').trim().slice(0, RETIRADO_CI_MAX),
      cantidad: cantidad,
      motivo: String(r.motivo || '').trim().slice(0, 20),
      destino: String(r.destino || '').trim().slice(0, 20),
      obs: String(r.obs || '').trim().slice(0, RETIRADO_OBS_MAX),
      proveedor: String(r.proveedor || '').trim().slice(0, RETIRADO_PROVEEDOR_MAX),
      quien: String(r.quien || '').trim().slice(0, 20),
      fecha: String(r.fecha || '').slice(0, 10),
      hora: String(r.hora || '').slice(0, 5),
      creadoEl: String(r.creadoEl || ''),
      /* archivado (D-424): deja de salir en el «Listado activo». Ausente = activo;
         siempre se devuelve el booleano, para que la app no tenga que adivinarlo.
         Al archivar se quita la foto, así que un archivado no la trae. */
      archivado: r.archivado === true
    };
    /* La reclamación (D-428). Solo se conserva si el retirado está reclamado;
       si no, los campos rec* sueltos se ignoran. */
    if (r.reclamado === true) {
      limpio.reclamado = true;
      const rec = {
        recFecha: fechaRetiradoValida(r.recFecha),
        recHechoPor: String(r.recHechoPor || '').trim().slice(0, RETIRADO_REC_HECHO_POR_MAX),
        recMotivo: String(r.recMotivo || '').trim().slice(0, RETIRADO_REC_MOTIVO_MAX),
        recRespuesta: String(r.recRespuesta || '').trim().slice(0, RETIRADO_REC_RESPUESTA_MAX),
        recPrevista: fechaRetiradoValida(r.recPrevista),
        recPor: String(r.recPor || '').trim().slice(0, 20),
        recDia: String(r.recDia || '').slice(0, 10),
        recHora: String(r.recHora || '').slice(0, 5),
        recEl: String(r.recEl || '').slice(0, 40),
        recEditadoPor: String(r.recEditadoPor || '').trim().slice(0, 20),
        recEditadoEl: String(r.recEditadoEl || '').slice(0, 40)
      };
      for (const k of Object.keys(rec)) if (rec[k]) limpio[k] = rec[k];
    }
    const coste = costeRetirado(r.costeUnitario);
    if (!coste.error && coste.valor !== undefined) limpio.costeUnitario = coste.valor;
    if (typeof r.foto === 'string' && r.foto) limpio.foto = r.foto;
    for (const k of ['qEdit', 'hEdit', 'fEdit', 'editadoEl',
                     'qArchivo', 'hArchivo', 'fArchivo', 'archivadoEl']) {
      if (r[k] !== undefined && r[k] !== null && r[k] !== '') {
        limpio[k] = String(r[k]).slice(0, 40);
      }
    }
    salida.push(limpio);
  }
  return salida;
}

/* Se queda con los últimos N días y con los fichajes de esos días. */
function podar(estado, zona) {
  const limite = new Date();
  limite.setDate(limite.getDate() - DIAS_QUE_SE_GUARDAN);
  const desde = limite.toLocaleDateString('en-CA', { timeZone: zona || 'Europe/Madrid' });

  const marcas = {};
  for (const k of Object.keys(estado.marcas)) {
    const dia = k.split('|')[0];
    if (dia >= desde) marcas[k] = estado.marcas[k];
  }
  /* Los traslados se guardan por día de ORIGEN: cuando el origen es viejo,
     el traslado ya no sirve para nada. */
  const traslados = {};
  for (const k of Object.keys(estado.traslados || {})) {
    if (k.split('|')[0] >= desde) traslados[k] = estado.traslados[k];
  }
  /* Las notas son una LISTA. Las PENDIENTES no caducan nunca: se arrastran
     para siempre, que es lo que pidió la propiedad. Solo se tiran las hechas
     cuando ya tienen 60 días: a partir de ahí no le dicen nada a nadie. */
  const limiteNotas = new Date();
  limiteNotas.setDate(limiteNotas.getDate() - 60);
  const desdeNotas = limiteNotas.toLocaleDateString('en-CA',
    { timeZone: zona || 'Europe/Madrid' });
  const notas = normalizaNotas(estado.notas).filter(n => !n.hecha || n.fecha >= desdeNotas);
  /* Los encargos NO caducan mientras no se hagan: se quitan hasta que alguien
     los cierre. Solo se tiran los ya hechos, pasados 60 días. */
  const encargos = (estado.encargos || []).filter(e => {
    if (!e.hecho) return true;
    return String(e.diaHecho || e.dia || '') >= desdeNotas;
  });
  /* Los recuentos del lunes se guardan mucho más tiempo: son el histórico
     con el que se hacen los pedidos. */
  const limiteRec = new Date();
  limiteRec.setDate(limiteRec.getDate() - 400);
  const desdeRec = limiteRec.toLocaleDateString('en-CA',
    { timeZone: zona || 'Europe/Madrid' });
  const recuentos = {};
  for (const f of Object.keys(estado.recuentos || {})) {
    if (f >= desdeRec) recuentos[f] = estado.recuentos[f];
  }
  /* el pan de la tahona: se guarda dos años, para poder cotejar facturas */
  const tahona = {};
  for (const f of Object.keys(estado.tahona || {})) {
    if (f >= desdeRec) tahona[f] = estado.tahona[f];
  }
  /* el pan de Zuaza, igual: se guarda para poder cuadrar las facturas */
  const zuaza = {};
  for (const f of Object.keys(estado.zuaza || {})) {
    if (f >= desdeRec) zuaza[f] = estado.zuaza[f];
  }
  /* Los retirados (caducados, rotos...) se guardan 400 días, como los
     recuentos, y como mucho los últimos 500. La lista va del más viejo al
     más nuevo, así que slice(-500) se queda con los más recientes. */
  const retirados = normalizaRetirados(estado.retirados)
    .filter(r => r.fecha >= desdeRec)
    .slice(-RETIRADOS_MAX);
  /* estados y avisos de tareas: mismo límite de 30 días que las marcas */
  const estados = {};
  for (const k of Object.keys(estado.estados || {})) {
    if (String(k).split('|')[0] >= desde) estados[k] = estado.estados[k];
  }
  const avisos = {};
  for (const k of Object.keys(estado.avisos || {})) {
    if (String(k).split('|')[0] >= desde) avisos[k] = estado.avisos[k];
  }
  return {
    version: estado.version,
    marcas: marcas,
    estados: estados,
    avisos: avisos,
    recuentos: recuentos,
    tahona: tahona,
    zuaza: zuaza,
    retirados: retirados,
    /* los encargos no caducan: se quedan hasta que se reciben */
    cascadas: estado.cascadas || {},
    /* los proveedores no caducan: son una agenda */
    proveedores: estado.proveedores || [],
    plantilla: estado.plantilla || {},
    nombres: estado.nombres || [],
    /* las ventanas del mes: se guardan 400 días, para saber cuándo se hizo cada una */
    ventanas: (() => {
      const out = {};
      const v = estado.ventanas || {};
      for (const k of Object.keys(v)) {
        const dia = String((v[k] || {}).dia || '').slice(0, 10);
        if (!dia || dia >= desdeRec) out[k] = v[k];
      }
      return out;
    })(),
    /* la papelera de encargos: se guarda 60 días, del más reciente al más viejo */
    borrados: (estado.borrados || []).filter(x =>
      String(x.borradoEl || '').slice(0, 10) >= desdeNotas).slice(0, 60),
    encargosFecha: (estado.encargosFecha || []).filter(x => {
      const fin = x.hasta || x.desde || '';
      return fin >= desdeNotas || !x.recibido;
    }),
    traslados: traslados,
    notas: notas,
    encargos: encargos,
    fichajes: (estado.fichajes || []).filter(f => String(f.dia || '') >= desde)
  };
}

/* Los campos de un encargo, limpios. Sirve para crearlo y para modificarlo:
   así lo que se puede guardar es lo mismo por los dos caminos. */
function camposEncargo(c) {
  const que = String(c.que || '').trim().slice(0, 200);
  if (!que) return { error: 'falta qué es' };
  const tipo = ['dia', 'rango', 'semana'].includes(c.tipo) ? c.tipo : 'dia';
  const desde = String(c.desde || '');
  if (!/^\d{4}-\d{2}-\d{2}$/.test(desde)) return { error: 'fecha no válida' };
  let hasta = String(c.hasta || desde);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(hasta) || hasta < desde) hasta = desde;
  if (tipo === 'dia') hasta = desde;
  const dias = Array.isArray(c.dias)
    ? c.dias.map(Number).filter(n => n >= 0 && n <= 6) : [];
  if (tipo === 'semana' && !dias.length) return { error: 'elige al menos un día' };
  const antelacion = Number.isFinite(Number(c.antelacion))
    ? Math.max(0, Math.min(60, Number(c.antelacion))) : 0;
  /* Un encargo puede llevar VARIOS productos: [{nombre, cantidad, nota}].
     El de antes (uno solo) se sigue aceptando: producto + cantidad. */
  let productos = [];
  if (Array.isArray(c.productos)) {
    productos = c.productos
      .filter(x => x && String(x.nombre || '').trim())
      .slice(0, 20)
      .map(x => {
        const nombre = String(x.nombre).trim().slice(0, 60);
        const n = Number(x.cantidad);
        const nota = String(x.nota || '').trim().slice(0, 200);
        return { nombre: nombre,
                 cantidad: Number.isFinite(n) ? Math.max(0, Math.min(9999, n)) : null,
                 nota: nota || undefined };
      });
  }
  const primero = productos[0] || null;
  const telTexto = String(c.telefono || "").trim();
  const telLimpio = telTexto.replace(/[\s.\-()]/g, "");
  if(telTexto && !/^\d{9}$/.test(telLimpio)) return { error: 'el teléfono debe tener 9 números' };
  return { campos: {
    que: que,
    producto: primero ? primero.nombre
      : (c.producto ? String(c.producto).slice(0, 40) : undefined),
    cantidad: primero ? (primero.cantidad === null ? undefined : primero.cantidad)
      : (Number.isFinite(Number(c.cantidad)) ? Number(c.cantidad) : undefined),
    productos: productos.length ? productos : undefined,
    nota: c.nota ? String(c.nota).slice(0, 300) : undefined,
    cliente: String(c.cliente || '').trim().slice(0, 60),
    telefono: telLimpio || undefined,
    tipo: tipo, desde: desde, hasta: hasta, dias: dias,
    antelacion: antelacion,
    quienPide: String(c.quienPide || 'coordinacion').slice(0, 20),
    quienRecibe: String(c.quienRecibe || 'coordinacion').slice(0, 20)
  }};
}

/* ------------------------------------------------------------------ manejador */
function crearManejador(opciones) {
  const store = opciones.store;
  const zona = opciones.zona || 'Europe/Madrid';
  const quien = opciones.quien || '';        /* qué número ha entrado, si se sabe */

  /* Los ids de trabajador tienen la forma op1, co2, ge1 (ver esPersona). Si
     el adaptador nos pasa la plantilla real en `opciones.trabajadores`
     (lista o diccionario por id), además se exige estar en ella; sin ese
     dato, «existe» significa que tiene forma de id de trabajador, que es lo
     que puede comprobar el núcleo (la tabla de claves solo vive en el
     servidor local y los adaptadores de Netlify/Cloudflare no la pasan). */
  const TRABAJADORES = opciones.trabajadores
    ? new Set(Array.isArray(opciones.trabajadores)
      ? opciones.trabajadores.map(String)
      : Object.keys(opciones.trabajadores))
    : null;
  const esQuienValido = (x) => esPersona(x) && (!TRABAJADORES || TRABAJADORES.has(String(x)));
  /* editar/borrar/archivar retirados: Jefa (ge*) o coordinación (co*), por `quien` */
  const puedeGestionarRetirados = (x) => esQuienValido(x) &&
    ['gerencia', 'coordinacion'].includes(puestoDeId(x));

  /* tamaño en bytes del estado tal y como se guardaría (para el tope de los
     retirados; se mide en UTF-8, no en caracteres) */
  function bytesEstado(estado) {
    const texto = JSON.stringify(estado);
    return typeof TextEncoder !== 'undefined'
      ? new TextEncoder().encode(texto).length
      : texto.length;
  }

  async function leer() {
    const guardado = await store.get(CLAVE, { type: 'json' });
    if (!guardado || typeof guardado !== 'object') return estadoVacio();
    return {
      version: Number(guardado.version) || 0,
      marcas: guardado.marcas && typeof guardado.marcas === 'object' ? guardado.marcas : {},
      estados: guardado.estados && typeof guardado.estados === 'object' ? guardado.estados : {},
      avisos: guardado.avisos && typeof guardado.avisos === 'object' ? guardado.avisos : {},
      traslados: guardado.traslados && typeof guardado.traslados === 'object'
        ? guardado.traslados : {},
      notas: normalizaNotas(guardado.notas),
      retirados: normalizaRetirados(guardado.retirados),
      encargos: Array.isArray(guardado.encargos) ? guardado.encargos : [],
      fichajes: Array.isArray(guardado.fichajes) ? guardado.fichajes : [],
      /* se guardaba, pero aquí se olvidaba: se escribía y no se leía nunca */
      recuentos: guardado.recuentos && typeof guardado.recuentos === 'object'
        ? guardado.recuentos : {},
      tahona: guardado.tahona && typeof guardado.tahona === 'object'
        ? guardado.tahona : {},
      zuaza: guardado.zuaza && typeof guardado.zuaza === 'object'
        ? guardado.zuaza : {},
      encargosFecha: Array.isArray(guardado.encargosFecha) ? guardado.encargosFecha : [],
      /* las cuatro ventanas del mes: cuándo se tickearon (D-359) */
      ventanas: guardado.ventanas && typeof guardado.ventanas === 'object'
        ? guardado.ventanas : {},
      /* la papelera: los encargos borrados, del más reciente al más viejo */
      borrados: Array.isArray(guardado.borrados) ? guardado.borrados : [],
      cascadas: guardado.cascadas && typeof guardado.cascadas === 'object'
        ? guardado.cascadas : {},
      /* la memoria de los nombres: no caduca nunca */
      nombres: Array.isArray(guardado.nombres) ? guardado.nombres : [],
      proveedores: Array.isArray(guardado.proveedores) ? guardado.proveedores : [],
      plantilla: guardado.plantilla && typeof guardado.plantilla === 'object'
        ? guardado.plantilla : {}
    };
  }

  async function escribir(estado) {
    estado.version = (Number(estado.version) || 0) + 1;
    await store.setJSON(CLAVE, estado);
    return estado;
  }

  async function leerTurnos() {
    return turnosNormalizados(await store.get(CLAVE_TURNOS, { type: 'json' }));
  }

  async function escribirTurnos(turnos) {
    turnos.version = (Number(turnos.version) || 0) + 1;
    await store.setJSON(CLAVE_TURNOS, turnos);
    return turnos;
  }

  /* -------- novedades: noticias, promociones y avisos que da de alta la Jefa */
  function novedadesVacio() {
    return { version: 0, items: [] };
  }
  function novedadesNormalizadas(raw) {
    if (!raw || typeof raw !== 'object' || !Array.isArray(raw.items)) return novedadesVacio();
    return {
      version: Number(raw.version) || 0,
      items: raw.items
        .filter(x => x && typeof x === 'object' && x.id)
        .map(x => ({
          id: String(x.id),
          titulo: String(x.titulo || ''),
          texto: String(x.texto || ''),
          fechaInicio: String(x.fechaInicio || ''),
          imagen: typeof x.imagen === 'string' ? x.imagen : '',
          creadoEl: String(x.creadoEl || ''),
          actualizadoEl: String(x.actualizadoEl || ''),
          creadoPor: String(x.creadoPor || '')
        }))
    };
  }
  async function leerNovedades() {
    return novedadesNormalizadas(await store.get(CLAVE_NOVEDADES, { type: 'json' }));
  }
  async function escribirNovedades(novedades) {
    novedades.version = (Number(novedades.version) || 0) + 1;
    await store.setJSON(CLAVE_NOVEDADES, novedades);
    return novedades;
  }

  /* Acepta una lista de cambios y los aplica sobre lo que haya guardado.
     Nunca escribe el estado entero que manda el cliente: eso pisaría lo que
     hayan hecho las demás mientras tanto. */
  function aplicar(estado, cambios, marca, hora) {
    let n = 0;
    for (const clave of Object.keys(cambios || {})) {
      if (!/^\d{4}-\d{2}-\d{2}\|/.test(clave)) continue;   /* tiene que llevar fecha */
      const valor = cambios[clave];
      if (valor) {
        const m = { q: marca, h: hora };
        /* El resumen de ventas del Asador guarda el OK/No OK por producto
           dentro de la propia marca. Solo se copian esos dos campos. */
        const res = (valor && typeof valor === 'object') ? valor.resumen : null;
        if (res && typeof res === 'object' && !Array.isArray(res)) {
          const limpio = {};
          for (const k of Object.keys(res).slice(0, 80)) {
            const x = res[k];
            if (!x || typeof x !== 'object') continue;
            if (x.estado === 'ok') limpio[k] = { estado: 'ok' };
            else if (x.estado === 'no') {
              limpio[k] = { estado: 'no',
                contado: String(x.contado == null ? '' : x.contado).slice(0, 20) };
            }
          }
          if (Object.keys(limpio).length) m.resumen = limpio;
        }
        estado.marcas[clave] = m;
        n++;
      } else {
        if (estado.marcas[clave]) { delete estado.marcas[clave]; n++; }
      }
    }
    return n;
  }

  return async function manejar(peticion) {
    const metodo = String(peticion.metodo || 'GET').toUpperCase();
    const ruta = String(peticion.ruta || '/');
    let cuerpo = null;
    try { cuerpo = peticion.cuerpo ? JSON.parse(peticion.cuerpo) : null; } catch (e) { cuerpo = null; }

    const marca = (cuerpo && String(cuerpo.quien || '').slice(0, 20)) || quien;
    const hora = horaLocal(zona);
    const dia = hoyISO(zona);

    /* -------- turnos: borrador, publicación e historial de la Jefa */
    if (ruta.endsWith('/turnos') && metodo === 'GET') {
      return { status: 200, body: respuestaTurnos(await leerTurnos()) };
    }
    if (ruta.endsWith('/turnos/borrador') && metodo === 'POST') {
      if (!cuerpo || typeof cuerpo !== 'object') {
        return { status: 400, body: { ok: false, error: 'falta el cuerpo' } };
      }
      const turnos = await leerTurnos();
      turnos.borrador = {
        ediciones: edicionesTurnoNormalizadas(cuerpo.ediciones),
        actualizadoEl: new Date().toISOString(),
        actualizadoPor: String(cuerpo.autor || 'Jefa').slice(0, 40)
      };
      await escribirTurnos(turnos);
      return { status: 200, body: respuestaTurnos(turnos) };
    }
    if (ruta.endsWith('/turnos/publicar') && metodo === 'POST') {
      if (!cuerpo || typeof cuerpo !== 'object' || cuerpo.confirmar !== true) {
        return { status: 400, body: { ok: false, error: 'hace falta confirmar la publicación' } };
      }
      const turnos = await leerTurnos();
      const antes = turnos.publicado ? turnos.publicado.ediciones : {};
      const ediciones = cuerpo.ediciones !== undefined
        ? edicionesTurnoNormalizadas(cuerpo.ediciones)
        : (turnos.borrador ? turnos.borrador.ediciones : (turnos.publicado ? turnos.publicado.ediciones : {}));
      const autor = String(cuerpo.autor || 'Jefa').slice(0, 40);
      const cambios = diffEdicionesTurno(antes, ediciones);
      turnos.publicado = {
        version: (Number(turnos.version) || 0) + 1,
        ediciones,
        publicadoEl: new Date().toISOString(),
        publicadoPor: autor,
        anio: Number(cuerpo.anio) || 2026
      };
      turnos.borrador = null;
      turnos.historial.push({
        version: turnos.publicado.version,
        tipo: 'publicacion',
        fecha: turnos.publicado.publicadoEl,
        autor,
        cambios: cambios.length,
        detalle: cambios.slice(0, 200),
        ediciones
      });
      turnos.historial = turnos.historial.slice(-TURNOS_HISTORIAL_MAX);
      await escribirTurnos(turnos);
      return { status: 200, body: respuestaTurnos(turnos) };
    }
    /* Horas de contrato por persona y año: solo la Jefa. El servidor local
       exige además la cookie de gerencia; aquí se comprueba que `quien` sea
       de gerencia para que el núcleo también lo proteja. */
    if (ruta.endsWith('/turnos/contratos') && metodo === 'POST') {
      if (!cuerpo || typeof cuerpo !== 'object' || Array.isArray(cuerpo)) {
        return { status: 400, body: { ok: false, error: 'faltan los datos' } };
      }
      if (!esQuienValido(marca) || puestoDeId(marca) !== 'gerencia') {
        return { status: 403, body: { ok: false, error: 'solo la Jefa puede cambiar las horas de contrato' } };
      }
      const anio = String(cuerpo.anio || '').trim();
      if (!/^20(26|27)$/.test(anio)) {
        return { status: 400, body: { ok: false, error: 'año no válido (2026 o 2027)' } };
      }
      const turnos = await leerTurnos();
      if (!turnos.contratos || typeof turnos.contratos !== 'object') turnos.contratos = {};
      const horas = normalizarContratosTurno({ [anio]: cuerpo.horas || {} })[anio] || {};
      turnos.contratos[anio] = horas;
      await escribirTurnos(turnos);
      return { status: 200, body: respuestaTurnos(turnos) };
    }

    /* -------- novedades */
    if (ruta.endsWith('/novedades') && metodo === 'GET') {
      const novedades = await leerNovedades();
      return { status: 200, body: { ok: true, version: novedades.version,
        items: novedades.items } };
    }
    if (ruta.endsWith('/novedades') && metodo === 'POST') {
      if (!cuerpo || typeof cuerpo !== 'object') {
        return { status: 400, body: { ok: false, error: 'falta el cuerpo' } };
      }
      const titulo = String(cuerpo.titulo || '').trim().slice(0, 120);
      const texto = String(cuerpo.texto || '').trim().slice(0, 5000);
      const fechaInicio = String(cuerpo.fechaInicio || '').trim();
      const imagen = typeof cuerpo.imagen === 'string' ? cuerpo.imagen : '';
      if (!titulo || !texto) {
        return { status: 400, body: { ok: false, error: 'faltan el título o el texto' } };
      }
      if (!/^\d{4}-\d{2}-\d{2}$/.test(fechaInicio)) {
        return { status: 400, body: { ok: false, error: 'la fecha de inicio no es válida' } };
      }
      if (imagen && (!/^data:image\//i.test(imagen) || imagen.length > 5 * 1024 * 1024)) {
        return { status: 400, body: { ok: false, error: 'la imagen no es válida o pesa demasiado' } };
      }
      const novedades = await leerNovedades();
      const id = String(cuerpo.id || '').trim();
      const ahora = new Date().toISOString();
      let guardada;
      const pos = id ? novedades.items.findIndex(x => x.id === id) : -1;
      if (id && pos < 0) {
        return { status: 404, body: { ok: false, error: 'la novedad no existe' } };
      }
      if (pos >= 0) {
        guardada = Object.assign({}, novedades.items[pos], {
          titulo, texto, fechaInicio, imagen,
          actualizadoEl: ahora
        });
        novedades.items[pos] = guardada;
      } else {
        guardada = {
          id: 'nov-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 8),
          titulo, texto, fechaInicio, imagen,
          creadoEl: ahora, actualizadoEl: ahora,
          creadoPor: String(cuerpo.quien || quien || 'Jefa').slice(0, 40)
        };
        novedades.items.push(guardada);
      }
      await escribirNovedades(novedades);
      return { status: 200, body: { ok: true, item: guardada, version: novedades.version } };
    }

    if (ruta.endsWith('/novedades/borrar') && metodo === 'POST') {
      if (!cuerpo || typeof cuerpo !== 'object') {
        return { status: 400, body: { ok: false, error: 'falta el cuerpo' } };
      }
      const id = String(cuerpo.id || '').trim();
      if (!id) return { status: 400, body: { ok: false, error: 'falta el id' } };
      const novedades = await leerNovedades();
      const antes = novedades.items.length;
      novedades.items = novedades.items.filter(x => x.id !== id);
      if (novedades.items.length === antes) {
        return { status: 404, body: { ok: false, error: 'la novedad no existe' } };
      }
      await escribirNovedades(novedades);
      return { status: 200, body: { ok: true, id: id, version: novedades.version } };
    }

    /* -------- estado */
    if (ruta.endsWith('/estado') && metodo === 'GET') {
      const estado = podar(await leer(), zona);
      return { status: 200, body: {
        ok: true, dia: dia, version: estado.version,
        marcas: estado.marcas, estados: estado.estados, avisos: estado.avisos,
        traslados: estado.traslados,
        notas: estado.notas, fichajes: estado.fichajes,
        encargos: estado.encargos, recuentos: estado.recuentos,
        tahona: estado.tahona, zuaza: estado.zuaza,
        encargosFecha: estado.encargosFecha,
        retirados: estado.retirados,
        borrados: estado.borrados, ventanas: estado.ventanas,
        cascadas: estado.cascadas, nombres: estado.nombres,
        proveedores: estado.proveedores, plantilla: estado.plantilla
      }};
    }

    /* -------- retirados: productos que se sacan de la venta (caducados,
       rotos, retirados por el proveedor...). Es un registro APARTE: no
       descuenta stock ni toca marcas, recuentos ni nada más.
       Lo apunta CUALQUIER trabajador; solo la Jefa y las coordinadoras
       pueden editarlo o borrarlo (ver la cabecera de la sección). */
    if (ruta.endsWith('/retirado') && metodo === 'POST') {
      if (!cuerpo || typeof cuerpo !== 'object' || Array.isArray(cuerpo)) {
        return { status: 400, body: { ok: false, error: 'faltan los datos' } };
      }
      if (!marca) return { status: 400, body: { ok: false, error: 'falta quién lo apunta' } };
      if (!esQuienValido(marca)) {
        return { status: 400, body: { ok: false, error: 'quién no válido' } };
      }
      const campos = camposRetirado(cuerpo, false);
      if (campos.error) return { status: 400, body: { ok: false, error: campos.error } };
      let foto = null;
      if (cuerpo.foto !== undefined && cuerpo.foto !== null && cuerpo.foto !== '') {
        const f = fotoRetirado(cuerpo.foto);
        if (f.error) return { status: f.status || 400, body: { ok: false, error: f.error } };
        foto = f.foto;
      }
      const estado = await leer();
      const retirado = {
        id: 'ret-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 8),
        producto: campos.campos.producto,
        ci: campos.campos.ci,
        cantidad: campos.campos.cantidad,
        motivo: campos.campos.motivo,
        destino: campos.campos.destino,
        obs: campos.campos.obs,
        proveedor: campos.campos.proveedor,
        quien: marca,
        fecha: dia,
        hora: hora,
        creadoEl: new Date().toISOString(),
        archivado: false
      };
      if (campos.campos.costeUnitario !== null && campos.campos.costeUnitario !== undefined) {
        retirado.costeUnitario = campos.campos.costeUnitario;
      }
      if (foto) retirado.foto = foto;
      /* el más nuevo, al final */
      estado.retirados = normalizaRetirados(estado.retirados).concat([retirado]);
      const podado = podar(estado, zona);
      if (bytesEstado(podado) > RETIRADO_ESTADO_MAX) {
        return { status: 413, body: { ok: false,
          error: 'demasiado grande: el estado pasaría de 25 MB; quita alguna foto o registro' } };
      }
      await escribir(podado);
      /* el alta devuelve 201 (creado); el resto de endpoints, 200 */
      return { status: 201, body: { ok: true, version: podado.version,
                                    retirado: retirado, retirados: podado.retirados } };
    }

    /* -------- editar un retirado: solo Jefa y coordinación.
       Se puede mandar el formulario entero o solo los campos que cambian.
       `foto: null` quita la foto; si `foto` no viene, se deja la que hubiera.
       El `quien` del registro (quien lo apuntó) NO se toca: el `quien` del
       cuerpo es quien edita, y queda anotado en qEdit/hEdit/fEdit. */
    if (ruta.endsWith('/retirado-editar') && metodo === 'POST') {
      if (!cuerpo || typeof cuerpo !== 'object' || Array.isArray(cuerpo)) {
        return { status: 400, body: { ok: false, error: 'faltan los datos' } };
      }
      const id = String(cuerpo.id || '').trim().slice(0, 40);
      if (!id) return { status: 400, body: { ok: false, error: 'falta el id' } };
      if (!marca) return { status: 400, body: { ok: false, error: 'falta quién' } };
      if (!puedeGestionarRetirados(marca)) {
        return { status: 403, body: { ok: false,
          error: 'solo la Jefa y las coordinadoras pueden modificar retirados' } };
      }
      const campos = camposRetirado(cuerpo, true);
      if (campos.error) return { status: 400, body: { ok: false, error: campos.error } };
      const cambios = campos.campos;
      let quitarFoto = false;
      let foto = null;
      if (Object.prototype.hasOwnProperty.call(cuerpo, 'foto')) {
        if (cuerpo.foto === null || cuerpo.foto === '') quitarFoto = true;
        else {
          const f = fotoRetirado(cuerpo.foto);
          if (f.error) return { status: f.status || 400, body: { ok: false, error: f.error } };
          foto = f.foto;
        }
      }
      if (!Object.keys(cambios).length && !quitarFoto && foto === null) {
        return { status: 400, body: { ok: false, error: 'no hay nada que cambiar' } };
      }
      const estado = await leer();
      const lista = normalizaRetirados(estado.retirados);
      const retirado = lista.find(x => x.id === id);
      if (!retirado) return { status: 404, body: { ok: false, error: 'no existe ese retirado' } };
      Object.assign(retirado, cambios);
      /* costeUnitario: null / '' en la edición = quitar el coste unitario */
      if (Object.prototype.hasOwnProperty.call(cambios, 'costeUnitario') &&
          (cambios.costeUnitario === null || cambios.costeUnitario === undefined)) {
        delete retirado.costeUnitario;
      }
      if (quitarFoto) delete retirado.foto;
      if (foto) retirado.foto = foto;
      retirado.qEdit = marca;
      retirado.hEdit = hora;
      retirado.fEdit = dia;
      retirado.editadoEl = new Date().toISOString();
      estado.retirados = lista;
      const podado = podar(estado, zona);
      if (bytesEstado(podado) > RETIRADO_ESTADO_MAX) {
        return { status: 413, body: { ok: false,
          error: 'demasiado grande: el estado pasaría de 25 MB; quita alguna foto o registro' } };
      }
      await escribir(podado);
      return { status: 200, body: { ok: true, version: podado.version,
                                    retirado: retirado, retirados: podado.retirados } };
    }

    /* -------- reclamar un retirado (D-428): guarda o cambia la ficha de
       reclamación y lo pasa a la pestaña «Reclamados». Solo la Jefa y las
       coordinadoras: Tienda apunta el retirado, pero no reclama. */
    if (ruta.endsWith('/retirado-reclamar') && metodo === 'POST') {
      if (!cuerpo || typeof cuerpo !== 'object' || Array.isArray(cuerpo)) {
        return { status: 400, body: { ok: false, error: 'faltan los datos' } };
      }
      const id = String(cuerpo.id || '').trim().slice(0, 40);
      if (!id) return { status: 400, body: { ok: false, error: 'falta el id' } };
      if (!marca) return { status: 400, body: { ok: false, error: 'falta quién' } };
      if (!esQuienValido(marca)) {
        return { status: 400, body: { ok: false, error: 'quién no válido' } };
      }
      if (!puedeGestionarRetirados(marca)) {
        return { status: 403, body: { ok: false,
          error: 'solo la Jefa y las coordinadoras pueden reclamar' } };
      }
      const campos = camposReclamacion(cuerpo);
      if (campos.error) return { status: 400, body: { ok: false, error: campos.error } };
      const estado = await leer();
      const lista = normalizaRetirados(estado.retirados);
      const retirado = lista.find(x => x.id === id);
      if (!retirado) return { status: 404, body: { ok: false, error: 'no existe ese retirado' } };
      if (retirado.archivado === true) {
        return { status: 400, body: { ok: false, error: 'ese retirado está archivado' } };
      }
      const yaReclamado = retirado.reclamado === true;
      retirado.reclamado = true;
      retirado.recFecha = campos.campos.fecha;
      retirado.recHechoPor = campos.campos.hechoPor;
      retirado.recMotivo = campos.campos.motivo;
      retirado.recRespuesta = campos.campos.respuesta;
      if (campos.campos.prevista) retirado.recPrevista = campos.campos.prevista;
      else delete retirado.recPrevista;
      if (!yaReclamado) {
        retirado.recPor = marca;
        retirado.recDia = dia;
        retirado.recHora = hora;
        retirado.recEl = new Date().toISOString();
      } else {
        retirado.recEditadoPor = marca;
        retirado.recEditadoEl = new Date().toISOString();
      }
      estado.retirados = lista;
      const podado = podar(estado, zona);
      if (bytesEstado(podado) > RETIRADO_ESTADO_MAX) {
        return { status: 413, body: { ok: false,
          error: 'demasiado grande: el estado pasaría de 25 MB; quita alguna foto o registro' } };
      }
      await escribir(podado);
      return { status: 200, body: { ok: true, version: podado.version,
                                    retirado: podado.retirados.find(x => x.id === id) || retirado,
                                    retirados: podado.retirados } };
    }

    /* -------- quitar la reclamación (D-428): vuelve al Listado activo.
       Mismos permisos que cambiarla: solo Jefa y coordinación. */
    if (ruta.endsWith('/retirado-desreclamar') && metodo === 'POST') {
      if (!cuerpo || typeof cuerpo !== 'object' || Array.isArray(cuerpo)) {
        return { status: 400, body: { ok: false, error: 'faltan los datos' } };
      }
      const id = String(cuerpo.id || '').trim().slice(0, 40);
      if (!id) return { status: 400, body: { ok: false, error: 'falta el id' } };
      if (!marca) return { status: 400, body: { ok: false, error: 'falta quién' } };
      if (!esQuienValido(marca)) {
        return { status: 400, body: { ok: false, error: 'quién no válido' } };
      }
      if (!puedeGestionarRetirados(marca)) {
        return { status: 403, body: { ok: false,
          error: 'solo la Jefa y las coordinadoras pueden quitar la reclamación' } };
      }
      const estado = await leer();
      const lista = normalizaRetirados(estado.retirados);
      const retirado = lista.find(x => x.id === id);
      if (!retirado) return { status: 404, body: { ok: false, error: 'no existe ese retirado' } };
      if (retirado.reclamado !== true) {
        return { status: 400, body: { ok: false, error: 'ese retirado no está reclamado' } };
      }
      for (const k of Object.keys(retirado)) {
        if (k === 'reclamado' || k.indexOf('rec') === 0) delete retirado[k];
      }
      estado.retirados = lista;
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true, version: podado.version,
                                    retirado: podado.retirados.find(x => x.id === id) || retirado,
                                    retirados: podado.retirados } };
    }

    /* -------- borrar un retirado: solo Jefa y coordinación. Borrar siempre
       se permite, aunque el estado venga de antes por encima del tope: así
       se puede recuperar quitando registros. */
    if (ruta.endsWith('/retirado-borrar') && metodo === 'POST') {
      if (!cuerpo || typeof cuerpo !== 'object' || Array.isArray(cuerpo)) {
        return { status: 400, body: { ok: false, error: 'faltan los datos' } };
      }
      const id = String(cuerpo.id || '').trim().slice(0, 40);
      if (!id) return { status: 400, body: { ok: false, error: 'falta el id' } };
      if (!marca) return { status: 400, body: { ok: false, error: 'falta quién' } };
      if (!puedeGestionarRetirados(marca)) {
        return { status: 403, body: { ok: false,
          error: 'solo la Jefa y las coordinadoras pueden borrar retirados' } };
      }
      const estado = await leer();
      const lista = normalizaRetirados(estado.retirados);
      const antes = lista.length;
      estado.retirados = lista.filter(x => x.id !== id);
      if (estado.retirados.length === antes) {
        return { status: 404, body: { ok: false, error: 'no existe ese retirado' } };
      }
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true, version: podado.version,
                                    borrados: 1, retirados: podado.retirados } };
    }

    /* -------- archivar un retirado (D-424): solo Jefa y coordinación.
       No se borra el registro: deja de salir en el «Listado activo»
       (archivado: true) y se apunta quién y cuándo. Al archivar se BORRA SU
       FOTO si la tenía: el registro conserva el dato, no la imagen. Como
       archivar solo quita cosas, se permite aunque el estado venga por encima
       del tope (igual que borrar). */
    if (ruta.endsWith('/retirado-archivar') && metodo === 'POST') {
      if (!cuerpo || typeof cuerpo !== 'object' || Array.isArray(cuerpo)) {
        return { status: 400, body: { ok: false, error: 'faltan los datos' } };
      }
      const id = String(cuerpo.id || '').trim().slice(0, 40);
      if (!id) return { status: 400, body: { ok: false, error: 'falta el id' } };
      if (!marca) return { status: 400, body: { ok: false, error: 'falta quién' } };
      if (!puedeGestionarRetirados(marca)) {
        return { status: 403, body: { ok: false,
          error: 'solo la Jefa y las coordinadoras pueden archivar retirados' } };
      }
      const estado = await leer();
      const lista = normalizaRetirados(estado.retirados);
      const retirado = lista.find(x => x.id === id);
      if (!retirado) return { status: 404, body: { ok: false, error: 'no existe ese retirado' } };
      retirado.archivado = true;
      retirado.qArchivo = marca;
      retirado.hArchivo = hora;
      retirado.fArchivo = dia;
      retirado.archivadoEl = new Date().toISOString();
      /* la foto se va con el archivado: no se guarda una imagen de algo ya archivado */
      delete retirado.foto;
      estado.retirados = lista;
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true, version: podado.version,
                                    retirado: podado.retirados.find(x => x.id === id) || retirado,
                                    retirados: podado.retirados } };
    }

    /* -------- encargos: tareas que alguien manda a otro puesto */
    if (ruta.endsWith('/encargo') && metodo === 'POST') {
      const c = cuerpo || {};
      const texto = String(c.t || '').trim().slice(0, 300);
      const puesto = String(c.p || '').slice(0, 20);
      const clave = c.clave ? String(c.clave).slice(0, 60) : '';
      if (!texto || !puesto) {
        return { status: 400, body: { ok: false, error: 'falta el texto o el puesto' } };
      }
      const estado = await leer();
      /* si lleva clave y ya existe sin hacer, no se duplica */
      if (clave && estado.encargos.some(e => e.clave === clave && !e.hecho)) {
        return { status: 200, body: { ok: true, yaEstaba: true, encargos: estado.encargos } };
      }
      /* la memoria de los nombres: solo el texto, sin fechas ni cantidades, y no caduca */
      estado.nombres = estado.nombres || [];
      if (!estado.nombres.includes(texto)) {
        estado.nombres.push(texto);
        if (estado.nombres.length > 500) estado.nombres.shift();
      }
      estado.encargos.push({
        id: Date.now().toString(36) + Math.random().toString(36).slice(2, 6),
        t: texto, p: puesto, q: marca,
        /* el pedido de Zuaza: el producto del desplegable y la cantidad.
           Si no vienen, no se guardan (undefined no se escribe en el JSON). */
        producto: c.producto ? String(c.producto).slice(0, 40) : undefined,
        cantidad: Number.isFinite(Number(c.cantidad)) ? Number(c.cantidad) : undefined,
        /* la observación: texto libre, lo que haga falta escribir */
        nota: c.nota ? String(c.nota).slice(0, 300) : undefined,
        f: /^\d{4}-\d{2}-\d{2}$/.test(String(c.f || '')) ? String(c.f) : null,
        diario: c.diario === true,
        turno: ['manana','tarde'].includes(c.turno) ? c.turno : null,
        /* extra = cuando se pueda · urgente = hoy y ya */
        /* extra = cuando se pueda · urgente = hoy y ya ·
           arreglar = algo que hay que reparar (lo apunta cualquiera, no caduca) */
        tipo: ['urgente', 'arreglar', 'llamada'].includes(c.tipo) ? c.tipo : 'extra',
        /* una llamada puede ser urgente, sin dejar de ser llamada */
        urgente: c.urgente === true,
        /* si es una llamada: a qué número y por qué */
        tel: c.tel ? String(c.tel).replace(/[^0-9]/g, '').slice(0, 15) : null,
        motivo: c.motivo ? String(c.motivo).slice(0, 200) : null,
        /* la respuesta de la llamada, si se apunta al meterla (D-340) */
        respuesta: c.respuesta ? String(c.respuesta).slice(0, 400) : undefined,
        antesDe: c.antesDe ? String(c.antesDe).slice(0, 5) : null,
        opciones: Array.isArray(c.opciones) ? c.opciones.slice(0, 40).map(String) : null,
        /* los sub-pasos: sin esto, un encargo con pasos los perdía */
        partes: Array.isArray(c.partes) ? c.partes.slice(0, 20).map(String) : null,
        que: c.que ? String(c.que).slice(0, 60) : null,
        clave: clave || null,
        /* lo que hay que crear cuando este se haga (la cascada) */
        cascada: Array.isArray(c.cascada) ? c.cascada.slice(0, 10) : null,
        h: hora, hecho: false
      });
      /* si la llamada es a alguien de fuera de la agenda, se guarda para la próxima (D-341) */
      if (c.tipo === 'llamada' && c.contactoNuevo === true) {
        const nombre = String(c.nombreContacto || '').trim().slice(0, 80);
        const tel = String(c.tel || '').replace(/[^0-9]/g, '').slice(0, 15);
        if (nombre) {
          estado.proveedores = Array.isArray(estado.proveedores) ? estado.proveedores : [];
          let prov = estado.proveedores.find(p =>
            String(p.n || '').toUpperCase() === nombre.toUpperCase());
          if (!prov) {
            prov = { n: nombre, cs: [] };
            estado.proveedores.push(prov);
            estado.proveedores.sort((x, y) => String(x.n || '')
              .localeCompare(String(y.n || ''), 'es'));
          }
          prov.cs = Array.isArray(prov.cs) ? prov.cs : [];
          if (tel && !prov.cs.some(x => String(x.t || '') === tel)) {
            prov.cs.push({ p: '', t: tel });
          }
        }
      }
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true, version: podado.version,
                                    encargos: podado.encargos } };
    }

    /* -------- un encargo hecho (y por tanto desaparece de la lista) */
    if (ruta.endsWith('/encargo-hecho') && metodo === 'POST') {
      if (!cuerpo || !cuerpo.id) {
        return { status: 400, body: { ok: false, error: 'falta el id' } };
      }
      const estado = await leer();
      const e = estado.encargos.find(x => x.id === String(cuerpo.id));
      if (!e) return { status: 404, body: { ok: false, error: 'no existe ese encargo' } };
      /* se puede marcar y DESMARCAR: si alguien le dio sin querer, se deshace */
      if (cuerpo.deshacer) {
        e.hecho = false;
        delete e.qHecho; delete e.hHecho; delete e.diaHecho;
      } else {
        e.hecho = true; e.qHecho = marca; e.hHecho = hora; e.diaHecho = hoyISO(zona);
      }
      if (cuerpo.que) e.que = String(cuerpo.que).slice(0, 60);

      /* LA CASCADA, AQUÍ MISMO: la lanza el servidor, no la pantalla.
         Así da igual quién la tache y desde dónde. */
      if (e.hecho) {
        const claveCasc = String(e.t || '')
          .toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')
          .replace(/\s+/g, ' ').trim().slice(0, 120);
        const hijos = (estado.cascadas && estado.cascadas[claveCasc]) || [];
        const hoyC = hoyISO(zona);
        for (const h of hijos) {
          const clave = 'cascada:' + claveCasc + ':' +
            String(h.que || '').toLowerCase().trim() + ':' + hoyC;
          if ((estado.encargos || []).some(x => x.clave === clave && !x.hecho)) continue;
          estado.encargos.push({
            id: Date.now().toString(36) + Math.random().toString(36).slice(2, 6),
            t: String(h.que || '').slice(0, 300),
            p: ['tienda', 'coordinacion', 'gerencia'].includes(h.p) ? h.p : 'tienda',
            f: hoyC, turno: h.turno || null, diario: false, tipo: 'extra',
            clave: clave, deCascada: claveCasc, q: marca, h: hora, hecho: false
          });
        }
      }

      /* LA CASCADA: al terminar este, nacen los siguientes.
         Y no nacen antes: hasta que este no se hace, los otros NO EXISTEN. */
      let nacidos = 0;
      for (const hijo of (e.cascada || [])) {
        if (!hijo || !hijo.t || !hijo.p) continue;
        const k = hijo.clave ? String(hijo.clave).slice(0, 60) : '';
        if (k && estado.encargos.some(x => x.clave === k && !x.hecho)) continue;  // ya está
        estado.encargos.push({
          id: Date.now().toString(36) + Math.random().toString(36).slice(2, 6) + nacidos,
          t: String(hijo.t).slice(0, 300),
          p: String(hijo.p).slice(0, 20),
          q: e.q,                       /* la pone quien la mandó */
          f: /^\d{4}-\d{2}-\d{2}$/.test(String(hijo.f || '')) ? String(hijo.f) : null,
          diario: hijo.diario === true,
          partes: Array.isArray(hijo.partes) ? hijo.partes.slice(0, 20).map(String) : null,
          clave: k || null,
          vieneDe: e.id,
          h: hora, hecho: false
        });
        nacidos++;
      }

      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true, version: podado.version,
                                    nacidos: nacidos, encargos: podado.encargos } };
    }

    /* -------- borrar un encargo (solo lo hace la gerencia) */
    if (ruta.endsWith('/encargo-borrar') && metodo === 'POST') {
      if (!cuerpo || !cuerpo.id) {
        return { status: 400, body: { ok: false, error: 'falta el id' } };
      }
      const estado = await leer();
      const antes = estado.encargos.length;
      estado.encargos = estado.encargos.filter(x => x.id !== String(cuerpo.id));
      const n = antes - estado.encargos.length;
      if (n) await escribir(podar(estado, zona));
      return { status: 200, body: { ok: true, borrados: n,
                                    encargos: podar(estado, zona).encargos } };
    }

    /* -------- el recuento del lunes: lo que sobró del asador el fin de semana.
       Es el stock inicial antes de hacer los pedidos. */
    if (ruta.endsWith('/recuento') && metodo === 'POST') {
      if (!cuerpo) return { status: 400, body: { ok: false, error: 'faltan los datos' } };
      const fecha = String(cuerpo.fecha || '');
      if (!/^\d{4}-\d{2}-\d{2}$/.test(fecha)) {
        return { status: 400, body: { ok: false, error: 'fecha no válida' } };
      }
      if (!marca) return { status: 400, body: { ok: false, error: 'falta quién lo apunta' } };
      const v = cuerpo.valores || {};
      const num = (x) => {
        const n = Number(x);
        return Number.isFinite(n) && n >= 0 ? Math.round(n * 100) / 100 : 0;
      };
      const estado = await leer();
      if (!estado.recuentos) estado.recuentos = {};
      const antes = estado.recuentos[fecha] || {};
      estado.recuentos[fecha] = {
        pollos: num(v.pollos), codillos: num(v.codillos),
        patatas: num(v.patatas), bravas: num(v.bravas),
        q: marca, h: hora,
        /* si lo cambia coordinación, se entiende aprobado */
        aprobado: marca.startsWith('co') ? true : false,
        qAprueba: marca.startsWith('co') ? marca : null
      };
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true, version: podado.version,
                                    recuentos: podado.recuentos } };
    }

    /* -------- sugerencias: lo que ya se ha escrito alguna vez */
    if (ruta.endsWith('/sugerencias') && metodo === 'POST') {
      const busca = String((cuerpo && cuerpo.q) || '')
        .toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').trim();
      const estado = await leer();
      const todos = estado.nombres || [];
      let salida;
      if (!busca) {
        salida = todos.slice(-12).reverse();
      } else {
        salida = todos
          .filter(n => n.toLowerCase().normalize('NFD')
            .replace(/[\u0300-\u036f]/g, '').includes(busca))
          .slice(-12);
      }
      return { status: 200, body: { ok: true, sugerencias: salida } };
    }

    /* -------- las cascadas: una tarea que, al hacerse, hace nacer la siguiente */
    const limpiaTarea = (x) => String(x || '')
      .toLowerCase()
      .normalize('NFD').replace(/[\u0300-\u036f]/g, '')
      .replace(/\s+/g, ' ').trim().slice(0, 120);

    /* solo coordinación y la Jefa montan cascadas */
    const puedeCascada = (quien) => /^(co|ge)/.test(String(quien || ''));

    if (ruta.endsWith('/cascada') && metodo === 'POST') {
      if (!cuerpo || !puedeCascada(cuerpo.quien)) {
        return { status: 403, body: { ok: false, error: 'solo coordinación y la Jefa' } };
      }
      const tarea = limpiaTarea(cuerpo.tarea);
      if (!tarea) return { status: 400, body: { ok: false, error: 'falta la tarea' } };
      const hijos = (Array.isArray(cuerpo.hijos) ? cuerpo.hijos : [])
        .map(h => ({
          que: String((h && h.que) || '').trim().slice(0, 200),
          p: ['tienda', 'coordinacion', 'gerencia'].includes(h && h.p) ? h.p : 'tienda',
          turno: ['manana', 'tarde'].includes(h && h.turno) ? h.turno : null,
          cuando: Number.isFinite(Number(h && h.cuando)) ? Math.max(0, Math.min(30, Number(h.cuando))) : 0
        }))
        .filter(h => h.que);
      const estado = await leer();
      if (!estado.cascadas) estado.cascadas = {};
      if (!hijos.length) delete estado.cascadas[tarea];
      else estado.cascadas[tarea] = hijos;
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true, cascadas: podado.cascadas } };
    }

    /* lanzar la cascada: se llama al terminar una tarea */
    if (ruta.endsWith('/cascada-lanzar') && metodo === 'POST') {
      const tarea = limpiaTarea(cuerpo && cuerpo.tarea);
      const fecha = String((cuerpo && cuerpo.fecha) || '');
      if (!tarea || !/^\d{4}-\d{2}-\d{2}$/.test(fecha)) {
        return { status: 400, body: { ok: false, error: 'faltan datos' } };
      }
      const estado = await leer();
      const hijos = (estado.cascadas && estado.cascadas[tarea]) || [];
      if (!hijos.length) return { status: 200, body: { ok: true, nacidos: [] } };

      const hoy = hoyISO(zona);
      const creados = [];
      for (const h of hijos) {
        /* la fecha del hijo: nunca en el pasado */
        let f = fecha;
        if (h.cuando > 0) {
          const d = new Date(fecha + 'T12:00:00Z');
          d.setUTCDate(d.getUTCDate() + h.cuando);
          f = d.toISOString().slice(0, 10);
        }
        if (f < hoy) f = hoy;
        /* si ya está puesto para ese día, no se duplica */
        const clave = 'cascada:' + tarea + ':' + limpiaTarea(h.que) + ':' + f;
        const ya = (estado.encargos || []).some(x =>
          x.clave === clave && !x.hecho);
        if (ya) continue;
        const id = Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
        estado.encargos.push({
          id: id, t: h.que, p: h.p, f: f, turno: h.turno,
          diario: false, tipo: 'extra', clave: clave,
          deCascada: tarea, q: marca, h: hora, hecho: false
        });
        creados.push({ id: id, t: h.que, p: h.p, f: f, turno: h.turno });
      }
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true, nacidos: creados, encargos: podado.encargos } };
    }

    /* -------- encargos: lo que hay que tener un día y hay que pedir antes */
    if (ruta.endsWith('/encargo-fecha') && metodo === 'POST') {
      const c = cuerpo || {};
      const f = camposEncargo(c);
      if (f.error) return { status: 400, body: { ok: false, error: f.error } };
      const estado = await leer();
      if (!estado.encargosFecha) estado.encargosFecha = [];
      const e = Object.assign({
        id: Date.now().toString(36) + Math.random().toString(36).slice(2, 6),
        q: marca, h: hora,
        pedidos: {},      /* por fecha de entrega: true cuando se pidió */
        recibidos: {},    /* por fecha de entrega: true cuando llegó */
        entregados: {}    /* por fecha de entrega: true cuando se lo llevaron */
      }, f.campos);
      estado.encargosFecha.push(e);
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true, version: podado.version,
                                    encargo: e, encargosFecha: podado.encargosFecha } };
    }

    /* -------- modificar un encargo: lo mismo, sobre el que ya está.
       No toca lo apuntado (pedido, recibido, entregado). */
    if (ruta.endsWith('/encargo-fecha-editar') && metodo === 'POST') {
      const c = cuerpo || {};
      const id = String(c.id || '');
      if (!id) return { status: 400, body: { ok: false, error: 'falta el id' } };
      const f = camposEncargo(c);
      if (f.error) return { status: 400, body: { ok: false, error: f.error } };
      const estado = await leer();
      const e = (estado.encargosFecha || []).find(x => String(x.id) === id);
      if (!e) return { status: 404, body: { ok: false, error: 'no existe ese encargo' } };
      Object.assign(e, f.campos);
      e.qEdit = marca || null;
      e.hEdit = hora;
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true, version: podado.version,
                                    encargo: e, encargosFecha: podado.encargosFecha } };
    }

    /* -------- marcar un encargo: pedido, recibido o entregado, en una fecha */
    if (ruta.endsWith('/encargo-fecha-hecho') && metodo === 'POST') {
      const c = cuerpo || {};
      const fecha = String(c.fecha || '');
      if (!/^\d{4}-\d{2}-\d{2}$/.test(fecha)) {
        return { status: 400, body: { ok: false, error: 'fecha no válida' } };
      }
      const CUALES = { pedido: 'pedidos', recibido: 'recibidos', entregado: 'entregados' };
      const cual = CUALES[String(c.cual || '')] || 'pedidos';
      const estado = await leer();
      const e = (estado.encargosFecha || []).find(x => String(x.id) === String(c.id));
      if (!e) return { status: 404, body: { ok: false, error: 'no existe ese encargo' } };
      if (!e[cual]) e[cual] = {};
      if (c.valor === false) delete e[cual][fecha];
      else e[cual][fecha] = marca || true;
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true, cual: cual,
                                    encargosFecha: podado.encargosFecha } };
    }

    /* -------- borrar un encargo */
    if (ruta.endsWith('/encargo-fecha-borrar') && metodo === 'POST') {
      const estado = await leer();
      const idBorrar = String((cuerpo && cuerpo.id) || '');
      const antes = (estado.encargosFecha || []).length;
      /* la PAPELERA (D-333): se guarda una copia antes de quitarlo, para
         poder recuperarlo si alguien lo borra sin querer. */
      const quitado = (estado.encargosFecha || []).find(x => String(x.id) === idBorrar);
      estado.encargosFecha = (estado.encargosFecha || [])
        .filter(x => String(x.id) !== idBorrar);
      if (estado.encargosFecha.length === antes) {
        return { status: 404, body: { ok: false, error: 'no existe ese encargo' } };
      }
      if (quitado) {
        if (!Array.isArray(estado.borrados)) estado.borrados = [];
        estado.borrados.unshift(Object.assign({}, quitado, {
          borradoPor: marca || null,
          borradoEl: dia + ' ' + hora
        }));
        estado.borrados = estado.borrados.slice(0, 60);
      }
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true,
                                    encargosFecha: podado.encargosFecha,
                                    borrados: podado.borrados } };
    }

    /* -------- sacar un encargo de la papelera (D-333) */
    if (ruta.endsWith('/encargo-fecha-recuperar') && metodo === 'POST') {
      const id = String((cuerpo && cuerpo.id) || '');
      if (!id) return { status: 400, body: { ok: false, error: 'falta el id' } };
      const estado = await leer();
      if (!Array.isArray(estado.borrados)) estado.borrados = [];
      const i = estado.borrados.findIndex(x => String(x.id) === id);
      if (i < 0) return { status: 404, body: { ok: false, error: 'no está en la papelera' } };
      const copia = estado.borrados.splice(i, 1)[0];
      const vuelta = Object.assign({}, copia);
      delete vuelta.borradoPor;
      delete vuelta.borradoEl;
      if (!Array.isArray(estado.encargosFecha)) estado.encargosFecha = [];
      estado.encargosFecha.push(vuelta);
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true, encargo: vuelta,
                                    encargosFecha: podado.encargosFecha,
                                    borrados: podado.borrados } };
    }

    /* -------- añadir un contacto a la agenda de llamadas (D-385) */
    if (ruta.endsWith('/contacto') && metodo === 'POST') {
      const c = cuerpo || {};
      const nombre = String(c.nombre || '').trim().slice(0, 80);
      const persona = String(c.persona || '').trim().slice(0, 60);
      const tel = String(c.telefono || '').replace(/[^0-9]/g, '').slice(0, 15);
      if (!nombre) {
        return { status: 400, body: { ok: false, error: 'falta el nombre' } };
      }
      const estado = await leer();
      estado.proveedores = Array.isArray(estado.proveedores) ? estado.proveedores : [];
      let prov = estado.proveedores.find(p =>
        String(p.n || '').toUpperCase() === nombre.toUpperCase());
      if (!prov) {
        prov = { n: nombre, cs: [] };
        estado.proveedores.push(prov);
        estado.proveedores.sort((x, y) => String(x.n || '')
          .localeCompare(String(y.n || ''), 'es'));
      }
      prov.cs = Array.isArray(prov.cs) ? prov.cs : [];
      if (tel) {
        const ya = prov.cs.find(x => String(x.t || '') === tel);
        if (ya) { if (persona) ya.p = persona; }
        else prov.cs.push({ p: persona, t: tel });
      }
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true, proveedores: podado.proveedores } };
    }

    /* -------- las cuatro ventanas del mes: tickearlas (D-359) */
    if (ruta.endsWith('/ventana') && metodo === 'POST') {
      const c = cuerpo || {};
      const clave = String(c.clave || '').slice(0, 40);
      if (!/^\d{4}-\d{2}\|[a-z]+$/.test(clave)) {
        return { status: 400, body: { ok: false, error: 'clave no válida' } };
      }
      const estado = await leer();
      if (!estado.ventanas || typeof estado.ventanas !== 'object') estado.ventanas = {};
      if (c.deshacer === true) {
        delete estado.ventanas[clave];
      } else {
        const hasta = String(c.hasta || '');
        estado.ventanas[clave] = {
          q: marca || null,
          h: hora,
          dia: dia + ' ' + hora,
          hasta: /^\d{4}-\d{2}-\d{2}$/.test(hasta) ? hasta : null
        };
      }
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true, ventanas: podado.ventanas } };
    }

    /* -------- el visto bueno de coordinación al recuento del lunes */
    if (ruta.endsWith('/recuento-aprobar') && metodo === 'POST') {
      const fecha = String((cuerpo && cuerpo.fecha) || '');
      if (!/^\d{4}-\d{2}-\d{2}$/.test(fecha)) {
        return { status: 400, body: { ok: false, error: 'fecha no válida' } };
      }
      if (!marca) return { status: 400, body: { ok: false, error: 'falta quién' } };
      const estado = await leer();
      const r = estado.recuentos && estado.recuentos[fecha];
      if (!r) return { status: 404, body: { ok: false, error: 'no hay recuento ese día' } };
      r.aprobado = true;
      r.qAprueba = marca;
      r.hAprueba = hora;
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true, recuentos: podado.recuentos } };
    }

    /* -------- borrar un recuento (para las pruebas y para deshacer un error) */
    if (ruta.endsWith('/recuento-borrar') && metodo === 'POST') {
      const fecha = String((cuerpo && cuerpo.fecha) || '');
      if (!/^\d{4}-\d{2}-\d{2}$/.test(fecha)) {
        return { status: 400, body: { ok: false, error: 'fecha no válida' } };
      }
      const estado = await leer();
      if (estado.recuentos && estado.recuentos[fecha]) {
        delete estado.recuentos[fecha];
        const podado = podar(estado, zona);
        await escribir(podado);
        return { status: 200, body: { ok: true, recuentos: podado.recuentos } };
      }
      return { status: 200, body: { ok: true, recuentos: estado.recuentos || {} } };
    }

    /* -------- borrar el pan de un día */
    if (ruta.endsWith('/tahona-borrar') && metodo === 'POST') {
      const fecha = String((cuerpo && cuerpo.fecha) || '');
      if (!/^\d{4}-\d{2}-\d{2}$/.test(fecha)) {
        return { status: 400, body: { ok: false, error: 'fecha no válida' } };
      }
      const estado = await leer();
      if (estado.tahona && estado.tahona[fecha]) {
        delete estado.tahona[fecha];
        const podado = podar(estado, zona);
        await escribir(podado);
        return { status: 200, body: { ok: true, tahona: podado.tahona } };
      }
      return { status: 200, body: { ok: true, tahona: estado.tahona || {} } };
    }

    /* -------- el pan de la tahona: entrada por la mañana, devolución por la noche */
    if (ruta.endsWith('/tahona') && metodo === 'POST') {
      if (!cuerpo) return { status: 400, body: { ok: false, error: 'faltan los datos' } };
      const fecha = String(cuerpo.fecha || '');
      if (!/^\d{4}-\d{2}-\d{2}$/.test(fecha)) {
        return { status: 400, body: { ok: false, error: 'fecha no válida' } };
      }
      if (!marca) return { status: 400, body: { ok: false, error: 'falta quién lo apunta' } };
      const cual = (cuerpo.cual === 'devolucion' || cuerpo.cual === 'pedido')
        ? cuerpo.cual : 'entrada';
      const PANES = ['txapata', 'txapatita', 'barra', 'cuarto', 'txoripan'];
      const v = cuerpo.valores || {};
      const num = (x) => {
        if (x === '' || x === null || x === undefined) return null;
        const n = Number(x);
        return Number.isFinite(n) && n >= 0 ? Math.round(n * 100) / 100 : null;
      };
      const limpio = {};
      for (const pan of PANES) limpio[pan] = num(v[pan]);
      const estado = await leer();
      if (!estado.tahona) estado.tahona = {};
      const dia = estado.tahona[fecha] || {};
      dia[cual] = limpio;
      dia.q = marca; dia.h = hora;
      estado.tahona[fecha] = dia;
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true, version: podado.version,
                                    tahona: podado.tahona } };
    }

    /* -------- borrar el pan de Zuaza de un día */
    if (ruta.endsWith('/zuaza-borrar') && metodo === 'POST') {
      const fecha = String((cuerpo && cuerpo.fecha) || '');
      if (!/^\d{4}-\d{2}-\d{2}$/.test(fecha)) {
        return { status: 400, body: { ok: false, error: 'fecha no válida' } };
      }
      const estado = await leer();
      if (estado.zuaza && estado.zuaza[fecha]) {
        delete estado.zuaza[fecha];
        const podado = podar(estado, zona);
        await escribir(podado);
        return { status: 200, body: { ok: true, zuaza: podado.zuaza } };
      }
      return { status: 200, body: { ok: true, zuaza: estado.zuaza || {} } };
    }

    /* -------- el pan de Zuaza: PRIMERO la devolución, después la entrada */
    if (ruta.endsWith('/zuaza') && metodo === 'POST') {
      if (!cuerpo) return { status: 400, body: { ok: false, error: 'faltan los datos' } };
      const fecha = String(cuerpo.fecha || '');
      if (!/^\d{4}-\d{2}-\d{2}$/.test(fecha)) {
        return { status: 400, body: { ok: false, error: 'fecha no válida' } };
      }
      if (!marca) return { status: 400, body: { ok: false, error: 'falta quién lo apunta' } };
      const cual = (cuerpo.cual === 'entrada' || cuerpo.cual === 'pedido')
        ? cuerpo.cual : 'devolucion';
      const PANES = ['casero', 'barra_casera', 'molde', 'integral',
                     'cereales', 'maiz', 'pasas_nueces', 'txoripan'];
      const v = cuerpo.valores || {};
      const num = (x) => {
        if (x === '' || x === null || x === undefined) return null;
        const n = Number(x);
        return Number.isFinite(n) && n >= 0 ? Math.round(n * 100) / 100 : null;
      };
      const limpio = {};
      for (const pan of PANES) limpio[pan] = num(v[pan]);
      const estado = await leer();
      if (!estado.zuaza) estado.zuaza = {};
      const dia = estado.zuaza[fecha] || {};
      dia[cual] = limpio;
      dia.q = marca; dia.h = hora;
      estado.zuaza[fecha] = dia;
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true, version: podado.version,
                                    zuaza: podado.zuaza } };
    }

    /* -------- cambiar el texto o la nota de una tarea del guion */
    if (ruta.endsWith('/plantilla') && metodo === 'POST') {
      const c = cuerpo || {};
      const clave = String(c.clave || '')
        .toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')
        .replace(/\s+/g, ' ').trim().slice(0, 120);
      if (!clave) return { status: 400, body: { ok: false, error: 'falta la tarea' } };
      const estado = await leer();
      if (!estado.plantilla) estado.plantilla = {};
      const t2 = String(c.t || '').trim().slice(0, 300);
      const n2 = c.n === undefined ? undefined : String(c.n || '').trim().slice(0, 300);
      if (!t2) {
        delete estado.plantilla[clave];
      } else {
        const antes = estado.plantilla[clave] || {};
        estado.plantilla[clave] = {
          t: t2,
          n: n2 === undefined ? (antes.n || null) : (n2 || null),
          q: marca, h: hora
        };
      }
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true, plantilla: podado.plantilla } };
    }

    /* -------- modificar una tarea extra ya creada */
    if (ruta.endsWith('/encargo-editar') && metodo === 'POST') {
      const c = cuerpo || {};
      if (!c.id) return { status: 400, body: { ok: false, error: 'falta el id' } };
      const estado = await leer();
      const e = estado.encargos.find(x => String(x.id) === String(c.id));
      if (!e) return { status: 404, body: { ok: false, error: 'no existe esa tarea' } };
      if (c.t !== undefined) {
        const txt = String(c.t || '').trim().slice(0, 300);
        if (txt) e.t = txt;
      }
      if (c.p !== undefined && ['tienda', 'coordinacion', 'gerencia'].includes(c.p)) e.p = c.p;
      if (c.turno !== undefined) e.turno = ['manana', 'tarde'].includes(c.turno) ? c.turno : null;
      if (c.tipo !== undefined) {
        e.tipo = ['extra', 'urgente', 'arreglar', 'llamada'].includes(c.tipo) ? c.tipo : 'extra';
      }
      if (c.f !== undefined && /^\d{4}-\d{2}-\d{2}$/.test(String(c.f))) e.f = String(c.f);
      if (c.motivo !== undefined) e.motivo = String(c.motivo || '').slice(0, 200) || null;
      e.qEditado = marca; e.hEditado = hora;
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true, encargos: podado.encargos } };
    }

    /* -------- la respuesta de una llamada (y cuándo se llamó) */
    if (ruta.endsWith('/encargo-respuesta') && metodo === 'POST') {
      const c = cuerpo || {};
      if (!c.id) return { status: 400, body: { ok: false, error: 'falta el id' } };
      const estado = await leer();
      const e = estado.encargos.find(x => String(x.id) === String(c.id));
      if (!e) return { status: 404, body: { ok: false, error: 'no existe esa tarea' } };
      if (c.llamado === true && !e.llamadoEn) { e.llamadoEn = hora; }
      if (c.respuesta !== undefined) {
        e.respuesta = String(c.respuesta || '').slice(0, 500) || null;
        e.qRespuesta = marca; e.hRespuesta = hora;
      }
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true, encargos: podado.encargos } };
    }

    /* -------- mover una tarea extra a otro día (o dejarla sin día) */
    if (ruta.endsWith('/encargo-mover') && metodo === 'POST') {
      if (!cuerpo || !cuerpo.id) {
        return { status: 400, body: { ok: false, error: 'falta el id' } };
      }
      const estado = await leer();
      const e = estado.encargos.find(x => String(x.id) === String(cuerpo.id));
      if (!e) return { status: 404, body: { ok: false, error: 'no existe esa tarea' } };
      const f = cuerpo.f;
      if (f && !/^\d{4}-\d{2}-\d{2}$/.test(String(f))) {
        return { status: 400, body: { ok: false, error: 'fecha no válida' } };
      }
      e.f = f ? String(f) : null;
      e.diario = false;
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true, version: podado.version,
                                    encargos: podado.encargos } };
    }

    /* -------- las notas del calendario: crear
       Una nota es: texto · fecha (el día en que se puso, y NO cambia) · tipo
       (general o personal) · quien (quien la escribió) · para (el puesto
       destinatario, solo si es personal) · hecha.
       El ARRASTRE no se guarda: se calcula al pintar con fecha < día y sin
       hacer. Así no hay copias y siempre se sabe de cuándo viene. */
    if (ruta.endsWith('/nota') && metodo === 'POST') {
      if (!cuerpo) return { status: 400, body: { ok: false, error: 'falta la nota' } };
      const texto = String(cuerpo.texto || '').trim().slice(0, 500);
      if (!texto) return { status: 400, body: { ok: false, error: 'la nota está vacía' } };
      const tipo = (cuerpo.tipo === 'personal' || cuerpo.ambito === 'personal')
        ? 'personal' : 'general';
      /* una personal SIN destinatario no se guarda: lo pidió la propiedad */
      const pedido = String(cuerpo.para || '');
      if (tipo === 'personal' && !PUESTOS_VALIDOS.includes(pedido) && !esPersona(pedido)) {
        return { status: 400, body: { ok: false,
          error: 'una nota personal necesita destinatario (puesto o persona)' } };
      }
      if (!marca) {
        return { status: 400, body: { ok: false, error: 'falta quién la escribe' } };
      }
      const fecha = String(cuerpo.fecha || dia);
      if (!/^\d{4}-\d{2}-\d{2}$/.test(fecha)) {
        return { status: 400, body: { ok: false, error: 'fecha no válida' } };
      }
      const estado = await leer();
      const nota = {
        id: idNota(),
        texto: texto,
        fecha: fecha,
        tipo: tipo,
        quien: marca,
        para: tipo === 'personal' ? pedido : null,
        hecha: false,
        hora: hora
      };
      estado.notas = normalizaNotas(estado.notas).concat([nota]);
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true, version: podado.version,
                                    nota: nota, notas: podado.notas } };
    }

    /* -------- contestar a una nota: se le añade la respuesta (D-409) */
    if (ruta.endsWith('/nota-contestar') && metodo === 'POST') {
      const c = cuerpo || {};
      const id = String(c.id || '').trim();
      const texto = String(c.texto || '').trim().slice(0, 500);
      if (!id || !texto) return { status: 400, body: { ok: false, error: 'faltan datos' } };
      if (!marca) return { status: 400, body: { ok: false, error: 'falta quién' } };
      const estado = await leer();
      const lista = normalizaNotas(estado.notas);
      const n = lista.find(x => x.id === id);
      if (!n) return { status: 404, body: { ok: false, error: 'no existe esa nota' } };
      if (!Array.isArray(n.respuestas)) n.respuestas = [];
      n.respuestas.push({ q: marca, texto: texto, h: hora, fecha: String(c.fecha || hoyISO(zona)) });
      estado.notas = lista;
      await escribir(podar(estado, zona));
      return { status: 200, body: { ok: true, notas: lista } };
    }

    /* -------- tickear una nota: NO se borra, cambia `hecha`.
       General: la tickea cualquiera que la vea.
       Personal: solo el puesto destinatario, y la Jefa. */
    if (ruta.endsWith('/nota-hecha') && metodo === 'POST') {
      const id = String((cuerpo && cuerpo.id) || '');
      if (!id) return { status: 400, body: { ok: false, error: 'falta el id' } };
      const estado = await leer();
      const lista = normalizaNotas(estado.notas);
      const n = lista.find(x => x.id === id);
      if (!n) return { status: 404, body: { ok: false, error: 'no existe esa nota' } };
      const puesto = puestoDeId(marca);
      if (n.tipo === 'personal' && puesto !== 'gerencia' &&
          n.para !== puesto && n.para !== marca) {
        return { status: 403, body: { ok: false, error: 'esa nota no es tuya' } };
      }
      /* se puede deshacer: si alguien tickea sin querer, se destickea */
      const querer = (cuerpo && typeof cuerpo.hecha === 'boolean')
        ? cuerpo.hecha === true : !n.hecha;
      n.hecha = querer;
      /* también el DÍA en que se tickeó: hace falta para el histórico (D-317) */
      if (querer) { n.qHecha = marca || null; n.hHecha = hora; n.fHecha = hoyISO(zona); }
      else { delete n.qHecha; delete n.hHecha; delete n.fHecha; }
      estado.notas = lista;
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true, version: podado.version,
                                    nota: n, notas: podado.notas } };
    }

    /* -------- borrar una nota: solo quien la escribió o la Jefa */
    if (ruta.endsWith('/nota-borrar') && metodo === 'POST') {
      const id = String((cuerpo && cuerpo.id) || '');
      if (!id) return { status: 400, body: { ok: false, error: 'falta el id' } };
      const estado = await leer();
      const lista = normalizaNotas(estado.notas);
      const n = lista.find(x => x.id === id);
      if (!n) return { status: 404, body: { ok: false, error: 'no existe esa nota' } };
      if (puestoDeId(marca) !== 'gerencia' && n.quien !== String(marca || '')) {
        return { status: 403, body: { ok: false,
          error: 'solo puede borrarla quien la escribió, o la Jefa' } };
      }
      estado.notas = lista.filter(x => x.id !== id);
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: { ok: true, borrada: 1, notas: podado.notas } };
    }

    /* -------- pasar una tarea a otro día (o dejarla sin día) */
    if (ruta.endsWith('/trasladar') && metodo === 'POST') {
      if (!cuerpo || !cuerpo.clave) {
        return { status: 400, body: { ok: false, error: 'falta la clave' } };
      }
      if (!/^\d{4}-\d{2}-\d{2}\|/.test(String(cuerpo.clave))) {
        return { status: 400, body: { ok: false, error: 'la clave tiene que llevar fecha' } };
      }
      const estado = await leer();
      const k = String(cuerpo.clave);
      const d = cuerpo.destino;
      /* la app manda la fecha suelta; antes solo se aceptaba un objeto,
         así que «pasar a otro día» no funcionaba y no daba la cara. */
      const esFecha = (x) => /^\d{4}-\d{2}-\d{2}$/.test(String(x || ''));
      if (!d) {
        delete estado.traslados[k];            /* se deja como estaba: sin día */
      } else if (esFecha(d)) {
        estado.traslados[k] = { f: String(d) };
      } else if (d.proxima) {
        estado.traslados[k] = { proxima: true, q: marca || String(d.q || '') };
      } else {
        if (!esFecha(d.f)) {
          return { status: 400, body: { ok: false, error: 'fecha de destino no válida' } };
        }
        const t = String(d.t || '').slice(0, 12);
        estado.traslados[k] = t ? { f: String(d.f), t: t } : { f: String(d.f) };
      }
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: {
        ok: true, version: podado.version, traslados: podado.traslados
      }};
    }

    /* -------- estados de tarea y avisos de la Jefa */
    if (ruta.endsWith('/tarea-estado') && metodo === 'POST') {
      if (!cuerpo) return { status: 400, body: { ok: false, error: 'faltan datos' } };
      const estado = await leer();
      const cambiosEstado = cuerpo.estados && typeof cuerpo.estados === 'object'
        ? cuerpo.estados : {};
      const cambiosAviso = cuerpo.avisos && typeof cuerpo.avisos === 'object'
        ? cuerpo.avisos : {};
      const estadosValidos = ['encurso', 'bloqueada', 'noaplica'];
      for (const k of Object.keys(cambiosEstado)) {
        if (!/^\d{4}-\d{2}-\d{2}\|/.test(k)) continue;
        const v = cambiosEstado[k];
        if (!v || v.estado === 'pendiente') { delete estado.estados[k]; continue; }
        if (!estadosValidos.includes(v.estado)) continue;
        estado.estados[k] = {
          estado: v.estado,
          motivo: String(v.motivo || '').slice(0, 200),
          q: marca,
          h: hora
        };
      }
      for (const k of Object.keys(cambiosAviso)) {
        if (!/^\d{4}-\d{2}-\d{2}\|/.test(k)) continue;
        const v = cambiosAviso[k];
        if (!v || v.activo === false || !v.hora) { delete estado.avisos[k]; continue; }
        if (!/^\d{2}:\d{2}$/.test(String(v.hora))) continue;
        estado.avisos[k] = {
          hora: String(v.hora),
          repetir: Math.max(1, Math.min(60, Number(v.repetir) || 5)),
          activo: true,
          q: marca,
          h: hora
        };
      }
      const podado = podar(estado, zona);
      await escribir(podado);
      return { status: 200, body: {
        ok: true, version: podado.version,
        estados: podado.estados, avisos: podado.avisos
      }};
    }

    /* -------- guardar marcas */
    if (ruta.endsWith('/marcas') && metodo === 'POST') {
      if (!cuerpo || !cuerpo.cambios) {
        return { status: 400, body: { ok: false, error: 'faltan los cambios' } };
      }
      const estado = await leer();
      const n = aplicar(estado, cuerpo.cambios, marca, hora);
      const podado = podar(estado, zona);
      if (n > 0) await escribir(podado);
      return { status: 200, body: {
        ok: true, aplicados: n, version: podado.version, hora: hora
      }};
    }

    /* -------- fichar: entrar o salir */
    if (ruta.endsWith('/fichar') && metodo === 'POST') {
      if (!cuerpo || !cuerpo.quien || !cuerpo.puesto) {
        return { status: 400, body: { ok: false, error: 'falta quién o el puesto' } };
      }
      const estado = await leer();
      const q = String(cuerpo.quien).slice(0, 20);
      const p = String(cuerpo.puesto).slice(0, 20);
      /* ¿tenía un fichaje abierto de hoy? */
      const abierto = estado.fichajes.find(f => f.q === q && f.dia === dia && !f.s);
      if (cuerpo.salir) {
        if (abierto) { abierto.s = hora; await escribir(podar(estado, zona)); }
        return { status: 200, body: { ok: true, salida: hora } };
      }
      if (abierto) {
        return { status: 200, body: { ok: true, yaEstaba: true, entrada: abierto.e } };
      }
      estado.fichajes.push({ q: q, p: p, e: hora, s: null, dia: dia });
      await escribir(podar(estado, zona));
      return { status: 200, body: { ok: true, entrada: hora, dia: dia } };
    }

    /* -------- entrar en gerencia: la clave se comprueba AQUÍ, no en el móvil */
    if (ruta.endsWith('/entrar') && metodo === 'POST') {
      const esperado = String(opciones.pinGerencia || '');
      if (!esperado) {
        return { status: 503, body: { ok: false,
          error: 'gerencia no está configurada' } };
      }
      const dado = String((cuerpo && cuerpo.pin) || '').trim();
      /* comparación de tiempo constante, para no filtrar por el tiempo */
      const a = Buffer.from(dado.padEnd(esperado.length, ' ').slice(0, esperado.length));
      const b = Buffer.from(esperado);
      const igual = a.length === b.length && require('node:crypto').timingSafeEqual(a, b);
      if (!igual) {
        return { status: 401, body: { ok: false, error: 'clave incorrecta' } };
      }
      return { status: 200, body: { ok: true, puesto: 'gerencia' } };
    }

    /* -------- olvidar un fichaje concreto (para las pruebas y los errores) */
    if (ruta.endsWith('/olvidar') && metodo === 'POST') {
      if (!cuerpo || !cuerpo.fichaje) {
        return { status: 400, body: { ok: false, error: 'falta el fichaje' } };
      }
      const f = cuerpo.fichaje;
      const estado = await leer();
      const antes = estado.fichajes.length;
      estado.fichajes = estado.fichajes.filter(x =>
        !(x.q === f.q && x.dia === f.dia && x.e === f.e));
      const n = antes - estado.fichajes.length;
      if (n) await escribir(podar(estado, zona));
      return { status: 200, body: { ok: true, borrados: n } };
    }

    /* -------- quién tengo delante */
    if (ruta.endsWith('/estado-fichajes') && metodo === 'GET') {
      const estado = podar(await leer(), zona);
      return { status: 200, body: { ok: true, dia: dia, fichajes: estado.fichajes } };
    }

    return { status: 404, body: { ok: false, error: 'no existe: ' + metodo + ' ' + ruta } };
  };
}

module.exports = { crearManejador, estadoVacio, podar, hoyISO, horaLocal,
                   MOTIVOS_RETIRADO, DESTINOS_RETIRADO,
                   RETIRADO_FOTO_MAX_BYTES, RETIRADO_ESTADO_MAX,
                   RETIRADO_PROVEEDOR_MAX };
