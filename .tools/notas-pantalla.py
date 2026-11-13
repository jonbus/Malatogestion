# -*- coding: utf-8 -*-
"""Las notas del calendario, en la pantalla (.tools/generar-nube.py).

  · el estado del cliente pasa a ser una lista
  · el arrastre se CALCULA al pintar (no se copia nada)
  · el bloque «Notas» dentro del calendario, con su formulario y su casilla
  · sube la versión a v-2026-10-27-101

Si algo no aparece, no se escribe nada y se dice qué ha fallado.
"""
import sys

sys.stdout.reconfigure(encoding="utf-8")

RUTA = r".tools\generar-nube.py"
t = open(RUTA, encoding="utf-8").read()
original = t
fallos = []


def cambia(viejo, nuevo, nombre):
    global t
    cuantas = t.count(viejo)
    if cuantas != 1:
        fallos.append("%s: aparece %d veces" % (nombre, cuantas))
        return False
    t = t.replace(viejo, nuevo, 1)
    print("  ok  " + nombre)
    return True


def corta(ini, fin, nuevo, nombre, testigo):
    """Sustituye el trozo que va de `ini` a `fin` (sin incluirlo)."""
    global t
    i = t.find(ini)
    j = t.find(fin)
    if i < 0 or j < 0 or j <= i:
        fallos.append("%s: no encuentro el trozo" % nombre)
        return False
    if testigo not in t[i:j]:
        fallos.append("%s: el trozo no es el que creía" % nombre)
        return False
    t = t[:i] + nuevo + t[j:]
    print("  ok  " + nombre)
    return True


# ------------------------------------------------ 1 · el estado del cliente
cambia(
    'let notas = {};            // el calendario: { "AAAA-MM-DD": [ {id,q,t,a,h} ] }',
    "let notas = [];            // las notas: lista de {id,texto,fecha,tipo,quien,para,hecha}\n"
    "let formNota = false;      // ¿está abierto el formulario de escribir una nota?",
    "el estado: notas es una lista",
)

cambia(
    'let textoNota = "", ambitoNota = "general";',
    'let textoNota = "", tipoNota = "general", paraNota = "";',
    "los borradores del formulario",
)

cambia(
    "      notas = d.notas || {};",
    "      notas = Array.isArray(d.notas) ? d.notas : [];",
    "cargar: se leen las notas",
)

# ------------------------------------------------ 2 · el arrastre y quién ve qué
VIEJO_NOTAS = """/* Lo que puede ver cada uno: lo general lo ve todo el mundo,
   lo personal solo su dueña (y gerencia, cuando exista). */
function notasDe(f){
  return (notas[f] || []).filter(n => n.a === "general" || n.q === quien.id);
}"""

