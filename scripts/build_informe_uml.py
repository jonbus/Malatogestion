from docx import Document
from docx.shared import Inches, Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.section import WD_SECTION
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from pathlib import Path
import datetime

BASE = Path('/home/jon/Harness_aplicaciones/Malatogestion')
INFO = BASE / 'docs/informes'
OUT = INFO / 'MalatoGestion-Informe-UML-2026-12-12.docx'
VERDE = '1E9A45'
VERDE_OSC = '146B30'
TINTA = '13251A'
GRIS = '5E6E63'
CREMA = 'EEE9DC'
LILA = 'A855F7'
AMBAR = 'D9A94C'

doc = Document()
# page A4, margins
sec = doc.sections[0]
sec.page_width = Cm(21.0)
sec.page_height = Cm(29.7)
for s in doc.sections:
    s.top_margin = Cm(2.0)
    s.bottom_margin = Cm(1.8)
    s.left_margin = Cm(1.9)
    s.right_margin = Cm(1.9)

styles = doc.styles
st = styles['Normal']
st.font.name = 'Arial'
st.font.size = Pt(10.5)
st.font.color.rgb = RGBColor.from_string(TINTA)
st.paragraph_format.space_after = Pt(6)
st.paragraph_format.line_spacing = 1.15

for name, size, color, before, after in [
    ('Heading 1', 17, VERDE_OSC, 16, 8),
    ('Heading 2', 13, VERDE_OSC, 12, 5),
    ('Heading 3', 11, TINTA, 9, 3),
]:
    h = styles[name]
    h.font.name = 'Arial'
    h.font.size = Pt(size)
    h.font.bold = True
    h.font.color.rgb = RGBColor.from_string(color)
    h.paragraph_format.space_before = Pt(before)
    h.paragraph_format.space_after = Pt(after)
    h.paragraph_format.keep_with_next = True

def shade(cell, color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:fill'), color)
    tcPr.append(shd)

def cell_margins(cell, top=60, bottom=60, left=80, right=80):
    tcPr = cell._tc.get_or_add_tcPr()
    mar = OxmlElement('w:tcMar')
    for tag, val in [('top', top), ('bottom', bottom), ('start', left), ('end', right)]:
        el = OxmlElement(f'w:{tag}')
        el.set(qn('w:w'), str(val))
        el.set(qn('w:type'), 'dxa')
        mar.append(el)
    tcPr.append(mar)

def table(headers, rows, widths=None, font_size=8.5, header_color=VERDE):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = 'Table Grid'
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    hdr = t.rows[0]
    trPr = hdr._tr.get_or_add_trPr()
    tblHeader = OxmlElement('w:tblHeader')
    tblHeader.set(qn('w:val'), 'true')
    trPr.append(tblHeader)
    for i, h in enumerate(headers):
        c = hdr.cells[i]
        c.text = ''
        p = c.paragraphs[0]
        r = p.add_run(h)
        r.bold = True
        r.font.size = Pt(font_size)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        p.paragraph_format.space_after = Pt(0)
        shade(c, header_color)
        cell_margins(c)
        if widths:
            c.width = Inches(widths[i])
    for ri, row in enumerate(rows):
        cells = t.add_row().cells
        trPr2 = t.rows[-1]._tr.get_or_add_trPr()
        cant = OxmlElement('w:cantSplit'); cant.set(qn('w:val'), 'true'); trPr2.append(cant)
        for i, val in enumerate(row):
            c = cells[i]
            c.text = ''
            p = c.paragraphs[0]
            r = p.add_run(str(val))
            r.font.size = Pt(font_size)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            if ri % 2 == 1:
                shade(c, 'F7FDF9')
            cell_margins(c)
            if widths:
                c.width = Inches(widths[i])
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t

def bullet(text, level=0):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.6 + 0.5*level)
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run('•  ' + text)
    r.font.size = Pt(10)
    return p

def note(text, color=CREMA):
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    c = t.cell(0, 0)
    c.text = ''
    p = c.paragraphs[0]
    r = p.add_run(text)
    r.font.size = Pt(9)
    r.font.italic = True
    r.font.color.rgb = RGBColor.from_string(GRIS)
    shade(c, color)
    cell_margins(c, 90, 90, 120, 120)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)

