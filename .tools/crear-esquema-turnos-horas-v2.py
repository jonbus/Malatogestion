# -*- coding: utf-8 -*-
"""Mapa actualizado de turnos, horarios y horas trabajadas (2026-2027)."""
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

INK = RGBColor(0x12, 0x25, 0x1A); GREEN = RGBColor(0x1E, 0x9A, 0x45); BRIGHT = RGBColor(0x2E, 0xC2, 0x58)
MINT = RGBColor(0xEF, 0xFA, 0xF2); CREAM = RGBColor(0xF7, 0xF4, 0xEC); WHITE = RGBColor(0xFF, 0xFF, 0xFF)
GRAY = RGBColor(0x5E, 0x6E, 0x63); LINE = RGBColor(0xD6, 0xED, 0xDD); AMBER = RGBColor(0xD9, 0x77, 0x06)
AMBER_L = RGBColor(0xFF, 0xF3, 0xDF); RED = RGBColor(0xB3, 0x26, 0x1E); RED_L = RGBColor(0xFD, 0xEC, 0xEA)
BLUE = RGBColor(0x1E, 0x6F, 0xA8); BLUE_L = RGBColor(0xE8, 0xF2, 0xFA); DARK = RGBColor(0x0E, 0x30, 0x24)
FONT = "Calibri"; SW, SH = 13.333, 7.5
prs = Presentation(); prs.slide_width = Inches(SW); prs.slide_height = Inches(SH)


def rect(s, x, y, w, h, fill=None, line=None, lw=1, rounded=False, radius=0.08):
    sh = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE,
                            Inches(x), Inches(y), Inches(w), Inches(h))
    if rounded:
        try: sh.adjustments[0] = radius
        except Exception: pass
    if fill is None: sh.fill.background()
    else: sh.fill.solid(); sh.fill.fore_color.rgb = fill
    if line is None: sh.line.fill.background()
    else: sh.line.color.rgb = line; sh.line.width = Pt(lw)
    sh.shadow.inherit = False
    return sh