NUEVO_NOTAS = r"""/* ----------------------------------------------------------- LAS NOTAS
   Una nota se queda SIEMPRE en el día en que se puso (`fecha`, que no
   cambia) y se ARRASTRA a los días siguientes mientras no esté hecha.
   El arrastre es VISUAL: no se copia nada, se calcula al pintar. Copiándola
   habría cuatro notas iguales a los cuatro días y tickar una no quitaría
   las otras tres.
   · general:  una sola casilla, la tickea cualquiera que la vea.
   · personal: `para` es el puesto destinatario; cada puesto ve la suya y
     la Jefa las ve todas, con el nombre de quien la escribió.
   El puesto es tienda · coordinacion · gerencia; `quien` es la persona. */
const NOMBRE_DE_PUESTO = { tienda: "Tienda", coordinacion: "Coordinación", gerencia: "Jefa" };

/* ¿esta nota la puede ver quien está delante? */
function notaVisible(n){
  if(!n) return false;
  if(n.tipo !== "personal") return true;
  if(!quien) return false;
  if(quien.puesto === "gerencia") return true;
  return String(n.para || "") === quien.puesto;
}

/* ¿la puede tickear? General: cualquiera. Personal: su puesto y la Jefa. */
function notaTickeable(n){
  if(!n) return false;
  if(n.tipo !== "personal") return true;
  return !!quien && (quien.puesto === "gerencia" || String(n.para || "") === quien.puesto);
}

/* Solo la borra quien la escribió o la Jefa. */
function notaBorable(n){
  return !!quien && !!n &&
    (quien.puesto === "gerencia" || String(n.quien || "") === quien.id);
}

/* «de ayer», «del martes», «del 3 de octubre»: de cuándo viene. */
function etiquetaOrigen(f, D){
  const dias = Math.round(
    (new Date(D + "T12:00:00") - new Date(f + "T12:00:00")) / 86400000);
  if(dias <= 1) return "de ayer";
  if(dias < 7){
    const w = semanaDe(f);
    const nombre = (DIAS.find(x => x[0] === w) || [w, w])[1];
    return "del " + nombre.toLowerCase();
  }
  return "del " + bonito(f);
}

/* Lo que se pinta en el día D:
     1 · las notas con fecha === D
     2 · las notas con fecha < D y sin hacer (las arrastradas), con su origen
   Generales primero y las hechas al final. */
function notasDelDia(D){
  const salida = [];
  (notas || []).forEach(n => {
    if(!notaVisible(n)) return;
    const f = String(n.fecha || "");
    if(f === D){
      salida.push({ n: n, origen: "", arrastrada: false });
    } else if(f < D && !n.hecha){
      salida.push({ n: n, origen: etiquetaOrigen(f, D), arrastrada: true });
    }
  });
  const clave = x => [
    x.n.hecha ? 1 : 0,                 /* las hechas, abajo del todo */
    x.n.tipo === "personal" ? 1 : 0,    /* las generales, primero */
    x.arrastrada ? 1 : 0,               /* primero las del propio día */
    String(x.n.fecha || ""),
    String(x.n.id || "")
  ];
  salida.sort((a, b) => {
    const ka = clave(a), kb = clave(b);
    for(let i = 0; i < ka.length; i++){
      if(ka[i] < kb[i]) return -1;
      if(ka[i] > kb[i]) return 1;
    }
    return 0;
  });
  return salida;
}

/* cuántas quedan sin hacer en un día: el numero del botón «Notas» */
function notasPendientesDe(D){
  return notasDelDia(D).filter(x => !x.n.hecha).length;
}"""

cambia(VIEJO_NOTAS, NUEVO_NOTAS, "el arrastre visual y los permisos")

# ------------------------------------------------ 3 · el punto del calendario
cambia(
    "    const hayNota = notasDe(f).length;",
    "    const hayNota = notasDelDia(f).length;",
    "el punto del día en el calendario",
)

# ------------------------------------------------ 4 · fuera la lista vieja
corta(
    "  const lista = notasDe(fechaSel);",
    "  /* Las tareas extra NO se listan aquí:",
    "",
    "la lista de notas antigua, fuera",
    "Personal · solo lo ves tú",
)

# ------------------------------------------------ 5 · los botones del calendario
VIEJO_MENU = """  html += `<div class="menu-grupo cal-menu">` +
    [["encargos", "Encargos", "📦"], ["llamadas", "Llamadas", "📞"],
     ["tareas", "Tareas", "✏️"], ["cascadas", "Cascadas", "🔗"]]
      .map(([k, n, d]) => `<button class="menu-btn${calBloque === k ? " activo" : ""}" ` +
        `type="button" onclick="abrirCal('${k}')">` +
        `<span class="menu-dibujo">${d}</span><b>${n}</b></button>`).join("") +
    `</div>`;"""

NUEVO_MENU = """  const cuantasNotas = notasPendientesDe(fechaSel);
  html += `<div class="menu-grupo cal-menu">` +
    [["notas", "Notas", "🗒️"], ["encargos", "Encargos", "📦"],
     ["llamadas", "Llamadas", "📞"],
     ["tareas", "Tareas", "✏️"], ["cascadas", "Cascadas", "🔗"]]
      .map(([k, n, d]) => `<button class="menu-btn${calBloque === k ? " activo" : ""}" ` +
        `type="button" onclick="abrirCal('${k}')">` +
        `<span class="menu-dibujo">${d}</span><b>${n}</b>` +
        ((k === "notas" && cuantasNotas)
          ? `<span class="menu-num">${cuantasNotas}</span>` : "") +
        `</button>`).join("") +
    `</div>`;"""