def caption(text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    r.font.size = Pt(8.5)
    r.font.italic = True
    r.font.color.rgb = RGBColor.from_string(GRIS)
    p.paragraph_format.space_after = Pt(10)

def h1(text):
    doc.add_heading(text, level=1)

def h2(text):
    doc.add_heading(text, level=2)

def para(text, bold=False, size=10.5, color=TINTA, after=6):
    par = doc.add_paragraph()
    r = par.add_run(text)
    r.bold = bold
    r.font.size = Pt(size)
    r.font.color.rgb = RGBColor.from_string(color)
    par.paragraph_format.space_after = Pt(after)
    return par

def field(par, instr):
    run = par.add_run()
    fldChar = OxmlElement('w:fldChar'); fldChar.set(qn('w:fldCharType'), 'begin')
    instrText = OxmlElement('w:instrText'); instrText.set(qn('xml:space'), 'preserve'); instrText.text = instr
    fldChar2 = OxmlElement('w:fldChar'); fldChar2.set(qn('w:fldCharType'), 'separate')
    t = OxmlElement('w:t'); t.text = '1'
    fldChar3 = OxmlElement('w:fldChar'); fldChar3.set(qn('w:fldCharType'), 'end')
    run._r.append(fldChar); run._r.append(instrText); run._r.append(fldChar2); run._r.append(t); run._r.append(fldChar3)

def header_footer():
    s = doc.sections[0]
    s.different_first_page_header_footer = True
    hp = s.header.paragraphs[0]
    hp.text = ''
    r = hp.add_run('MalatoGestión  ·  Informe UML y casos de uso')
    r.font.size = Pt(8)
    r.font.color.rgb = RGBColor.from_string(GRIS)
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    fp = s.footer.paragraphs[0]
    fp.text = ''
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = fp.add_run('Versión 2026.12.12-1  ·  Página ')
    r.font.size = Pt(8)
    r.font.color.rgb = RGBColor.from_string(GRIS)
    field(fp, 'PAGE')
    r2 = fp.add_run(' de ')
    r2.font.size = Pt(8)
    r2.font.color.rgb = RGBColor.from_string(GRIS)
    field(fp, 'NUMPAGES')

header_footer()

# ---------------- PORTADA ----------------
for _ in range(2):
    doc.add_paragraph()
logo = BASE / 'app-gestion/landing/logo-o-verde.png'
if logo.exists():
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(logo), width=Inches(1.15))
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run('MALATOGESTIÓN')
r.font.size = Pt(30)
r.font.bold = True
r.font.color.rgb = RGBColor.from_string(VERDE_OSC)
p.paragraph_format.space_after = Pt(4)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run('Informe UML y análisis de casos de uso por perfil')
r.font.size = Pt(18)
r.font.bold = True
r.font.color.rgb = RGBColor.from_string(TINTA)
p.paragraph_format.space_after = Pt(10)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run('Tienda · Coordinación · Jefa / Gerencia')
r.font.size = Pt(12)
r.font.color.rgb = RGBColor.from_string(GRIS)
p.paragraph_format.space_after = Pt(30)

# cover version box
t = doc.add_table(rows=1, cols=1)
t.alignment = WD_TABLE_ALIGNMENT.CENTER
c = t.cell(0, 0)
shade(c, VERDE)
c.text = ''
p = c.paragraphs[0]
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run('Base versionada 2026.12.12-1   ·   12 de diciembre de 2026')
r.font.size = Pt(10)
r.font.bold = True
r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
p.paragraph_format.space_before = Pt(6)
p.paragraph_format.space_after = Pt(6)
cell_margins(c, 120, 120, 160, 160)

doc.add_paragraph()
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run('40 casos de uso catalogados  ·  3 perfiles  ·  3 diagramas UML')
r.font.size = Pt(10)
r.font.color.rgb = RGBColor.from_string(GRIS)

doc.add_page_break()

# ---------------- ÍNDICE ----------------
h1('Contenido')
for line in [
    '1. Resumen ejecutivo',
    '2. Actores y alcance',
    '3. Método y fuentes',
    '4. Catálogo de casos de uso',
    '5. Matriz de permisos observada',
    '6. Flujos de trabajo por perfil',
    '7. Diagramas UML',
    '8. Hallazgos y riesgos',
    '9. Recomendaciones y backlog',
    '10. Conclusión',
    'Anexo. Trazabilidad técnica',
]:
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(5)
    r = p.add_run(line)
    r.font.size = Pt(11)
    r.font.color.rgb = RGBColor.from_string(TINTA)

