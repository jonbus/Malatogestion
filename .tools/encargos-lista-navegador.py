# -*- coding: utf-8 -*-
"""La lista de encargos del calendario, con clics de verdad:
   · sin casilla y sin «Llega»
   · proveedor arriba, lo encargado debajo y el estado a la derecha
   · botones Recibido y Entregado
   · ✎ Modificar, que abre el formulario relleno y guarda los cambios

  node docs/nube/servidor-local.mjs 8099
  python .tools/encargos-lista-navegador.py
  (y despues el Chrome sin ventana)

Crea un encargo de prueba en el servidor LOCAL y lo borra al terminar.
"""
import sys

sys.stdout.reconfigure(encoding="utf-8")

ORIGEN = r"docs\nube\public\index.html"
DESTINO = r"docs\nube\public\_pruebas-lista.html"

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
  const fila = () => document.querySelector(".enc-cal");
  const estado = () => {
    const e = fila();
    const chip = e ? e.querySelector(".enc-cal-estado") : null;
    return chip ? chip.textContent.trim() : "";
  };
  const marca = "PRUEBA-LISTA-" + Date.now();
  let creado = null;
  try{
    await espera(150);
    quien = { puesto: "coordinacion", numero: 2, id: "co2" };
    document.getElementById("login").hidden = true;
    document.getElementById("app").hidden = false;
    await cargar();
    tab = "calendario"; fechaSel = DIA; pinta();

    /* 1 · crear un encargo de hoy, sin pedirlo antes */
    boton(/Encargos/).click(); await espera(300);
    boton(/^Zuaza$/).click(); await espera(600);
    /* el formulario pone el cursor en la primera casilla */
    salida.cursorAlAbrir = (document.activeElement || {}).id || "";
    const l = document.querySelectorAll(".enc-linea");
    const sel = l[0].querySelector("select");
    sel.value = "Casero"; sel.dispatchEvent(new Event("change"));
    await espera(250);
    /* al elegir producto salta solo a la cantidad */
    salida.saltaACantidad = (document.activeElement || {}).id === "enc-cant-0";
    const can = l[0].querySelector("input[type=number]");
    can.value = "2"; can.dispatchEvent(new Event("input"));
    /* y con Enter pasa a la nota del producto, y de ahí a «Para quién» */
    can.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    await espera(250);
    salida.enterVaALaNota = (document.activeElement || {}).id === "enc-nota-0";
    const notaL = document.getElementById("enc-nota-0");
    notaL.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    await espera(250);
    salida.enterVaAParaQuien = (document.activeElement || {}).id === "enc-cli";
    const cli = document.getElementById("enc-cli");
    cli.value = marca; cli.dispatchEvent(new Event("input"));
    const antes = document.getElementById("enc-antes");
    antes.value = "0"; antes.dispatchEvent(new Event("change"));
    boton(/Añadir el encargo/).click();
    await espera(900);

    creado = (encargosFecha || []).find(e => e.cliente === marca);
    salida.creado = !!creado;

    /* 2 · la lista nueva */
    const f = fila();
    salida.hayFila = !!f;
    salida.proveedor = f ? f.querySelector(".enc-cal-prov").textContent.trim() : "";
    salida.productos = f ? f.querySelector(".enc-cal-prods").textContent.trim() : "";
    salida.estadoInicial = estado();
    salida.sinCasilla = f ? !f.querySelector(".caja") : false;
    salida.sinLlega = !document.getElementById("cuerpo").innerHTML.includes("Llega:");
    salida.botonRecibido = !!boton(/^Recibido$/);
    salida.botonModificar = !!boton(/Modificar/);

    /* 3 · recibido y entregado */
    boton(/^Recibido$/).click(); await espera(800);
    salida.estadoRecibido = estado();
    salida.botonEntregado = !!boton(/^Entregado$/);
    boton(/^Entregado$/).click(); await espera(800);
    salida.estadoEntregado = estado();
    const g = (encargosFecha || []).find(e => e.cliente === marca) || {};
    salida.guardaRecibido = !!g.recibidos && !!g.recibidos[fechaSel];
    salida.guardaEntregado = g.entregados ? g.entregados[fechaSel] : "";

    /* 4 · modificar: el formulario tiene que verse SIN bajar a mano */
    const fila0 = fila();
    if(fila0) fila0.scrollIntoView({ block: "center" });
    await espera(250);
    const yAntes = window.scrollY;
    boton(/Modificar/).click(); await espera(800);
    const formEl = document.getElementById("enc-form");
    const rr = formEl ? formEl.getBoundingClientRect() : null;
    salida.formVisibleSinBajar = !!rr && rr.top < window.innerHeight && rr.bottom > 0;
    salida.bajoSolo = window.scrollY > yAntes;
    salida.formularioModificar = !!document.getElementById("enc-cli");
    salida.tituloModificar = document.getElementById("cuerpo").innerHTML
      .includes("Modificar encargo");
    salida.vieneRelleno = document.getElementById("enc-cli") &&
      document.getElementById("enc-cli").value === marca;
    const cli2 = document.getElementById("enc-cli");
    cli2.value = marca + "-EDIT"; cli2.dispatchEvent(new Event("input"));
    boton(/Guardar cambios/).click();
    await espera(900);
    const g2 = (encargosFecha || []).find(e => e.id === (creado || {}).id) || {};
    salida.clienteCambiado = g2.cliente === marca + "-EDIT";
    salida.sigueEstado = !!(g2.recibidos && g2.recibidos[fechaSel]) &&
      !!(g2.entregados && g2.entregados[fechaSel]);
    salida.formCerrado = !document.getElementById("enc-cli");

    /* 5 · ya recogido: fuera de la tarjeta de arriba y a «Ya recogidos» */
    tab = "dia"; fechaSel = DIA; pinta(); await espera(350);
    const gordos = [...document.querySelectorAll(".encargo-gordo")]
      .map(x => x.textContent).join(" ");
    salida.fueraDeArriba = !gordos.includes(marca + "-EDIT");
    const hDia = document.getElementById("cuerpo").innerHTML;
    const bloqueRec = [...document.querySelectorAll("h2.bloque-viene")]
      .some(h => /Ya recogidos/.test(h.textContent || ""));
    salida.enRecogidos = bloqueRec && hDia.includes(marca + "-EDIT");

    /* 6 · borrar: primero pregunta, y si se dice que no, no borra nada */
    tab = "calendario"; calBloque = "encargos"; fechaSel = DIA; pinta(); await espera(350);
    const botonEn = (raiz, re) => [...raiz.querySelectorAll("button")]
      .find(b => re.test(b.textContent || ""));
    const antesDeBorrar = (encargosFecha || []).length;
    boton(/Eliminar/).click(); await espera(450);
    salida.debugBotones = [...document.querySelectorAll("#cuerpo button")]
      .map(b => (b.textContent || "").trim()).slice(-8);
    salida.debugAborrar = (typeof encargoABorrar === "string") ? encargoABorrar : "?";
    const modal = document.getElementById("confirmar-borrar");
    salida.pregunta = !!modal && /¿Borrar este encargo\?/.test(modal.textContent);
    salida.bocadillo = modal ? modal.textContent.replace(/\s+/g, " ").trim().slice(0, 100) : "";
    if(modal){
      botonEn(modal, /No, dejarlo/).click();
      await espera(450);
      salida.noBorraSiSeDiceNo = (encargosFecha || []).length === antesDeBorrar &&
        !document.getElementById("confirmar-borrar");
      boton(/Eliminar/).click(); await espera(450);
      const m2 = document.getElementById("confirmar-borrar");
      botonEn(m2, /Sí, borrarlo/).click();
      await espera(1200);
    }
    salida.borrado = !(encargosFecha || []).some(e => e.id === (creado || {}).id);
    salida.fueraDeLaPantalla = !document.getElementById("cuerpo").innerHTML
      .includes(marca + "-EDIT");
    if(salida.borrado) creado = null;   /* ya no hay que limpiarlo */
  }catch(e){
    salida.excepcion = String(e.message) + " || " +
      String(e.stack || "").split("\n").slice(0, 3).join(" / ");
  }
  /* limpieza */
  try{
    if(creado){
      const r = await fetch("/api/encargo-fecha-borrar", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: creado.id })
      });
      const d = await r.json();
      salida.limpiado = r.ok && !(d.encargosFecha || []).some(e => e.id === creado.id);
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