cambia(VIEJO_MENU, NUEVO_MENU, "el botón «Notas» en el calendario")

cambia(
    '  if(calBloque === "llamadas") html += bloqueLlamada();',
    '  if(calBloque === "notas") html += bloqueNotas();\n'
    '  if(calBloque === "llamadas") html += bloqueLlamada();',
    "el bloque «Notas» dentro del calendario",
)

# ------------------------------------------------ 6 · fuera el campo viejo
VIEJO_CAMPO = """  html += `<div class="nueva-nota">
      <input type="text" id="nota-txt" maxlength="500"
             placeholder="Añadir una nota para este día…" value="${textoNota}">
      <select id="nota-amb">
        <option value="general"${ambitoNota === "general" ? " selected" : ""}>General</option>
        <option value="personal"${ambitoNota === "personal" ? " selected" : ""}>Personal</option>
      </select>
      <button id="nota-add" class="btn-add" type="button">Añadir</button>
    </div>`;

"""

cambia(VIEJO_CAMPO, "", "fuera el campo de nota viejo (ahora vive en el bloque)")

# ------------------------------------------------ 7 · fuera sus enganches
VIEJO_ENGANCHES = """  const inp = document.getElementById("nota-txt");
  inp.addEventListener("input", ()=>{ textoNota = inp.value; });
  inp.addEventListener("keydown", e=>{ if(e.key === "Enter"){ e.preventDefault(); anadirNota(); } });
  document.getElementById("nota-amb").addEventListener("change", e=>{ ambitoNota = e.target.value; });
  document.getElementById("nota-add").addEventListener("click", anadirNota);
"""

NUEVO_ENGANCHES = """  /* el Enter guarda la nota; el resto de los campos van por atributo */
  const inpNota = document.getElementById("nota-txt");
  if(inpNota){
    inpNota.addEventListener("keydown", e=>{
      if(e.key === "Enter"){ e.preventDefault(); guardarNota(); }
    });
  }
"""

cambia(VIEJO_ENGANCHES, NUEVO_ENGANCHES, "los enganches del formulario")

VIEJO_BORRAR = """  document.querySelectorAll("[data-borrar]").forEach(b=>{
    b.addEventListener("click", async e=>{ e.stopPropagation(); await borrarNota(b.dataset.borrar); });
  });
"""

cambia(VIEJO_BORRAR, "", "fuera los enganches de borrar (van por onclick)")

# ------------------------------------------------ 8 · escribir, tickear, borrar
VIEJO_ANADIR = """async function anadirNota(){
  const t = (textoNota || "").trim();
  if(!t) return;
  ponerSync("trabajando", "Guardando la nota…");
  try{
    const r = await fetch("/api/nota", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quien: quien.id, fecha: fechaSel, texto: t, ambito: ambitoNota })
    });
    if(!r.ok) throw new Error("HTTP " + r.status);
    const d = await r.json();
    notas = d.notas || {};
    textoNota = "";
    ponerSync("ok", "Nota guardada");
    pinta();
  }catch(e){
    ponerSync("error", "No se pudo guardar la nota");
  }
}"""

