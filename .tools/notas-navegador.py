# -*- coding: utf-8 -*-
"""Prepara una copia de la aplicación con un guion de pruebas metido dentro,
para abrirla en un navegador de verdad (Chrome sin ventana).

No se toca index.html: la copia se llama _pruebas-notas.html y se borra
después. Se sirve desde el mismo sitio para que /api/estado sea del mismo
origen y las notas sean las de verdad.
"""
import sys

sys.stdout.reconfigure(encoding="utf-8")

ORIGEN = r"docs\nube\public\index.html"
DESTINO = r"docs\nube\public\_pruebas-notas.html"

GUION = r"""
<script>
/* ---------------- guion de la prueba, metido dentro de la página ------------- */
window.__errores = [];
window.addEventListener("error", e => {
  window.__errores.push(String(e.message) + " @" + e.lineno + ":" + e.colno);
});
window.addEventListener("unhandledrejection", e => {
  window.__errores.push("promesa: " + String((e.reason && e.reason.message) || e.reason));
});
(async () => {
  const salida = {};
  const espera = ms => new Promise(r => setTimeout(r, ms));
  try{
    await espera(150);
    /* entrar como coordinación, sin tocar el servidor de la clave */
    quien = { puesto: "coordinacion", numero: 2, id: "co2" };
    document.getElementById("login").hidden = true;
    document.getElementById("app").hidden = false;
    await cargar();                    /* las notas de verdad, del servidor */
    salida.notasDelServidor = (notas || []).length;
    tab = "calendario";
    fechaSel = DIA;
    abrirCal("notas");                 /* lo mismo que pulsar el botón «Notas» */
    const c = document.getElementById("cuerpo");
    const h = c.innerHTML;
    salida.bloqueNotas = h.includes("Notas ·");
    salida.filas = document.querySelectorAll(".nota-fila").length;
    salida.casillas = document.querySelectorAll(".nota-caja").length;
    salida.botonEscribir = h.includes("Escribir una nota");
    salida.puntoDelDia = document.querySelectorAll(".punto-nota").length;
    salida.contadorBoton = h.includes("menu-num");

    escribirNota();                    /* el botón «+ Escribir una nota» */
    salida.formulario = !!document.getElementById("nota-txt");
    salida.dosOpciones = document.querySelectorAll("input[name=nota-tipo]").length;
    salida.selectEnGeneral = !!document.getElementById("nota-para");

    ponerTipoNota("personal");         /* elegir «Personal» */
    salida.selectEnPersonal = !!document.getElementById("nota-para");
    salida.puestoPorDefecto = (document.getElementById("nota-para") || {}).value;
    salida.avisoDestinatario = document.querySelectorAll(".aviso-falta").length;

    /* escribir y guardar de verdad, contra el servidor */
    const marca = "PRUEBA-NAVEGADOR-" + Date.now();
    const inp = document.getElementById("nota-txt");
    inp.value = marca;
    inp.dispatchEvent(new Event("input"));
    await guardarNota();
    await espera(400);
    const nueva = (notas || []).find(n => String(n.texto) === marca);
    salida.guardada = !!nueva;
    salida.guardadaPersonal = !!nueva && nueva.tipo === "personal" &&
      nueva.para === "coordinacion";
    salida.formCerrado = !document.getElementById("nota-txt");
    salida.seVeEnPantalla = document.getElementById("cuerpo").innerHTML.includes(marca);

    /* tickearla desde la casilla */
    if(nueva){
      await tickNota(nueva.id);
      await espera(400);
      salida.tickeada = !!(notas || []).find(n => n.id === nueva.id && n.hecha === true);
      salida.tachadaEnPantalla =
        document.querySelectorAll(".nota-fila.hecha").length > 0;
    }

    /* y otra general, para ver que la general sí se guarda sin puesto */
    textoNota = ""; tipoNota = "general"; paraNota = "";
    /* abrirCal es un interruptor: si ya está abierto, lo cerraría */
    if(calBloque !== "notas") abrirCal("notas");
    escribirNota();
    const inp2 = document.getElementById("nota-txt");
    inp2.value = marca + "-GENERAL";
    inp2.dispatchEvent(new Event("input"));
    await guardarNota();
    await espera(400);
    const gen = (notas || []).find(n => String(n.texto) === marca + "-GENERAL");
    salida.generalGuardada = !!gen && gen.tipo === "general" && gen.para === null;

    /* limpieza: se borran las dos de la prueba */
    for(const n of (notas || []).filter(x => String(x.texto).startsWith(marca))){
      await borrarNota(n.id);
    }
    await espera(400);
    salida.limpias = !(notas || []).some(n => String(n.texto).startsWith(marca));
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