# ---------------- 1 RESUMEN ----------------
doc.add_page_break()
h1('1. Resumen ejecutivo')
para('MalatoGestión no es un ERP completo. Es una herramienta de ejecución y seguimiento del trabajo diario de una tienda pequeña. Su núcleo es que cada persona entra con su perfil, consulta las tareas que le tocan, las marca y deja constancia de lo que ocurre; la Jefa supervisa, compra, fija precios y lleva la administración.')
para('El modelo tiene tres perfiles operativos y una regla de cobertura: se puede hacer el trabajo de otro puesto. Esa flexibilidad es una fortaleza para una plantilla pequeña, pero también un punto de riesgo si no se registra bien quién hizo cada cosa.')

# KPI table
t = doc.add_table(rows=2, cols=3)
t.alignment = WD_TABLE_ALIGNMENT.CENTER
kpis = [('3', 'perfiles operativos'), ('40', 'casos de uso catalogados'), ('3', 'diagramas UML')]
for i, (num, label) in enumerate(kpis):
    c = t.cell(0, i)
    shade(c, 'F7FDF9')
    c.text = ''
    pp = c.paragraphs[0]
    pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = pp.add_run(num)
    r.font.size = Pt(26)
    r.font.bold = True
    r.font.color.rgb = RGBColor.from_string(VERDE_OSC)
    c2 = t.cell(1, i)
    shade(c2, 'F7FDF9')
    c2.text = ''
    pp2 = c2.paragraphs[0]
    pp2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r2 = pp2.add_run(label)
    r2.font.size = Pt(8.5)
    r2.font.color.rgb = RGBColor.from_string(GRIS)
    cell_margins(c, 100, 40, 80, 80)
    cell_margins(c2, 20, 100, 80, 80)
doc.add_paragraph()

h2('Conclusión anticipada')
para('La app está bien orientada a la ejecución diaria, pero todavía trata los permisos y la trazabilidad como confianza operativa, no como control formal. El siguiente salto no es añadir más botones: es convertir las tareas en un flujo con estado, evidencia y responsables, y conectar ese flujo con stock, compras y ventas.')

# ---------------- 2 ACTORES ----------------
doc.add_page_break()
h1('2. Actores y alcance')
h2('Actores')
table(
    ['Actor', 'Personas', 'Función principal', 'Nivel'],
    [
        ['Tienda', '3', 'Ejecutar apertura, atención, reposición, limpieza y cierre', 'Ejecución'],
        ['Coordinación', '2', 'Abrir la tienda, hornadas, fruta, pedidos, montaje y cierre', 'Ejecución y coordinación'],
        ['Jefa / Gerencia', '1', 'Compras, precios, caja, proveedores, personal y administración', 'Gestión'],
        ['Sistema / API', '—', 'Guardar estado, tareas, notas, encargos y sincronización', 'Soporte'],
    ],
    widths=[1.15, 0.65, 3.35, 1.25],
    font_size=8.8,
)
h2('Frontera del sistema')
para('Dentro de la app: rutinas, tareas, notas, encargos, pan, recuento, calendario, cumplimiento, precios, ofertas, personal y administración.')
para('Fuera de la app: TPV, stock real, compras a proveedores, cobros, facturación y logística.')

h2('Regla de cobertura entre perfiles')
note('Tienda puede hacer de Coordinación; Coordinación puede hacer de Tienda; la Jefa puede hacer de Coordinación. El tick queda en la lista del puesto que se está haciendo, con el nombre de quien lo hizo.')

# ---------------- 3 METODO ----------------
h1('3. Método y fuentes')
para('El análisis se ha reconstruido desde la aplicación real, no desde una idea teórica. Se han revisado menús, datos, rutas de navegación y acciones existentes.')
for b in [
    'MENU_POR_PUESTO y FILA_DIA: menús y botones de cada perfil.',
    'DATOS: rutinas de tienda, coordinación y jefatura.',
    'cumplimientoHoy, barrasUltimos5 y bloqueCumplimiento: seguimiento.',
    'tocarEn, hechaEn y lanzarCascada: marcado y cascadas.',
    'abrirDeOtro y prestado: cobertura entre perfiles.',
    'pintaPanes, pintaCalendario y pintaTurnos: pan, calendario y turnos.',
    'extras/actividades.js: informes y cumplimiento de Tienda y Coordinación.',
]:
    bullet(b)