NUEVO_ANADIR = r"""/* ------------------------------------------- EL BLOQUE «NOTAS»
   Las notas del día elegido: las suyas y las que se arrastran de días
   anteriores (notasDelDia hace ese cálculo). */
function notaDelDiaTexto(f){
  const w = semanaDe(f);
  const d = DIAS.find(x => x[0] === w);
  return (d ? d[1] : "") + " " + bonito(f);
}

function bloqueNotas(){
  const lista = notasDelDia(fechaSel);
  const pend = lista.filter(x => !x.n.hecha).length;
  const hechas = lista.length - pend;
  let html = `<h2 class="bloque">Notas · ${notaDelDiaTexto(fechaSel)}` +
    `<small>${pend ? pend + " sin hacer" : "nada pendiente"}` +
    `${hechas ? " · " + hechas + (hechas === 1 ? " hecha" : " hechas") : ""}` +
    `</small></h2>`;

  html += `<div class="notas-barra">` +
    `<button class="btn-add-2" type="button" onclick="escribirNota()">` +
    (formNota ? "Cancelar" : "+ Escribir una nota") + `</button>` +
    `<span class="pista">Se queda en su día: mientras no se haga, sigue saliendo` +
    `</span></div>`;

  if(formNota) html += formNotaHtml();

  if(!lista.length){
    return html + `<div class="lista"><div class="aviso-item">` +
      `Este día no tiene notas.</div></div>`;
  }
  html += `<div class="notas-lista">`;
  lista.forEach(x => { html += filaNota(x); });
  html += `</div>`;
  return html;
}

/* El formulario corto: el texto, general o personal, y el puesto.
   El desplegable de puestos SOLO sale si se elige «Personal». */
function formNotaHtml(){
  const esJefa = !!(quien && quien.puesto === "gerencia");
  const para = paraNota || (esJefa ? "" : (quien ? quien.puesto : ""));
  const opc = (v, txt) =>
    `<option value="${v}"${para === v ? " selected" : ""}>${txt}</option>`;
  return `<div class="nota-form">` +
    `<input type="text" id="nota-txt" maxlength="500" autocomplete="off" ` +
      `placeholder="Escribe la nota…" value="${escapaTexto(textoNota)}" ` +
      `oninput="textoNota=this.value">` +
    `<div class="fila">` +
      `<label class="nota-op"><input type="radio" name="nota-tipo" value="general"` +
        `${tipoNota === "general" ? " checked" : ""}` +
        ` onchange="ponerTipoNota('general')"> General — para todos</label>` +
      `<label class="nota-op"><input type="radio" name="nota-tipo" value="personal"` +
        `${tipoNota === "personal" ? " checked" : ""}` +
        ` onchange="ponerTipoNota('personal')"> Personal — para:</label>` +
      (tipoNota === "personal"
        ? `<select id="nota-para" onchange="ponerParaNota(this.value)">` +
          `<option value=""${para === "" ? " selected" : ""}>` +
          `— elige el puesto —</option>` +
          opc("tienda", "Tienda") + opc("coordinacion", "Coordinación") +
          opc("gerencia", "Jefa") + `</select>`
        : "") +
    `</div>` +
    `<div class="fila">` +
      `<button class="btn-add" type="button" onclick="guardarNota()">Guardar</button>` +
      (tipoNota === "personal" && para === ""
        ? `<span class="pista aviso-falta">Elige el puesto: sin destinatario no se` +
          ` guarda</span>`
        : `<span class="pista">${tipoNota === "personal"
            ? "Solo lo verá ese puesto" : "Lo verá todo el mundo"}</span>`) +
    `</div></div>`;
}

/* Una fila: la casilla grande a la izquierda, el texto, y el origen a la
   derecha en pequeño. Las hechas van tachadas. */
function filaNota(x){
  const n = x.n, hecha = n.hecha === true;
  let meta = (n.tipo === "personal")
    ? "personal · " + (NOMBRE_DE_PUESTO[n.para] || "sin puesto")
    : "general";
  /* la Jefa ve de quién es cada una */
  if(quien && quien.puesto === "gerencia"){
    meta += " · la escribió " + (nombreDe(n.quien) || "alguien");
  }
  return `<div class="nota-fila${hecha ? " hecha" : ""}">` +
    `<button class="nota-caja" type="button" data-nota="${n.id}" ` +
      `title="${hecha ? "Destickear" : "Tickear"}" aria-pressed="${hecha}" ` +
      `onclick="tickNota('${n.id}')">✓</button>` +
    `<span class="nota-cuerpo">` +
      `<span class="nota-texto">${escapaTexto(n.texto)}</span>` +
      `<span class="nota-meta">${escapaTexto(meta)}</span></span>` +
    (x.origen ? `<span class="nota-origen">${escapaTexto(x.origen)}</span>` : "") +
    (notaBorable(n)
      ? `<button class="nota-x" type="button" title="Borrar" ` +
        `onclick="borrarNota('${n.id}')">✕</button>`
      : "") +
    `</div>`;
}

function escribirNota(){
  formNota = !formNota;
  if(!formNota) textoNota = "";
  pinta();
  if(formNota){
    const i = document.getElementById("nota-txt");
    if(i) i.focus();
  }
}

function ponerTipoNota(t){
  tipoNota = (t === "personal") ? "personal" : "general";
  /* los demás puestos empiezan por el suyo; la Jefa tiene que elegir */
  if(tipoNota === "personal" && !paraNota && quien && quien.puesto !== "gerencia"){
    paraNota = quien.puesto;
  }
  pinta();
  const i = document.getElementById("nota-txt");
  if(i){ i.focus(); i.selectionStart = i.selectionEnd = i.value.length; }
}

function ponerParaNota(v){
  paraNota = String(v || "");
}

async function guardarNota(){
  const inp = document.getElementById("nota-txt");
  const texto = String((inp ? inp.value : textoNota) || "").trim();
  if(!texto){ ponerSync("error", "La nota está vacía"); return; }
  const tipo = tipoNota === "personal" ? "personal" : "general";
  let para = null;
  if(tipo === "personal"){
    const sel = document.getElementById("nota-para");
    para = String((sel ? sel.value : paraNota) || "");
    /* sin destinatario NO se guarda: lo pidió la propiedad */
    if(!para){
      ponerSync("error", "Elige el puesto de la nota personal");
      const s2 = document.getElementById("nota-para");
      if(s2) s2.focus();
      return;
    }
  }
  ponerSync("trabajando", "Guardando la nota…");
  try{
    const r = await fetch("/api/nota", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quien: quien.id, fecha: fechaSel, texto: texto,
                             tipo: tipo, para: para })
    });
    const d = await r.json();
    if(!r.ok || !d.ok) throw new Error((d && d.error) || ("HTTP " + r.status));
    notas = Array.isArray(d.notas) ? d.notas : notas;
    textoNota = ""; paraNota = ""; tipoNota = "general"; formNota = false;
    ponerSync("ok", "Nota guardada");
  }catch(e){
    ponerSync("error", "No se pudo guardar la nota");
  }
  pinta();
}

/* La casilla: NO borra la nota, la tickea (o la destickea). */
async function tickNota(id){
  ponerSync("trabajando", "Guardando…");
  try{
    const r = await fetch("/api/nota-hecha", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quien: quien.id, id: id })
    });
    const d = await r.json();
    if(!r.ok || !d.ok) throw new Error((d && d.error) || ("HTTP " + r.status));
    notas = Array.isArray(d.notas) ? d.notas : notas;
    ponerSync("ok", "Nota actualizada");
  }catch(e){
    ponerSync("error", "No se pudo tickear la nota");
  }
  pinta();
}"""

