# -*- coding: utf-8 -*-
"""La cascada de una tarea CON PARTES (como «Frutas Tito · precios y etiquetas»):
   · al tachar la primera parte NO nace nada
   · al tachar la última, nacen los hijos de la cascada

  node docs/nube/servidor-local.mjs 8099
  python .tools/cascada-partes-navegador.py
  (y despues el Chrome sin ventana)
"""
import sys

sys.stdout.reconfigure(encoding="utf-8")

ORIGEN = r"docs\nube\public\index.html"
DESTINO = r"docs\nube\public\_pruebas-cascada-partes.html"

GUION = r"""
<script>
window.__errores = [];
addEventListener("error", e => window.__errores.push(String(e.message) + " @" + e.lineno));
addEventListener("unhandledrejection", e => window.__errores.push(
  "promesa: " + String((e.reason && e.reason.message) || e.reason)));
(async () => {
  const salida = {};
  const espera = ms => new Promise(r => setTimeout(r, ms));
  const TAREA = "Frutas Tito · precios y etiquetas";
  const HIJO = "PRUEBA CASCADA PARTES " + Date.now();
  const abrirBloques = async () => {
    for(let i = 0; i < 20; i++){
      const c = [...document.querySelectorAll("#cuerpo h2.plega")]
        .find(h => ((h.querySelector(".flecha") || {}).textContent || "") === "▸");
      if(!c) break;
      c.click(); await espera(120);
    }
  };
  const elItem = () => [...document.querySelectorAll("#cuerpo .item")]
    .find(x => ((x.querySelector(".txt b") || {}).textContent || "") === TAREA);
  let creado = null;
  try{
    await espera(150);
    quien = { puesto: "gerencia", numero: 1, id: "ge1" };
    document.getElementById("login").hidden = true;
    document.getElementById("app").hidden = false;
    await cargar();

    /* se monta la cascada de la tarea, como la montaría la Jefa */
    await fetch("/api/cascada", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quien: "ge1", tarea: TAREA,
        hijos: [{ que: HIJO, p: "coordinacion", turno: "manana", cuando: 0 }] })
    });
    await cargar();

    /* la tarea se tacha primero por partes */
    tab = "gerencia"; fechaSel = DIA; pinta(); await espera(300);
    await abrirBloques();
    let it = elItem();
    salida.hayTarea = !!it;
    salida.partes = it ? it.querySelectorAll(".parte").length : 0;
    if(it){
      it.querySelectorAll(".parte")[0].click();
      await espera(900);
    }
    salida.trasPrimeraParte = (encargos || []).some(e => e.t === HIJO);

    /* y ahora la última parte */
    await abrirBloques();
    it = elItem();
    if(it && it.querySelectorAll(".parte").length > 1){
      it.querySelectorAll(".parte")[1].click();
      await espera(1500);
    }
    salida.trasLaUltima = (encargos || []).some(e => e.t === HIJO);
    creado = (encargos || []).find(e => e.t === HIJO) || null;
    salida.hijo = creado ? { p: creado.p, f: creado.f, de: creado.deCascada } : null;
  }catch(e){
    salida.excepcion = String(e.message) + " || " +
      String(e.stack || "").split("\n").slice(0, 3).join(" / ");
  }
  /* limpieza: fuera la cascada de prueba y la tarea que nació */
  try{
    await fetch("/api/cascada", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quien: "ge1", tarea: TAREA, hijos: [] })
    });
    if(creado){
      await fetch("/api/encargo-borrar", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: creado.id })
      });
    }
    salida.limpiado = true;
  }catch(e){ salida.limpiado = false; }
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
