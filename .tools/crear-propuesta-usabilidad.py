"""Genera la propuesta de usabilidad de Malato Gestión (PPTX -> PDF).

Requiere python-pptx (solo para regenerar la presentación):
  python3 -m pip install --target .tools/python-office python-pptx
  PYTHONPATH=.tools/python-office python3 .tools/crear-propuesta-usabilidad.py
"""

from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn

# ------------------------------------------------------------------ palette
INK = RGBColor(0x12, 0x25, 0x1A)
GREEN = RGBColor(0x1E, 0x9A, 0x45)
BRIGHT = RGBColor(0x2E, 0xC2, 0x58)
MINT = RGBColor(0xEF, 0xFA, 0xF2)
CREAM = RGBColor(0xF7, 0xF4, 0xEC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
GRAY = RGBColor(0x5E, 0x6E, 0x63)
LINE = RGBColor(0xD6, 0xED, 0xDD)
AMBER = RGBColor(0xD9, 0x77, 0x06)
RED = RGBColor(0xB3, 0x26, 0x1E)
SOFT = RGBColor(0xEC, 0xEC, 0xE4)
DARK = RGBColor(0x0E, 0x30, 0x24)
FONT = "Calibri"

SW, SH = 13.333, 7.5
prs = Presentation()
prs.slide_width = Inches(SW)
prs.slide_height = Inches(SH)


def rgb(hex_color):
    return RGBColor.from_string(hex_color)


def rect(slide, x, y, w, h, fill=None, line=None, lw=1, rounded=False, radius=0.12):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE,
        Inches(x), Inches(y), Inches(w), Inches(h),
    )
    if rounded:
        try:
            shape.adjustments[0] = radius
        except Exception:
            pass
    if fill is None:
        shape.fill.background()
    else:
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(lw)
    shape.shadow.inherit = False
    return shape


def text(slide, x, y, w, h, value, size=14, bold=False, color=INK,
         align=PP_ALIGN.LEFT, font=FONT, spacing=1.0, anchor=MSO_ANCHOR.TOP,
         italic=False, margins=0.02):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = Inches(margins)
    tf.margin_right = Inches(margins)
    tf.margin_top = Inches(margins)
    tf.margin_bottom = Inches(margins)
    tf.vertical_anchor = anchor
    lines = value.split("\n")
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = spacing
        run = p.add_run()
        run.text = line
        run.font.name = font
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.italic = italic
        run.font.color.rgb = color
    return box


def bullet(slide, x, y, w, value, size=14, color=INK, dot=GREEN):
    rect(slide, x, y + 0.09, 0.09, 0.09, fill=dot, rounded=True, radius=0.5)
    text(slide, x + 0.18, y, w - 0.18, 0.5, value, size=size, color=color)


def footer(slide, number, label="Propuesta de usabilidad · Malato Gestión · Diciembre 2026"):
    text(slide, 0.6, 7.13, 8, 0.25, label, size=8.5, color=GRAY)
    text(slide, 12.1, 7.13, 0.65, 0.25, f"{number:02d}", size=8.5, color=GRAY, align=PP_ALIGN.RIGHT)


def header(slide, kicker, title, subtitle=None):
    text(slide, 0.6, 0.34, 10, 0.25, kicker.upper(), size=9, bold=True, color=GREEN)
    text(slide, 0.6, 0.55, 11.8, 0.85, title, size=25, bold=True, color=DARK)
    if subtitle:
        text(slide, 0.6, 1.42, 11.5, 0.5, subtitle, size=13, color=GRAY, spacing=1.05)


def new_slide(bg=WHITE):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    rect(slide, 0, 0, SW, SH, fill=bg)
    return slide


def tablet(slide, x, y, w, h, label, tone):
    rect(slide, x, y, w, h, fill=WHITE, line=LINE, lw=1, rounded=True, radius=0.06)
    rect(slide, x + 0.06, y + 0.06, w - 0.12, h - 0.12, fill=WHITE, line=None, rounded=True, radius=0.05)
    text(slide, x, y - 0.3, w, 0.22, label, size=10, bold=True, color=tone)


def phone_header(slide, x, y, w, title, subtitle=""):
    rect(slide, x + 0.08, y + 0.08, w - 0.16, 0.55, fill=GREEN, rounded=False)
    text(slide, x + 0.2, y + 0.12, w - 0.4, 0.2, title, size=9.5, bold=True, color=WHITE)
    if subtitle:
        text(slide, x + 0.2, y + 0.34, w - 0.4, 0.2, subtitle, size=7.5, color=WHITE)


def chip(slide, x, y, w, h, label, fill=MINT, color=GREEN, size=8, bold=True):
    rect(slide, x, y, w, h, fill=fill, line=None, rounded=True, radius=0.5)
    text(slide, x, y + 0.01, w, h - 0.02, label, size=size, bold=bold, color=color, align=PP_ALIGN.CENTER,
         anchor=MSO_ANCHOR.MIDDLE)


def card(slide, x, y, w, h, title, sub="", fill=WHITE, line=LINE, title_color=INK, sub_color=GRAY,
         size=9, sub_size=7.5, accent=None, radius=0.10):
    rect(slide, x, y, w, h, fill=fill, line=line, lw=0.8, rounded=True, radius=radius)
    if accent is not None:
        rect(slide, x + 0.1, y + 0.1, 0.07, h - 0.2, fill=accent, rounded=True, radius=0.5)
    text(slide, x + 0.2, y + 0.1, w - 0.3, h - 0.18, title, size=size, bold=True, color=title_color,
         spacing=0.95)
    if sub:
        text(slide, x + 0.2, y + h - 0.3, w - 0.3, 0.22, sub, size=sub_size, color=sub_color)


def pill_nav(slide, x, y, w, items, active=0):
    rect(slide, x, y, w, 0.34, fill=WHITE, line=LINE, lw=0.8, rounded=True, radius=0.4)
    n = len(items)
    step = w / n
    for i, item in enumerate(items):
        text(slide, x + i * step, y + 0.02, step, 0.3, item, size=7, bold=(i == active),
             color=GREEN if i == active else GRAY, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)


