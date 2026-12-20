# PDF de nóminas · año 2026

PDF listos para **enviar a la asesoría** con el resumen del mes: la misma página y las mismas
cifras que la hoja «Resumen del mes» de
[`../resumen-mensual-horas.xlsx`](../resumen-mensual-horas.xlsx), con el mes ya fijado.
Cada PDF es **una página A4 horizontal**. No hace falta tocar el desplegable de la Excel.

Generados por [`../generar-pdfs-nominas.py`](../generar-pdfs-nominas.py) a partir del cuadrante
publicado (`../datos-publicados-2026.json`) y del mismo diseño que la hoja «Resumen del mes».

## Ficheros

| Fichero | Mes | Páginas |
|---|---|---:|
| `resumen-nominas-enero-2026.pdf` | Enero 2026 | 1 |
| `resumen-nominas-febrero-2026.pdf` | Febrero 2026 | 1 |
| `resumen-nominas-marzo-2026.pdf` | Marzo 2026 | 1 |
| `resumen-nominas-abril-2026.pdf` | Abril 2026 | 1 |
| `resumen-nominas-mayo-2026.pdf` | Mayo 2026 | 1 |
| `resumen-nominas-junio-2026.pdf` | Junio 2026 | 1 |
| `resumen-nominas-julio-2026.pdf` | Julio 2026 | 1 |
| `resumen-nominas-agosto-2026.pdf` | Agosto 2026 | 1 |
| `resumen-nominas-septiembre-2026.pdf` | Septiembre 2026 | 1 |
| `resumen-nominas-octubre-2026.pdf` | Octubre 2026 | 1 |
| `resumen-nominas-noviembre-2026.pdf` | Noviembre 2026 | 1 |
| `resumen-nominas-diciembre-2026.pdf` | Diciembre 2026 | 1 |
| `resumen-nominas-2026-todos-los-meses.pdf` | Los 12 meses seguidos (enero → diciembre) | 12 |

- Para enviar un mes: el PDF de ese mes (o el de «todos los meses» si se quieren los 12 juntos).
- Los meses son completos. Las semanas de los extremos del cuadrante se recortan al año natural.

## Qué contiene cada página

Por trabajadora (OP 1, OP 2, OP 3, COORD 1, COORD 2):

- **Horas totales** = **Horas festivas** + **Horas laborables**.
- **Horas festivas (DyF)** = domingos + festivos (se pagan diferente), desglosadas en
  **Domingos** y **Festivos**. Si un festivo cae en domingo se cuenta en Domingos, una sola vez.
- **Horas laborables** = lunes a sábado no festivos (los sábados normales son laborables, no festivos).
- **Días trabajados** = días con más de 0 h.
- **Vacaciones en el mes**: periodo y nº de días dentro del mes (días marcados `VAC` en los datos).
- **Baja en el mes**: periodo y nº de días dentro del mes; en el cuadrante de 2026 no hay ninguna.
- Fila **«Comprobación»**: «Cuadre OK · Total = Festivas + Laborables · Festivas = Domingos + Festivos».

**Solo el equipo (OP 1–3 y COORD 1–2)**: la **Jefa (YO) no entra** en las nóminas para la asesoría
(de momento): no aparece en el Excel ni en los PDF. Sus horas siguen en el JSON del cuadrante.

También se pueden descargar desde la app: **Jefa → pestaña «Turno» → botones «Crear Excel» y
«PDF del mes»** (con selector Enero–Diciembre 2026). Esos botones llevan el Excel y los 12 PDF
incrustados en `docs/nube/public/index.html`; si se regeneran los ficheros, hay que regenerar la app
(`.tools/generar-nube.py`) y desplegarla.

## Cómo se regeneran

```powershell
# 1) publicar el estado aprobado (aplica las ediciones y regenera todo)
python3 .tools/publicar-turnos.py --url http://127.0.0.1:8099

# o, si el JSON publicado ya está actualizado:
python3 docs/turnos/generar-resumen-mensual.py --sin-recalcular
python3 docs/turnos/prueba-resumen-mensual.py
python3 docs/turnos/generar-pdfs-nominas.py
# o solo un mes:
python3 docs/turnos/generar-pdfs-nominas.py --mes "Agosto 2026"
```

- Para convertir a PDF se usa el **LibreOffice Kit** si está; si no, `libreoffice`/`soffice` del sistema.
- `generar-pdfs-nominas.py` avisa si no encuentra ninguno y se para.
- `prueba-resumen-mensual.py` comprueba el Excel y los PDF: 12 meses, cuadre, totales y que no
  aparezca la Jefa.
- Los PDF **no** se generan desde el libro Excel: se generan con el mismo código y datos, con los
  valores del mes fijados.

## Notas para la asesoría

- Las horas «festivas» son las mismas **DyF** del libro: domingos y festivos.
- Las horas se asignan al **día natural** de la fecha (no al inicio de la semana): las semanas que
  cruzan de mes se reparten por días.
- Las vacaciones son los días marcados `VAC` en el cuadrante, con el periodo partido por mes si cruza.
- Solo horas, sin importes.

## Lo que no se ha tocado

- La app sí se ha tocado: `.tools/generar-nube.py` y `docs/nube/public/index.html` llevan el Excel y
  los 12 PDF incrustados. El estado central y la publicación están en `docs/nube/netlify/functions/nucleo.js`.
- `datos-semanas.json` sigue siendo la fuente real del verano; la base anual se reconstruye con
  `.tools/construir-cuadrante.py`.
