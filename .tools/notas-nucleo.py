# -*- coding: utf-8 -*-
"""Las notas del calendario, en el servidor (docs/NOTAS.md).

Lo que hace falta:
  · estado.notas pasa a ser una LISTA
  · leer / podar / /api/estado la conservan
  · /api/nota, /api/nota-hecha y /api/nota-borrar

Se avisa de todo lo que no se encuentre y no se escribe nada.
"""
import sys

sys.stdout.reconfigure(encoding="utf-8")

RUTA = r"docs\nube\netlify\functions\nucleo.js"
t = open(RUTA, encoding="utf-8").read()
original = t
fallos = []


def cambia(viejo, nuevo, nombre):
    """Sustituye UNA vez; si no está (o está dos veces), lo apunta."""
    global t
    cuantas = t.count(viejo)
    if cuantas != 1:
        fallos.append("%s: aparece %d veces" % (nombre, cuantas))
        return False
    t = t.replace(viejo, nuevo, 1)
    print("  ok  " + nombre)
    return True


# ------------------------------------------------------- 1 · el estado vacío
cambia(
    "  return { version: 0, marcas: {}, fichajes: [], traslados: {}, notas: {},\n"
    "             encargos: [], recuentos: {}, tahona: {}, zuaza: {}, "
    "encargosFecha: [], cascadas: {}, nombres: [], proveedores: [], plantilla: {} };",
    "  return { version: 0, marcas: {}, fichajes: [], traslados: {}, notas: [],\n"
    "             encargos: [], recuentos: {}, tahona: {}, zuaza: {}, "
    "encargosFecha: [], cascadas: {}, nombres: [], proveedores: [], plantilla: {} };",
    "estadoVacio: notas es una lista",
)

# ------------------------------------------------------- 2 · las utilidades
ANCLA_UTIL = "/* Se queda con los últimos N días y con los fichajes de esos días. */"

UTILIDADES = r"""/* ------------------------------------------------------------- las notas
   Una nota del calendario:
     { id, texto, fecha, tipo: 'general'|'personal', quien, para, hecha }
   · fecha es el día en que se puso y NO cambia nunca.
   · El ARRASTRE es VISUAL: no se copia nada de un día a otro. La pantalla
     enseña las del día y las pendientes de días anteriores.
   · Al tickear no se borran: cambia `hecha`.
   · `quien` es la persona que la escribió (op1, co1, ge1), como en todo lo
     demás; `para` es el PUESTO destinatario (tienda · coordinacion ·
     gerencia), igual que el `p` de los encargos. */
const PUESTOS_VALIDOS = ['tienda', 'coordinacion', 'gerencia'];

function puestoDeId(id) {
  const s = String(id || '');
  if (/^ge/.test(s)) return 'gerencia';
  if (/^co/.test(s)) return 'coordinacion';
  if (/^op/.test(s)) return 'tienda';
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
    if (!PUESTOS_VALIDOS.includes(para)) para = tipo === 'personal'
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
      hHecha: n.hHecha ? String(n.hHecha).slice(0, 5) : undefined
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

"""

cambia(ANCLA_UTIL, UTILIDADES + ANCLA_UTIL, "las utilidades de las notas")

# ------------------------------------------------------- 3 · la poda
PODA_VIEJA = """  /* Las notas son para días FUTUROS, así que no se pueden podar por antigüedad
     del mismo modo: se guardan las de los últimos 60 días en adelante. */
  const limiteNotas = new Date();
  limiteNotas.setDate(limiteNotas.getDate() - 60);
  const desdeNotas = limiteNotas.toLocaleDateString('en-CA',
    { timeZone: zona || 'Europe/Madrid' });
  const notas = {};
  for (const f of Object.keys(estado.notas || {})) {
    if (f >= desdeNotas) notas[f] = estado.notas[f];
  }"""

PODA_NUEVA = """  /* Las notas son una LISTA. Las PENDIENTES no caducan nunca: se arrastran
     para siempre, que es lo que pidió la propiedad. Solo se tiran las hechas
     cuando ya tienen 60 días: a partir de ahí no le dicen nada a nadie. */
  const limiteNotas = new Date();
  limiteNotas.setDate(limiteNotas.getDate() - 60);
  const desdeNotas = limiteNotas.toLocaleDateString('en-CA',
    { timeZone: zona || 'Europe/Madrid' });
  const notas = normalizaNotas(estado.notas).filter(n => !n.hecha || n.fecha >= desdeNotas);"""

cambia(PODA_VIEJA, PODA_NUEVA, "podar: las notas son una lista")

# ------------------------------------------------------- 4 · leer
cambia(
    "      notas: guardado.notas && typeof guardado.notas === 'object' ? guardado.notas : {},",
    "      notas: normalizaNotas(guardado.notas),",
    "leer: las notas sobreviven",
)

# ------------------------------------------------------- 5 · los tres endpoints
INI = "    /* -------- añadir una nota al calendario */"
FIN = "    /* -------- pasar una tarea a otro día (o dejarla sin día) */"

i = t.find(INI)
j = t.find(FIN)
if i < 0 or j < 0 or j < i:
    fallos.append("no encuentro el trozo de los endpoints de notas")
else:
    trozo = t[i:j]
    if "nota-borrar" not in trozo:
        fallos.append("el trozo que iba a cambiar no lleva /nota-borrar")
    else:
        NUEVOS = r"""    /* -------- las notas del calendario: crear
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
      if (tipo === 'personal' && !PUESTOS_VALIDOS.includes(pedido)) {
        return { status: 400, body: { ok: false,
          error: 'una nota personal necesita el puesto destinatario' } };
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
      if (n.tipo === 'personal' && puesto !== 'gerencia' && n.para !== puesto) {
        return { status: 403, body: { ok: false, error: 'esa nota no es de tu puesto' } };
      }
      /* se puede deshacer: si alguien tickea sin querer, se destickea */
      const querer = (cuerpo && typeof cuerpo.hecha === 'boolean')
        ? cuerpo.hecha === true : !n.hecha;
      n.hecha = querer;
      if (querer) { n.qHecha = marca || null; n.hHecha = hora; }
      else { delete n.qHecha; delete n.hHecha; }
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

"""
        t = t[:i] + NUEVOS + t[j:]
        print("  ok  los tres endpoints: /nota, /nota-hecha y /nota-borrar")

# ------------------------------------------------------- 6 · la respuesta /api/estado
# (ya devolvía `notas`; ahora devuelve la lista, sin tocar nada)

if fallos:
    print("\n  NO SE HA ESCRITO NADA:")
    for f in fallos:
        print("    · " + f)
    sys.exit(1)

if t == original:
    print("\n  (ya estaba todo: no hay nada que cambiar)")
    sys.exit(0)

open(RUTA, "w", encoding="utf-8").write(t)
print("\n  escrito " + RUTA)