# ---------------- 4 CATALOGO ----------------
doc.add_page_break()
h1('4. Catálogo de casos de uso')
para('Se han catalogado 40 casos: 9 comunes, 8 de Tienda, 9 de Coordinación y 14 de Jefatura. Los casos comunes explican el acceso y el lenguaje compartido del sistema.')

h2('4.1 Casos comunes')
table(
    ['ID', 'Caso de uso', 'Actor', 'Resultado'],
    [
        ['C01', 'Entrar y elegir persona', 'Todos', 'Sesión identificada'],
        ['C02', 'Cambiar fecha y contexto', 'Todos', 'Se consulta otro día'],
        ['C03', 'Hacer de otro puesto', 'Todos', 'Se trabaja sobre la lista del otro perfil'],
        ['C04', 'Consultar rutina y tareas', 'Todos', 'Se ve el trabajo previsto'],
        ['C05', 'Marcar tarea o subtarea', 'Todos', 'Progreso actualizado'],
        ['C06', 'Añadir nota o incidencia', 'Todos', 'Información compartida'],
        ['C07', 'Consultar cumplimiento', 'Todos', 'Porcentaje y evolución'],
        ['C08', 'Consultar calendario y turnos', 'Todos', 'Disponibilidad y horario'],
        ['C09', 'Editar el texto de una tarea', 'Todos', 'Cambio global en la plantilla'],
    ],
    widths=[0.55, 2.25, 0.9, 2.55],
    font_size=8.5,
    header_color=VERDE_OSC,
)

h2('4.2 Tienda')
table(
    ['ID', 'Caso de uso', 'Disparador', 'Resultado'],
    [
        ['T01', 'Abrir turno de mañana o tarde', 'Entrada al turno', 'Rutina y tareas del día abiertas'],
        ['T02', 'Ejecutar rutina diaria', 'Inicio del turno', 'Tareas base completadas'],
        ['T03', 'Ejecutar tareas del día de la semana', 'Día concreto', 'Limpiezas o reposiciones específicas'],
        ['T04', 'Registrar el pan', 'Llegada/venta de pan', 'Registro del pan del día'],
        ['T05', 'Gestionar encargos y avisos', 'Encargo recibido', 'Encargo visible y entregable'],
        ['T06', 'Hacer recuento del asador', 'Lunes o necesidad', 'Recuento guardado'],
        ['T07', 'Cerrar la tienda', 'Fin del día', 'Cierre completo y caja'],
        ['T08', 'Hacer de coordinación', 'Cobertura', 'Tareas de coordinación'],
    ],
    widths=[0.5, 2.2, 1.35, 2.2],
    font_size=8.5,
)

h2('4.3 Coordinación')
table(
    ['ID', 'Caso de uso', 'Disparador', 'Resultado'],
    [
        ['CO01', 'Abrir con patrón A o B', 'Llegada', 'Apertura adaptada al día'],
        ['CO02', 'Ejecutar bloques de apertura', 'Inicio de apertura', 'Hornadas y tienda listas'],
        ['CO03', 'Ejecutar rutina diaria', 'Durante el día', 'Pedidos, lineal y reposición'],
        ['CO04', 'Ejecutar tareas del día', 'Día concreto', 'Cadagua, pollos, bollería, etc.'],
        ['CO05', 'Preparar y pasar pedidos', 'Necesidad de reposición', 'Pedido en curso'],
        ['CO06', 'Registrar pan y encargos', 'Llegada/entrega', 'Trazabilidad del pan'],
        ['CO07', 'Hacer recuento / inventario', 'Necesidad de control', 'Recuento guardado'],
        ['CO08', 'Cerrar coordinación', 'Fin del día', 'Caja 3 y cámaras revisadas'],
        ['CO09', 'Hacer de tienda', 'Cobertura', 'Tareas de tienda'],
    ],
    widths=[0.55, 2.15, 1.35, 2.2],
    font_size=8.5,
    header_color='7E22CE',
)