def progress(slide, x, y, w, done, total, color=BRIGHT):
    rect(slide, x, y, w, 0.12, fill=WHITE, line=None, rounded=True, radius=0.5)
    rect(slide, x, y, max(0.1, w * done / max(total, 1)), 0.12, fill=color, line=None, rounded=True, radius=0.5)
    text(slide, x, y - 0.2, w, 0.16, f"{done} de {total}", size=7, color=WHITE, align=PP_ALIGN.RIGHT)


def section_label(slide, x, y, w, label, color=GRAY):
    text(slide, x, y, w, 0.2, label.upper(), size=7.5, bold=True, color=color)


# ================================================================== 01 portada
s = new_slide(DARK)
rect(s, 0, 0, SW, SH, fill=DARK)
rect(s, 8.2, -1.2, 6.8, 6.8, fill=rgb("174D36"), rounded=True, radius=0.5)
text(s, 0.8, 1.0, 2.2, 0.3, "MALATO · GESTIÓN", size=10, bold=True, color=BRIGHT)
text(s, 0.8, 1.55, 7.4, 1.8, "Trabajar más fácil,\ngestionar mejor.", size=40, bold=True, color=CREAM, spacing=0.92)
text(s, 0.8, 3.55, 6.9, 0.9, "Propuesta de usabilidad para la tienda:\nmenos menús, una sola pantalla para trabajar\ny la gestión donde no estorba.", size=16, color=rgb("DDEADF"), spacing=1.1)
text(s, 0.8, 6.55, 8, 0.3, "Diciembre 2026 · Documento para la propiedad y el equipo", size=10, color=rgb("A9C9B5"))

# tablet en la portada
tx, ty, tw, th = 8.55, 1.25, 4.0, 5.2
tablet(s, tx, ty, tw, th, "", BRIGHT)
phone_header(s, tx, ty, tw, "Hola", "Tienda · mañana")
text(s, tx + 0.25, ty + 0.78, tw - 0.5, 0.2, "MI DÍA", size=8, bold=True, color=GREEN)
progress(s, tx + 0.25, ty + 1.02, tw - 0.5, 5, 12)
card(s, tx + 0.25, ty + 1.35, tw - 0.5, 0.85, "Reponer fruta y verdura", "Ahora · 15 min · 3 partes", fill=MINT, line=None, accent=GREEN)
card(s, tx + 0.25, ty + 2.3, tw - 0.5, 0.75, "Apuntar el pan", "Después · 5 min", fill=WHITE, line=LINE)
card(s, tx + 0.25, ty + 3.15, tw - 0.5, 0.75, "PEDIR HOY: Cofresa", "Antes de las 11:00", fill=rgb("FFF4E0"), line=None, accent=AMBER)
card(s, tx + 0.25, ty + 4.0, tw - 0.5, 0.75, "Limpiar cámara de pollos", "Más tarde · 6 partes", fill=WHITE, line=LINE)
pill_nav(s, tx + 0.2, ty + th - 0.55, tw - 0.4, ["Hoy", "Pedidos", "Avisos", "Yo"])

# ================================================================== 02 diagnóstico
s = new_slide(CREAM)
header(s, "Lo que hemos visto", "La app hace más cosas.\nLa portada pide más decisiones.",
       "No es un problema de funciones: es un problema de dónde las ponemos.")
stats = [
    ("6 + 6", "botones y avisos\nen la portada", "Tienda y Coordinación"),
    ("224", "tareas descritas\nen la app", "más las que vendrán"),
    ("31 / 59", "proveedores y\nteléfonos", "hoy, por letras"),
    ("0", "pantallas de gestión\nde productos", "pendiente"),
]
for i, (big, label, note) in enumerate(stats):
    x = 0.6 + i * 3.12
    rect(s, x, 1.95, 2.85, 2.0, fill=WHITE, line=LINE, lw=1, rounded=True, radius=0.08)
    text(s, x + 0.2, 2.1, 2.45, 0.7, big, size=34, bold=True, color=GREEN)
    text(s, x + 0.2, 2.8, 2.45, 0.6, label, size=11, color=INK, spacing=0.95)
    text(s, x + 0.2, 3.45, 2.45, 0.3, note, size=8.5, color=GRAY)
text(s, 0.6, 4.35, 12.1, 0.8,
     "Cada función nueva se convierte en un botón o en un aviso. La cocina añadirá otro grupo.\n"
     "Los productos y proveedores crecen, pero no tienen una pantalla de gestión.",
     size=15, color=INK, spacing=1.15)
rect(s, 0.6, 5.55, 12.1, 0.9, fill=MINT, line=None, rounded=True, radius=0.1)
text(s, 0.85, 5.68, 11.6, 0.6,
     "La pregunta no es «¿qué más metemos?», sino «¿qué puede seguir viendo una persona sin perderse?».",
     size=14, bold=True, color=DARK, spacing=1.05)
footer(s, 2)

# ================================================================== 03 fortalezas
s = new_slide(WHITE)
header(s, "Lo que no queremos perder", "La base ya es buena.\nNo hay que empezar de cero.",
       "La propuesta conserva lo que funciona y cambia solo la forma de organizarlo.")
items = [
    ("Botones grandes y claros", "Pensados para tablet y para gente de pie."),
    ("Progreso visible", "«3 de 12» da sensación de avance; no hay que buscar el estado."),
    ("Aviso de guardado", "La persona sabe si se guardó; no adivina."),
    ("Las palabras de la tienda", "Tareas, pan, tahona, encargos: el lenguaje es del negocio."),
    ("El conocimiento documentado", "224 tareas y 295 decisiones son un activo enorme."),
]
for i, (title, desc) in enumerate(items):
    y = 1.9 + i * 0.78
    rect(s, 0.6, y, 0.34, 0.34, fill=MINT, line=None, rounded=True, radius=0.5)
    text(s, 0.6, y + 0.02, 0.34, 0.3, "✓", size=13, bold=True, color=GREEN, align=PP_ALIGN.CENTER,
         anchor=MSO_ANCHOR.MIDDLE)
    text(s, 1.1, y - 0.02, 6.6, 0.3, title, size=13, bold=True, color=INK)
    text(s, 1.1, y + 0.25, 6.6, 0.35, desc, size=10.5, color=GRAY)
