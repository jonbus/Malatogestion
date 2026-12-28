# -*- coding: utf-8 -*-
"""Genera el esquema de turnos, horarios y horas trabajadas (PPTX -> PDF).

Requiere python-pptx (solo para regenerar):
  python3 -m pip install --target .tools/python-office python-pptx
  PYTHONPATH=.tools/python-office python3 .tools/crear-esquema-turnos-horas.py
"""
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

INK = RGBColor(0x12, 0x25, 0x1A)
GREEN = RGBColor(0x1E, 0x9A, 0x45)
BRIGHT = RGBColor(0x2E, 0xC2, 0x58)
MINT = RGBColor(0xEF, 0xFA, 0xF2)
CREAM = RGBColor(0xF7, 0xF4, 0xEC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
GRAY = RGBColor(0x5E, 0x6E, 0x63)
LINE = RGBColor(0xD6, 0xED, 0xDD)
AMBER = RGBColor(0xD9, 0x77, 0x06)
AMBER_L = RGBColor(0xFF, 0xF3, 0xDF)
RED = RGBColor(0xB3, 0x26, 0x1E)
RED_L = RGBColor(0xFD, 0xEC, 0xEA)
BLUE = RGBColor(0x1E, 0x6F, 0xA8)
BLUE_L = RGBColor(0xE8, 0xF2, 0xFA)
SOFT = RGBColor(0xEC, 0xEC, 0xE4)
DARK = RGBColor(0x0E, 0x30, 0x24)
FONT = "Calibri"

SW, SH = 13.333, 7.5
prs = Presentation()
prs.slide_width = Inches(SW)
prs.slide_height = Inches(SH)


def rect(slide, x, y, w, h, fill=None, line=None, lw=1, rounded=False, radius=0.10):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE,
        Inches(x), Inches(y), Inches(w), Inches(h))
    if rounded:
        try:
            shape.adjustments[0] = radius
        except Exception:
            pass
    if fill is None:
        shape.fill.background()
    else:
        shape.fill.solid(); shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line; shape.line.width = Pt(lw)
    shape.shadow.inherit = False
    return shape