cambia(VIEJO_ANADIR, NUEVO_ANADIR, "el bloque, el formulario y la casilla")

VIEJO_BORRARN = """async function borrarNota(id){
  ponerSync("trabajando", "Borrando la nota…");
  try{
    const r = await fetch("/api/nota-borrar", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: id })
    });
    if(!r.ok) throw new Error("HTTP " + r.status);
    const d = await r.json();
    notas = d.notas || {};
    ponerSync("ok", "Nota borrada");
    pinta();
  }catch(e){
    ponerSync("error", "No se pudo borrar la nota");
  }
}"""

NUEVO_BORRARN = """async function borrarNota(id){
  ponerSync("trabajando", "Borrando la nota…");
  try{
    const r = await fetch("/api/nota-borrar", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quien: quien.id, id: id })
    });
    const d = await r.json();
    if(!r.ok || !d.ok) throw new Error((d && d.error) || ("HTTP " + r.status));
    notas = Array.isArray(d.notas) ? d.notas : notas;
    ponerSync("ok", "Nota borrada");
  }catch(e){
    ponerSync("error", "No se pudo borrar la nota");
  }
  pinta();
}"""

cambia(VIEJO_BORRARN, NUEVO_BORRARN, "borrar la nota, con quién")

# ------------------------------------------------ 9 · abrir el bloque limpio
cambia(
    '  /* al abrir «Tareas» se abre el formulario entero, no un botón que hay que pulsar */\n'
    '  if(calBloque === "tareas") formTarea = true;',
    '  /* al abrir «Tareas» se abre el formulario entero, no un botón que hay que pulsar */\n'
    '  if(calBloque === "tareas") formTarea = true;\n'
    '  /* al abrir «Notas» primero se lee lo que hay; el formulario, si se pide */\n'
    '  if(calBloque === "notas"){ formNota = false; textoNota = ""; }',
    "abrirCal: «Notas» empieza cerrado",
)

