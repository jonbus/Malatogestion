# -*- coding: utf-8 -*-
"""Recorre todas las pantallas de los tres puestos y avisa si salta un error
   de JavaScript (como los de «c is not defined» o «elegirContacto is not defined»)."""
import sys
sys.stdout.reconfigure(encoding="utf-8")

ORIGEN = r"docs\nube\public\index.html"
DESTINO = r"docs\nube\public\_pruebas-humo.html"

GUION = r"""
<script>
window.__errores = [];
addEventListener("error", e => window.__errores.push(String(e.message) + " @" + e.lineno));
addEventListener("unhandledrejection", e => window.__errores.push(
  "promesa: " + String((e.reason && e.reason.message) || e.reason)));
(async () => {
  const salida = { vueltas: {}, errores: [] };
  const espera = ms => new Promise(r => setTimeout(r, ms));
  const pulsar = async (re) => {
    const b = [...document.querySelectorAll("#cuerpo button")]
      .find(x => re.test(x.textContent || ""));
    if(!b) return false;
    b.click();
    await espera(320);
    return true;
  };
  try{
    await espera(200);
    try{ localStorage.setItem("malato-entrado","1"); }catch(e){}
    const puerta = document.getElementById("puerta-clave");
    if(puerta) puerta.style.display = "none";
    const gente = [["tienda",1,"op1"],["tienda",2,"op2"],["coordinacion",1,"co1"],
                   ["coordinacion",2,"co2"],["gerencia",1,"ge1"]];
    for(const [puesto, numero, id] of gente){
      const clave = puesto + numero;
      quien = { puesto: puesto, numero: numero, id: id };
      document.getElementById("login").hidden = true;
      document.getElementById("app").hidden = false;
      await cargar();
      const antes = window.__errores.length;
      /* el menú: cada botón, y volver */
      tab = "menu"; prestado = ""; pintaTabs(); pinta(); await espera(250);
      const botones = [...document.querySelectorAll("#cuerpo .menu-btn")].map(b => b.textContent.trim());
      for(let i = 0; i < botones.length; i++){
        const bs = [...document.querySelectorAll("#cuerpo .menu-btn")];
        if(!bs[i]) continue;
        bs[i].click();
        await espera(320);
        prestado = ""; tab = "menu"; pintaTabs(); pinta(); await espera(200);
      }
      /* la agenda: cada bloque */
      abrirSeccion("calendario"); await espera(300);
      for(const nombre of ["Encargos", "Tareas", "Notas", "Cascadas", "Llamadas"]){
        await pulsar(new RegExp("^\\s*" + nombre + "\\s*$"));
        await espera(250);
      }
      /* dentro de encargos: modificar uno si lo hay */
      await pulsar(/^Encargos$/);
      await espera(250);
      await pulsar(/Modificar/);
      await espera(300);
      /* dentro de llamadas: elegir letra y contacto */
      await pulsar(/^Llamadas$/);
      await espera(250);
      const letra = document.getElementById("ll-letra");
      if(letra && letra.options.length > 1){
        letra.value = letra.options[1].value;
        letra.dispatchEvent(new Event("change", { bubbles: true }));
        await espera(400);
        const prov = document.getElementById("ll-prov");
        if(prov && prov.options.length > 1){
          prov.value = prov.options[1].value;
          prov.dispatchEvent(new Event("change", { bubbles: true }));
          await espera(250);
        }
      }
      salida.vueltas[clave] = {
        botones: botones.length,
        errores: window.__errores.length - antes
      };
    }
  }catch(e){
    salida.excepcion = String(e.message) + " || " + String(e.stack || "").split("\n").slice(0,3).join(" / ");
  }
  salida.errores = window.__errores;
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
