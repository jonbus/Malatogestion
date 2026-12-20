# PDF de nóminas · verano 2026

PDF listos para **enviar a la asesoría** con el resumen del mes: la misma página y las mismas
cifras que la hoja «Resumen del mes» de
[`../resumen-mensual-horas.xlsx`](../resumen-mensual-horas.xlsx), con el mes ya fijado.
Cada PDF es **una página A4 horizontal**. No hace falta tocar el desplegable de la Excel.

Generados por [`../generar-pdfs-nominas.py`](../generar-pdfs-nominas.py) a partir de
`datos-semanas.json` y del mismo diseño que la hoja «Resumen del mes» del libro.

## Ficheros

| Fichero | Mes | Páginas |
|---|---|---:|
| `resumen-nominas-junio-2026.pdf` | Junio 2026 (15–30, parcial) | 1 |
| `resumen-nominas-julio-2026.pdf` | Julio 2026 | 1 |
| `resumen-nominas-agosto-2026.pdf` | Agosto 2026 | 1 |
| `resumen-nominas-septiembre-2026.pdf` | Septiembre 2026 | 1 |
| `resumen-nominas-octubre-2026.pdf` | Octubre 2026 (01–04, parcial) | 1 |
| `resumen-nominas-verano-2026-todos-los-meses.pdf` | Los 5 meses seguidos (junio → octubre) | 5 |

- Para enviar un mes: el PDF de ese mes (o el de «todos los meses» si se quieren los 5 juntos).
- **Junio** y **octubre** son parciales: el Excel de verano solo cubre del 15/06 al 04/10/2026.
  La propia página lo indica en «Periodo en los datos». El resto de esos meses no está en los datos.

## Qué contiene cada página

Por trabajadora (OP 1, OP 2, OP 3, COORD 1, COORD 2):

- **Horas totales** = **Horas festivas** + **Horas laborables**.
- **Horas festivas (DyF)** = domingos + festivos (se pagan diferente), desglosadas en
  **Domingos** y **Festivos**.
- **Horas laborables** = lunes a sábado no festivos (los sábados normales son laborables, no festivos).
- **Días trabajados** = días con más de 0 h.
- **Vacaciones en el mes**: periodo y nº de días dentro del mes (días marcados `VAC` en los datos).
- **Baja en el mes**: periodo y nº de días dentro del mes. **En las 16 semanas de datos no hay
  ninguna baja registrada**, así que sale «—» y 0 días; no se inventa ninguna.
- Fila **«Comprobación»**: «Cuadre OK · Total = Festivas + Laborables · Festivas = Domingos + Festivos».

**Solo el equipo (OP 1–3 y COORD 1–2)**: la **Jefa (YO) no entra** en las nóminas para la asesoría
(de momento): no aparece en el Excel ni en los PDF. Sus horas siguen en `docs/turnos/datos-semanas.json`
por si se quieren recuperar más adelante.

También se pueden descargar desde la app: **Jefa → pestaña «Turno» → botones «Crear Excel» y
«PDF del mes»** (con selector Junio–Octubre 2026). Esos botones llevan el Excel y los 5 PDF
incrustados en `docs/nube/public/index.html`; si se regeneran los ficheros, hay que regenerar la app
(`.tools/generar-nube.py`) y desplegarla en la Pi.

Festivos del periodo (calendario de la app): **25/07 Santiago** y **15/08 Asunción**, los dos en
sábado. Ningún otro festivo cae entre el 15/06 y el 04/10/2026.

## Cómo se regeneran

```powershell
# 1) (si cambian los datos o el libro) regenerar el Excel y pasar la prueba
& "<python-con-openpyxl>" docs/turnos/generar-resumen-mensual.py
& "<python-con-openpyxl>" docs/turnos/prueba-resumen-mensual.py

# 2) generar todos los PDF (5 por mes + el de todos los meses)
& "<python-con-openpyxl>" docs/turnos/generar-pdfs-nominas.py
# o solo un mes:
& "<python-con-openpyxl>" docs/turnos/generar-pdfs-nominas.py --mes "Agosto 2026"
```

- Necesita el **LibreOffice Kit** (incluido en DeepSeek Harness) para convertir a PDF; el script
  avisa y se para si no lo encuentra.
- Si `pypdf` está instalado (en el Python del entorno, sí), el script comprueba páginas y texto de
  cada PDF: 1 página por mes, nombre del mes, «Cuadre OK» y el total del equipo.
- La prueba `prueba-resumen-mensual.py` también comprueba estos PDF: que existen, que cada uno es de
  su mes, que no llevan «desplegable» ni rutas internas y que el de todos los meses tiene 5 páginas.
- Los PDF **no** se generan desde el libro Excel: se generan con el mismo código y datos, con los
  valores del mes fijados. Si cambias datos, vuelve a lanzar el generador del Excel **y** el de PDF.

## Notas para la asesoría

- Las horas «festivas» son las mismas **DyF** del libro: domingos y festivos. Si la asesoría solo
  quiere separar los 2 festivos de calendario, están las columnas «Domingos» y «Festivos».
- Las horas se asignan al **día natural** de la fecha (no al inicio de la semana): las semanas 3, 7,
  12 y 16 cruzan de mes y se reparten por días (p. ej. 29–30/06 a junio y 1–5/07 a julio).
- Las vacaciones son los días marcados `VAC` en la hoja original (días naturales del periodo), con
  el periodo partido por mes si cruza.
- Solo horas, sin importes.

## Lo que no se ha tocado

- **La app sí se ha tocado** para añadir los botones de «Turno» de la Jefa: `.tools/generar-nube.py`
  y `docs/nube/public/index.html` (el Excel y los 5 PDF van incrustados; no se ha tocado el servidor
  de la Pi). El despliegue en la Pi lo hace el Lead con `.tools/subir-pi.ps1`; desde aquí no se ha
  desplegado ni se ha hecho commit/push.
- No se han modificado `datos-semanas.json`, `docs/referencia/`, ni las demos / `PROPUESTA.md` /
  `multisemana.html`.
