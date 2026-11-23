# -*- coding: utf-8 -*-
"""Tres cosas, con clics de verdad:
   1 · el título «Hacer de…» en naranja intenso
   2 · el Recuento Asador es UNA tarea: al tocarla se abre la pantalla y al
       guardar queda hecha (no hay que tickear dos veces)
   3 · «Limpiar el congelado» dice desde cuándo no se hace

  node docs/nube/servidor-local.mjs 8099
  python .tools/tienda-tareas-navegador.py
  (y despues el Chrome sin ventana)
"""
import sys

sys.stdout.reconfigure(encoding="utf-8")

ORIGEN = r"docs\nube\public\index.html"
DESTINO = r"docs\nube\public\_pruebas-tienda.html"

GUION = r"""
<script>
window.__errores = [];
addEventListener("error", e => window.__errores.push(String(e.message) + " @" + e.lineno));
addEventListener("unhandledrejection", e => window.__errores.push(
  "promesa: " + String((e.reason && e.reason.message) || e.reason)));
(async () => {
  const salida = {};
  const espera = ms => new Promise(r => setTimeout(r, ms));
  const abrirBloques = async () => {
    for(let i = 0; i < 14; i++){
      const c = [...document.querySelectorAll("#cuerpo h2.plega")]
        .find(h => ((h.querySelector(".flecha") || {}).textContent || "") === "▸");
      if(!c) break;
      c.click(); await espera(120);
    }
  };
  const item = txt => [...document.querySelectorAll("#cuerpo .item")]
      .find(x => ((x.querySelector(".txt b") || {}).textContent || "") === txt);
  const lunes = f => {
    const d = new Date(f + "T12:00:00");
    const w = (d.getDay() + 6) % 7;
    d.setDate(d.getDate() - w);
    return d.toLocaleDateString("en-CA");
  };
  try{
    await espera(150);
    document.getElementById("puerta-clave").style.display = "none";
    document.getElementById("login").hidden = true;
    document.getElementById("app").hidden = false;
    quien = { puesto: "coordinacion", numero: 2, id: "co2" };
    await cargar();

    /* ---- 1 · el título de «Hacer de…» en naranja ---- */
    quien = { puesto: "coordinacion", numero: 2, id: "co2" };
    prestado = ""; tab = "menu"; pintaTabs(); pinta(); await espera(250);
    const t = document.querySelector("#cuerpo h2.bloque-otro");
    salida.tituloNaranja = t ? getComputedStyle(t).color : "";
    salida.tituloTexto = t ? t.textContent.trim().slice(0, 20) : "";

    /* ---- 2 · Recuento Asador: una sola tarea ---- */
    quien = { puesto: "tienda", numero: 1, id: "op1" };
    const lunesPasad = lunes(sumarDias(DIA, -7));
    tab = "manana"; fechaSel = lunesPasad; pintaTabs(); pinta(); await espera(250);
    await abrirBloques();
    const rec = item("Recuento Asador");
    salida.hayTareaRecuento = !!rec;
    salida.noHayOtraDeContar = !item("Contar");
    salida.estadoAntes = rec ? rec.querySelector(".txt").textContent : "";
    if(rec){
      rec.querySelector(".cab-item").click();          /* el toque abre la pantalla */
      await espera(600);
      const it2 = item("Recuento Asador");
      salida.abrePantalla = !!it2 && !!it2.querySelector("[data-rec]");
      salida.campos = it2 ? it2.querySelectorAll("[data-rec]").length : 0;
      /* el panel del recuento tiene que verse sin bajar a mano */
      const campo = it2 ? it2.querySelector("[data-rec]") : null;
      const rc = campo ? campo.getBoundingClientRect() : null;
      salida.recuentoSeVe = !!rc && rc.top < window.innerHeight && rc.bottom > 0;
      const vals = { pollos: "7", codillos: "3", patatas: "2", bravas: "1" };
      it2.querySelectorAll("[data-rec]").forEach(i => {
        i.value = vals[i.dataset.rec];
        i.dispatchEvent(new Event("input"));
      });
      it2.querySelector("#rec-guardar").click();
      await espera(1200);
      const it3 = item("Recuento Asador");
      salida.quedaHecha = !!it3 && it3.classList.contains("hecha");
      salida.apuntado = JSON.stringify((recuentos || {})[lunesPasad] || null);
      salida.guardadoBien = !!recuentos[lunesPasad] &&
        Number(recuentos[lunesPasad].pollos) === 7 &&
        Number(recuentos[lunesPasad].bravas) === 1;
    }

    /* ---- 3 · el congelado: desde cuándo no se hace ---- */
    const miercoles = sumarDias(lunes(sumarDias(DIA, -7)), 2);
    tab = "manana"; fechaSel = miercoles; pinta(); await espera(250);
    await abrirBloques();
    const cong = item("Limpiar el congelado");
    salida.hayCongelado = !!cong;
    salida.textoCongelado = cong ? cong.querySelector(".txt").textContent : "";
    salida.diceDesde = !!cong && /No se hace desde el \d\d\/\d\d|No se ha hecho nunca/
      .test(cong.textContent);
    salida.sinPartes = !!cong && cong.querySelectorAll(".parte").length === 0;

    /* ---- 4 · el formulario de una nota también se ve sin bajar a mano ---- */
    quien = { puesto: "coordinacion", numero: 2, id: "co2" };
    tab = "calendario"; fechaSel = DIA; pinta(); await espera(250);
    const bNotas = [...document.querySelectorAll("#cuerpo button")]
      .find(b => /Notas/.test(b.textContent || ""));
    if(bNotas){ bNotas.click(); await espera(300); }
    const bEscribir = [...document.querySelectorAll("#cuerpo button")]
      .find(b => /Escribir una nota/.test(b.textContent || ""));
    salida.hayBotonNota = !!bEscribir;
    if(bEscribir){
      window.scrollTo(0, document.body.scrollHeight);
      await espera(200);
      bEscribir.click(); await espera(600);
      const n = document.getElementById("nota-txt");
      const rn = n ? n.getBoundingClientRect() : null;
      salida.notaSeVe = !!rn && rn.top < window.innerHeight && rn.bottom > 0;
    }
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
