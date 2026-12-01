# -*- coding: utf-8 -*-
"""Comprueba que, al abrir un formulario, la pantalla salta al campo que toca (D-335)."""
import sys
sys.stdout.reconfigure(encoding="utf-8")

ORIGEN = r"docs\nube\public\index.html"
DESTINO = r"docs\nube\public\_pruebas-saltos.html"

GUION = r"""
<script>
window.__errores = [];
addEventListener("error", e => window.__errores.push(String(e.message) + " @" + e.lineno));
addEventListener("unhandledrejection", e => window.__errores.push(
  "promesa: " + String((e.reason && e.reason.message) || e.reason)));
(async () => {
  const salida = {};
  const espera = ms => new Promise(r => setTimeout(r, ms));
  const pulsa = async (texto) => {
    const b = [...document.querySelectorAll("#cuerpo button")]
      .find(x => new RegExp(texto).test(x.textContent || ""));
    if(!b) return false;
    b.click();
    await espera(350);
    return true;
  };
  try{
    await espera(200);
    try{ localStorage.setItem("malato-entrado","1"); }catch(e){}
    const puerta = document.getElementById("puerta-clave");
    if(puerta) puerta.style.display = "none";
    quien = { puesto: "coordinacion", numero: 1, id: "co1" };
    document.getElementById("login").hidden = true;
    document.getElementById("app").hidden = false;
    await cargar();
    tab = "calendario"; prestado = ""; pintaTabs(); pinta(); await espera(300);

    /* tareas extra */
    salida.tareasClick = await pulsa("Tareas");
    salida.tareasCampo = (document.activeElement || {}).id || "";

    /* encargos: el genérico primero */
    salida.encargosClick = await pulsa("Encargos");
    salida.addEncargoClick = await pulsa("Añadir un encargo");
    salida.encargoCampo = (document.activeElement || {}).id || "";
    /* y luego el de un proveedor (Tahona) */
    salida.encargosOtra = await pulsa("Encargos");   /* cierra */
    salida.encargosTres = await pulsa("Encargos");   /* abre */
    salida.tahonaClick = await pulsa("Tahona");
    salida.tahonaCampo = (document.activeElement || {}).id || "";

    /* notas: hay que elegir General o Personal y luego Crear nota */
    salida.notasClick = await pulsa("Notas");
    salida.generalClick = await pulsa("General");
    salida.crearNotaClick = await pulsa("Crear nota");
    salida.notaCampo = (document.activeElement || {}).id || "";

    /* llamadas */
    salida.llamadasClick = await pulsa("Llamadas");
    salida.llamadaCampo = (document.activeElement || {}).id || "";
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