rect(s, 8.0, 1.85, 4.7, 4.75, fill=DARK, line=None, rounded=True, radius=0.06)
text(s, 8.3, 2.1, 4.1, 0.3, "LA REGLA", size=9, bold=True, color=BRIGHT)
text(s, 8.3, 2.5, 4.1, 3.1,
     "La complejidad\nde gestión puede\ncrecer.\n\nLo que no puede\ncrecer es lo que\nve la persona que\nentra a trabajar.",
     size=21, bold=True, color=CREAM, spacing=0.95)
text(s, 8.3, 5.85, 4.1, 0.5, "Ese es el filtro de todas las decisiones que vienen.", size=10, color=rgb("A9C9B5"))
footer(s, 3)

# ================================================================== 04 dos superficies
s = new_slide(WHITE)
header(s, "La idea", "Dos superficies, no una lista de funciones.",
       "La operación responde «¿qué hago ahora?». La gestión responde «¿qué quiero cambiar?».")
# Operación
rect(s, 0.6, 1.95, 5.9, 4.55, fill=MINT, line=None, rounded=True, radius=0.05)
text(s, 0.85, 2.05, 5.4, 0.3, "OPERACIÓN · LO QUE SE HACE HOY", size=9, bold=True, color=GREEN)
ops = ["Mi día", "Pedidos de hoy", "Avisos", "Yo / mi turno"]
for i, item in enumerate(ops):
    y = 2.55 + i * 0.72
    rect(s, 0.9, y, 5.3, 0.55, fill=WHITE, line=LINE, lw=0.8, rounded=True, radius=0.15)
    text(s, 1.1, y + 0.08, 4.9, 0.35, item, size=13, bold=True, color=DARK)
text(s, 0.9, 5.6, 5.3, 0.5, "Máximo 5 destinos.\nUna acción principal por tarjeta.", size=10, color=GRAY, spacing=1.05)
# Gestión
rect(s, 6.85, 1.95, 5.9, 4.55, fill=CREAM, line=None, rounded=True, radius=0.05)
text(s, 7.1, 2.05, 5.4, 0.3, "GESTIÓN · LO QUE SE CONFIGURA", size=9, bold=True, color=AMBER)
mgmt = ["Catálogo y precios", "Proveedores", "Pedidos y compras", "Equipo y sombreros", "Reglas e informes"]
for i, item in enumerate(mgmt):
    y = 2.5 + i * 0.62
    rect(s, 7.15, y, 5.3, 0.48, fill=WHITE, line=LINE, lw=0.8, rounded=True, radius=0.15)
    text(s, 7.35, y + 0.07, 4.9, 0.3, item, size=12, color=INK)
text(s, 7.15, 5.75, 5.3, 0.4, "Solo con permiso. Nunca en la portada de operación.", size=10, color=GRAY)
text(s, 0.6, 6.55, 12.1, 0.4, "Añadir un producto o un proveedor no añade un botón: añade una fila en Gestión.",
     size=13, bold=True, color=DARK, align=PP_ALIGN.CENTER)
footer(s, 4)

# ================================================================== 05 entrada
s = new_slide(WHITE)
header(s, "Cambio 1 · Entrada", "Primero quién eres.\nDespués, el sombrero que toca hoy.",
       "La app deja de encerrarte en un puesto fijo; el sombrero se pone y se quita.")
tablet(s, 0.6, 1.95, 5.9, 4.55, "ANTES · puesto + número, sin PIN", AMBER)
phone_header(s, 0.6, 1.85, 5.9, "Tienda Malato", "¿En qué puesto estás?")
text(s, 0.85, 2.65, 5.3, 0.25, "¿EN QUÉ PUESTO ESTÁS?", size=8, bold=True, color=GREEN)
for i, item in enumerate(["Tienda", "Coordinación"]):
    rect(s, 0.85 + i * 2.65, 2.95, 2.4, 0.5, fill=GREEN if i == 0 else WHITE, line=LINE, rounded=True, radius=0.15)
    text(s, 0.85 + i * 2.65, 3.03, 2.4, 0.3, item, size=10, bold=True, color=WHITE if i == 0 else GREEN,
         align=PP_ALIGN.CENTER)
text(s, 0.85, 3.65, 5.3, 0.25, "NÚMERO", size=8, bold=True, color=GREEN)
for i in range(1, 4):
    rect(s, 0.85 + (i - 1) * 1.0, 3.95, 0.75, 0.5, fill=WHITE, line=LINE, rounded=True, radius=0.15)
    text(s, 0.85 + (i - 1) * 1.0, 4.03, 0.75, 0.3, str(i), size=11, bold=True, color=GREEN, align=PP_ALIGN.CENTER)
