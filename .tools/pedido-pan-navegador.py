# -*- coding: utf-8 -*-
"""El recordatorio del pedido del pan de Zuaza (20:00):
   · sale el aviso rojo parpadeando
   · al tocarlo, el resumen de lo que hay que pedir
   · al confirmar, se apunta el pedido y se abre el WhatsApp con el mensaje

  node docs/nube/servidor-local.mjs 8099
  python .tools/pedido-pan-navegador.py
  (y despues el Chrome sin ventana)

Crea un encargo de Zuaza para mañana en el servidor LOCAL y lo borra al acabar.
"""
import sys

sys.stdout.reconfigure(encoding="utf-8")

ORIGEN = r"docs\nube\public\index.html"
DESTINO = r"docs\nube\public\_pruebas-pan.html"

GUION = r"""
<script>
window.__errores = [];
addEventListener("error", e => window.__errores.push(String(e.message) + " @" + e.lineno));
addEventListener("unhandledrejection", e => window.__errores.push(
  "promesa: " + String((e.reason && e.reason.message) || e.reason)));
(async () => {
  const salida = {};
  const espera = ms => new Promise(r => setTimeout(r, ms));
  let creado = null;
  try{
    await espera(150);
    quien = { puesto: "coordinacion", numero: 2, id: "co2" };
    document.getElementById("login").hidden = true;
    document.getElementById("app").hidden = false;
    await cargar();

    /* un encargo de Zuaza para mañana, para que el resumen tenga algo */
    const manana = diaDeManana();
    const marca = "PRUEBA-PAN-" + Date.now();
    const r = await fetch("/api/encargo-fecha", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quien: "co2", que: "Zuaza", cliente: marca, tipo: "dia",
        desde: manana, hasta: manana, antelacion: 0,
        productos: [{ nombre: "Casero", cantidad: 3 }, { nombre: "Molde", cantidad: 2 }] })
    });
    const d = await r.json();
    encargosFecha = d.encargosFecha || [];
    creado = (encargosFecha || []).find(e => e.cliente === marca) || null;
    salida.encargoCreado = !!creado;

    /* se fuerza la hora: como si fueran las 20:00 */
    HORA_PEDIDO_PAN = 0; pedidoPanSnooze = 0; pinta(); await espera(300);
    const caja = document.getElementById("pedido-pan");
    salida.hayAviso = !!caja;
    salida.parpadea = caja ? !!caja.querySelector(".aviso-pan.late") : false;
    salida.textoAviso = caja ? caja.textContent.replace(/\s+/g, " ").trim() : "";

    /* al tocar el aviso, el resumen */
    if(caja){
      caja.querySelector(".aviso-pan").click();
      await espera(350);
    }
    const modal = document.querySelector("#pedido-pan .conf-caja");
    salida.abreResumen = !!modal;
    salida.resumen = modal ? modal.textContent.replace(/\s+/g, " ").trim().slice(0, 160) : "";
    salida.lineas = [...document.querySelectorAll("#pedido-pan .ped-linea")]
      .map(x => x.textContent.replace(/\s+/g, " ").trim());

    /* al confirmar: se apunta y se abre el WhatsApp */
    window.__abierto = "";
    window.open = (u) => { window.__abierto = String(u || ""); return null; };
    if(modal){
      const b = [...modal.querySelectorAll("button")]
        .find(x => /Confirmar y abrir WhatsApp/.test(x.textContent || ""));
      if(b) b.click();
      await espera(1200);
    }
    salida.abreWhatsapp = /wa\.me\/34635739926/.test(window.__abierto);
    let texto = "";
    try{ texto = decodeURIComponent((window.__abierto.split("text=")[1] || "")); }catch(e){}
    salida.llevaLaCantidad = /3 Casero/.test(texto) && /2 Molde/.test(texto);
    salida.textoWhatsapp = texto.replace(/\n/g, " | ").slice(0, 140);
    const dia = (zuaza || {})[manana] || {};
    salida.apuntado = !!(dia.pedido && Object.keys(dia.pedido).length);
    salida.cantidades = dia.pedido ? { casero: dia.pedido.casero, molde: dia.pedido.molde } : null;
    salida.avisoSeVa = !document.getElementById("pedido-pan");
  }catch(e){
    salida.excepcion = String(e.message) + " || " +
      String(e.stack || "").split("\n").slice(0, 3).join(" / ");
  }
  try{
    if(creado){
      await fetch("/api/encargo-fecha-borrar", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: creado.id })
      });
      salida.limpiado = true;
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
