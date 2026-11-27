# -*- coding: utf-8 -*-
"""La sesión de la Jefa en un dispositivo (D-314):
   · si se queda su sesión y la semana ha caducado, «Salir»/recargar NO puede
     reventar: sale la pantalla de entrar y se limpia
   · si la semana sigue abierta, entra sola y «Salir» funciona

  node docs/nube/servidor-local.mjs 8099
  python .tools/login-jefa-navegador.py
  (y despues el Chrome sin ventana, con ?caso=sin-semana o ?caso=con-semana)
"""
import sys

sys.stdout.reconfigure(encoding="utf-8")

ORIGEN = r"docs\nube\public\index.html"
DESTINO = r"docs\nube\public\_pruebas-login-jefa.html"

GUION = r"""
<script>
window.__errores = [];
addEventListener("error", e => window.__errores.push(String(e.message) + " @" + e.lineno));
addEventListener("unhandledrejection", e => window.__errores.push(
  "promesa: " + String((e.reason && e.reason.message) || e.reason)));
const CASO = (location.search.match(/caso=([a-z-]+)/) || [])[1] || "sin-semana";
(async () => {
  const espera = ms => new Promise(r => setTimeout(r, ms));
  const salida = { caso: CASO };
  const fallo = () => {
    const f = document.getElementById("fallo");
    if(!f || f.style.display === "none") return "";
    const sp = f.querySelector("span");
    return (sp ? sp.textContent : "").trim();
  };
  try{
    /* primera pasada: se deja el dispositivo como lo dejaría la Jefa */
    if(!sessionStorage.getItem("preparado")){
      localStorage.setItem("tienda-quien", JSON.stringify({ puesto: "gerencia", numero: 1, id: "ge1" }));
      if(CASO === "con-semana"){
        localStorage.setItem("gerencia-hasta", String(Date.now() + 6 * 24 * 3600 * 1000));
      } else {
        localStorage.removeItem("gerencia-hasta");
      }
      sessionStorage.setItem("preparado", "1");
      location.reload();
      return;
    }

    await espera(1000);
    salida.pantallaEntrar = !document.getElementById("login").hidden;
    salida.appOculta = document.getElementById("app").hidden;
    salida.entraLaJefa = !document.getElementById("app").hidden &&
      (document.getElementById("q-nombre") || {}).textContent === "Jefa";
    salida.sesionGuardada = !!localStorage.getItem("tienda-quien");
    salida.falloAlCargar = fallo();
    if(salida.entraLaJefa){
      const b = document.getElementById("btn-salir");
      if(b){ b.click(); await espera(900); }
      salida.pantallaEntrarAlSalir = !document.getElementById("login").hidden;
      salida.falloAlSalir = fallo();
      salida.semanaLimpiada = !localStorage.getItem("gerencia-hasta");
    }
  }catch(e){
    salida.excepcion = String(e.message);
  }
  sessionStorage.clear();
  localStorage.removeItem("tienda-quien");
  localStorage.removeItem("gerencia-hasta");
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
