# -*- coding: utf-8 -*-
"""El calendario laboral en formato calendario (D-322):
   casillas de color, semanas numeradas, leyenda y los dos avisos.
   Sin horas (ni totales)."""
import sys
sys.stdout.reconfigure(encoding="utf-8")

ORIGEN = r"docs\nube\public\index.html"
DESTINO = r"docs\nube\public\_pruebas-laboral.html"

GUION = r"""
<script>
window.__errores = [];
addEventListener("error", e => window.__errores.push(String(e.message) + " @" + e.lineno));
addEventListener("unhandledrejection", e => window.__errores.push(
  "promesa: " + String((e.reason && e.reason.message) || e.reason)));
(async () => {
  const salida = {};
  const espera = ms => new Promise(r => setTimeout(r, ms));
  const cuantos = sel => document.querySelectorAll(sel).length;
  const textos = sel => [...document.querySelectorAll(sel)]
      .map(x => (x.textContent || "").replace(/\s+/g, " ").trim());
  const abrir = async (puesto, numero, id) => {
    quien = { puesto: puesto, numero: numero, id: id };
    document.getElementById("login").hidden = true;
    document.getElementById("app").hidden = false;
    await cargar();
    tab = "menu"; prestado = ""; pintaTabs(); pinta(); await espera(250);
    const b = [...document.querySelectorAll("#cuerpo button")]
      .find(x => /Calendario laboral/.test(x.textContent || ""));
    salida["boton_" + puesto] = !!b;
    if(b) b.click();
    await espera(350);
  };
  try{
    await espera(150);
    /* ---- tienda 1 ---- */
    await abrir("tienda", 1, "op1");
    salida.cabeceraTienda = (document.querySelector("#cuerpo .ger-cab") || {}).textContent || "";
    salida.casillas = cuantos("#cuerpo .lab-dia");
    salida.semanasTienda = textos("#cuerpo .lab-num");
    salida.conTramo = textos("#cuerpo .lab-dia span").filter(t => /–/.test(t)).length;
    salida.colores = {
      manana: cuantos("#cuerpo .lab-dia.tipo-manana"),
      tarde: cuantos("#cuerpo .lab-dia.tipo-tarde"),
      finde: cuantos("#cuerpo .lab-dia.tipo-finde"),
      libre: cuantos("#cuerpo .lab-dia.tipo-libre")
    };
    salida.leyenda = textos("#cuerpo .lab-chip");
    salida.nota1 = textos("#cuerpo .aviso-item").some(t => /causas mayores/.test(t));
    salida.nota2 = textos("#cuerpo .aviso-item").some(t => /junio, julio, agosto/.test(t) &&
      /primera quincena de septiembre/.test(t));
    salida.sinHoras = !/[0-9](,[0-9])? h\b/.test(document.getElementById("cuerpo").textContent || "");

    /* ---- coordinación 2 ---- */
    await abrir("coordinacion", 2, "co2");
    salida.casillasCoordinacion = cuantos("#cuerpo .lab-dia");
    salida.semanasCoordinacion = textos("#cuerpo .lab-num");
    salida.tramoCoordinacion = textos("#cuerpo .lab-dia span").find(t => /–/.test(t)) || "";
    salida.colorCoordinacion = cuantos("#cuerpo .lab-dia.tipo-manana") > 0;

    /* ---- la Jefa ---- */
    await abrir("gerencia", 1, "ge1");
    salida.casillasJefa = cuantos("#cuerpo .lab-dia");
    salida.semanasJefa = textos("#cuerpo .lab-num");

    /* ---- cambiar de mes ---- */
    const antes = (document.querySelector("#cuerpo .ger-cab") || {}).textContent || "";
    const bm = [...document.querySelectorAll("#cuerpo button")].find(x => /mes ▶/.test(x.textContent || ""));
    if(bm){ bm.click(); await espera(350); }
    const despues = (document.querySelector("#cuerpo .ger-cab") || {}).textContent || "";
    salida.cambiaDeMes = !!antes && antes !== despues;
    salida.mesSiguiente = despues;
  }catch(e){
    salida.excepcion = String(e.message) + " || " + String(e.stack || "").split("\n").slice(0,3).join(" / ");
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
t = t.replace("</body>", GUION, 1)
open(DESTINO, "w", encoding="utf-8").write(t)
print("  ok  " + DESTINO)
