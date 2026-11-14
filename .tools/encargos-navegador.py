# -*- coding: utf-8 -*-
"""Prepara una copia de la aplicacion con un guion dentro, para probar el alta
de un encargo con VARIOS productos con clics de verdad (Chrome sin ventana).

No se toca index.html: la copia se llama _pruebas-encargos.html y se borra
despues. Se sirve desde el mismo sitio para que /api/... sea del mismo origen.
El encargo que crea lo borra el propio guion al terminar.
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
    /* entrar como coordinacion, sin fichar y sin tocar el servidor */
    quien = { puesto: "coordinacion", numero: 2, id: "co2" };
    document.getElementById("login").hidden = true;
    document.getElementById("app").hidden = false;
    await cargar();
    tab = "calendario"; fechaSel = DIA; pinta();

    /* 1 · abrir el bloque Encargos */
    const pestana = boton(/Encargos/);
    salida.hayPestana = !!pestana;
    pestana.click();
    await espera(300);
    salida.bloqueAbierto = !!document.getElementById("enc-nueva");

    /* 2 · pedir a Zuaza */
    const deZuaza = boton(/^Zuaza$/);
    salida.hayZuaza = !!deZuaza;
    deZuaza.click();
    await espera(300);

    const lineas = () => document.querySelectorAll(".enc-linea");
    salida.lineasAlEmpezar = lineas().length;
    salida.hayOtroProducto = !!boton(/otro producto/);

    /* 3 · el primer producto: Casero x2 */
    let sel = lineas()[0].querySelector("select");
    sel.value = "Casero"; sel.dispatchEvent(new Event("change"));
    let can = lineas()[0].querySelector("input[type=number]");
    can.value = "2"; can.dispatchEvent(new Event("input"));

    /* 4 · otro producto: Molde x3 */
    boton(/otro producto/).click();
    await espera(300);
    salida.lineasConDos = lineas().length;
    salida.primeraSiguePuesta = lineas()[0].querySelector("select").value === "Casero" &&
      lineas()[0].querySelector("input[type=number]").value === "2";
    sel = lineas()[1].querySelector("select");
    sel.value = "Molde"; sel.dispatchEvent(new Event("change"));
    can = lineas()[1].querySelector("input[type=number]");
    can.value = "3"; can.dispatchEvent(new Event("input"));

    /* 5 · para quién y guardar */
    const cli = document.getElementById("enc-cli");
    cli.value = marca; cli.dispatchEvent(new Event("input"));
    const antes = (encargosFecha || []).length;
    boton(/Añadir el encargo/).click();
    await espera(900);

    salida.guardado = (encargosFecha || []).length === antes + 1;
    creado = (encargosFecha || []).find(e => e.cliente === marca);
    salida.unSoloEncargo = !!creado;
    salida.numProductos = creado ? (creado.productos || []).length : 0;
    salida.productos = creado
      ? (creado.productos || []).map(p => p.cantidad + " " + p.nombre) : [];
    salida.formCerrado = !document.getElementById("enc-cli");

    /* 6 · el resumen por dias lo enseña */
    boton(/Resumen por días/).click();
    await espera(300);
    const h = document.getElementById("cuerpo").innerHTML;
    salida.resumenCasero = h.includes("Casero");
    salida.resumenMolde = h.includes("Molde");
    salida.resumenCantidades = /<b>2<\/b>\s*Casero/.test(h) && /<b>3<\/b>\s*Molde/.test(h);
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