def text(slide, x, y, w, h, value, size=12, bold=False, color=INK, align=PP_ALIGN.LEFT,
         font=FONT, spacing=1.0, anchor=MSO_ANCHOR.TOP, margins=0.02, italic=False):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = Inches(margins); tf.margin_right = Inches(margins)
    tf.margin_top = Inches(margins); tf.margin_bottom = Inches(margins)
    tf.vertical_anchor = anchor
    for i, line in enumerate(str(value).split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align; p.line_spacing = spacing
        r = p.add_run(); r.text = line
        r.font.name = font; r.font.size = Pt(size); r.font.bold = bold
        r.font.italic = italic; r.font.color.rgb = color
    return box


def header(slide, kicker, title, subtitle=None):
    text(slide, 0.55, 0.28, 10, 0.22, kicker.upper(), size=9, bold=True, color=GREEN)
    text(slide, 0.55, 0.47, 12.2, 0.75, title, size=25, bold=True, color=DARK, spacing=0.95)
    if subtitle:
        text(slide, 0.55, 1.23, 12.1, 0.42, subtitle, size=12, color=GRAY, spacing=1.0)


def footer(slide, num, label="Mapa de horarios, turnos y horas · Malato Gestión · 20/12/2026"):
    text(slide, 0.55, 7.16, 10.5, 0.22, label, size=8, color=GRAY)
    text(slide, 12.25, 7.16, 0.55, 0.22, f"{num:02d}", size=8, color=GRAY, align=PP_ALIGN.RIGHT)


def new_slide(bg=WHITE):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    rect(slide, 0, 0, SW, SH, fill=bg)
    return slide


def box(slide, x, y, w, h, lines, fill=WHITE, line=LINE, color=INK, size=9, bold=False,
        align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.MIDDLE, lw=0.9, rounded=True):
    rect(slide, x, y, w, h, fill=fill, line=line, lw=lw, rounded=rounded, radius=0.08)
    text(slide, x + 0.10, y + 0.04, w - 0.20, h - 0.08, lines, size=size, bold=bold, color=color,
         align=align, anchor=anchor, spacing=0.95)


def arrow(slide, x, y, w=0.28, h=0.26, color=GREEN):
    sh = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid(); sh.fill.fore_color.rgb = color
    sh.line.fill.background(); sh.shadow.inherit = False
    return sh


def down_arrow(slide, x, y, w=0.24, h=0.28, color=AMBER):
    sh = slide.shapes.add_shape(MSO_SHAPE.DOWN_ARROW, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid(); sh.fill.fore_color.rgb = color
    sh.line.fill.background(); sh.shadow.inherit = False
    return sh


def small_tag(slide, x, y, w, label, fill, color=WHITE, size=7.5):
    rect(slide, x, y, w, 0.24, fill=fill, line=None, rounded=True, radius=0.5)
    text(slide, x, y + 0.02, w, 0.19, label, size=size, bold=True, color=color,
         align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)


# ===================================================================== 1 portada
s = new_slide(DARK)
rect(s, 0, 0, SW, SH, fill=DARK)
text(s, 0.8, 0.85, 4.0, 0.3, "MALATO · GESTIÓN", size=10, bold=True, color=BRIGHT)
text(s, 0.8, 1.35, 8.3, 1.65, "Horarios, turnos\ny horas trabajadas", size=39, bold=True, color=CREAM, spacing=0.92)
text(s, 0.8, 3.1, 7.2, 0.9,
     "Mapa del sistema: dónde vive cada dato,\nquién lo usa y dónde hay que cambiar.",
     size=16, color=RGBColor(0xDD, 0xEA, 0xDF), spacing=1.05)
rect(s, 0.8, 4.35, 7.1, 1.15, fill=RGBColor(0x17, 0x4D, 0x36), line=None, rounded=True, radius=0.08)
text(s, 1.05, 4.52, 6.6, 0.8,
     "Hoy no hay una sola verdad: el mismo horario de verano\nestá en cinco sitios. Cambiar uno no cambia los demás.",
     size=14, bold=True, color=CREAM, spacing=1.05)
text(s, 0.8, 6.55, 7.5, 0.3, "20 de diciembre de 2026 · Documento de trabajo", size=10, color=RGBColor(0xA9, 0xC9, 0xB5))
# stack 5 copies
bx, by = 9.15, 1.55
text(s, bx - 0.05, by - 0.45, 3.3, 0.35, "El mismo horario, cinco copias", size=11, bold=True, color=CREAM)
for i, lab in enumerate(["Excel de verano", "datos-semanas.json", "demo-turnos.html", "propuesta-dias-A.html", "app (base64)"]):
    yy = by + i * 0.58
    rect(s, bx + i * 0.12, yy, 3.0, 0.46, fill=RGBColor(0x1B, 0x5A, 0x40), line=RGBColor(0x2E, 0x8A, 0x62), lw=0.8, rounded=True, radius=0.10)
    text(s, bx + i * 0.12 + 0.12, yy + 0.10, 2.7, 0.25, lab, size=9.5, color=CREAM)
text(s, bx, 4.6, 3.2, 0.9, "Y la rotación base\n(PlantillasHorarios.xlsx)\nes otra copia distinta.", size=11, color=RGBColor(0xDD, 0xEA, 0xDF), spacing=1.1)

# ===================================================================== 2 flujo
s = new_slide(WHITE)
header(s, "El mapa general", "De los Excel a la app y a las nóminas.",
       "Cada flecha es un paso manual o un script. Cambiar una caja no cambia automáticamente la siguiente.")
# lane labels
lanes = [
    ("1 · ROTACIÓN\nBASE", 1.78),
    ("2 · VERANO REAL\nY NÓMINAS", 2.98),
    ("3 · TABLA JEFA\n(PROPUESTA A)", 4.18),
    ("4 · HORAS\nREALES", 5.68),
]
for label, y in lanes:
    text(s, 0.35, y + 0.18, 1.15, 0.55, label, size=8.5, bold=True, color=GREEN, spacing=0.95)
# lane 1
box(s, 1.55, 1.78, 2.1, 0.80, "PlantillasHorarios.xlsx\n(rotación base)", fill=BLUE_L, line=BLUE, color=BLUE, size=9)
arrow(s, 3.72, 2.05)
box(s, 4.05, 1.78, 2.5, 0.80, "Copia manual\n.tools/generar-nube.py\nconstantes de turnos", fill=AMBER_L, line=AMBER, color=AMBER, size=8.5)
arrow(s, 6.62, 2.05)
box(s, 6.95, 1.78, 2.55, 0.80, "App · Calendario laboral\nApp · El día (Tienda/Coord)\nDATOS.turnos + turnoDe()", fill=MINT, line=GREEN, color=DARK, size=8.5)
box(s, 9.75, 1.78, 2.9, 0.80, "No alimenta\nJefa Turno ni las nóminas", fill=RED_L, line=RED, color=RED, size=8.5, bold=True)
# lane 2
box(s, 1.55, 2.98, 2.1, 0.80, "horarios-verano-2026\n-anonimizado.xlsx", fill=BLUE_L, line=BLUE, color=BLUE, size=8.5)
arrow(s, 3.72, 3.25)
box(s, 4.05, 2.98, 2.3, 0.80, "extraer-datos.py\n→ datos-semanas.json\n+ demo-turnos.html", fill=AMBER_L, line=AMBER, color=AMBER, size=8)
arrow(s, 6.42, 3.25)
box(s, 6.75, 2.98, 2.25, 0.80, "generar-resumen-mensual.py\n→ resumen-mensual-horas.xlsx", fill=AMBER_L, line=AMBER, color=AMBER, size=8)
arrow(s, 9.07, 3.25)
box(s, 9.4, 2.98, 1.75, 0.80, "generar-pdfs-nominas.py\n→ 5 PDFs/mes + resumen", fill=AMBER_L, line=AMBER, color=AMBER, size=8)
# lane 3
down_arrow(s, 5.0, 3.82, color=AMBER)
box(s, 4.05, 4.18, 2.35, 0.82, "propuesta-dias-A.html\n(16 semanas; sin script\nque la regenere)", fill=AMBER_L, line=AMBER, color=AMBER, size=8.5)
arrow(s, 6.47, 4.47)
box(s, 6.8, 4.18, 2.55, 0.82, "generar-nube.py\nincrusta en base64: A + xlsx + PDFs", fill=AMBER_L, line=AMBER, color=AMBER, size=8.5)
arrow(s, 9.42, 4.47)
box(s, 9.75, 4.18, 2.9, 0.82, "App · Jefa · Turno\n(Tabla A + botones de nóminas)", fill=MINT, line=GREEN, color=DARK, size=8.5)
rect(s, 4.05, 5.10, 8.6, 0.47, fill=RED_L, line=None, rounded=True, radius=0.3)
text(s, 4.18, 5.12, 8.35, 0.43,
     "Las ediciones de la tabla A se guardan en localStorage del navegador: no vuelven al JSON, al Excel, a los PDFs ni al calendario.",
     size=8.1, bold=True, color=RED)
# lane 4
box(s, 1.55, 5.68, 2.5, 0.72, "Servidor: fichajes\n+ /api/fichar", fill=SOFT, line=GRAY, color=INK, size=8.5)
arrow(s, 4.12, 5.91, color=GRAY)
box(s, 4.45, 5.68, 2.3, 0.72, "Sin pantalla\n(sin uso)", fill=RED_L, line=RED, color=RED, size=8.5)
arrow(s, 6.82, 5.91, color=RED)
box(s, 7.15, 5.68, 2.45, 0.72, "Ningún informe\nlo lee", fill=RED_L, line=RED, color=RED, size=8.5)
box(s, 10.0, 5.68, 2.65, 0.72, "Nueva plataforma\nsin módulo de RRHH/turnos", fill=RED_L, line=RED, color=RED, size=8.5, bold=True)
# legend
for i, (lab, col) in enumerate([("Fuente", BLUE), ("Copia / paso manual", AMBER), ("App / runtime", GREEN), ("Hueco / riesgo", RED)]):
    x = 0.55 + i * 2.35
    rect(s, x, 6.62, 0.16, 0.16, fill=col, line=None)
    text(s, x + 0.22, 6.59, 2.0, 0.22, lab, size=8, color=GRAY)
text(s, 9.9, 6.59, 2.9, 0.35, "Leer: cada fila es un mundo distinto;\nno comparten una única fuente.", size=7.8, color=GRAY, align=PP_ALIGN.RIGHT)
footer(s, 2)

# ===================================================================== 3 entidades
s = new_slide(CREAM)
header(s, "Qué es cada cosa", "Entidades, copias y dónde viven.",
       "El modelo tiene seis piezas; hoy cada una se guarda en un sitio distinto.")
# left entity diagram
box(s, 0.55, 1.78, 2.25, 0.62, "Persona\n(puesto + número) · login", fill=BLUE_L, line=BLUE, color=BLUE, size=8.5)
box(s, 3.1, 1.78, 2.6, 0.62, "Contrato\nh/semana · h/año · convenio", fill=BLUE_L, line=BLUE, color=BLUE, size=8.5)
arrow(s, 2.82, 1.98, color=BLUE)
box(s, 0.55, 2.78, 2.25, 0.70, "Patrón / rotación\nA/B/C · S1–S4 · anclas", fill=AMBER_L, line=AMBER, color=AMBER, size=8.5)
box(s, 3.1, 2.78, 2.6, 0.70, "Semana → Día\nfecha · tramos · horas · estado", fill=AMBER_L, line=AMBER, color=AMBER, size=8.5)
arrow(s, 2.82, 3.02, color=AMBER)
box(s, 0.55, 3.78, 2.25, 0.70, "Ausencia\nvacaciones · baja · cubre", fill=AMBER_L, line=AMBER, color=AMBER, size=8.5)
box(s, 3.1, 3.78, 2.6, 0.70, "Festivo\nfijo · Semana Santa", fill=AMBER_L, line=AMBER, color=AMBER, size=8.5)
down_arrow(s, 4.25, 4.5, color=AMBER)
box(s, 0.55, 4.95, 5.15, 0.78, "Resumen mensual → Nómina PDF\npersona × mes · total · DyF · laborables · vacaciones", fill=MINT, line=GREEN, color=DARK, size=8.3)
box(s, 0.55, 6.0, 5.15, 0.62, "Fichaje real · append-only · D-51\nHoy: estado/API del servidor, sin pantalla ni informe.", fill=RED_L, line=RED, color=RED, size=8.3, bold=True)
# right table
rows = [
    ("Entidad", "Dónde vive hoy", "Copias / riesgo"),
    ("Persona y contrato", "RRHH-TURNOS.md + GENTE / PERSONAS en código + claves.json", "Varios sitios; no hay modelo único"),
    ("Rotación base", "PlantillasHorarios.xlsx → copia manual en generar-nube.py → app", "Excel + constantes + app"),
    ("Semana / día real", "datos-semanas.json, demo-turnos.html, propuesta-dias-A.html, app base64", "5 copias del mismo verano"),
    ("Ausencias", "AUSENCIAS (generador) y celdas vac en JSON / A", "2 sitios; se actualizan a mano"),
    ("Festivos", "FESTIVOS_FIJOS / FESTIVOS_2026 (generador) + festivosDe() en la app", "La app y el resumen leen la lista por caminos distintos"),
    ("Horas mensuales", "resumen-mensual-horas.xlsx y PDFs (desde JSON; no desde A ni fichaje)", "2 salidas generadas; no leen la app"),
    ("Fichaje real", "Servidor: fichajes + /api/fichar; sin pantalla ni uso", "Dormido; backend nuevo sin módulo"),
]
tbl = s.shapes.add_table(len(rows), 3, Inches(6.55), Inches(1.78), Inches(6.25), Inches(4.75)).table
tbl.columns[0].width = Inches(1.45)
tbl.columns[1].width = Inches(3.15)
tbl.columns[2].width = Inches(1.65)
for ri, row in enumerate(rows):
    for ci, val in enumerate(row):
        cell = tbl.cell(ri, ci)
        cell.text = val
        cell.margin_left = Inches(0.05); cell.margin_right = Inches(0.04)
        cell.margin_top = Inches(0.03); cell.margin_bottom = Inches(0.03)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.fill.solid()
        cell.fill.fore_color.rgb = DARK if ri == 0 else (WHITE if ri % 2 else MINT)
        for p in cell.text_frame.paragraphs:
            p.line_spacing = 0.92
            for r in p.runs:
                r.font.name = FONT
                r.font.size = Pt(7.5 if ri > 0 else 8)
                r.font.bold = (ri == 0 or ci == 0)
                r.font.color.rgb = CREAM if ri == 0 else (INK if ci != 2 else (RED if ri in (3, 4, 7) else GRAY))
rect(s, 6.55, 6.65, 6.25, 0.34, fill=AMBER_L, line=None, rounded=True, radius=0.3)
text(s, 6.68, 6.69, 6.0, 0.24,
     "La rotación base no es el verano real. La app muestra las dos cosas en pantallas distintas.",
     size=8, bold=True, color=AMBER)
footer(s, 3)

# ===================================================================== 4 matriz
s = new_slide(WHITE)
header(s, "Dónde tocar", "Si quieres cambiar algo, mira esta tabla.",
       "No hay un único punto de cambio: cada cambio tiene su propia ruta y sus propias copias.")
rows = [
    ("Quiero cambiar…", "Fuente que hay que tocar", "Después hay que ejecutar", "Áreas que lo usan", "Criticidad"),
    ("Rotación base\n(A/B/C, S1–S4)", ".tools/generar-nube.py\n(constantes copiadas de PlantillasHorarios.xlsx)", "generar-nube.py\ny desplegar", "Calendario laboral y\nEl día (Tienda/Coord)", "Alta\ndesacople"),
    ("Semana real de verano\n(día, horas, vacaciones)", "Excel de verano → extraer-datos.py\n+ actualizar a mano propuesta-dias-A.html", "resumen → PDFs →\ngenerar-nube.py", "Jefa Turno, nóminas,\nJSON y demo", "CRÍTICA"),
    ("Vacaciones / ausencias", "AUSENCIAS en el generador (calendario)\n+ celdas vac en JSON / A (verano y nóminas)", "resumen → PDFs →\ngenerar-nube.py", "Calendario, Jefa Turno,\nnóminas", "Alta\ndos sitios"),
    ("Festivos", "FESTIVOS_FIJOS / FESTIVOS_2026 (generador)\n+ regla de Semana Santa en la app", "resumen → PDFs →\ngenerar-nube.py", "Calendario, Jefa Turno,\nnóminas", "Alta"),
    ("Alta de trabajadora,\ncontrato u horas anuales", "RRHH-TURNOS.md + listas GENTE / PERSONAS\n+ filas de A + claves.json", "regenerar app\ny resúmenes", "Todo el sistema", "CRÍTICA"),
    ("Reglas de cómputo\n(DyF, convenio, horas anuales)", "RRHH-TURNOS.md / HORAS-ANUALES.md\n+ generar-resumen-mensual.py + lógica de A + app", "PDFs, app y\nrevisar tests", "Nóminas, informes,\nJefa Turno", "CRÍTICA"),
    ("Editar la tabla semanal\ndesde la app (Jefa)", "Nada más: se guarda en localStorage\n(malato.turnos.diasA.v1)", "Ninguna", "Solo ese navegador;\nno llega a JSON, Excel,\nPDFs ni calendario", "TRAMPA"),
    ("Horas realmente\ntrabajadas / fichaje", "Hoy: servidor con fichajes y /api/fichar,\nsin pantalla y sin uso en informes", "Crear pantalla/módulo\ny conectar", "Nóminas legales y\ncómputo anual", "CRÍTICA\nHUECO"),
]
tbl = s.shapes.add_table(len(rows), 5, Inches(0.5), Inches(1.72), Inches(12.3), Inches(4.95)).table
widths = [2.05, 3.75, 2.05, 2.85, 1.6]
for i, w in enumerate(widths):
    tbl.columns[i].width = Inches(w)
for ri, row in enumerate(rows):
    tbl.rows[ri].height = Inches(0.38 if ri == 0 else 0.57)
    for ci, val in enumerate(row):
        cell = tbl.cell(ri, ci)
        cell.text = val
        cell.margin_left = Inches(0.05); cell.margin_right = Inches(0.04)
        cell.margin_top = Inches(0.02); cell.margin_bottom = Inches(0.02)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.fill.solid()
        if ri == 0:
            cell.fill.fore_color.rgb = DARK
        elif ci == 4:
            cell.fill.fore_color.rgb = RED_L if "CRÍTICA" in val else (AMBER_L if "TRAMPA" in val else MINT)
        else:
            cell.fill.fore_color.rgb = WHITE if ri % 2 else CREAM
        for p in cell.text_frame.paragraphs:
            p.line_spacing = 0.88
            for r in p.runs:
                r.font.name = FONT
                r.font.size = Pt(7.7 if ri > 0 else 8.2)
                r.font.bold = (ri == 0 or ci == 0 or ci == 4)
                if ri == 0:
                    r.font.color.rgb = CREAM
                elif ci == 4:
                    r.font.color.rgb = RED if "CRÍTICA" in val else AMBER
                elif ci == 0:
                    r.font.color.rgb = INK
                else:
                    r.font.color.rgb = GRAY
text(s, 0.55, 6.82, 12.1, 0.28,
     "No editar a mano index.html, resumen-mensual-horas.xlsx ni los PDFs: son artefactos generados. Sí se editan las fuentes y A, pero A es una copia manual.",
     size=8.4, color=AMBER, bold=True)
footer(s, 4)

# ===================================================================== 5 criticas
s = new_slide(CREAM)
header(s, "Las áreas críticas", "Lo que más duele si se cambia en un solo sitio.",
       "Criticidad = impacto operativo, legal o de nómina si el dato no está en la fuente correcta.")
cards = [
    ("Nóminas / asesoría", "CRÍTICA", RED, RED_L,
     "Se generan desde datos-semanas.json y los festivos del generador. La tabla A editada en la app no entra. Solo junio–octubre 2026; la Jefa queda fuera.", "Si cambias un día en la app, la nómina no se mueve."),
    ("Jefa · Turno (tabla A)", "CRÍTICA", RED, RED_L,
     "Copia manual de 16 semanas de verano; la app la incrusta. Ediciones locales en localStorage. No hay script que la regenere desde el JSON.", "Lo que edita la Jefa no vuelve al sistema."),
    ("Calendario laboral / El día", "ALTA", AMBER, AMBER_L,
     "Rotación base hardcoded en .tools/generar-nube.py. No refleja el verano real ni la tabla A. Cambiar requiere editar el generador y desplegar.", "La app enseña dos horarios distintos."),
    ("Personas y contratos", "CRÍTICA", RED, RED_L,
     "No hay modelo único: RRHH-TURNOS.md, listas GENTE/PERSONAS, filas de A y claves.json. El saldo anual no se calcula en la app.", "Alta de una persona = tocar varios sitios."),
    ("Fichaje / horas reales", "CRÍTICA · HUECO", RED, RED_L,
     "La pantalla no existe (D-261). El servidor conserva fichajes y /api/fichar; los informes usan horario planificado. El backend nuevo no tiene módulo de RRHH.", "D-51 exige registro de jornada; hoy no se usa."),
    ("Festivos, ausencias y pipeline", "ALTA", AMBER, AMBER_L,
     "Festivos y vacaciones están en dos sitios (generador y JSON/A). El resumen lee los festivos del generador por regex. El orden de regeneración es manual.", "Un cambio olvidado desincroniza todo."),
]
for i, (title, tag, color, bg, desc, foot) in enumerate(cards):
    col, row = i % 3, i // 3
    x = 0.5 + col * 4.12
    y = 1.72 + row * 2.38
    rect(s, x, y, 3.92, 2.18, fill=WHITE, line=color if color == RED else LINE, lw=1.2, rounded=True, radius=0.06)
    rect(s, x + 0.16, y + 0.16, 0.07, 1.85, fill=color, line=None, rounded=True, radius=0.5)
    text(s, x + 0.33, y + 0.14, 3.3, 0.3, title, size=11.5, bold=True, color=DARK)
    small_tag(s, x + 0.33, y + 0.50, 1.55, tag, color)
    text(s, x + 0.33, y + 0.83, 3.3, 0.95, desc, size=7.8, color=INK, spacing=1.05)
    text(s, x + 0.33, y + 1.83, 3.3, 0.26, foot, size=7.6, bold=True, color=color)
footer(s, 5)

# ===================================================================== 6 propuesta
s = new_slide(WHITE)
header(s, "Cómo debería funcionar", "Una fuente, muchas vistas.",
       "La app no debe ser la fuente: debe ser una vista. Si edita, escribe en la fuente.")
# left diagram
box(s, 0.55, 1.72, 2.85, 0.88, "CONFIGURACIÓN\npersonas · contratos · patrones\nfestivos · ausencias · convenio", fill=BLUE_L, line=BLUE, color=BLUE, size=8.3, bold=False)
box(s, 0.55, 2.74, 2.85, 0.72, "PLANIFICACIÓN\nsemanas · días · tramos", fill=BLUE_L, line=BLUE, color=BLUE, size=8.3)
box(s, 0.55, 3.6, 2.85, 0.72, "REGISTRO\nfichaje real · append-only", fill=RED_L, line=RED, color=RED, size=8.3)
for yy in (2.0, 3.14, 4.0):
    arrow(s, 3.5, yy, w=0.35, h=0.28, color=GREEN)
box(s, 3.99, 1.9, 2.55, 2.35, "UNA SOLA FUENTE\ndatos + reglas\n\nJSON o base de datos\n\nnada de copias manuales\nen HTML, Excel o base64", fill=MINT, line=GREEN, color=DARK, size=8.8, bold=False)
arrow(s, 6.62, 3.04, w=0.35, h=0.28)
box(s, 7.05, 1.72, 2.55, 0.84, "App\nCalendario · Mi día\nJefa Turno · avisos", fill=MINT, line=GREEN, color=DARK, size=8.5)
box(s, 7.05, 2.72, 2.55, 0.72, "Nóminas\nExcel · PDF · asesoría", fill=AMBER_L, line=AMBER, color=AMBER, size=8.5)
box(s, 7.05, 3.58, 2.55, 0.72, "Informes\nmensual · anual · cuadrante", fill=BLUE_L, line=BLUE, color=BLUE, size=8.5)
text(s, 7.05, 4.48, 2.55, 0.55, "Todas se generan;\nninguna se edita a mano.", size=8, bold=True, color=GRAY, spacing=1.0)
# right priorities
rect(s, 10.0, 1.72, 2.85, 3.72, fill=CREAM, line=None, rounded=True, radius=0.05)
text(s, 10.18, 1.86, 2.5, 0.25, "PRIORIDADES", size=8.5, bold=True, color=GREEN)
priorities = [
    "Elegir una fuente para la planificación; que A y la app la lean; eliminar la copia manual.",
    "Unificar la rotación base con la planificación real o separarlas con claridad.",
    "Nóminas y PDFs desde la misma fuente; incluir ediciones y meses fuera del verano.",
    "Modelo único de personas, contratos y saldo anual.",
    "Fichaje real (D-51 / D-187) y conectar el informe de horas.",
    "Chequeo automático de coherencia y actualizar la documentación.",
]
for i, item in enumerate(priorities):
    y = 2.12 + i * 0.54
    rect(s, 10.18, y + 0.05, 0.22, 0.22, fill=GREEN, line=None, rounded=True, radius=0.5)
    text(s, 10.18, y + 0.05, 0.22, 0.22, str(i + 1), size=7, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 10.48, y - 0.02, 2.22, 0.52, item, size=7.1, color=INK, spacing=0.86)
# bottom two boxes
rect(s, 0.55, 5.55, 6.6, 0.95, fill=RED_L, line=None, rounded=True, radius=0.06)
text(s, 0.72, 5.62, 6.25, 0.28, "DECISIÓN PENDIENTE", size=8, bold=True, color=RED)
text(s, 0.72, 5.88, 6.25, 0.55,
     "¿El fichaje confirma el turno (D-238) o registra la hora real (D-51)?\nHoy no hay pantalla y los informes usan el horario planificado.",
     size=8.2, color=INK, spacing=1.0)
rect(s, 7.4, 5.55, 5.4, 0.95, fill=AMBER_L, line=None, rounded=True, radius=0.06)
text(s, 7.57, 5.62, 5.05, 0.28, "ORDEN ACTUAL MIENTRAS NO SE CAMBIE", size=8, bold=True, color=AMBER)
text(s, 7.57, 5.88, 5.05, 0.55,
     "Excel → extraer-datos.py → A (manual) → resumen → PDFs →\ngenerar-nube.py → desplegar. No editar index.html ni xlsx/PDF.",
     size=7.6, color=INK, spacing=1.1)
text(s, 0.55, 6.65, 12.1, 0.35,
     "El objetivo no es tener más pantallas: es que un cambio en un turno, una ausencia o un festivo se vea a la vez en el calendario, la tabla de la Jefa y las nóminas.",
     size=8.6, bold=True, color=GRAY, align=PP_ALIGN.CENTER)
footer(s, 6)

prs.save("/home/jon/Harness_aplicaciones/Malatogestion/docs/turnos/ESQUEMA-TURNOS-Y-HORAS-2026-12-20.pptx")
print("PPTX guardado")
