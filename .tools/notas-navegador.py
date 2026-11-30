# -*- coding: utf-8 -*-
"""Las notas con la estructura nueva (D-317):
   Notas → Personal o General → Crear · Ver notas · Histórico

  node docs/nube/servidor-local.mjs 8099
  python .tools/notas-navegador.py
  (y despues el Chrome sin ventana)
"""
import sys

sys.stdout.reconfigure(encoding="utf-8")

ORIGEN = r"docs\nube\public\index.html"
DESTINO = r"docs\nube\public\_pruebas-notas.html"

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
  const textos = sel => [...document.querySelectorAll(sel)]
      .map(x => (x.textContent || "").replace(/\s+/g, " ").trim());
  const marcaG = "PRUEBA-GENERAL-" + Date.now();
  const marcaP = "PRUEBA-PERSONAL-" + Date.now();
  const notasCreadas = [];
  const abrirNotas = async () => {
    tab = "calendario"; fechaSel = DIA; calBloque = "notas";
    notasTipo = ""; notasVista = ""; formNota = false; pinta();
    await espera(300);
  };
  try{
    await espera(150);
    quien = { puesto: "coordinacion", numero: 2, id: "co2" };
    document.getElementById("login").hidden = true;
    document.getElementById("app").hidden = false;
    await cargar();

    /* 1 · al entrar: Personal o General */
    await abrirNotas();
    salida.opciones = textos("#cuerpo .notas-barra button");
    salida.hayPersonal = !!boton(/^Personal/);
    salida.hayGeneral = !!boton(/^General/);

    /* 2 · dentro de General: los tres botones */
    boton(/^General/).click(); await espera(350);
    salida.tresBotones = textos("#cuerpo .notas-barra button");

    /* 3 · ver notas: delante la fecha */
    boton(/Ver notas/).click(); await espera(350);
    salida.filasVer = textos("#cuerpo .nota-fila").length;
    salida.fechasDelante = textos("#cuerpo .nota-fila .nota-fecha").length > 0;
    salida.primeraFecha = textos("#cuerpo .nota-fila .nota-fecha")[0] || "";

    /* 4 · crear una general */
    boton(/Crear nota/).click(); await espera(350);
    const inp = document.getElementById("nota-txt");
    salida.formulario = !!inp;
    inp.value = marcaG; inp.dispatchEvent(new Event("input"));
    boton(/Guardar la nota/).click(); await espera(900);
    salida.apareceSinTocar = (document.getElementById("cuerpo").textContent || "").includes(marcaG);
    const nueva = (notas || []).find(n => n.texto === marcaG);
    if(nueva) notasCreadas.push(nueva.id);

    /* 5 · tickearla: se va de «Ver» al «Histórico» */
    const fila = [...document.querySelectorAll("#cuerpo .nota-fila")]
      .find(x => (x.textContent || "").includes(marcaG));
    if(fila) fila.querySelector(".nota-caja").click();
    await espera(900);
    salida.yaNoEnVer = !(document.getElementById("cuerpo").textContent || "").includes(marcaG);
    const tickeada = (notas || []).find(n => n.texto === marcaG) || {};
    salida.guardaFechaTickeo = !!tickeada.fHecha;
    boton(/Histórico/).click(); await espera(400);
    salida.enHistorico = (document.getElementById("cuerpo").textContent || "").includes(marcaG);
    const filaH = [...document.querySelectorAll("#cuerpo .nota-fila")]
      .find(x => (x.textContent || "").includes(marcaG));
    salida.fechasHistorial = filaH ? ((filaH.querySelector(".nota-fecha") || {}).textContent || "") : "";
    salida.diceTickada = filaH ? /tickada el/.test(filaH.textContent) : false;
    salida.botonDeshacer = filaH ? !!filaH.querySelector(".nota-deshacer") : false;

    /* 5b · deshacer: vuelve a pendientes */
    if(filaH && filaH.querySelector(".nota-deshacer")){
      filaH.querySelector(".nota-deshacer").click();
      await espera(900);
      const devuelta = (notas || []).find(n => n.texto === marcaG) || {};
      salida.vuelveAPendiente = devuelta.hecha === false;
      salida.sinFechaTickeo = !devuelta.fHecha;
      boton(/Ver notas/).click(); await espera(400);
      salida.otraVezEnVer = (document.getElementById("cuerpo").textContent || "").includes(marcaG);
    }

    /* 6 · una personal, que va al puesto de quien la escribe */
    boton(/Personal \/ General/).click(); await espera(300);
    boton(/^Personal/).click(); await espera(300);
    boton(/Crear nota/).click(); await espera(300);
    salida.desplegablePersonas = !!document.getElementById("nota-para");
    salida.opciones = salida.desplegablePersonas
      ? [...document.getElementById("nota-para").options].map(o => o.textContent) : [];
    const inp2 = document.getElementById("nota-txt");
    inp2.value = marcaP; inp2.dispatchEvent(new Event("input"));
    boton(/Guardar la nota/).click(); await espera(900);
    const nuevaP = (notas || []).find(n => n.texto === marcaP);
    if(nuevaP) notasCreadas.push(nuevaP.id);
    salida.personalGuardada = !!nuevaP && nuevaP.tipo === "personal" && nuevaP.para === "co2";
    salida.personalSeVe = (document.getElementById("cuerpo").textContent || "").includes(marcaP);
  }catch(e){
    salida.excepcion = String(e.message) + " || " +
      String(e.stack || "").split("\n").slice(0, 3).join(" / ");
  }
  try{
    for(const id of notasCreadas){
      await fetch("/api/nota-borrar", { method: "POST",
        headers: { "Content-Type": "application/json" }, body: JSON.stringify({ quien: "co2", id: id }) });
    }
    salida.limpiado = true;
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
t = t.replace("</body>", GUION, 1)
open(DESTINO, "w", encoding="utf-8").write(t)
print("  ok  " + DESTINO)