h2('4.4 Jefa / Gerencia')
table(
    ['ID', 'Caso de uso', 'Disparador', 'Resultado'],
    [
        ['J01', 'Entrar y apoyar en tienda', 'Inicio del día', 'Presencia hasta las 9:00'],
        ['J02', 'Mirar bancos y hacer caja', 'Inicio del día', 'Caja y bancos controlados'],
        ['J03', 'Dar entrada a mercancía', 'Recepción', 'Género registrado'],
        ['J04', 'Actualizar precios y etiquetas', 'Cambio de precio', 'Precios y etiquetas actualizados'],
        ['J05', 'Pedidos Cofresa y Digasa', 'Lunes/martes/miércoles', 'Pedido preparado/transmitido'],
        ['J06', 'Pedido de planta / DiTrans', 'Lunes a martes', 'Pedido de central cerrado'],
        ['J07', 'Preparar ofertas y cartelería', 'Antes del hasta', 'Oferta y stoppers listos'],
        ['J08', 'Frutas Tito: precios y etiquetas', 'Semanal', 'Fruta etiquetada'],
        ['J09', 'Facturas, talones y papeles', 'Recepción/contabilidad', 'Documentación ordenada'],
        ['J10', 'Horas, asesoría fiscal e hipoteca', 'Mensual', 'Obligaciones administrativas'],
        ['J11', 'Extracto bancario y cotejo', 'Del 20 al 30', 'Extracto cuadrado'],
        ['J12', 'Personal, turnos y ausencias', 'Necesidad', 'Planificación actualizada'],
        ['J13', 'Editar plantillas e historial', 'Cambio de proceso', 'Plantilla o historial actualizado'],
        ['J14', 'Hacer de coordinación', 'Cobertura', 'Tareas de coordinación'],
    ],
    widths=[0.5, 2.25, 1.4, 2.1],
    font_size=8.3,
    header_color=AMBAR,
)

h2('4.5 Detalle de los casos críticos')
for title, body in [
    ('C03 · Hacer de otro puesto', 'El usuario elige el puesto que va a cubrir. Se abre su menú y sus tareas. El tick queda en la lista del puesto cubierto, con el nombre de quien lo hizo. No se crea otra cuenta y no hay autorización adicional.'),
    ('T07 · Cerrar la tienda', 'Incluye limpieza, basura, apagado de luces y aire, recogida de fruta y pan, desinfección de maquinaria, caja, apagado de balanzas y datáfono, alarma, persiana y cierre. Es el caso con más dependencias físicas.'),
    ('CO01 · Apertura A/B', 'El patrón A cubre de lunes a sábado, con apertura a las 8:00 y sábado a las 9:00. El patrón B cubre domingos y festivos con apertura a las 10:00. La apertura se divide en bloques: al llegar, hornada, segunda hornada, antes de abrir y una vez abierta.'),
    ('J04 · Precios y etiquetas', 'Se detecta producto nuevo o cambio de precio, se actualiza, se saca la etiqueta, se coloca y, en ofertas, se prepara cartelería y stoppers. Los precios definitivos viven en GreenVB.'),
    ('J05 · Pedidos a proveedores', 'Incluye Cofresa antes de las 11:00 del lunes, Digasa con conteo de leche, refrescos y cervezas, oferta manual del comercial, pedido de planta de lunes a martes y Frutas Tito.'),
]:
    h2(title)
    para(body)


# ---------------- 5 MATRIZ ----------------
doc.add_page_break()
h1('5. Matriz de permisos observada')
para('La app separa los perfiles por navegación y menús, pero no impone permisos duros en cada endpoint. Es una matriz observada, no un RBAC formal: está diseñada para un equipo pequeño y de confianza.')
table(
    ['Acción', 'Tienda', 'Coordinación', 'Jefa'],
    [
        ['Entrar y consultar su menú', 'Sí', 'Sí', 'Sí'],
        ['Marcar tareas de su perfil', 'Sí', 'Sí', 'Sí'],
        ['Hacer de otro puesto', 'Sí', 'Sí', 'Sí'],
        ['Añadir notas e incidencias', 'Sí', 'Sí', 'Sí'],
        ['Registrar pan', 'Sí', 'Sí', 'Sí'],
        ['Crear y gestionar encargos', 'Sí', 'Sí', 'Sí'],
        ['Borrar encargos', 'No', 'No', 'Sí'],
        ['Editar texto de tareas', 'Sí', 'Sí', 'Sí'],
        ['Precios, etiquetas y ofertas', 'No', 'No', 'Sí'],
        ['Pedidos y proveedores', 'No', 'Parcial', 'Sí'],
        ['Caja, bancos y asesorías', 'No', 'No', 'Sí'],
        ['Personal, turnos y ausencias', 'No', 'Parcial', 'Sí'],
    ],
    widths=[3.1, 0.95, 1.45, 1.1],
    font_size=8.8,
    header_color=VERDE_OSC,
)
note('La cobertura entre puestos se apoya en la confianza del equipo. Si la plantilla crece, conviene convertir esta matriz en permisos efectivos por endpoint.')