# ------------------------------------------------ 10 · el estilo
VIEJO_CSS = """  .nota-x:hover{color:var(--rojo)}"""

NUEVO_CSS = """  .nota-x:hover{color:var(--rojo)}
  /* ---- las notas del calendario ---- */
  .notas-barra{display:flex; align-items:center; gap:10px; flex-wrap:wrap;
               margin:8px 0 10px}
  .notas-lista{display:flex; flex-direction:column; gap:6px}
  .nota-fila{display:flex; align-items:flex-start; gap:10px; background:#fff;
             border:1px solid var(--borde); border-radius:12px; padding:10px 12px}
  .nota-fila.hecha{background:#F7FAF8}
  .nota-caja{flex:0 0 auto; width:38px; height:38px; border-radius:10px;
             border:2px solid var(--borde); background:#fff; color:transparent;
             font-size:18px; font-weight:800; line-height:1; cursor:pointer;
             display:flex; align-items:center; justify-content:center; padding:0}
  .nota-fila.hecha .nota-caja{background:var(--verde); border-color:var(--verde);
                              color:#fff}
  .nota-cuerpo{flex:1 1 auto; min-width:0}
  .nota-texto{display:block; font-size:14.5px; line-height:1.35; overflow-wrap:anywhere}
  .nota-fila.hecha .nota-texto{text-decoration:line-through; color:var(--gris)}
  .nota-meta{display:block; font-size:11px; color:var(--gris); margin-top:2px}
  .nota-origen{flex:0 0 auto; font-size:10.5px; color:var(--gris); font-weight:600;
               white-space:nowrap; margin-top:4px}
  .nota-form{background:#fff; border:1px solid var(--borde); border-radius:12px;
             padding:12px; display:flex; flex-direction:column; gap:9px;
             margin-bottom:10px}
  .nota-form input[type=text]{border:1px solid var(--borde); border-radius:9px;
             padding:11px 12px; font-family:inherit; font-size:14.5px}
  .nota-form .fila{display:flex; align-items:center; gap:14px; flex-wrap:wrap}
  .nota-form select{border:1px solid var(--borde); border-radius:9px; padding:10px;
             font-family:inherit; font-size:13.5px; background:#fff}
  .nota-op{display:flex; align-items:center; gap:7px; font-size:13.5px; cursor:pointer}
  .nota-op input{width:20px; height:20px}
  .aviso-falta{color:var(--rojo); font-weight:700}"""

cambia(VIEJO_CSS, NUEVO_CSS, "el estilo del bloque")

# ------------------------------------------------ 11 · la versión
cambia(
    'const VERSION = "v-2026-10-27-100";',
    'const VERSION = "v-2026-10-27-101";',
    "la versión, a la 101",
)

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
