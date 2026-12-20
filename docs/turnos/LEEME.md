# Turnos de la tienda · demo editable

Demo **autónoma** para enseñar a la dueña la hoja de turnos en formato Excel, con colores y editable.
No forma parte de la app: no sube nada a la Pi, no hace push, no despliega y no toca `docs/nube/` ni `.tools/generar-nube.py`.

> **Importante (diciembre 2026).** Esta demo sigue siendo de 16 semanas. La tabla semanal que
> está incrustada en la app es `propuesta-dias-A.html`, que ahora tiene **105 semanas de 2026-2027**
> y guarda/publica en el estado central. Los datos anuales están en `datos-cuadrante-2026.json`,
> `datos-cuadrante-2027.json` y la vista conjunta `datos-cuadrante-2026-2027.json`; el flujo completo
> está en [PUBLICACION.md](PUBLICACION.md). El estado central lo usan el calendario y las nóminas;
> la demo `demo-turnos.html` no.

## Cómo se abre

- **Doble clic en `demo-turnos.html`** (funciona con `file://`, sin internet ni dependencias).
- O por un servidor local cualquiera, por ejemplo:
  `python -m http.server 8100 --directory docs/turnos` → `http://127.0.0.1:8100/demo-turnos.html`
  (también vale `http://127.0.0.1:8100/`, que redirige con `index.html`).
- El servidor de la app (`docs/nube/servidor-local.mjs`) solo sirve `docs/nube/public/`; por eso las
  capturas se hicieron copiando la demo temporalmente a `docs/nube/public/_prueba-turnos.html`
  (ignorado por git; **ya borrado**). La demo definitiva vive en `docs/turnos/`.

## Ficheros

| Fichero | Para qué |
|---|---|
| `demo-turnos.html` | **La demo entera**: HTML + CSS + JS + los datos reales incrustados. Sin CDN ni dependencias externas. |
| `index.html` | Redirección a `demo-turnos.html` para abrirla sirviendo la carpeta. |
| `extraer-datos.py` | Lee el Excel real de verano, valida los totales y reinyecta los datos en la demo. |
| `datos-semanas.json` | Las 16 semanas reales extraídas, en claro (para consultar o reutilizar). |
| `prueba-demo.mjs` | Prueba automática con Chrome headless: **88 comprobaciones** (datos, edición, totales, localStorage, modos, reset, atajos de URL). |
| `LEEME.md` | Esto. |
| `propuesta-dias-A.html` | La tabla semanal que se incrusta en la app: 53 semanas, editor y publicación. |
| `datos-cuadrante-2026.json` | Cuadrante base anual (rotación + verano real). |
| `PUBLICACION.md` | Borrador, publicación, historial y regeneración de nóminas. |

> En la misma carpeta conviven `multisemana.html` y `PROPUESTA.md`: son de la otra tarea (formatos para
> ver varias semanas a la vez), no de esta demo. Nada de esto toca la app.

## Datos reales

- Fuente: `docs/referencia/horarios-verano-2026-anonimizado.xlsx`, hoja `VacasTodas2026`,
  **sección con etiquetas genéricas** `OP 1`–`OP 3`, `COORD 1`–`COORD 2` y `YO` (filas 3–294).
  La otra mitad del libro lleva nombres propios y **no se usa**.
- **16 semanas reales**, de lunes a domingo, del **15/06 al 04/10/2026**.
- La semana 1 (`15/06-21/06`) cuadra con la hoja que pasó la dueña:
  **OP 1 18,50 · OP 2 11,50 · OP 3 16,00 · COORD 1 35,50 · COORD 2 14,50** · YO 7,00.
  El total de la semana es 103,00 h (FD 41,50 + M 41,50 + T 20,00).
- Los totales semanales calculados coinciden con la columna R del Excel en las 80 filas que tienen
  total (40 de tienda + 40 de coordinación). El script avisa si algún día deja de cuadrar.
- Criterios al extraer:
  - Cada casilla guarda **horario (1 o 2 tramos) + horas del día**, como la hoja: las horas son un
    valor y el total semanal es la fórmula `=D+F+H+J+L+N+P`.
  - Día sin horas → `libre`; `VAC` → vacaciones. (En la hoja muchas casillas de descanso están en
    blanco; en la demo se muestran como *libre* para verlo de un vistazo.)
  - La fila **YO** no trae horas en la hoja: se calculan a partir de los tramos. El texto con nombres
    propios que había en esa fila **no se copia**.
  - Horarios que en la hoja aparecen con 0 h (p. ej. OP 3 los días 28/09, 29/09 y 30/09) se tratan
    como `libre`: manda el total de la hoja.
  - Notas de la hoja (`$$$$$`, `xx`, `Venir con SA`) se muestran como nota `✎` en la casilla.
  - Hay **3 casillas** donde el horario escrito no dura lo mismo que las horas de la hoja:
    27/07 COORD 2 jueves (9:30–13:30 con 3 h), 10/08 OP 1 viernes (11:00–14:30 con 4,5 h) y
    10/08 OP 3 martes (11:00–14:30 + 17:30–21:30 con 3,5 h). Se respetan **las horas de la hoja**
    (los totales no cambian); si se edita el horario, las horas se recalculan y el editor avisa.
  - La **marca** junto al nombre (`FD` / `M` / `T` / `1ª`–`4ª`) es la columna Q de la hoja original.