def text(s, x, y, w, h, value, size=12, bold=False, color=INK, align=PP_ALIGN.LEFT,
         spacing=1.0, anchor=MSO_ANCHOR.TOP, italic=False):
    box = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame; tf.clear(); tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Inches(0.02)
    tf.vertical_anchor = anchor
    for i, line in enumerate(str(value).split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align; p.line_spacing = spacing
        r = p.add_run(); r.text = line
        r.font.name = FONT; r.font.size = Pt(size); r.font.bold = bold; r.font.italic = italic
        r.font.color.rgb = color
    return box


def header(s, kicker, title, subtitle=None):
    text(s, 0.55, 0.28, 10, 0.22, kicker.upper(), size=9, bold=True, color=GREEN)
    text(s, 0.55, 0.47, 12.2, 0.75, title, size=25, bold=True, color=DARK, spacing=0.95)
    if subtitle: text(s, 0.55, 1.23, 12.1, 0.42, subtitle, size=12, color=GRAY)


def footer(s, num):
    text(s, 0.55, 7.16, 10.5, 0.22, "Mapa de horarios, turnos y horas · Malato Gestión · 20/12/2026", size=8, color=GRAY)
    text(s, 12.25, 7.16, 0.55, 0.22, f"{num:02d}", size=8, color=GRAY, align=PP_ALIGN.RIGHT)


def new_slide(bg=WHITE):
    s = prs.slides.add_slide(prs.slide_layouts[6]); rect(s, 0, 0, SW, SH, fill=bg); return s


def box(s, x, y, w, h, lines, fill=WHITE, line=LINE, color=INK, size=9, bold=False, align=PP_ALIGN.LEFT, lw=0.9):
    rect(s, x, y, w, h, fill=fill, line=line, lw=lw, rounded=True, radius=0.08)
    text(s, x + 0.10, y + 0.04, w - 0.20, h - 0.08, lines, size=size, bold=bold, color=color,
         align=align, anchor=MSO_ANCHOR.MIDDLE, spacing=0.95)


def arrow(s, x, y, w=0.28, h=0.26, color=GREEN):
    sh = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid(); sh.fill.fore_color.rgb = color; sh.line.fill.background(); sh.shadow.inherit = False
    return sh


def down(s, x, y, w=0.24, h=0.28, color=AMBER):
    sh = s.shapes.add_shape(MSO_SHAPE.DOWN_ARROW, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid(); sh.fill.fore_color.rgb = color; sh.line.fill.background(); sh.shadow.inherit = False
    return sh


def tag(s, x, y, w, label, fill, color=WHITE, size=7.5):
    rect(s, x, y, w, 0.24, fill=fill, line=None, rounded=True, radius=0.5)
    text(s, x, y + 0.02, w, 0.19, label, size=size, bold=True, color=color, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)


# 1 portada
s = new_slide(DARK); rect(s, 0, 0, SW, SH, fill=DARK)
text(s, 0.8, 0.85, 4.0, 0.3, "MALATO · GESTIÓN", size=10, bold=True, color=BRIGHT)
text(s, 0.8, 1.35, 8.6, 1.65, "Horarios, turnos\ny horas trabajadas", size=39, bold=True, color=CREAM, spacing=0.92)
text(s, 0.8, 3.08, 7.5, 0.8, "Mapa actualizado · 2026-2027", size=21, bold=True, color=BRIGHT)
text(s, 0.8, 3.65, 7.2, 0.75, "Ya hay un estado central: borrador, publicación e historial.\nEl calendario, el JSON y las nóminas leen de ahí.", size=14, color=RGBColor(0xDD, 0xEA, 0xDF), spacing=1.05)
rect(s, 0.8, 4.7, 7.1, 1.1, fill=RGBColor(0x17, 0x4D, 0x36), line=None, rounded=True, radius=0.08)
text(s, 1.05, 4.85, 6.6, 0.8, "2026: 53 semanas (rotación + verano real)\n2027: 53 semanas (rotación + festivos)", size=13, bold=True, color=CREAM, spacing=1.08)
text(s, 0.8, 6.5, 7.5, 0.3, "20 de diciembre de 2026 · Documento actualizado", size=10, color=RGBColor(0xA9, 0xC9, 0xB5))
# right stack
text(s, 9.15, 1.1, 3.3, 0.35, "Lo que ha cambiado", size=11, bold=True, color=CREAM)
items = ["Estado central en Cloudflare KV", "Borrador automático", "Publicar con confirmación", "Historial con autor y fecha", "Cuadrante 2026-2027", "Excel y PDF de 12 meses 2026"]
for i, lab in enumerate(items):
    yy = 1.55 + i * 0.62
    rect(s, 9.15 + (i % 2) * 0.1, yy, 3.0, 0.46, fill=RGBColor(0x1B, 0x5A, 0x40), line=RGBColor(0x2E, 0x8A, 0x62), lw=0.8, rounded=True, radius=0.1)
    text(s, 9.28, yy + 0.1, 2.75, 0.24, lab, size=9.2, color=CREAM)

# 2 flujo
s = new_slide(WHITE)
header(s, "El mapa actual", "De la tabla de la Jefa al calendario, el JSON y las nóminas.",
       "Lo que edita la Jefa ya no se queda en su navegador. Cada fila es un camino real.")
# lane labels
lanes = [("1 · BASE", 1.78), ("2 · EDICIÓN\nY PUBLICACIÓN", 2.95), ("3 · CONSUMO", 4.25), ("4 · NÓMINAS\n2026", 5.62)]
for label, y in lanes:
    text(s, 0.35, y + 0.14, 1.2, 0.55, label, size=8.3, bold=True, color=GREEN, spacing=0.95)
# lane 1
box(s, 1.55, 1.78, 2.2, 0.85, "Bases 2026 y 2027\nrotación + verano 2026\n+ festivos", fill=BLUE_L, line=BLUE, color=BLUE, size=8.2)
arrow(s, 3.82, 2.05)
box(s, 4.15, 1.95, 2.7, 0.9, "construir-cuadrante.py\n2026 + 2027 + vista 105 semanas", fill=AMBER_L, line=AMBER, color=AMBER, size=8.5)
arrow(s, 6.92, 2.05)
box(s, 7.25, 1.78, 2.7, 0.82, "Tabla A\n105 semanas · base + ediciones", fill=MINT, line=GREEN, color=DARK, size=8.5)
arrow(s, 10.02, 2.05)
box(s, 10.35, 1.78, 2.35, 0.82, "App\nJefa · Turno", fill=MINT, line=GREEN, color=DARK, size=8.5)
# lane 2
box(s, 1.55, 2.95, 2.5, 0.8, "Jefa edita una casilla\nborrador automático", fill=AMBER_L, line=AMBER, color=AMBER, size=8.5)
arrow(s, 4.15, 3.2)
box(s, 4.5, 2.95, 2.35, 0.8, "POST /api/turnos/borrador\nse guarda cada cambio", fill=AMBER_L, line=AMBER, color=AMBER, size=8.3)
arrow(s, 6.95, 3.2)
box(s, 7.3, 2.95, 2.25, 0.8, "Publicar…\nconfirmación de Jefa", fill=AMBER_L, line=AMBER, color=AMBER, size=8.3)
arrow(s, 9.62, 3.2)
box(s, 9.95, 2.95, 2.7, 0.8, "KV turnos\npublicado + historial", fill=MINT, line=GREEN, color=DARK, size=8.3)
# lane 3
down(s, 4.65, 3.82, color=GREEN)
box(s, 1.55, 4.28, 2.7, 0.85, "App · Calendario laboral\nApp · El día\n/ api/turnos", fill=MINT, line=GREEN, color=DARK, size=8.4)
box(s, 4.45, 4.28, 2.8, 0.85, "Calendario y El día\npintan la versión publicada", fill=MINT, line=GREEN, color=DARK, size=8.4)
box(s, 7.45, 4.28, 2.5, 0.85, "Misma base\npara 2026 y 2027", fill=MINT, line=GREEN, color=DARK, size=8.4)
box(s, 10.15, 4.28, 2.55, 0.85, "2027: agenda y tabla\nNóminas 2027: pendientes", fill=AMBER_L, line=AMBER, color=AMBER, size=8.3)
# lane 4
box(s, 1.55, 5.62, 2.75, 0.8, "publicar-turnos.py\nlee /api/turnos", fill=BLUE_L, line=BLUE, color=BLUE, size=8.4)
arrow(s, 4.42, 5.88)
box(s, 4.75, 5.62, 2.8, 0.8, "datos-publicados-2026.json\n(base 2026 + ediciones)", fill=BLUE_L, line=BLUE, color=BLUE, size=8.2)
arrow(s, 7.67, 5.88)
box(s, 8.0, 5.62, 2.45, 0.8, "Excel + 12 PDF\nformato actual", fill=AMBER_L, line=AMBER, color=AMBER, size=8.3)
arrow(s, 10.55, 5.88)
box(s, 10.88, 5.62, 1.85, 0.8, "App\nincrusta los ficheros", fill=MINT, line=GREEN, color=DARK, size=8.2)
# legend
for i, (lab, col) in enumerate([("Fuente", BLUE), ("Copia / proceso", AMBER), ("App / estado central", GREEN), ("Pendiente", RED)]):
    x = 0.55 + i * 2.35; rect(s, x, 6.67, 0.16, 0.16, fill=col, line=None); text(s, x + 0.22, 6.64, 2.0, 0.22, lab, size=8, color=GRAY)
text(s, 9.9, 6.62, 2.9, 0.35, "El Action de GitHub es opcional:\nsin secretos, se lanza a mano.", size=7.8, color=GRAY, align=PP_ALIGN.RIGHT)
footer(s, 2)

# 3 matriz
s = new_slide(WHITE)
header(s, "Dónde tocar", "Si quieres cambiar algo, mira esta tabla.",
       "La tabla de la Jefa ya es el punto de edición; la base y los generadores siguen siendo la fuente de la rotación.")
rows = [
    ("Quiero cambiar…", "Fuente que hay que tocar", "Después hay que…", "Áreas que lo usan", "Criticidad"),
    ("Un turno, vacaciones o un día\n(desde la app, Jefa)", "Tabla A: propuesta-dias-A.html\nBorrador automático → Publicar…", "Confirmar publicación", "Calendario, El día,\nJSON/KV y 2027", "CENTRAL"),
    ("Rotación base 2026/2027", ".tools/generar-nube.py +\nconstruir-cuadrante.py", "Regenerar base y app", "Tabla A; calendario", "ALTA"),
    ("Vacaciones, festivos o el\nverano real de 2026", "AUSENCIAS/festivos + Excel de verano\ny construir-cuadrante.py", "Regenerar y publicar", "Calendario, A,\nJSON y nóminas 2026", "ALTA"),
    ("Alta de trabajadora,\ncontrato u horas anuales", "RRHH-TURNOS.md + listas GENTE/\nPERSONAS + filas de A + base", "Regenerar app\ny nóminas", "Todo el sistema", "CRÍTICA"),
    ("Reglas de cómputo\no formato de nóminas", "generar-resumen-mensual.py\n+ generar-pdfs-nominas.py", "Regenerar XML/PDF\ny app", "Nóminas 2026", "ALTA"),
    ("Nóminas de 2027", "No generadas: falta verano real\nde 2027 y publicador anual", "Ampliar generador", "Nóminas 2027", "PENDIENTE"),
    ("Fichaje real / horas\ntrabajadas reales", "No existe pantalla; el servidor\nconserva fichajes sin uso", "Crear módulo legal", "Nóminas y cómputo\nanual", "CRÍTICA · HUECO"),
]
tbl = s.shapes.add_table(len(rows), 5, Inches(0.5), Inches(1.72), Inches(12.3), Inches(4.9)).table
for i, w in enumerate([2.15, 3.85, 1.95, 2.65, 1.7]): tbl.columns[i].width = Inches(w)
for ri, row in enumerate(rows):
    tbl.rows[ri].height = Inches(0.38 if ri == 0 else 0.56)
    for ci, val in enumerate(row):
        cell = tbl.cell(ri, ci); cell.text = val
        cell.margin_left = Inches(0.05); cell.margin_right = Inches(0.04)
        cell.margin_top = Inches(0.02); cell.margin_bottom = Inches(0.02)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE; cell.fill.solid()
        if ri == 0: cell.fill.fore_color.rgb = DARK
        elif ci == 4: cell.fill.fore_color.rgb = GREEN if val == "CENTRAL" else (RED_L if ("CRÍTICA" in val or "PENDIENTE" in val) else AMBER_L)
        else: cell.fill.fore_color.rgb = WHITE if ri % 2 else CREAM
        for p in cell.text_frame.paragraphs:
            p.line_spacing = 0.88
            for r in p.runs:
                r.font.name = FONT; r.font.size = Pt(7.8 if ri else 8.2); r.font.bold = (ri == 0 or ci == 0 or ci == 4)
                if ri == 0: r.font.color.rgb = CREAM
                elif ci == 4: r.font.color.rgb = WHITE if val == "CENTRAL" else (RED if ("CRÍTICA" in val or "PENDIENTE" in val) else AMBER)
                elif ci == 0: r.font.color.rgb = INK
                else: r.font.color.rgb = GRAY
text(s, 0.55, 6.78, 12.1, 0.28,
     "La base de 2026 pesa para las nóminas; la de 2027 ya está para planificar. La Jefa edita la vista combinada y el calendario usa lo publicado.",
     size=8.5, color=AMBER, bold=True)
footer(s, 3)

# 4 estado
s = new_slide(CREAM)
header(s, "Estado actual", "Lo que ya está resuelto y lo que sigue abierto.",
       "Semáforo honesto: verde hecho y probado; ámbar pendiente de decisión; rojo hueco de fondo.")
cards = [
    ("RESUELTO", "Borrador, publicación\ne historial", GREEN, "Cada edición se guarda como borrador en KV. La Jefa publica con confirmación. El historial guarda autor, fecha y celdas cambiadas.", "Probado con API y Chromium local."),
    ("RESUELTO", "Calendario y El día\nal día", GREEN, "La app aplica la versión publicada contra la base 2026-2027. Al publicar se repinta sin recargar; al abrir, ya la lee.", "Verano real y 2027 en la misma base."),
    ("RESUELTO", "Nóminas 2026\nen 12 meses", GREEN, "Excel anual y 12 PDF + anual, con el formato de asesoría. La app lleva el Excel y los 12 PDF incrustados.", "223 comprobaciones, 0 fallos."),
    ("RESUELTO", "Cuadrante 2027", GREEN, "53 semanas generadas con rotación base, festivos y vacaciones conocidas. La tabla A tiene 105 semanas (2026-2027).", "La barra de nóminas 2026 se oculta en 2027."),
    ("PENDIENTE", "Nóminas 2027", AMBER, "El calendario ya usa 2027, pero el Excel/PDF de 2027 aún no se ha generado: falta cargar el verano real de 2027 y ampliar el publicador.", "El generador de 2026 es el punto de partida."),
    ("PENDIENTE", "Publicación automática", AMBER, "El Worker puede disparar un Action de GitHub al publicar, pero necesita secretos de GitHub/Cloudflare. Sin ellos, el publicador se lanza a mano.", "publicar-turnos.py --deploy."),
    ("ABIERTO", "Fichaje / horas reales", RED, "Sigue sin pantalla ni uso en informes. Las horas de nóminas son las planificadas del cuadrante. D-51 exige registro real.", "El rol de Jefa y el control de acceso también están por endurecer."),
    ("ABIERTO", "Personas, contratos y\nsaldo anual", RED, "No hay modelo único: documentación, listas en código y filas de A. El saldo anual no se calcula en la app.", "Afecta a altas, sustituciones y cómputo."),
]
for i, (tagtxt, title, color, desc, foot) in enumerate(cards):
    col, row = i % 4, i // 4
    x = 0.45 + col * 3.15; y = 1.72 + row * 2.35
    rect(s, x, y, 2.95, 2.12, fill=WHITE, line=color if color != AMBER else LINE, lw=1.2, rounded=True, radius=0.06)
    rect(s, x + 0.14, y + 0.14, 0.07, 1.82, fill=color, line=None, rounded=True, radius=0.5)
    tag(s, x + 0.28, y + 0.14, 1.25, tagtxt, color, size=6.8)
    text(s, x + 0.28, y + 0.45, 2.5, 0.45, title, size=10.5, bold=True, color=DARK, spacing=0.9)
    text(s, x + 0.28, y + 0.94, 2.5, 0.85, desc, size=7.4, color=INK, spacing=1.02)
    text(s, x + 0.28, y + 1.78, 2.5, 0.24, foot, size=6.9, bold=True, color=color)
footer(s, 4)

# 5 publicar
s = new_slide(WHITE)
header(s, "El camino de una edición", "De la casilla de la Jefa a la nómina.",
       "2026 se actualiza entero; 2027 ya se puede planificar. La nómina de 2027 queda para la siguiente fase.")
steps = [
    ("1", "Jefa edita", "Una casilla de la tabla A (105 semanas).\nSe guarda en localStorage y se envía\ncomo borrador al servidor.", AMBER_L, AMBER),
    ("2", "Publicar…", "Confirmación explícita.\nEl servidor guarda la versión publicada\ny el historial; vacía el borrador.", AMBER_L, AMBER),
    ("3", "Calendario y JSON", "La app lee /api/turnos y repinta.\nEl servidor ya devuelve el JSON publicado.\nAl recargar, lo vuelve a leer.", MINT, GREEN),
    ("4", "Excel y PDF 2026", "publicar-turnos.py aplica las ediciones\na la base 2026 y regenera 12 meses.\nLa app incrusta los ficheros.", BLUE_L, BLUE),
    ("5", "App y despliegue", "generar-nube.py reconstruye la app.\nwrangler deploy la publica.\n2027: agenda y tabla; nóminas pendientes.", MINT, GREEN),
]
for i, (num, title, desc, fill, color) in enumerate(steps):
    x = 0.5 + i * 2.55; y = 1.75
    box(s, x, y, 2.25, 0.48, title, fill=color, line=color, color=WHITE, size=10, bold=True, align=PP_ALIGN.CENTER)
    box(s, x, y + 0.52, 2.25, 1.7, desc, fill=fill, line=color, color=INK, size=8.1)
    if i < 4: arrow(s, x + 2.28, y + 0.16, w=0.2, h=0.2, color=GREEN)
# command footer
rect(s, 0.55, 4.55, 12.1, 1.25, fill=CREAM, line=None, rounded=True, radius=0.05)
text(s, 0.75, 4.65, 11.6, 0.25, "COMANDOS Y FICHEROS", size=8, bold=True, color=GREEN)
text(s, 0.75, 4.93, 11.6, 0.75,
     "Publicar:  python3 .tools/publicar-turnos.py --url https://app.supermalato.workers.dev --deploy\n"
     "Manual:    npm test / node docs/nube/prueba-turnos.mjs / python3 docs/turnos/prueba-resumen-mensual.py\n"
     "Dossier:   docs/turnos/PUBLICACION.md · base: datos-cuadrante-2026.json / datos-cuadrante-2027.json / datos-cuadrante-2026-2027.json",
     size=8.3, color=INK, spacing=1.1)
text(s, 0.55, 6.05, 12.1, 0.45,
     "El botón de publicar guarda el estado; el Action de GitHub, si está configurado, lanza la regeneración y el despliegue automáticamente.\n"
     "Sin secretos, tras publicar hay que ejecutar el publicador. El despliegue lo hace publicar-turnos.py --deploy o el Action.",
     size=8.3, color=GRAY, align=PP_ALIGN.CENTER, spacing=1.1)
footer(s, 5)

prs.save("/home/jon/Harness_aplicaciones/Malatogestion/docs/turnos/ESQUEMA-TURNOS-Y-HORAS-2026-12-20-ACTUALIZADO.pptx")
print("PPTX actualizado guardado")