rect(s, 0.85, 4.75, 5.3, 0.55, fill=GREEN, rounded=True, radius=0.2)
text(s, 0.85, 4.85, 5.3, 0.3, "Entrar", size=12, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
text(s, 0.85, 5.5, 5.3, 0.5, "Hoy no se pide PIN en Tienda ni Coordinación.\nLa Jefa tiene una entrada aparte.", size=9, color=GRAY)

tablet(s, 6.85, 1.95, 5.9, 4.55, "DESPUÉS · persona + PIN + sombrero sugerido", GREEN)
phone_header(s, 6.85, 1.85, 5.9, "Hola", "Turno de mañana · 7:00")
text(s, 7.1, 2.65, 5.3, 0.25, "HOY ENTRAS COMO", size=8, bold=True, color=GREEN)
rect(s, 7.1, 2.95, 5.3, 0.62, fill=MINT, line=None, rounded=True, radius=0.15)
text(s, 7.3, 3.05, 3.6, 0.3, "Tienda", size=14, bold=True, color=DARK)
text(s, 10.2, 3.05, 2.0, 0.3, "Cambiar ›", size=9, bold=True, color=GREEN)
text(s, 7.1, 3.75, 5.3, 0.25, "TU PIN", size=8, bold=True, color=GREEN)
for i in range(4):
    rect(s, 7.1 + i * 0.55, 4.0, 0.42, 0.5, fill=WHITE, line=LINE, rounded=True, radius=0.2)
    text(s, 7.1 + i * 0.55, 4.08, 0.42, 0.3, "•", size=16, bold=True, color=GRAY, align=PP_ALIGN.CENTER)
rect(s, 7.1, 4.8, 5.3, 0.55, fill=GREEN, rounded=True, radius=0.2)
text(s, 7.1, 4.9, 5.3, 0.3, "Entrar", size=12, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
text(s, 7.1, 5.55, 5.3, 0.5, "Un solo login para todas.\nEl sombrero se cambia sin salir.", size=9, color=GRAY)
footer(s, 5)

# ================================================================== 06 Mi día
s = new_slide(CREAM)
header(s, "Cambio 2 · Inicio", "De un menú de funciones a «Mi día».",
       "La portada responde a «¿qué hago ahora?»; las herramientas se buscan, no se recorren.")
tablet(s, 0.6, 1.95, 5.9, 4.55, "ANTES · menú + 6 paneles de aviso", AMBER)
phone_header(s, 0.6, 1.85, 5.9, "Tienda Malato", "Tienda · 7 de diciembre")
for i, item in enumerate(["PEDIR HOY: Cofresa", "PARA ARREGLAR · 2"]):
    rect(s, 0.85, 2.55 + i * 0.38, 5.3, 0.3, fill=rgb("FFF4E0") if i == 0 else rgb("FDECEA"), line=None, rounded=True, radius=0.2)
    text(s, 0.95, 2.58 + i * 0.38, 5.1, 0.2, item, size=7.5, bold=True, color=AMBER if i == 0 else RED)
labels = ["Calendario", "Panes", "Extra", "Mañana", "Tarde", "Cierre"]
for i, lab in enumerate(labels):
    col, row = i % 3, i // 3
    x = 0.85 + col * 1.78
    y = 3.45 + row * 1.18
    rect(s, x, y, 1.6, 1.0, fill=WHITE, line=LINE, rounded=True, radius=0.12)
    rect(s, x + 0.68, y + 0.17, 0.24, 0.24, fill=MINT, line=None, rounded=True, radius=0.5)
    text(s, x + 0.05, y + 0.5, 1.5, 0.3, lab, size=9, bold=True, color=DARK, align=PP_ALIGN.CENTER)
text(s, 0.85, 5.95, 5.3, 0.25, "Cada función nueva = otro botón. La cocina añadirá otro grupo.", size=8.5, color=GRAY)

tablet(s, 6.85, 1.95, 5.9, 4.55, "DESPUÉS · Mi día", GREEN)
phone_header(s, 6.85, 1.85, 5.9, "Hola", "Tienda · mañana")
text(s, 7.1, 2.55, 5.3, 0.2, "AHORA", size=7.5, bold=True, color=GREEN)
card(s, 7.1, 2.78, 2.55, 0.95, "Reponer fruta", "15 min · 3 partes", fill=MINT, line=None, accent=GREEN)
card(s, 9.8, 2.78, 2.55, 0.95, "Apuntar el pan", "5 min", fill=WHITE, line=LINE, accent=BRIGHT)
text(s, 7.1, 3.88, 5.3, 0.2, "DESPUÉS", size=7.5, bold=True, color=GRAY)
for i, lab in enumerate(["Limpiar cámara de pollos · 6 partes", "Reponer bebidas frías", "Revisar charcutería"]):
    rect(s, 7.1, 4.1 + i * 0.32, 5.3, 0.25, fill=WHITE, line=LINE, rounded=True, radius=0.3)
    text(s, 7.2, 4.12 + i * 0.32, 5.1, 0.18, lab, size=7, color=INK)
text(s, 7.1, 5.2, 5.3, 0.2, "AVISOS", size=7.5, bold=True, color=AMBER)
rect(s, 7.1, 5.42, 5.3, 0.32, fill=rgb("FFF4E0"), line=None, rounded=True, radius=0.2)
text(s, 7.2, 5.45, 5.1, 0.2, "PEDIR HOY: Cofresa · antes de las 11:00", size=7.5, bold=True, color=AMBER)
pill_nav(s, 7.1, 5.95, 5.3, ["Hoy", "Pedidos", "Avisos", "Yo"])
footer(s, 6)

# ================================================================== 07 tarea
s = new_slide(WHITE)
header(s, "Cambio 3 · Tarea", "Una tarea, una acción principal.",
       "El gesto de trabajar (marcar hecho) deja de competir con el de gestionar (cambiar, mover, cascada).")
tablet(s, 0.6, 1.95, 5.9, 4.55, "ANTES · la fila lo mezcla todo", AMBER)
phone_header(s, 0.6, 1.85, 5.9, "Mañana", "Tienda · 7 de diciembre")
for i, lab in enumerate(["Frentear y reponer", "Limpiar cámara de pollos", "Apuntar el pan"]):
    y = 2.55 + i * 0.95
    rect(s, 0.85, y, 5.3, 0.8, fill=WHITE, line=LINE, rounded=True, radius=0.08)
    text(s, 1.0, y + 0.1, 4.0, 0.22, lab, size=8.5, bold=True, color=INK)
    text(s, 1.0, y + 0.32, 4.2, 0.18, "3 / 8 partes · nota · quién lo marcó", size=6.5, color=GRAY)
    text(s, 4.7, y + 0.12, 1.3, 0.2, "✎ cambiar", size=7, bold=True, color=AMBER)
    text(s, 4.7, y + 0.38, 1.3, 0.2, "Pasar a otro día ›", size=6.5, color=AMBER)
text(s, 0.85, 5.55, 5.3, 0.4, "Partes, producto, opciones, cascada, «pasar» y «cambiar»\nen la misma fila.", size=8.5, color=GRAY, spacing=1.0)

tablet(s, 6.85, 1.95, 5.9, 4.55, "DESPUÉS · una tarjeta, un botón", GREEN)
phone_header(s, 6.85, 1.85, 5.9, "Limpiar cámara de pollos", "Hoy · bloque de limpieza")
text(s, 7.1, 2.55, 5.3, 0.35, "6 partes · 20 min", size=8, color=GRAY)
for i, lab in enumerate(["Suelo, puerta derecha", "Suelo, puerta izquierda", "Puertas"]):
    y = 2.95 + i * 0.34
    rect(s, 7.1, y, 0.28, 0.24, fill=MINT, line=LINE, rounded=True, radius=0.2)
    text(s, 7.1, y, 0.28, 0.24, "✓" if i == 0 else "", size=7, bold=True, color=GREEN, align=PP_ALIGN.CENTER)
    text(s, 7.5, y - 0.01, 4.6, 0.22, lab, size=8, color=INK)
text(s, 7.1, 4.15, 5.3, 0.2, "GUÍA · foto y pasos", size=7.5, bold=True, color=GREEN)
rect(s, 7.1, 4.38, 5.3, 0.35, fill=MINT, line=None, rounded=True, radius=0.2)
text(s, 7.2, 4.41, 5.1, 0.2, "Ver cómo se hace ›", size=8, bold=True, color=GREEN)
rect(s, 7.1, 4.95, 3.9, 0.55, fill=GREEN, rounded=True, radius=0.2)
text(s, 7.1, 5.05, 3.9, 0.3, "Hecho", size=13, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
rect(s, 11.15, 4.95, 1.25, 0.55, fill=WHITE, line=LINE, rounded=True, radius=0.2)
text(s, 11.15, 5.05, 1.25, 0.3, "⋯", size=14, bold=True, color=GRAY, align=PP_ALIGN.CENTER)
text(s, 7.1, 5.65, 5.3, 0.25, "Reportar problema · solo si hace falta", size=7.5, color=GRAY)
footer(s, 7)

# ================================================================== 08 extra/encargos
s = new_slide(CREAM)
header(s, "Cambio 4 · Lo que surge", "Tres intenciones, un solo sitio.",
       "Tarea extra, encargo y automatización dejan de ser tres pantallas con sus propios botones.")
tablet(s, 0.6, 1.95, 5.9, 4.55, "ANTES · tres puertas y varios paneles", AMBER)
phone_header(s, 0.6, 1.85, 5.9, "Tareas extra", "Tienda · 7 de diciembre")
for i, lab in enumerate(["Nueva tarea extra", "Nuevo encargo", "Nueva cascada"]):
    rect(s, 0.85, 2.6 + i * 0.75, 5.3, 0.55, fill=WHITE, line=LINE, rounded=True, radius=0.12)
    text(s, 1.05, 2.7 + i * 0.75, 4.9, 0.3, lab, size=9.5, bold=True, color=INK)
text(s, 0.85, 5.1, 5.3, 0.6, "Los paneles de plantilla, cascada y edición\nse apilan en la portada.", size=8.5, color=GRAY)
text(s, 0.85, 5.75, 5.3, 0.25, "Hoy hay dos caminos para lo mismo.", size=7.5, color=AMBER)

tablet(s, 6.85, 1.95, 5.9, 4.55, "DESPUÉS · un «+» con tres tarjetas", GREEN)
phone_header(s, 6.85, 1.85, 5.9, "¿Qué quieres añadir?", "Hoy · 7 de diciembre")
opts = [
    ("Tarea extra", "Urgente, para arreglar o para otro día", GREEN),
    ("Encargo", "Producto, cliente, día y aviso de pedir", GREEN),
    ("Automatizar", "Cuando se haga esto, crear aquello (coordinación)", AMBER),
]
for i, (title, desc, color) in enumerate(opts):
    y = 2.55 + i * 1.08
    rect(s, 7.1, y, 5.3, 0.9, fill=WHITE, line=LINE, rounded=True, radius=0.1)
    rect(s, 7.22, y + 0.12, 0.08, 0.66, fill=color, rounded=True, radius=0.5)
    text(s, 7.45, y + 0.12, 4.7, 0.25, title, size=10.5, bold=True, color=DARK)
    text(s, 7.45, y + 0.4, 4.7, 0.4, desc, size=7.5, color=GRAY)
text(s, 7.1, 5.85, 5.3, 0.25, "Un formulario, tres intenciones. La cascada, detrás.", size=8, color=GRAY)
footer(s, 8)

# ================================================================== 09 pedidos/proveedores
s = new_slide(WHITE)
header(s, "Cambio 5 · Pedidos y proveedores", "El día manda; la agenda se busca.",
       "Hoy los proveedores se recorren por letras. Mañana se buscan y se ve solo lo que toca pedir.")
tablet(s, 0.6, 1.95, 5.9, 4.55, "ANTES · por letras, 31 proveedores", AMBER)
phone_header(s, 0.6, 1.85, 5.9, "Llamadas", "Proveedores")
letters = ["A", "B", "C", "D", "E", "F", "G", "H"]
for i, letter in enumerate(letters):
    rect(s, 0.85 + (i % 8) * 0.66, 2.55, 0.56, 0.36, fill=WHITE, line=LINE, rounded=True, radius=0.2)
    text(s, 0.85 + (i % 8) * 0.66, 2.59, 0.56, 0.25, letter, size=8, bold=True, color=GREEN, align=PP_ALIGN.CENTER)
for i, (name, phone) in enumerate([("Cadagua · 15:00", "94 4·· ··"), ("Cofresa · 11:00", "94 4·· ··"), ("Digasa · 13:00", "94 4·· ··")]):
    y = 3.15 + i * 0.6
    rect(s, 0.85, y, 5.3, 0.48, fill=WHITE, line=LINE, rounded=True, radius=0.1)
    text(s, 1.0, y + 0.08, 3.8, 0.25, name, size=8.5, bold=True, color=INK)
    text(s, 4.8, y + 0.08, 1.2, 0.25, "Llamar", size=8, bold=True, color=GREEN, align=PP_ALIGN.RIGHT)
text(s, 0.85, 5.25, 5.3, 0.6, "31 proveedores y 59 teléfonos.\nLa respuesta se apunta después de llamar.", size=8.5, color=GRAY)

tablet(s, 6.85, 1.95, 5.9, 4.55, "DESPUÉS · Pedidos de hoy", GREEN)
phone_header(s, 6.85, 1.85, 5.9, "Pedidos de hoy", "Jueves · 7 de diciembre")
rect(s, 7.1, 2.55, 5.3, 0.32, fill=MINT, line=None, rounded=True, radius=0.2)
text(s, 7.2, 2.58, 5.1, 0.2, "🔍 Buscar proveedor o producto", size=7.5, color=GRAY)
orders = [
    ("Cofresa", "Pedir antes de 11:00 · 2 líneas", "Llamar", AMBER),
    ("Digasa", "Pedido de planta · cerrar hoy", "Abrir", GREEN),
    ("Cadagua", "Confirmar entrega · 15:00", "Hecho", SOFT),
]
for i, (name, desc, action, color) in enumerate(orders):
    y = 3.0 + i * 0.78
    rect(s, 7.1, y, 5.3, 0.65, fill=WHITE, line=LINE, rounded=True, radius=0.1)
    text(s, 7.25, y + 0.08, 2.8, 0.22, name, size=9, bold=True, color=INK)
    text(s, 7.25, y + 0.3, 3.4, 0.22, desc, size=6.8, color=GRAY)
    rect(s, 10.75, y + 0.12, 1.45, 0.38, fill=color, rounded=True, radius=0.2)
    text(s, 10.75, y + 0.18, 1.45, 0.24, action, size=7.5, bold=True, color=WHITE if color != SOFT else INK,
         align=PP_ALIGN.CENTER)
text(s, 7.1, 5.45, 5.3, 0.3, "Proveedores, productos y horarios: en Gestión.", size=8, bold=True, color=GREEN)
footer(s, 9)

# ================================================================== 10 productos
s = new_slide(CREAM)
header(s, "Nueva página · Gestión de productos", "Los datos crecen detrás.\nLa operación no se entera.",
       "Una tabla para buscar, dar de alta y actualizar; no un desplegable más en la pantalla de tienda.")
rect(s, 0.6, 1.95, 12.1, 4.55, fill=WHITE, line=LINE, lw=1, rounded=True, radius=0.03)
text(s, 0.85, 2.0, 5, 0.25, "CATÁLOGO · todos los productos", size=9, bold=True, color=GREEN)
rect(s, 0.85, 2.35, 4.2, 0.36, fill=MINT, line=None, rounded=True, radius=0.2)
text(s, 0.98, 2.39, 3.9, 0.22, "🔍 Buscar por nombre, EAN o proveedor", size=7.5, color=GRAY)
rect(s, 9.9, 2.35, 2.55, 0.36, fill=GREEN, rounded=True, radius=0.2)
text(s, 9.9, 2.41, 2.55, 0.22, "+ Alta rápida", size=8, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
cols = [("Producto", 0.9, 3.1), ("Proveedor", 4.3, 1.8), ("Precio", 6.4, 1.0), ("Stock", 7.6, 0.9), ("Estado", 8.7, 1.0)]
for label, x, w in cols:
    text(s, x, 2.9, w, 0.2, label.upper(), size=6.5, bold=True, color=GRAY)
rows = [
    ("Leche entera 1 L", "Digasa", "1,25 €", "24", "Activo"),
    ("Pan de Zuaza", "Zuaza", "2,80 €", "6", "Activo"),
    ("Pollo asado", "Caserío", "6,50 €", "—", "Activo"),
    ("AL28", "Suministros", "12,90 €", "3", "Bajo"),
    ("Fairy", "Suministros", "3,10 €", "—", "Activo"),
]
for i, row in enumerate(rows):
    y = 3.2 + i * 0.48
    rect(s, 0.85, y, 11.55, 0.38, fill=WHITE if i % 2 == 0 else rgb("FBFCFA"), line=None)
    for (label, x, w), value in zip(cols, row):
        color = AMBER if value == "Bajo" else INK
        text(s, x, y + 0.09, w, 0.22, value, size=7.5, color=color, bold=(label == "Producto"))
text(s, 0.85, 5.85, 11.5, 0.35, "Importar CSV · historial de precios · proveedor preferente · stock mínimo · foto y EAN",
     size=8.5, color=GRAY)
text(s, 0.6, 6.55, 12.1, 0.4, "Los productos, proveedores y precios viven en Gestión. La tienda solo ve lo que necesita para hoy.",
     size=12, bold=True, color=DARK, align=PP_ALIGN.CENTER)
footer(s, 10)

# ================================================================== 11 cocina
s = new_slide(WHITE)
header(s, "Cocina", "Su propio «Mi día», no otro menú.",
       "La cocina es un sombrero, no un cuarto grupo de botones. Necesita su día y sus guías.")
tablet(s, 0.6, 1.95, 5.9, 4.55, "COCINA · el día y el asador", GREEN)
phone_header(s, 0.6, 1.85, 5.9, "Hola", "Cocina · mañana")
text(s, 0.85, 2.55, 5.3, 0.2, "AHORA", size=7.5, bold=True, color=GREEN)
card(s, 0.85, 2.78, 5.3, 0.78, "Pollo · 2,5 h", "Meter a las 11:00 · 12 ud", fill=MINT, line=None, accent=GREEN)
text(s, 0.85, 3.7, 5.3, 0.2, "DESPUÉS", size=7.5, bold=True, color=GRAY)
for i, (t, d) in enumerate([("Codillo · 2 h", "A las 12:00"), ("Costilla · 2 h + reposo", "Dos opciones"), ("Patatas · 30 min", "Sin gluten")]):
    rect(s, 0.85, 3.92 + i * 0.38, 5.3, 0.3, fill=WHITE, line=LINE, rounded=True, radius=0.2)
    text(s, 0.98, 3.95 + i * 0.38, 3.0, 0.22, t, size=7.5, bold=True, color=INK)
    text(s, 4.2, 3.95 + i * 0.38, 1.8, 0.22, d, size=6.8, color=GRAY, align=PP_ALIGN.RIGHT)
rect(s, 0.85, 5.35, 5.3, 0.42, fill=MINT, line=None, rounded=True, radius=0.2)
text(s, 0.95, 5.42, 5.1, 0.25, "📖 Instrucciones del asador", size=8, bold=True, color=GREEN)
text(s, 0.85, 5.9, 5.3, 0.25, "Sin menú nuevo. Las guías, dentro de la tarea.", size=7.5, color=GRAY)
rect(s, 6.85, 1.95, 5.9, 4.55, fill=CREAM, line=None, rounded=True, radius=0.05)
text(s, 7.1, 2.1, 5.3, 0.3, "LO QUE CAMBIA PARA COCINA", size=9, bold=True, color=AMBER)
for i, item in enumerate([
    "Entra como cualquier persona, con su sombrero.",
    "Ve su día y sus guías, no los menús de tienda.",
    "El asador y los tiempos, dentro de la tarea.",
    "Reporta un problema sin salir de su día.",
    "No necesita aprender la app entera.",
]):
    bullet(s, 7.1, 2.55 + i * 0.5, 5.2, item, size=9.5, color=INK, dot=GREEN)
text(s, 7.1, 5.35, 5.3, 0.7, "La cocina es la prueba de que el modelo\nde sombreros funciona para crecer.",
     size=11, bold=True, color=DARK, spacing=1.05)
footer(s, 11)

# ================================================================== 12 navegación
s = new_slide(CREAM)
header(s, "Navegación", "Nunca más de cinco destinos.\nLo demás, se busca.",
       "La barra inferior cambia por rol; el número de sitios a los que ir no crece.")
roles = [
    ("TIENDA", ["Hoy", "Pedidos", "Avisos", "Yo"], 4),
    ("COORDINACIÓN", ["Hoy", "Pedidos", "Avisos", "Gestión", "Yo"], 5),
    ("GERENCIA", ["Hoy", "Gestión", "Avisos", "Yo"], 4),
    ("COCINA", ["Hoy", "Avisos", "Yo"], 3),
]
for i, (role, items, count) in enumerate(roles):
    x = 0.6 + i * 3.1
    rect(s, x, 1.95, 2.85, 3.55, fill=WHITE, line=LINE, lw=1, rounded=True, radius=0.06)
    text(s, x + 0.2, 2.1, 2.45, 0.25, role, size=9, bold=True, color=GREEN)
    text(s, x + 0.2, 2.35, 2.45, 0.4, f"{count} destinos", size=18, bold=True, color=DARK)
    for j, item in enumerate(items):
        y = 2.95 + j * 0.42
        rect(s, x + 0.2, y, 2.45, 0.3, fill=MINT if j == 0 else WHITE, line=LINE, rounded=True, radius=0.2)
        text(s, x + 0.3, y + 0.04, 2.2, 0.2, item, size=8, bold=(j == 0), color=GREEN if j == 0 else INK)
text(s, 0.6, 5.7, 12.1, 0.3, "Si una función no cabe en 5 destinos, no es un destino: es una acción dentro de otro.",
     size=13, bold=True, color=DARK, align=PP_ALIGN.CENTER)
text(s, 0.6, 6.15, 12.1, 0.4, "Gestión es un destino de Gerencia/Coordinación; nunca aparece en la barra de Tienda o Cocina.",
     size=10, color=GRAY, align=PP_ALIGN.CENTER)
footer(s, 12)

# ================================================================== 13 piloto
s = new_slide(WHITE)
header(s, "Cómo lo probamos", "Un piloto pequeño, en paralelo, sin riesgo.",
       "No se cambia la app de golpe. Se prueba «Mi día» con tres personas durante dos semanas.")
steps = [
    ("1 · Antes", "Medimos 5 tareas reales:\ntoques, tiempo y errores.", "Semana 0"),
    ("2 · Prototipo", "Enseñamos «Mi día» en papel\ny lo probamos con 3 personas.", "Semanas 1–2"),
    ("3 · Piloto", "La tienda usa «Mi día» en paralelo;\nla app actual sigue disponible.", "Semanas 3–4"),
    ("4 · Decisión", "Comparamos, ajustamos y decidimos\nqué se migra después.", "Semana 5"),
]
for i, (title, desc, when) in enumerate(steps):
    x = 0.6 + i * 3.1
    rect(s, x, 1.95, 2.85, 3.2, fill=CREAM if i % 2 == 0 else MINT, line=None, rounded=True, radius=0.06)
    text(s, x + 0.2, 2.1, 2.45, 0.3, title, size=12, bold=True, color=DARK)
    text(s, x + 0.2, 2.55, 2.45, 1.5, desc, size=9, color=INK, spacing=1.05)
    text(s, x + 0.2, 4.2, 2.45, 0.3, f"Salida: {['línea base', 'lista de fricciones', 'uso real', 'decisión'][i]}", size=7.5, color=GREEN)
    text(s, x + 0.2, 4.65, 2.45, 0.25, when, size=8, bold=True, color=GREEN)
rect(s, 0.6, 5.45, 12.1, 0.95, fill=DARK, line=None, rounded=True, radius=0.08)
text(s, 0.85, 5.58, 11.6, 0.65,
     "Riesgo controlado: no se retira nada, no se migran datos, no se cambia la forma de cobrar.\n"
     "Solo se prueba si la nueva portada reduce el esfuerzo de las personas.",
     size=11, color=CREAM, spacing=1.1)
footer(s, 13)

# ================================================================== 14 métricas
s = new_slide(CREAM)
header(s, "Cómo medimos", "Si no baja el esfuerzo, no vale.",
       "Tres números sencillos, medidos antes y después del piloto.")
metrics = [
    ("Toques por tarea", "Hoy: por medir", "Objetivo: ≤ 2", "El gesto de marcar y resolver."),
    ("Tiempo hasta completar", "Hoy: variable", "Objetivo: −20 %", "En una tarea estándar y con partes."),
    ("Avisos ignorados", "Hoy: varios banners", "Objetivo: < 1 por turno", "Una bandeja, un aviso prioritario."),
]
for i, (title, now, goal, desc) in enumerate(metrics):
    x = 0.6 + i * 4.05
    rect(s, x, 1.95, 3.75, 2.5, fill=WHITE, line=LINE, lw=1, rounded=True, radius=0.06)
    text(s, x + 0.25, 2.15, 3.25, 0.3, title, size=12, bold=True, color=DARK)
    text(s, x + 0.25, 2.7, 3.25, 0.3, now, size=10, color=GRAY)
    text(s, x + 0.25, 3.05, 3.25, 0.45, goal, size=20, bold=True, color=GREEN)
    text(s, x + 0.25, 3.75, 3.25, 0.5, desc, size=8.5, color=GRAY, spacing=1.0)
text(s, 0.6, 4.8, 12.1, 0.35, "Además: tiempo de formación de una persona nueva (< 30 min) y una encuesta de 3 preguntas.",
     size=11, color=INK)
rect(s, 0.6, 5.45, 12.1, 0.9, fill=MINT, line=None, rounded=True, radius=0.08)
text(s, 0.85, 5.58, 11.6, 0.6,
     "El objetivo no es que la app haga más cosas. Es que la persona que entra a las 7:00 sepa qué hacer sin pensar en la app.",
     size=12, bold=True, color=DARK, spacing=1.05)
footer(s, 14)

# ================================================================== 15 plan
s = new_slide(WHITE)
header(s, "Plan de 90 días", "Primero lo que se ve.\nDespués, lo que se migra.",
       "Una secuencia corta para no volver a llenar la pantalla mientras se construye.")
phases = [
    ("0–2", "Decidir", "Un solo producto.\nPresupuesto de 5 destinos.\n3 personas piloto.", GREEN),
    ("3–4", "Prototipo", "«Mi día», entrada y tarea.\nPrueba con 3 personas.", GREEN),
    ("5–8", "Construir", "Mi día + tarea + pedidos.\nCatálogo y proveedores en Gestión.", AMBER),
    ("9–12", "Piloto y decidir", "2 semanas en paralelo.\nMedir y ajustar.", AMBER),
]
for i, (when, title, desc, color) in enumerate(phases):
    x = 0.6 + i * 3.12
    rect(s, x, 1.95, 2.85, 3.8, fill=WHITE, line=LINE, lw=1, rounded=True, radius=0.06)
    rect(s, x, 1.95, 2.85, 0.12, fill=color, rounded=False)
    text(s, x + 0.2, 2.2, 2.45, 0.3, f"SEMANA {when}", size=8, bold=True, color=color)
    text(s, x + 0.2, 2.55, 2.45, 0.4, title, size=15, bold=True, color=DARK)
    text(s, x + 0.2, 3.1, 2.45, 1.2, desc, size=9, color=INK, spacing=1.05)
    text(s, x + 0.2, 4.55, 2.45, 0.3, f"Salida: {['decisión', 'prototipo', 'piloto listo', 'informe'][i]}", size=7.5, color=GREEN)
text(s, 0.6, 6.0, 12.1, 0.35, "No se migra una función si antes no está cubierta por «Mi día» o por Gestión.",
     size=12, bold=True, color=DARK, align=PP_ALIGN.CENTER)
text(s, 0.6, 6.4, 12.1, 0.3, "No se añade un destino sin quitar o fusionar otro.",
     size=11, color=GRAY, align=PP_ALIGN.CENTER)
footer(s, 15)

# ================================================================== 16 cierre
s = new_slide(DARK)
rect(s, 0, 0, SW, SH, fill=DARK)
text(s, 0.8, 1.0, 2.2, 0.3, "MALATO · GESTIÓN", size=10, bold=True, color=BRIGHT)
text(s, 0.8, 1.55, 10.8, 1.6, "Para decidir, no para\nseguir añadiendo.", size=38, bold=True, color=CREAM, spacing=0.95)
text(s, 0.8, 3.35, 9.6, 0.9, "La propuesta cabe en tres decisiones:", size=15, color=rgb("DDEADF"))
decisions = [
    "1 · Elegir un solo producto y congelar los menús nuevos.",
    "2 · Aprobar el piloto de «Mi día» con 3 personas durante 2 semanas.",
    "3 · Nombrar a las 3 personas y fijar la fecha de inicio.",
]
for i, item in enumerate(decisions):
    text(s, 0.8, 3.95 + i * 0.5, 10.8, 0.4, item, size=14, color=CREAM, bold=(i == 0))
text(s, 0.8, 6.4, 10.8, 0.3, "Gracias · Diciembre 2026 · Documento de trabajo", size=10, color=rgb("A9C9B5"))

prs.save("/home/jon/Harness_aplicaciones/Malatogestion/docs/auditoria/PROPUESTA-USABILIDAD-MALATO-2026-12.pptx")
print("PPTX guardado")