## Colores y resumen FD / M / T

- Se usan **los mismos colores que el «Calendario laboral» de la app**, para que la dueña los
  reconozca: **mañana = verde**, **tarde = azul**, **finde = ámbar**, **vacaciones = rosa**,
  **libre = crema**.
- Añadidos para la demo: **festivo = coral** y **partido** (mañana y tarde el mismo día) con fondo
  lila y barra violeta; cada tramo conserva su color.
- Resumen de la derecha:
  - **FD** = horas de sábado, domingo y festivos (ámbar / coral).
  - **M** = mañanas de lunes a viernes (verde).
  - **T** = tardes de lunes a viernes (azul).
  - **FD + M + T = total semanal** (se comprueba en la prueba automática).
  - En un partido de lunes a viernes las horas se reparten entre M y T según lo que dure cada tramo.
- Abajo: **total de horas por día** y personas que trabajan ese día. A la derecha: totales por
  persona y totales generales (FD / M / T / total).
- En móvil, debajo de la rejilla hay tarjetas con el resumen de cada persona (FD/M/T, total y barra
  de colores).

## Qué se puede editar

- **Tocar una casilla** abre el editor:
  - lista de turnos (mañanas, tardes, partidos, **libre**, **vacaciones**, **festivo** y «otro
    horario»);
  - horario editable con 1 o 2 tramos (añadir/quitar el segundo → partido);
  - **horas del día** editables a mano (acepta coma o punto), con aviso si no coinciden con el
    horario y botón para poner la duración;
  - nota opcional;
  - **vista previa** de la casilla y del total semanal *antes → después*.
- Al guardar, se recalculan solos: totales por persona, FD/M/T, total del día, totales generales y
  tarjetas de resumen.
- **Cambiar de semana**: `‹ ›` o la lista (16 semanas). Cada semana se edita por separado; las que
  tienen cambios se marcan con `✎`.
- **Modo YO**: resalta la fila `YO` (gerencia), atenúa el resto y muestra un aviso con tus horas de
  la semana.
- **Solo lectura**: bloquea la edición (y el botón de volver) para enseñar la hoja sin tocar nada.
- **Volver a datos de partida**: pide confirmación y borra todos los cambios guardados; vuelve a la
  semana 1.
- **Quitar el cambio de esta casilla** (dentro del editor): restaura solo esa casilla.
- Casillas editadas: punto violeta en la esquina.
- Guardado: `localStorage`, clave `malato.turnos.demo.v1`
  (`{v, semana, modoYo, soloLectura, ediciones}`). **Solo en este navegador**; no se envía nada.
  Si el navegador no deja guardar (p. ej. algún modo privado), la demo lo avisa en las notas.
- Atajos de URL (para capturas): `#semana=2`, `#yo=1`, `#solo=1`, `#editar=OP1-6`
  (persona y día 0–6), `#scroll=fin`. Ejemplos: `demo-turnos.html#semana=2&yo=1`.

## Regenerar y probar

```powershell
# 1) Reextraer del Excel e incrustar en la demo (no toca nada más)
& "<python-con-openpyxl>" docs/turnos/extraer-datos.py

# 2) Prueba automática (Chrome headless, igual que .tools/captura-movil.mjs)
node docs/turnos/prueba-demo.mjs
node docs/turnos/prueba-demo.mjs "http://127.0.0.1:8100/demo-turnos.html"
```

La prueba abre el HTML con `file://` por defecto (sin servidor) y comprueba: datos y totales de la
semana 1, reparto FD/M/T, edición a libre, cambio de horas, preset partido, quitar cambio, cambio de
semana, edición de la semana 2, Modo YO, Solo lectura, volver a datos de partida, atajos de URL y
que no hay errores de JavaScript. También se ha ejecutado contra el servidor de la app (con la
copia temporal `_prueba-turnos.html`) y contra un servidor estático: **88/88**.

## Capturas (`docs/capturas/`)

| Captura | Qué enseña |
|---|---|
| `turnos-demo-movil.png` (390×900) | Semana 1 en móvil: rejilla con colores, libres, marcas y partido. |
| `turnos-demo-movil-totales.png` (390×900) | La misma tabla desplazada a la derecha: **FD / M / T / Total**. |
| `turnos-demo-movil-completa.png` (390×1900) | Página completa: rejilla + tarjetas de resumen + notas. |
| `turnos-demo-editor.png` (390×900) | Editor de la casilla OP 1 domingo (partido real 9-15 + 17-21,30, 10,50 h). |
| `turnos-demo-vacaciones.png` (390×900) | Semana 2: vacaciones en rosa + partido de COORD 1. |
| `turnos-demo-notas.png` (390×900) | Semana 13: nota `✎ xx` de la hoja original. |
| `turnos-demo-modo-yo.png` (390×1500) | Semana 2 con **Modo YO**: fila YO resaltada, resto atenuado. |
| `turnos-demo-escritorio.png` (1280×900) | Vista de ordenador completa. |

Hechas con `node .tools/captura-movil.mjs <url> <png> <ancho> <alto>`.

## Lo que NO se ha tocado

- `docs/nube/` (salvo la copia temporal `_prueba-turnos.html`, ya borrada), `.tools/generar-nube.py`,
  la app, la Pi y git: sin commits, sin push, sin despliegue.
- Solo hay ficheros nuevos en `docs/turnos/` y `docs/capturas/turnos-demo-*.png`.
