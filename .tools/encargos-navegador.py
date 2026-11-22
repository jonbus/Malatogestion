# -*- coding: utf-8 -*-
"""Un encargo con VARIOS productos, una nota por producto y la observación del
encargo; y que las dos cosas se vean en la tarjeta del día.

  node docs/nube/servidor-local.mjs 8099       (en otra ventana)
  python .tools/encargos-navegador.py
  (y despues el Chrome sin ventana, como en las otras)

Crea un encargo de prueba en el servidor LOCAL y lo borra al terminar.
No se lanza contra la Pi.
"""
import sys

sys.stdout.reconfigure(encoding="utf-8")

ORIGEN = r"docs\nube\public\index.html"
DESTINO = r"docs\nube\public\_pruebas-encargos.html"

GUION = r"""
<script>
window.__errores = [];
addEventListener("error", e => window.__errores.push(String(e.message) + " @" + e.lineno));
addEventListener("unhandledrejection", e => window.__errores.push(
  "promesa: " + String((e.reason && e.reason.message) || e.reason)));
(async () => {
  const salida = {};
  const espera = ms => new Promise(r => setTimeout(r, ms));
  const boton = re => [...document.querySelectorAll("#cuerpo button")]
      .find(b => re.test((b.textContent || "").trim()));
  const marca = "PRUEBA-NAVEGADOR-ENCARGOS-" + Date.now();
  let creado = null;
  try{
    await espera(150);
    quien = { puesto: "coordinacion", numero: 2, id: "co2" };
    document.getElementById("login").hidden = true;
    document.getElementById("app").hidden = false;
    await cargar();
    tab = "calendario"; fechaSel = DIA; pinta();

    /* abrir el bloque de encargos y pedir a Zuaza */
    boton(/Encargos/).click(); await espera(300);
    salida.bloqueAbierto = !!document.getElementById("enc-nueva");
    boton(/^Zuaza$/).click(); await espera(300);

    const lineas = () => document.querySelectorAll(".enc-linea");
    salida.lineasAlEmpezar = lineas().length;
    salida.hayNotaPorProducto = !!document.querySelector(".enc-nota-linea");

    /* producto 1: Casero x2, sin sal */
    let sel = lineas()[0].querySelector("select");
    sel.value = "Casero"; sel.dispatchEvent(new Event("change"));
    let can = lineas()[0].querySelector("input[type=number]");
    can.value = "2"; can.dispatchEvent(new Event("input"));
    let nota = lineas()[0].querySelector(".enc-nota-linea");
    nota.value = "sin sal"; nota.dispatchEvent(new Event("input"));

    /* producto 2: Molde x3, cortado */
    boton(/otro producto/).click(); await espera(300);
    salida.lineasConDos = lineas().length;
    sel = lineas()[1].querySelector("select");
    sel.value = "Molde"; sel.dispatchEvent(new Event("change"));
    can = lineas()[1].querySelector("input[type=number]");
    can.value = "3"; can.dispatchEvent(new Event("input"));
    nota = lineas()[1].querySelector(".enc-nota-linea");
    nota.value = "cortado"; nota.dispatchEvent(new Event("input"));

    /* para quién y la observación del encargo */
    const cli = document.getElementById("enc-cli");
    cli.value = marca; cli.dispatchEvent(new Event("input"));
    const obs = document.getElementById("enc-nota");
    salida.hayObservacion = !!obs;
    if(obs){ obs.value = "para las 9"; obs.dispatchEvent(new Event("input")); }

    const antes = (encargosFecha || []).length;
    boton(/Añadir el encargo/).click();
    await espera(900);

    salida.guardado = (encargosFecha || []).length === antes + 1;
    creado = (encargosFecha || []).find(e => e.cliente === marca);
    salida.unSoloEncargo = !!creado;
    salida.dosProductos = creado ? (creado.productos || []).length === 2 : false;
    salida.notaProducto1 = creado ? (((creado.productos || [])[0]) || {}).nota : "";
    salida.notaProducto2 = creado ? (((creado.productos || [])[1]) || {}).nota : "";
    salida.observacion = creado ? creado.nota : "";

    /* la tarjeta del día tiene que enseñar las dos cosas */
    tab = "dia"; pinta(); await espera(300);
    const h = document.getElementById("cuerpo").innerHTML;
    salida.tarjeta = /encargo-gordo/.test(h);
    salida.tarjetaObservacion = h.includes("para las 9");
    salida.tarjetaNotasProducto = h.includes("(sin sal)") && h.includes("(cortado)");
    salida.tarjetaProductos = h.includes("Casero") && h.includes("Molde");
  }catch(e){
    salida.excepcion = String(e.message) + " || " +
      String(e.stack || "").split("\n").slice(0, 3).join(" / ");
  }
  /* limpieza: el encargo de prueba se borra */
  try{
    if(creado){
      const r = await fetch("/api/encargo-fecha-borrar", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: creado.id, quien: "co2" })
      });
      const d = await r.json();
      salida.limpiado = r.ok && !(d.encargosFecha || []).some(e => e.cliente === marca);
    }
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