# ---------------- 6 FLUJOS ----------------
doc.add_page_break()
h1('6. Flujos de trabajo por perfil')
for title, lines, color in [
    ('Tienda', [
        'Entrar y elegir persona.',
        'Elegir mañana o tarde.',
        'Rutina base + tareas del día + antes de irse.',
        'Marcar tareas, subtareas y notas.',
        'Cierre de tienda y cumplimiento.',
    ], VERDE),
    ('Coordinación', [
        'Entrar y elegir persona.',
        'Apertura A o B, dividida en bloques.',
        'Hornadas, pedidos, montaje y rutina del día.',
        'Registro de pan, encargos y recuentos.',
        'Cierre de coordinación y cumplimiento.',
    ], LILA),
    ('Jefa / Gerencia', [
        'Entrar y apoyar en tienda hasta las 9:00.',
        'Bancos, caja y entrada de mercancía.',
        'Precios, etiquetas, ofertas y pedidos.',
        'Administración y personal.',
        'Seguimiento, historial y cobertura.',
    ], AMBAR),
]:
    h2(title)
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    c = t.cell(0, 0)
    shade(c, 'F7FDF9' if color == VERDE else ('FBF7FF' if color == LILA else 'FFF9EE'))
    c.text = ''
    first = True
    for line in lines:
        pp = c.paragraphs[0] if first else c.add_paragraph()
        first = False
        pp.paragraph_format.space_after = Pt(3)
        r = pp.add_run(line)
        r.font.size = Pt(9.2)
        r.font.color.rgb = RGBColor.from_string(TINTA)
    cell_margins(c, 110, 110, 140, 140)

# ---------------- 7 DIAGRAMAS ----------------
doc.add_page_break()
h1('7. Diagramas UML')
para('Los diagramas muestran los casos de uso principales de cada perfil. El detalle completo está en el catálogo de la sección 4. Los diagramas se han separado por perfil para evitar un diagrama único ilegible.')
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.add_run().add_picture(str(INFO / 'casos-uso-perfiles.png'), width=Inches(6.25))
caption('Vista conjunta de los tres perfiles. Fuente: elaboración propia a partir de la app actual.')

for filename, title, width in [
    ('uc-tienda.png', 'Tienda', 3.75),
    ('uc-coordinacion.png', 'Coordinación', 3.75),
    ('uc-jefa.png', 'Jefa / Gerencia', 3.9),
]:
    doc.add_page_break()
    h2(title)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(INFO / filename), width=Inches(width))
    caption(f'Diagrama UML de casos de uso · {title}. Fuente: app actual y catálogo de la sección 4.')

# ---------------- 8 RIESGOS ----------------
doc.add_page_break()
h1('8. Hallazgos y riesgos')
table(
    ['Riesgo', 'Impacto', 'Mitigación'],
    [
        ['Permisos de navegación, no RBAC formal', 'Una persona puede intentar acciones fuera de su perfil', 'Definir permisos por endpoint y auditoría'],
        ['Cumplimiento sin calidad', 'Una tarea marcada no garantiza que esté bien hecha', 'Estado, evidencia y doble check en tareas críticas'],
        ['Stock desconectado', 'Decisiones de compra con datos incompletos', 'Integrar recepciones, ventas y ajustes'],
        ['Duplicidad de fuentes', 'GreenVB, app antigua y app nueva pueden discrepar', 'Definir una fuente de verdad y sincronización'],
        ['Tareas críticas dependen de memoria', 'Olvidos en cierre, caja, alarma o frío', 'Alertas por vibración y escalado'],
        ['Exceso de carga en coordinación', 'Cuello de botella en apertura y cierre', 'Reparto explícito y cobertura'],
    ],
    widths=[2.0, 2.4, 2.2],
    font_size=8.6,
    header_color='C2410C',
)
h2('Fortalezas')
for b in [
    'Modelo muy pegado a la operación real, con nombres, partes y avisos concretos.',
    'Cobertura entre perfiles mediante «hacer de».',
    'Trazabilidad básica de quién marca cada tarea.',
    'Cumplimiento visible y ciclo diario completo.',
    'Conocimiento operativo centralizado, no solo en la memoria.',
]:
    bullet(b)

