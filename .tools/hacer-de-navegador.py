# -*- coding: utf-8 -*-
"""Prueba «hacer de otro puesto»: que el tick caiga en la lista del puesto que
se está haciendo, y con el nombre de quien lo hizo.

  node docs/nube/servidor-local.mjs 8099       (en otra ventana)
  python .tools/hacer-de-navegador.py
  (y despues el Chrome sin ventana, como en las otras)

Abre los bloques como lo haría cualquiera (tocando el título), tickea de
verdad y desmarca al final. Crea marcas en el servidor LOCAL y las quita.
No se lanza contra la Pi.
"""
import sys

sys.stdout.reconfigure(encoding="utf-8")

ORIGEN = r"docs\nube\public\index.html"
DESTINO = r"docs\nube\public\_pruebas-hacerde.html"

GUION = r"""
<script>
window.__errores = [];
addEventListener("error", e => window.__errores.push(String(e.message) + " @" + e.lineno));
addEventListener("unhandledrejection", e => window.__errores.push(
  "promesa: " + String((e.reason && e.reason.message) || e.reason)));
(async () => {
  const salida = { casos: {} };
  const espera = ms => new Promise(r => setTimeout(r, ms));
  const boton = re => [...document.querySelectorAll("#cuerpo button")]
      .find(b => re.test((b.getAttribute("onclick") || "") + " " + (b.textContent || "")));

  /* los bloques vienen plegados: se abren tocando el título, como se hace */
  async function abrirBloques(){
    for(let i = 0; i < 14; i++){
      const c = [...document.querySelectorAll("#cuerpo h2.plega")]
        .find(h => ((h.querySelector(".flecha") || {}).textContent || "") === "▸");
      if(!c) break;
      c.click();
      await espera(120);
    }
  }

  /* una tarea del día que se está mirando, sin sub-pasos y sin hacer */
  const tareaSuelta = () => [...document.querySelectorAll("#cuerpo .item")]
      .find(it => {
        const k = String(it.dataset.k || "");
        /* arr/pas son de OTROS días: tickearlas escribiría su fecha, no esta */
        if(!k || /^(arr|pas|enc)/.test(k)) return false;
        if(it.querySelector(".partes")) return false;   /* con sub-pasos, el clic abre */
        return !it.classList.contains("hecha");
      });

  /* una vuelta completa por un sentido */
  async function probar(quienObj, destino, destinoTab, prefijoEsperado, autorEsperado){
    const r = {};
    quien = quienObj; prestado = ""; tab = "menu"; pintaTabs(); pinta();
    await espera(150);
    const b = boton(new RegExp("abrirDeOtro\\('" + destino + "','" + destinoTab + "'\\)"));
    r.hayBoton = !!b;
    if(!b) return r;
    b.click(); await espera(250);
    r.banner = document.getElementById("cuerpo").innerHTML.includes("Lo que tickees queda en la lista de");
    r.banda = !!document.querySelector(".prestado-banda");
    r.marco = document.body.classList.contains("haciendo-de");
    r.cabecera = /TAREAS DE/.test(document.getElementById("sub").textContent || "");
    r.botonSalir = [...document.querySelectorAll("#tabs .tab")]
      .some(b => /Salir de/.test(b.textContent || ""));
    r.prestado = prestado; r.tab = tab;
    await abrirBloques();

    const it = tareaSuelta();
    if(!it){ r.error = "no hay tarea suelta"; return r; }
    const k = it.dataset.k;
    const antes = new Set(Object.keys(marcas || {}));
    it.querySelector(".cab-item").click();
    await espera(250);
    const nueva = Object.keys(marcas || {}).find(x => !antes.has(x)) || "";
    r.tarea = k;
    r.clave = nueva;
    r.prefijo = nueva.split("|")[1] || "";
    r.fecha = nueva.split("|")[0] || "";
    r.autor = ((marcas || {})[nueva] || {}).q || "";
    r.prefijoBien = r.prefijo === prefijoEsperado;
    r.autorBien = r.autor === autorEsperado;

    /* el puesto dueño de la lista lo tiene que ver hecho */
    quien = { puesto: destino, numero: 1,
              id: (destino === "tienda" ? "op" : "co") + 1 };
    prestado = ""; tab = destinoTab; pintaTabs(); pinta();
    await espera(200);
    r.sinMarcoAlVolver = !document.body.classList.contains("haciendo-de");
    r.botonVuelveANormal = [...document.querySelectorAll("#tabs .tab")]
      .some(b => /Menú/.test(b.textContent || ""));
    await abrirBloques();
    const it2 = [...document.querySelectorAll("#cuerpo .item")]
      .find(x => x.dataset.k === k);
    r.loVeElOtro = !!it2 && it2.classList.contains("hecha");
    /* y se desmarca desde ahí, para dejar el estado como estaba */
    if(it2){ it2.querySelector(".cab-item").click(); await espera(900); }
    r.desmarcada = !(marcas || {})[nueva];
    return r;
  }

  try{
    await espera(200);
    document.getElementById("login").hidden = true;
    document.getElementById("app").hidden = false;
    await cargar();
    fechaSel = DIA;
    salida.dia = fechaSel;

    /* 1 · la Jefa hace las tareas de coordinación */
    salida.casos.jefaCoordinacion = await probar(
      { puesto: "gerencia", numero: 1, id: "ge1" },
      "coordinacion", "dia", "co", "ge1");

    /* 2 · coordinación hace las tareas de tienda */
    salida.casos.coordinacionTienda = await probar(
      { puesto: "coordinacion", numero: 2, id: "co2" },
      "tienda", "manana", "op", "co2");

    /* 3 · tienda hace las tareas de coordinación */
    salida.casos.tiendaCoordinacion = await probar(
      { puesto: "tienda", numero: 1, id: "op1" },
      "coordinacion", "dia", "co", "op1");

    /* 4 · control: cada uno en lo suyo sigue yendo a lo suyo */
    for(const [nombre, q, t, pref] of [
      ["tiendaSola", { puesto: "tienda", numero: 1, id: "op1" }, "manana", "op"],
      ["coordinacionSola", { puesto: "coordinacion", numero: 2, id: "co2" }, "dia", "co"]
    ]){
      quien = q; prestado = ""; tab = t; pintaTabs(); pinta(); await espera(200);
      await abrirBloques();
      const it = tareaSuelta();
      if(!it){ salida.casos[nombre] = { error: "sin tarea" }; continue; }
      const antes = new Set(Object.keys(marcas || {}));
      it.querySelector(".cab-item").click(); await espera(250);
      const nueva = Object.keys(marcas || {}).find(x => !antes.has(x)) || "";
      const r = {
        prefijo: nueva.split("|")[1] || "",
        autor: ((marcas || {})[nueva] || {}).q || "",
        prefijoBien: (nueva.split("|")[1] || "") === pref
      };
      /* hay que volver a buscar la fila: al tickear se repinta */
      const it2 = [...document.querySelectorAll("#cuerpo .item")].find(x => x.dataset.k === it.dataset.k);
      if(it2) it2.querySelector(".cab-item").click();
      await espera(900);
      r.desmarcada = !(marcas || {})[nueva];
      salida.casos[nombre] = r;
    }

    /* limpieza: que no quede nada de la prueba en el servidor */
    const claves = Object.values(salida.casos).map(c => c.clave).filter(Boolean);
    const est = await fetch("/api/estado").then(r => r.json());
    salida.quedanEnServidor = claves.filter(c => est.marcas && est.marcas[c]);
    /* por si algo se quedó a medias: se quita y se comprueba */
    if(salida.quedanEnServidor.length){
      const cambios = {};
      salida.quedanEnServidor.forEach(c => { cambios[c] = false; });
      await fetch("/api/marcas", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ quien: "co1", cambios: cambios }) });
      const est2 = await fetch("/api/estado").then(r => r.json());
      salida.limpiadoAlFinal = !salida.quedanEnServidor.some(c => est2.marcas && est2.marcas[c]);
    } else { salida.limpiadoAlFinal = true; }
  }catch(e){
    salida.excepcion = String(e.message) + " || " +
      String(e.stack || "").split("\n").slice(0, 3).join(" / ");
  }
  salida.erroresJs = window.__errores;
  const pre = document.createElement("pre");
  pre.id = "resultado-prueba";
  pre.textContent = JSON.stringify(salida, null, 1);
  document.body.appendChild(pre);
})();
</script>
</body>"""

t = open(ORIGEN, encoding="utf-8").read()
if t.count("</body>") != 1:
    print("  no encuentro el cierre del body")
    sys.exit(1)
t = t.replace("</body>", GUION, 1)
open(DESTINO, "w", encoding="utf-8").write(t)
print("  ok  " + DESTINO)