# ---------------- 9 BACKLOG ----------------
h1('9. Recomendaciones y backlog')
table(
    ['Prioridad', 'Acción', 'Resultado esperado'],
    [
        ['Alta', 'Permisos formales por perfil y endpoint', 'Control real de acceso'],
        ['Alta', 'Estado de tarea y motivo al bloquear', 'Saber qué pasa, no solo que falta'],
        ['Alta', 'Alertas de tareas críticas por vibración', 'Menos olvidos en cierre y frío'],
        ['Alta', 'Evidencia en caja, cierre y recepción', 'Cierre verificable'],
        ['Media', 'Historial de cumplimiento semanal', 'Tendencias y detección de problemas'],
        ['Media', 'Integración de stock y ventas', 'Decisiones de compra mejores'],
        ['Media', 'Panel de carga por persona y día', 'Reparto más justo'],
        ['Baja', 'Firma digital y fotos', 'Mayor evidencia'],
        ['Baja', 'Notificaciones push', 'Avisos con la app cerrada'],
    ],
    widths=[0.9, 3.2, 2.5],
    font_size=8.6,
    header_color=VERDE_OSC,
)
note('Para las alertas: todas las tablets son Android. La vibración directa funciona con la app abierta. Para que funcione con la pantalla bloqueada hace falta instalar la app como PWA y usar notificaciones push.')

# ---------------- 10 CONCLUSION ----------------
doc.add_page_break()
h1('10. Conclusión')
para('MalatoGestión está bien orientada a la ejecución diaria. Su mayor valor es que recoge el conocimiento operativo real de la tienda en rutinas, tareas, avisos y cierres. Su mayor fragilidad es que los permisos, la evidencia y el stock todavía se apoyan en la confianza y en procesos externos.')
para('La coordinación es el punto más crítico: concentra apertura, hornadas, pedidos, montaje y cierre en muy pocas personas. La tienda ejecuta y la Jefa gobierna, pero las tres vistas comparten el mismo sistema y la misma necesidad: saber qué está hecho, qué está bloqueado y qué falta.')
para('El siguiente paso no es añadir más pantallas. Es convertir las tareas en un flujo con estado, evidencia y responsables, y conectar ese flujo con stock, compras y ventas. El UML de este informe sirve como mapa para priorizar ese trabajo.')

# ---------------- ANEXO ----------------
h1('Anexo. Trazabilidad técnica')
para('Fuentes principales:')
for b in [
    'app-gestion/public/index.html',
    'app-gestion/extras/actividades.js',
    'MENU_POR_PUESTO y FILA_DIA',
    'DATOS de tienda, coordinación y jefatura',
    'cumplimientoHoy, barrasUltimos5 y bloqueCumplimiento',
    'tocarEn, hechaEn y lanzarCascada',
    'abrirDeOtro y prestado',
    'pintaPanes, pintaCalendario y pintaTurnos',
]:
    bullet(b)
para('Versión de la base: 2026.12.12-1. Fecha del informe: 12 de diciembre de 2026.', size=9, color=GRIS)

# core properties
cp = doc.core_properties
cp.title = 'MalatoGestión · Informe UML y análisis de casos de uso'
cp.subject = 'Casos de uso por perfil y diagramas UML'
cp.author = 'MalatoGestión'
cp.comments = 'Informe basado en la app actual · versión 2026.12.12-1'
cp.category = 'Análisis funcional'
cp.keywords = 'UML, casos de uso, tienda, coordinación, jefatura'

doc.save(OUT)
print('OK', OUT, OUT.stat().st_size)
