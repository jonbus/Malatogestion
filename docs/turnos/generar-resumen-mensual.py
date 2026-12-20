#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Genera docs/turnos/resumen-mensual-horas.xlsx: resumen mensual de horas por
trabajadora (horas totales, horas DyF = domingos y festivos, horas no-DyF y
días trabajados), detalle semanal y por día, hoja aparte para la Jefa (YO),
página «Resumen del mes» para nóminas (desplegable de mes, festivas/laborables
y vacaciones/bajas) y notas con el criterio.

Lee:
    docs/turnos/datos-semanas.json          (16 semanas reales, 15/06 -> 04/10/2026)
    .tools/generar-nube.py                  (solo lectura: FESTIVOS_2026 / FESTIVOS_FIJOS)
Escribe:
    docs/turnos/resumen-mensual-horas.xlsx
        · Si encuentra el LibreOffice Kit (o se le pasan --node/--libreoffice-cli),
          pasa su «recalculate» para dejar calculadas las fórmulas del desplegable
          (fórmulas + valores calculados guardados). Con --sin-recalcular se salta.

No toca la app ni los datos de origen. Solo horas, sin importes.

Uso:  <python-con-openpyxl> docs/turnos/generar-resumen-mensual.py [--sin-recalcular]
"""
import datetime as dt
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.page import PageMargins
from openpyxl.worksheet.properties import PageSetupProperties

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
JSON_DATOS = AQUI / "datos-semanas.json"
XLSX_SALIDA = AQUI / "resumen-mensual-horas.xlsx"
APP_GENERAR = RAIZ / ".tools" / "generar-nube.py"

PERSONAS = ["OP 1", "OP 2", "OP 3", "COORD 1", "COORD 2"]
JEFA = "YO"
TODAS = PERSONAS + [JEFA]
INICIO = dt.date(2026, 6, 15)
FIN = dt.date(2026, 10, 4)

# (mes, nombre visible, periodo dentro de las 16 semanas)
MESES = [
    (6, "Junio 2026", "15–30/06 · parcial"),
    (7, "Julio 2026", "01–31/07 · completo"),
    (8, "Agosto 2026", "01–31/08 · completo"),
    (9, "Septiembre 2026", "01–30/09 · completo"),
    (10, "Octubre 2026", "01–04/10 · parcial"),
]
NOMBRE_MES = {m: nombre for m, nombre, _ in MESES}
DIAS_SEMANA = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]

# Orden de las hojas del libro. La primera es la página de nóminas.
ORDEN_HOJAS = ["Resumen del mes", "Resumen mensual", "Detalle semanal",
               "Detalle por día", "Jefa (YO)", "Base nóminas", "Notas"]
MES_DEFECTO = "Agosto 2026"
HOJA_BASE = "Base nóminas"

# Festivos del calendario de la app que caen dentro de 15/06 -> 04/10/2026.
# Se contrasta con FESTIVOS_2026 de .tools/generar-nube.py (ver leer_festivos_app).
FESTIVOS_PERIODO = {"2026-07-25": "Santiago", "2026-08-15": "Asunción"}

# ---------------------------------------------------------------------------
# Colores y estilos
# ---------------------------------------------------------------------------
C_TEXTO = "1F1F1F"
C_GRIS = "5B5B5B"
C_VERDE = "1F4A2E"          # cabeceras
C_VERDE_OSC = "163A23"
C_VERDE_CLARO = "EAF3E6"    # columna de horas totales
C_VERDE_BANDA = "F5F9F3"    # bandas por trabajadora
C_VERDE_TOTAL = "C9DCC2"    # filas de total
C_VERDE_BORDE = "B9C6B4"
C_AMBAR_OSC = "9A4A08"
C_AMBAR_HEADER = "B45309"   # cabecera DyF
C_AMBAR = "F4B860"          # totales DyF
C_AMBAR_CLARO = "FDE7C8"    # celdas DyF
C_AMBAR_TEXTO = "7C3A0A"
C_CORAL_OSC = "9C2B12"
C_CORAL_HEADER = "B23A1E"
C_CORAL = "F8CBAD"          # día festivo (coral)
C_AMBAR_DIA = "FDEBC8"      # domingo (ámbar claro)
C_BORDE = "C4CFBF"
C_BORDE_SUAVE = "E1E7DF"
C_ROSA_HEADER = "A63D6B"    # cabecera de vacaciones
C_ROSA_CLARO = "FCE9F1"     # celdas de vacaciones
C_ROSA_TEXTO = "7A1F4C"
C_BAJA_CLARO = "FBEDEA"     # celdas de baja
C_MORADO = "6D28D9"         # Jefa (YO) en la página de nóminas
C_MORADO_CLARO = "F3EEFD"
C_SELECTOR = "FFF2CC"       # celda del desplegable de mes
C_AMBAR_SUB = "C56B1A"      # subcabeceras ámbar (domingos / festivos)
C_AZUL_TAB = "1D4ED8"       # pestaña de la página de nóminas

AL_IZQ = Alignment(horizontal="left", vertical="center")
AL_IZQ_IND = Alignment(horizontal="left", vertical="center", indent=1)
AL_CEN = Alignment(horizontal="center", vertical="center")
AL_DER = Alignment(horizontal="right", vertical="center")
AL_ENV = Alignment(horizontal="left", vertical="top", wrap_text=True, indent=1)
AL_CAB = Alignment(horizontal="center", vertical="center", wrap_text=True)

BORDE_CELDA = Border(
    left=Side(style="thin", color=C_BORDE),
    right=Side(style="thin", color=C_BORDE),
    top=Side(style="thin", color=C_BORDE),
    bottom=Side(style="thin", color=C_BORDE),
)
BORDE_CABECERA = Border(
    left=Side(style="thin", color="FFFFFF"),
    right=Side(style="thin", color="FFFFFF"),
    top=Side(style="thin", color="FFFFFF"),
    bottom=Side(style="medium", color=C_VERDE_OSC),
)
BORDE_TOTAL = Border(
    left=Side(style="thin", color=C_BORDE),
    right=Side(style="thin", color=C_BORDE),
    top=Side(style="double", color=C_VERDE),
    bottom=Side(style="thin", color=C_BORDE),
)
BORDE_SUAVE = Border(
    left=Side(style="thin", color="FFFFFF"),
    right=Side(style="thin", color="FFFFFF"),
    top=Side(style="thin", color="FFFFFF"),
    bottom=Side(style="thin", color=C_BORDE_SUAVE),
)


def F(size=10.5, bold=False, italic=False, color=C_TEXTO, name="Calibri"):
    return Font(name=name, size=size, bold=bold, italic=italic, color=color)


def R(color):
    return PatternFill(fill_type="solid", start_color=color, end_color=color)


def escribir(ws, fila, col, valor, *, font=None, fill=None, borde=None, align=None, formato=None):
    c = ws.cell(row=fila, column=col, value=valor)
    if font is not None:
        c.font = font
    if fill is not None:
        c.fill = fill
    if borde is not None:
        c.border = borde
    if align is not None:
        c.alignment = align
    if formato is not None:
        c.number_format = formato
    return c


def fusionar(ws, rango, valor=None, *, font=None, fill=None, borde=None, align=None, formato=None):
    ws.merge_cells(rango)
    for fila in ws[rango]:
        for c in fila:
            if fill is not None:
                c.fill = fill
            if borde is not None:
                c.border = borde
            if align is not None:
                c.alignment = align
    c = ws[rango.split(":")[0]]
    if valor is not None:
        c.value = valor
    if font is not None:
        c.font = font
    if formato is not None:
        c.number_format = formato
    return c


def seccion(ws, fila, c1, c2, texto, fondo=C_VERDE, color="FFFFFF", tam=10.5):
    rango = "%s%d:%s%d" % (get_column_letter(c1), fila, get_column_letter(c2), fila)
    fusionar(ws, rango, texto, font=F(tam, True, color=color), fill=R(fondo),
             align=Alignment(horizontal="left", vertical="center", indent=1))
    ws.row_dimensions[fila].height = 22


def cabecera(ws, fila, col, texto, fondo=C_VERDE, alin=AL_CAB):
    return escribir(ws, fila, col, texto, font=F(10.5, True, color="FFFFFF"),
                    fill=R(fondo), borde=BORDE_CABECERA, align=alin)


def es_num(x):
    """Formato español: 1.549,50 (solo para textos de notas)."""
    return ("%.2f" % x).replace(",", "X").replace(".", ",").replace("X", ".")


def es_pct(x):
    return ("%.1f" % x).replace(".", ",")


# ---------------------------------------------------------------------------
# Lectura de datos y festivos
# ---------------------------------------------------------------------------
def leer_festivos_app():
    """Devuelve {iso: nombre} de los festivos de la app dentro del periodo.

    Lee FESTIVOS_2026 y FESTIVOS_FIJOS de .tools/generar-nube.py (solo lectura).
    Si el fichero no está o no se puede interpretar, usa FESTIVOS_PERIODO.
    """
    fallback = dict(FESTIVOS_PERIODO)
    if not APP_GENERAR.exists():
        print("[aviso] no encuentro .tools/generar-nube.py; uso la lista conocida de festivos")
        return fallback
    try:
        texto = APP_GENERAR.read_text(encoding="utf-8")
    except OSError:
        print("[aviso] no puedo leer .tools/generar-nube.py; uso la lista conocida de festivos")
        return fallback
    m = re.search(r"FESTIVOS_2026\s*=\s*\[(.*?)\]", texto, re.S)
    m2 = re.search(r"FESTIVOS_FIJOS\s*=\s*\{(.*?)\}", texto, re.S)
    if not m or not m2:
        print("[aviso] no reconozco FESTIVOS_2026/FESTIVOS_FIJOS en la app; uso la lista conocida")
        return fallback
    fechas = re.findall(r'"(\d{4}-\d{2}-\d{2})"', m.group(1))
    nombres = dict(re.findall(r'"(\d{2}-\d{2})"\s*:\s*"([^"]+)"', m2.group(1)))
    en_periodo = {}
    for iso in fechas:
        f = dt.date.fromisoformat(iso)
        if INICIO <= f <= FIN:
            en_periodo[iso] = nombres.get(iso[5:], "festivo")
    if en_periodo != fallback:
        print("[aviso] la app da %r para el periodo; uso la lista de la app" % (en_periodo,))
    return en_periodo


def es_domingo(f):
    return f.weekday() == 6


def es_festivo(f, festivos):
    return f.isoformat() in festivos


def es_dyf(f, festivos):
    """DyF = domingo O festivo (un festivo en domingo se cuenta una sola vez)."""
    return es_domingo(f) or es_festivo(f, festivos)


def cargar_datos():
    """Lee y valida datos-semanas.json.

    Devuelve (datos, fechas, horas, semanas, estados), donde
    estados[persona][fecha] = {"estado": "turno|libre|vac|baja", "nota": "..."}.
    """
    datos = json.loads(JSON_DATOS.read_text(encoding="utf-8"))
    semanas_json = datos.get("semanas") or []
    personas_meta = (datos.get("meta") or {}).get("personas") or []
    if personas_meta != TODAS:
        raise SystemExit("Personas del JSON inesperadas: %r" % (personas_meta,))
    if len(semanas_json) != 16:
        raise SystemExit("Se esperaban 16 semanas y hay %d" % len(semanas_json))
    horas = {p: {} for p in TODAS}
    estados = {p: {} for p in TODAS}
    semanas = []
    for s in semanas_json:
        ini = dt.date.fromisoformat(s["inicio"])
        if ini.weekday() != 0:
            raise SystemExit("La semana %s no empieza en lunes" % s.get("id"))
        if len(s["filas"]) != 6:
            raise SystemExit("La semana %s no tiene 6 filas" % s.get("id"))
        fin = ini + dt.timedelta(days=6)
        for f in s["filas"]:
            p = f["persona"]
            if p not in TODAS:
                raise SystemExit("Persona desconocida en %s: %r" % (s.get("id"), p))
            dias = f["dias"]
            if len(dias) != 7:
                raise SystemExit("%s %s: %d días (se esperaban 7)" % (s.get("id"), p, len(dias)))
            for i, d in enumerate(dias):
                h = round(float(d.get("horas") or 0), 2)
                if h < 0:
                    raise SystemExit("%s %s: horas negativas" % (s.get("id"), p))
                fecha = ini + dt.timedelta(days=i)
                horas[p][fecha] = h
                estados[p][fecha] = {
                    "estado": str(d.get("estado") or "libre").strip().lower(),
                    "nota": str(d.get("nota") or "").strip(),
                }
            suma = round(sum(float(d.get("horas") or 0) for d in dias), 2)
            total = round(float(f.get("total") or 0), 2)
            if abs(suma - total) > 0.011:
                raise SystemExit("%s %s: suma de días %.2f != total %.2f" % (s.get("id"), p, suma, total))
            th = f.get("totalHoja")
            if th is not None and abs(round(float(th), 2) - total) > 0.011:
                raise SystemExit("%s %s: totalHoja %.2f != total %.2f" % (s.get("id"), p, th, total))
        semanas.append({"numero": int(s["numero"]), "inicio": ini, "fin": fin,
                        "texto": str(s["id"]).replace("-", "–")})
    fechas = sorted(horas[PERSONAS[0]].keys())
    esperadas = [INICIO + dt.timedelta(days=i) for i in range((FIN - INICIO).days + 1)]
    if fechas != esperadas:
        raise SystemExit("Las fechas del JSON no cubren 15/06 -> 04/10/2026 sin huecos")
    for p in TODAS:
        if sorted(horas[p].keys()) != esperadas:
            raise SystemExit("%s no tiene los 112 días" % p)
    return datos, fechas, horas, semanas, estados


def sumar_stats(lista):
    out = {}
    for k in ("total", "dyf", "nodyf", "domingo", "festivo"):
        out[k] = round(sum(x[k] for x in lista), 2)
    out["dias"] = sum(x["dias"] for x in lista)
    return out


def stats_de_dias(horas_p, fechas, festivos):
    total = round(sum(horas_p[f] for f in fechas), 2)
    dyf = round(sum(horas_p[f] for f in fechas if es_dyf(f, festivos)), 2)
    domingo = round(sum(horas_p[f] for f in fechas if es_domingo(f)), 2)
    festivo = round(sum(horas_p[f] for f in fechas if es_festivo(f, festivos)), 2)
    return {
        "total": total,
        "dyf": dyf,
        "nodyf": round(total - dyf, 2),
        "dias": sum(1 for f in fechas if horas_p[f] > 0),
        "domingo": domingo,
        "festivo": festivo,
    }


def calcular(horas, fechas, semanas, festivos):
    mensual = {}
    for p in TODAS:
        for m, _, _ in MESES:
            fs = [f for f in fechas if f.month == m]
            mensual[(p, m)] = stats_de_dias(horas[p], fs, festivos)
    semanal = {}
    for p in TODAS:
        for s in semanas:
            fs = [s["inicio"] + dt.timedelta(days=i) for i in range(7)]
            semanal[(p, s["numero"])] = stats_de_dias(horas[p], fs, festivos)
    tot_persona = {p: sumar_stats([mensual[(p, m)] for m, _, _ in MESES]) for p in PERSONAS}
    tot_equipo = sumar_stats([tot_persona[p] for p in PERSONAS])
    tot_mes = {m: sumar_stats([mensual[(p, m)] for p in PERSONAS]) for m, _, _ in MESES}
    yo_mensual = {m: mensual[(JEFA, m)] for m, _, _ in MESES}
    yo_tot = sumar_stats(list(yo_mensual.values()))
    yo_semanal = {s["numero"]: semanal[(JEFA, s["numero"])] for s in semanas}
    return {
        "mensual": mensual,
        "semanal": semanal,
        "tot_persona": tot_persona,
        "tot_equipo": tot_equipo,
        "tot_mes": tot_mes,
        "yo_mensual": yo_mensual,
        "yo_tot": yo_tot,
        "yo_semanal": yo_semanal,
    }


# ---------------------------------------------------------------------------
# Nóminas: datos por trabajadora y mes (vacaciones, bajas...) y meses
# ---------------------------------------------------------------------------
def es_baja_info(info):
    """¿El día es de baja? Estado «baja» o una nota que contenga «baja»/«incapacidad»."""
    estado = str(info.get("estado") or "").strip().lower()
    if estado in ("baja", "baja_medica", "baja médica", "incapacidad", "it"):
        return True
    nota = str(info.get("nota") or "").strip().lower()
    return "baja" in nota or "incapacidad" in nota


def texto_rangos(fechas):
    """[date, ...] -> '22/06–28/06; 01/07–03/07' (o '—' si no hay fechas)."""
    if not fechas:
        return "—"
    fs = sorted(fechas)
    rangos = []
    ini = prev = fs[0]
    for f in fs[1:]:
        if (f - prev).days == 1:
            prev = f
        else:
            rangos.append((ini, prev))
            ini = prev = f
    rangos.append((ini, prev))
    partes = []
    for a, b in rangos:
        if a == b:
            partes.append(a.strftime("%d/%m"))
        else:
            partes.append("%s–%s" % (a.strftime("%d/%m"), b.strftime("%d/%m")))
    return "; ".join(partes)


def calcular_nominas(horas, estados, fechas, festivos):
    """Datos de nóminas por (persona, mes): horas separadas, días, vacaciones y bajas.

    Claves por fila: total, dyf (= festivas), nodyf (= laborables), domingo,
    festivo, dias; vac_dias, vac_periodo, baja_dias, baja_periodo.
    """
    nominas = {}
    for p in TODAS:
        for m, _, _ in MESES:
            fs = [f for f in fechas if f.month == m]
            st = stats_de_dias(horas[p], fs, festivos)
            vac = [f for f in fs if estados[p][f]["estado"] == "vac"]
            baja = [f for f in fs if es_baja_info(estados[p][f])]
            nominas[(p, m)] = dict(
                st,
                vac_dias=len(vac),
                vac_periodo=texto_rangos(vac),
                baja_dias=len(baja),
                baja_periodo=texto_rangos(baja),
            )
    return nominas


def datos_meses(fechas, festivos):
    """Info por mes para el desplegable: periodo en los datos, días y festivos."""
    out = {}
    for m, nombre, periodo in MESES:
        fs = [f for f in fechas if f.month == m]
        fest = [f for f in fs if es_festivo(f, festivos)]
        if fest:
            txt = "; ".join("%s %s (%s)" % (f.strftime("%d/%m"), festivos[f.isoformat()],
                                            DIAS_SEMANA[f.weekday()]) for f in fest)
        else:
            txt = "—"
        out[m] = {"nombre": nombre, "periodo": periodo, "dias": len(fs), "festivos": txt}
    return out


# ---------------------------------------------------------------------------
# Hoja 1 · Resumen mensual
# ---------------------------------------------------------------------------
def construir_resumen(wb, semanas, fechas, horas, festivos, calc):
    ws = wb.active
    ws.title = "Resumen mensual"
    ws.sheet_properties.tabColor = C_VERDE
    ws.sheet_view.showGridLines = False
    anchos = {"A": 15, "B": 16, "C": 20, "D": 13, "E": 12.5, "F": 13.5, "G": 13.5,
              "H": 15, "I": 13, "J": 12.5, "K": 13.5, "L": 13.5}
    for col, w in anchos.items():
        ws.column_dimensions[col].width = w

    mensual = calc["mensual"]
    tot_persona = calc["tot_persona"]
    tot_equipo = calc["tot_equipo"]
    tot_mes = calc["tot_mes"]
    yo_tot = calc["yo_tot"]

    fusionar(ws, "A1:L1", "MALATO · Resumen mensual de horas · verano 2026",
             font=F(18, True, color=C_VERDE), align=AL_IZQ)
    ws.row_dimensions[1].height = 32
    fusionar(ws, "A2:L2",
             "Del 15/06/2026 al 04/10/2026 · 16 semanas · 112 días · OP 1–3 y COORD 1–2 "
             "(la Jefa va en hoja aparte) · solo horas, sin importes",
             font=F(10.5, italic=True, color=C_GRIS), align=AL_IZQ)
    ws.row_dimensions[2].height = 18
    fusionar(ws, "A3:F3",
             "Criterio: DyF = domingos y festivos (se paga diferente) · el resto "
             "(lunes a sábado no festivos) NO es DyF",
             font=F(10, True, color=C_AMBAR_OSC), align=AL_IZQ)
    ws.row_dimensions[3].height = 18
    escribir(ws, 3, 8, "Leyenda:", font=F(10, True, color=C_GRIS), align=AL_DER)
    escribir(ws, 3, 9, "DyF", font=F(10, True, color=C_AMBAR_TEXTO), fill=R(C_AMBAR_CLARO),
             borde=BORDE_CELDA, align=AL_CEN)
    escribir(ws, 3, 10, "no DyF", font=F(10, color=C_TEXTO), fill=R("FFFFFF"),
             borde=BORDE_CELDA, align=AL_CEN)
    escribir(ws, 3, 11, "Total", font=F(10, True, color=C_VERDE), fill=R(C_VERDE_CLARO),
             borde=BORDE_CELDA, align=AL_CEN)
    ws.row_dimensions[4].height = 6

    # --- Bloque 1: por trabajadora y mes (filtrable) ---
    seccion(ws, 5, 1, 7, "1 · POR TRABAJADORA Y MES  ·  filtra u ordena con las flechas de la cabecera")
    seccion(ws, 5, 8, 12, "2 · TOTALES POR TRABAJADORA")
    cabeceras_1 = ["Trabajadora", "Mes", "Periodo", "Horas totales", "Horas DyF",
                   "Horas no-DyF", "Días trabajados"]
    for i, t in enumerate(cabeceras_1, start=1):
        cabecera(ws, 6, i, t, fondo=(C_AMBAR_HEADER if i == 5 else C_VERDE),
                 alin=(AL_IZQ_IND if i == 1 else AL_CAB))
    cabeceras_2 = ["Trabajadora", "Horas totales", "Horas DyF", "Horas no-DyF", "Días trabajados"]
    for i, t in enumerate(cabeceras_2, start=8):
        cabecera(ws, 6, i, t, fondo=(C_AMBAR_HEADER if i == 10 else C_VERDE),
                 alin=(AL_IZQ_IND if i == 8 else AL_CAB))
    ws.row_dimensions[6].height = 32

    for i, p in enumerate(PERSONAS):
        banda = C_VERDE_BANDA if i % 2 == 0 else "FFFFFF"
        for k, (m, nombre, periodo) in enumerate(MESES):
            r = 7 + i * 5 + k
            st = mensual[(p, m)]
            parcial = periodo.endswith("parcial")
            escribir(ws, r, 1, p, font=F(10.5, True, color=C_TEXTO), fill=R(banda),
                     borde=BORDE_CELDA, align=AL_IZQ_IND)
            escribir(ws, r, 2, nombre, font=F(10.5, color=C_TEXTO), fill=R(banda),
                     borde=BORDE_CELDA, align=AL_IZQ_IND)
            escribir(ws, r, 3, periodo,
                     font=F(9.5, italic=parcial, color=(C_GRIS if parcial else C_TEXTO)),
                     fill=R(banda), borde=BORDE_CELDA, align=AL_CEN)
            escribir(ws, r, 4, st["total"], font=F(10.5, color=C_VERDE_OSC),
                     fill=R(C_VERDE_CLARO), borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
            escribir(ws, r, 5, st["dyf"], font=F(10.5, True, color=C_AMBAR_TEXTO),
                     fill=R(C_AMBAR_CLARO), borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
            escribir(ws, r, 6, st["nodyf"], font=F(10.5, color=C_TEXTO), fill=R(banda),
                     borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
            escribir(ws, r, 7, st["dias"], font=F(10.5, color=C_TEXTO), fill=R(banda),
                     borde=BORDE_CELDA, align=AL_CEN, formato="0")
            ws.row_dimensions[r].height = 17

    # Total del bloque 1
    r = 32
    fusionar(ws, "A%d:C%d" % (r, r), "TOTAL EQUIPO (5 trabajadoras · 16 semanas)",
             font=F(10.5, True, color=C_VERDE_OSC), fill=R(C_VERDE_TOTAL),
             borde=BORDE_TOTAL, align=AL_IZQ_IND)
    escribir(ws, r, 4, tot_equipo["total"], font=F(11, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
    escribir(ws, r, 5, tot_equipo["dyf"], font=F(11, True, color="5C2A04"),
             fill=R(C_AMBAR), borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
    escribir(ws, r, 6, tot_equipo["nodyf"], font=F(11, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
    escribir(ws, r, 7, tot_equipo["dias"], font=F(11, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_CEN, formato="0")
    ws.row_dimensions[r].height = 21

    # --- Bloque 2: totales por trabajadora (H:L) ---
    for i, p in enumerate(PERSONAS):
        r = 7 + i
        st = tot_persona[p]
        banda = C_VERDE_BANDA if i % 2 == 0 else "FFFFFF"
        escribir(ws, r, 8, p, font=F(10.5, True, color=C_TEXTO), fill=R(banda),
                 borde=BORDE_CELDA, align=AL_IZQ_IND)
        escribir(ws, r, 9, st["total"], font=F(10.5, color=C_VERDE_OSC),
                 fill=R(C_VERDE_CLARO), borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
        escribir(ws, r, 10, st["dyf"], font=F(10.5, True, color=C_AMBAR_TEXTO),
                 fill=R(C_AMBAR_CLARO), borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
        escribir(ws, r, 11, st["nodyf"], font=F(10.5, color=C_TEXTO), fill=R(banda),
                 borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
        escribir(ws, r, 12, st["dias"], font=F(10.5, color=C_TEXTO), fill=R(banda),
                 borde=BORDE_CELDA, align=AL_CEN, formato="0")
    r = 12
    escribir(ws, r, 8, "TOTAL EQUIPO", font=F(10.5, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_IZQ_IND)
    escribir(ws, r, 9, tot_equipo["total"], font=F(10.5, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
    escribir(ws, r, 10, tot_equipo["dyf"], font=F(10.5, True, color="5C2A04"),
             fill=R(C_AMBAR), borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
    escribir(ws, r, 11, tot_equipo["nodyf"], font=F(10.5, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
    escribir(ws, r, 12, tot_equipo["dias"], font=F(10.5, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_CEN, formato="0")
    ws.row_dimensions[r].height = 20

    # --- Bloque 3: totales por mes (H:L) ---
    seccion(ws, 14, 8, 12, "3 · TOTALES POR MES")
    cabeceras_3 = ["Mes", "Horas totales", "Horas DyF", "Horas no-DyF", "Días-persona"]
    for i, t in enumerate(cabeceras_3, start=8):
        cabecera(ws, 15, i, t, fondo=(C_AMBAR_HEADER if i == 10 else C_VERDE),
                 alin=(AL_IZQ_IND if i == 8 else AL_CAB))
    ws.row_dimensions[15].height = 30
    for k, (m, nombre, _) in enumerate(MESES):
        r = 16 + k
        st = tot_mes[m]
        escribir(ws, r, 8, nombre, font=F(10.5, color=C_TEXTO), fill=R("FFFFFF"),
                 borde=BORDE_CELDA, align=AL_IZQ_IND)
        escribir(ws, r, 9, st["total"], font=F(10.5, color=C_VERDE_OSC),
                 fill=R(C_VERDE_CLARO), borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
        escribir(ws, r, 10, st["dyf"], font=F(10.5, True, color=C_AMBAR_TEXTO),
                 fill=R(C_AMBAR_CLARO), borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
        escribir(ws, r, 11, st["nodyf"], font=F(10.5, color=C_TEXTO), fill=R("FFFFFF"),
                 borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
        escribir(ws, r, 12, st["dias"], font=F(10.5, color=C_TEXTO), fill=R("FFFFFF"),
                 borde=BORDE_CELDA, align=AL_CEN, formato="0")
        ws.row_dimensions[r].height = 17
    r = 21
    escribir(ws, r, 8, "TOTAL", font=F(10.5, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_IZQ_IND)
    escribir(ws, r, 9, tot_equipo["total"], font=F(10.5, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
    escribir(ws, r, 10, tot_equipo["dyf"], font=F(10.5, True, color="5C2A04"),
             fill=R(C_AMBAR), borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
    escribir(ws, r, 11, tot_equipo["nodyf"], font=F(10.5, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
    escribir(ws, r, 12, tot_equipo["dias"], font=F(10.5, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_CEN, formato="0")
    ws.row_dimensions[r].height = 20
    fusionar(ws, "H22:L22",
             "Días-persona = suma de días trabajados de las 5 personas; no son días naturales del mes.",
             font=F(9, italic=True, color=C_GRIS), align=AL_ENV)
    ws.row_dimensions[22].height = 26

    # --- Notas al pie del bloque 1 ---
    ws.row_dimensions[33].height = 8
    fusionar(ws, "A34:G34",
             "Nota: la Jefa (YO) no se mezcla con OP/COORD. Sus horas (%s h · %s DyF · %d días) "
             "están en la hoja «Jefa (YO)» y no entran en estos totales."
             % (es_num(yo_tot["total"]), es_num(yo_tot["dyf"]), yo_tot["dias"]),
             font=F(9.5, italic=True, color=C_GRIS), align=AL_ENV)
    ws.row_dimensions[34].height = 28
    fusionar(ws, "A35:G35",
             "Prueba automática: docs/turnos/prueba-resumen-mensual.py · comprueba que la suma "
             "de las 16 semanas de cada trabajadora = su total, que DyF = horas de domingos + "
             "festivos y que total = DyF + no-DyF.",
             font=F(9.5, italic=True, color=C_GRIS), align=AL_ENV)
    ws.row_dimensions[35].height = 28
    fusionar(ws, "A36:G36",
             "Fuente: docs/turnos/datos-semanas.json · Festivos: calendario de la app "
             "(25/07/2026 Santiago y 15/08/2026 Asunción, ambos sábados).",
             font=F(9.5, italic=True, color=C_GRIS), align=AL_ENV)
    ws.row_dimensions[36].height = 20

    # --- Gráfico de apoyo (H24): barras horizontales apiladas, cabe en una página ---
    chart = BarChart()
    chart.type = "bar"
    chart.grouping = "stacked"
    chart.overlap = 100
    chart.style = 10
    chart.title = "Horas por trabajadora · DyF vs no-DyF"
    chart.y_axis.title = "Horas"
    chart.y_axis.numFmt = "0"
    chart.y_axis.majorGridlines = None
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    chart.x_axis.tickLblSkip = 1   # que se vean las 5 trabajadoras en el eje
    chart.x_axis.tickMarkSkip = 1
    datos_graf = Reference(ws, min_col=10, max_col=11, min_row=6, max_row=11)
    cats = Reference(ws, min_col=8, min_row=7, max_row=11)
    chart.add_data(datos_graf, titles_from_data=True)
    chart.set_categories(cats)
    s0 = chart.series[0]
    s0.graphicalProperties.solidFill = C_AMBAR
    s0.graphicalProperties.line.solidFill = C_AMBAR_OSC
    s1 = chart.series[1]
    s1.graphicalProperties.solidFill = "A8C8B0"
    s1.graphicalProperties.line.solidFill = "6E9A7E"
    chart.legend.position = "b"
    chart.width = 13.2
    chart.height = 7.8
    ws.add_chart(chart, "H24")

    ws.auto_filter.ref = "A6:G31"
    ws.freeze_panes = "A7"
    return ws


# ---------------------------------------------------------------------------
# Hoja 2 · Detalle semanal
# ---------------------------------------------------------------------------
def construir_semanal(wb, semanas, horas, festivos, calc):
    ws = wb.create_sheet("Detalle semanal")
    ws.sheet_properties.tabColor = C_AMBAR_HEADER
    ws.sheet_view.showGridLines = False
    anchos = {"A": 13, "B": 13, "C": 11, "D": 11, "E": 11, "F": 11, "G": 11,
              "H": 11, "I": 11, "J": 11, "K": 11, "L": 11, "M": 12.5, "N": 11}
    for col, w in anchos.items():
        ws.column_dimensions[col].width = w

    semanal = calc["semanal"]
    tot_persona = calc["tot_persona"]
    tot_equipo = calc["tot_equipo"]

    fusionar(ws, "A1:N1", "MALATO · Detalle semanal de horas · 16 semanas (15/06 → 04/10/2026)",
             font=F(18, True, color=C_VERDE), align=AL_IZQ)
    ws.row_dimensions[1].height = 32
    fusionar(ws, "A2:N2",
             "Por trabajadora y semana: horas totales y, de ellas, horas DyF (domingos y festivos). "
             "La columna «DyF» va en ámbar.",
             font=F(10.5, italic=True, color=C_GRIS), align=AL_IZQ)
    ws.row_dimensions[2].height = 18
    fusionar(ws, "A3:N3",
             "Cada semana es de lunes a domingo. Las 16 semanas de cada trabajadora suman su total "
             "del «Resumen mensual». Debajo está el detalle largo (filtrable) con no-DyF, domingos, "
             "festivos y días trabajados.",
             font=F(10, italic=True, color=C_GRIS), align=AL_IZQ)
    ws.row_dimensions[3].height = 18
    ws.row_dimensions[4].height = 6

    # --- Matriz: semanas × trabajadoras ---
    fusionar(ws, "A5:B5", "Semana", font=F(10.5, True, color="FFFFFF"),
             fill=R(C_VERDE), borde=BORDE_CABECERA, align=AL_CAB)
    for j, p in enumerate(PERSONAS):
        c1 = 3 + 2 * j
        c2 = c1 + 1
        rango = "%s5:%s5" % (get_column_letter(c1), get_column_letter(c2))
        fusionar(ws, rango, p, font=F(10.5, True, color="FFFFFF"), fill=R(C_VERDE),
                 borde=BORDE_CABECERA, align=AL_CAB)
    fusionar(ws, "M5:N5", "TOTAL EQUIPO (5)", font=F(10.5, True, color="FFFFFF"),
             fill=R(C_VERDE_OSC), borde=BORDE_CABECERA, align=AL_CAB)
    ws.row_dimensions[5].height = 21
    cabecera(ws, 6, 1, "Semana", alin=AL_CAB)
    cabecera(ws, 6, 2, "Fechas", alin=AL_CAB)
    for j in range(5):
        c1 = 3 + 2 * j
        cabecera(ws, 6, c1, "Horas", alin=AL_CAB)
        cabecera(ws, 6, c1 + 1, "DyF", fondo=C_AMBAR_HEADER, alin=AL_CAB)
    cabecera(ws, 6, 13, "Horas", alin=AL_CAB)
    cabecera(ws, 6, 14, "DyF", fondo=C_AMBAR_HEADER, alin=AL_CAB)
    ws.row_dimensions[6].height = 20

    for k, s in enumerate(semanas):
        r = 7 + k
        num = s["numero"]
        banda = C_VERDE_BANDA if k % 2 == 0 else "FFFFFF"
        escribir(ws, r, 1, num, font=F(10.5, True, color=C_VERDE_OSC), fill=R(banda),
                 borde=BORDE_CELDA, align=AL_CEN, formato="0")
        escribir(ws, r, 2, s["texto"], font=F(10.5, color=C_TEXTO), fill=R(banda),
                 borde=BORDE_CELDA, align=AL_CEN)
        for j, p in enumerate(PERSONAS):
            st = semanal[(p, num)]
            c1 = 3 + 2 * j
            escribir(ws, r, c1, st["total"], font=F(10.5, color=C_VERDE_OSC),
                     fill=R(C_VERDE_CLARO), borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
            escribir(ws, r, c1 + 1, st["dyf"], font=F(10.5, True, color=C_AMBAR_TEXTO),
                     fill=R(C_AMBAR_CLARO), borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
        equipo = sumar_stats([semanal[(p, num)] for p in PERSONAS])
        escribir(ws, r, 13, equipo["total"], font=F(10.5, True, color=C_VERDE_OSC),
                 fill=R(C_VERDE_CLARO), borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
        escribir(ws, r, 14, equipo["dyf"], font=F(10.5, True, color=C_AMBAR_TEXTO),
                 fill=R(C_AMBAR_CLARO), borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
        ws.row_dimensions[r].height = 17

    r = 23
    fusionar(ws, "A%d:B%d" % (r, r), "TOTAL", font=F(10.5, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_IZQ_IND)
    for j, p in enumerate(PERSONAS):
        c1 = 3 + 2 * j
        escribir(ws, r, c1, tot_persona[p]["total"], font=F(10.5, True, color=C_VERDE_OSC),
                 fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
        escribir(ws, r, c1 + 1, tot_persona[p]["dyf"], font=F(10.5, True, color="5C2A04"),
                 fill=R(C_AMBAR), borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
    escribir(ws, r, 13, tot_equipo["total"], font=F(10.5, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
    escribir(ws, r, 14, tot_equipo["dyf"], font=F(10.5, True, color="5C2A04"),
             fill=R(C_AMBAR), borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
    ws.row_dimensions[r].height = 21
    ws.row_dimensions[24].height = 8

    # --- Detalle largo filtrable ---
    seccion(ws, 26, 1, 9,
            "DETALLE LARGO POR TRABAJADORA Y SEMANA · 80 filas · filtra u ordena con las flechas")
    cabeceras = ["Trabajadora", "Semana", "Fechas", "Horas totales", "Horas DyF",
                 "Horas no-DyF", "Días trabajados", "Horas domingo", "Horas festivo"]
    for i, t in enumerate(cabeceras, start=1):
        fondo = C_AMBAR_HEADER if i == 5 else C_VERDE
        cabecera(ws, 27, i, t, fondo=fondo, alin=(AL_IZQ_IND if i == 1 else AL_CAB))
    ws.row_dimensions[27].height = 34

    for i, p in enumerate(PERSONAS):
        banda = C_VERDE_BANDA if i % 2 == 0 else "FFFFFF"
        for k, s in enumerate(semanas):
            r = 28 + i * 16 + k
            num = s["numero"]
            st = semanal[(p, num)]
            escribir(ws, r, 1, p, font=F(10.5, True, color=C_TEXTO), fill=R(banda),
                     borde=BORDE_CELDA, align=AL_IZQ_IND)
            escribir(ws, r, 2, num, font=F(10.5, color=C_TEXTO), fill=R(banda),
                     borde=BORDE_CELDA, align=AL_CEN, formato="0")
            escribir(ws, r, 3, s["texto"], font=F(10.5, color=C_TEXTO), fill=R(banda),
                     borde=BORDE_CELDA, align=AL_CEN)
            escribir(ws, r, 4, st["total"], font=F(10.5, color=C_VERDE_OSC),
                     fill=R(C_VERDE_CLARO), borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
            escribir(ws, r, 5, st["dyf"], font=F(10.5, True, color=C_AMBAR_TEXTO),
                     fill=R(C_AMBAR_CLARO), borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
            escribir(ws, r, 6, st["nodyf"], font=F(10.5, color=C_TEXTO), fill=R(banda),
                     borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
            escribir(ws, r, 7, st["dias"], font=F(10.5, color=C_TEXTO), fill=R(banda),
                     borde=BORDE_CELDA, align=AL_CEN, formato="0")
            escribir(ws, r, 8, st["domingo"], font=F(10.5, color=C_TEXTO),
                     fill=R("FFF4E2"), borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
            escribir(ws, r, 9, st["festivo"], font=F(10.5, color=C_TEXTO),
                     fill=R("FFF4E2"), borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
            ws.row_dimensions[r].height = 17

    r = 108
    fusionar(ws, "A%d:C%d" % (r, r), "TOTAL EQUIPO (5 trabajadoras · 16 semanas)",
             font=F(10.5, True, color=C_VERDE_OSC), fill=R(C_VERDE_TOTAL),
             borde=BORDE_TOTAL, align=AL_IZQ_IND)
    valores = {"total": tot_equipo["total"], "dyf": tot_equipo["dyf"], "nodyf": tot_equipo["nodyf"],
               "dias": tot_equipo["dias"], "domingo": tot_equipo["domingo"],
               "festivo": tot_equipo["festivo"]}
    for j, clave in enumerate(["total", "dyf", "nodyf", "dias", "domingo", "festivo"], start=4):
        es_dyf_col = clave in ("dyf", "domingo", "festivo")
        fondo = C_AMBAR if clave == "dyf" else (C_VERDE_TOTAL if not es_dyf_col else "F7D9A8")
        color = "5C2A04" if es_dyf_col else C_VERDE_OSC
        escribir(ws, r, j, valores[clave], font=F(10.5, True, color=color), fill=R(fondo),
                 borde=BORDE_TOTAL, align=AL_CEN, formato=("0" if clave == "dias" else "0.00"))
    ws.row_dimensions[r].height = 21

    fusionar(ws, "A110:I110",
             "El detalle largo incluye no-DyF, Horas domingo y Horas festivo. Los dos festivos del "
             "periodo (25/07 Santiago y 15/08 Asunción) caen en sábado; ninguno en domingo, así que "
             "DyF = Horas domingo + Horas festivo. Si un festivo cayera en domingo, se contaría una "
             "sola vez.",
             font=F(9, italic=True, color=C_GRIS), align=AL_ENV)
    ws.row_dimensions[109].height = 8
    ws.row_dimensions[110].height = 42

    ws.auto_filter.ref = "A27:I107"
    return ws


# ---------------------------------------------------------------------------
# Hoja 3 · Detalle por día
# ---------------------------------------------------------------------------
def construir_diario(wb, semanas, fechas, horas, festivos, calc):
    ws = wb.create_sheet("Detalle por día")
    ws.sheet_properties.tabColor = C_CORAL_HEADER
    ws.sheet_view.showGridLines = False
    anchos = {"A": 12, "B": 11, "C": 9, "D": 16, "E": 8, "F": 10, "G": 10,
              "H": 10, "I": 10, "J": 10, "K": 12}
    for col, w in anchos.items():
        ws.column_dimensions[col].width = w

    tot_persona = calc["tot_persona"]
    tot_equipo = calc["tot_equipo"]

    fusionar(ws, "A1:K1", "MALATO · Detalle por día · 112 días (15/06 → 04/10/2026)",
             font=F(18, True, color=C_VERDE), align=AL_IZQ)
    ws.row_dimensions[1].height = 32
    fusionar(ws, "A2:K2",
             "Horas por trabajadora y día. En ámbar los domingos; en coral los festivos (ambos son DyF). "
             "Un sábado normal NO es DyF. Vacaciones y libres = 0 h.",
             font=F(10.5, italic=True, color=C_GRIS), align=AL_IZQ)
    ws.row_dimensions[2].height = 18
    fusionar(ws, "A3:F3",
             "Festivos de la app: 25/07 Santiago y 15/08 Asunción (sábados).",
             font=F(9.5, italic=True, color=C_GRIS), align=AL_IZQ)
    fusionar(ws, "G3:H3", "domingo = DyF", font=F(9.5, True, color=C_AMBAR_OSC),
             fill=R(C_AMBAR_DIA), borde=BORDE_CELDA, align=AL_CEN)
    fusionar(ws, "I3:J3", "festivo = DyF", font=F(9.5, True, color=C_CORAL_OSC),
             fill=R(C_CORAL), borde=BORDE_CELDA, align=AL_CEN)
    ws.row_dimensions[3].height = 18
    ws.row_dimensions[4].height = 6

    seccion(ws, 5, 1, 11,
            "DETALLE POR DÍA · OP 1–3 y COORD 1–2 · filas resaltadas = DyF · 112 días seguidos")
    cabeceras = ["Fecha", "Día", "Festivo", "Nombre festivo", "¿DyF?", "OP 1", "OP 2", "OP 3",
                 "COORD 1", "COORD 2", "Total equipo"]
    for i, t in enumerate(cabeceras, start=1):
        if i in (3, 4):
            fondo = C_CORAL_HEADER
        elif i == 5:
            fondo = C_AMBAR_HEADER
        elif i == 11:
            fondo = C_VERDE_OSC
        else:
            fondo = C_VERDE
        cabecera(ws, 6, i, t, fondo=fondo, alin=(AL_IZQ_IND if i == 4 else AL_CAB))
    ws.row_dimensions[6].height = 30

    for k, f in enumerate(fechas):
        r = 7 + k
        iso = f.isoformat()
        fest = iso in festivos
        dom = es_domingo(f)
        dyf = dom or fest
        if fest:
            fondo = C_CORAL
            color_fuerte = C_CORAL_OSC
        elif dom:
            fondo = C_AMBAR_DIA
            color_fuerte = C_AMBAR_OSC
        else:
            fondo = "FFFFFF"
            color_fuerte = C_TEXTO
        # Fecha y día
        escribir(ws, r, 1, f, font=F(10.5, bool(dyf), color=color_fuerte),
                 fill=R(fondo), borde=BORDE_CELDA, align=AL_CEN, formato="DD/MM/YYYY")
        escribir(ws, r, 2, DIAS_SEMANA[f.weekday()], font=F(10.5, bool(dyf), color=color_fuerte),
                 fill=R(fondo), borde=BORDE_CELDA, align=AL_CEN)
        escribir(ws, r, 3, "Sí" if fest else "No", font=F(10.5, fest, color=(color_fuerte if fest else C_TEXTO)),
                 fill=R(fondo), borde=BORDE_CELDA, align=AL_CEN)
        escribir(ws, r, 4, festivos.get(iso, "—"),
                 font=F(10.5, fest, color=(color_fuerte if fest else C_GRIS)),
                 fill=R(fondo), borde=BORDE_CELDA, align=AL_CEN)
        escribir(ws, r, 5, "Sí" if dyf else "No", font=F(10.5, dyf, color=(color_fuerte if dyf else C_TEXTO)),
                 fill=R(fondo), borde=BORDE_CELDA, align=AL_CEN)
        total_dia = 0.0
        for j, p in enumerate(PERSONAS):
            h = horas[p][f]
            total_dia += h
            if h == 0:
                color_h, negrita_h = "A6ADA5", False
            elif dyf:
                color_h, negrita_h = "5C2A04", True
            else:
                color_h, negrita_h = C_TEXTO, False
            escribir(ws, r, 6 + j, h, font=F(10.5, negrita_h, color=color_h), fill=R(fondo),
                     borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
        total_dia = round(total_dia, 2)
        if total_dia == 0:
            color_t, negrita_t = "A6ADA5", False
        else:
            color_t, negrita_t = C_VERDE_OSC, True
        fondo_t = fondo if dyf else ("F1F7EE" if total_dia > 0 else "FFFFFF")
        escribir(ws, r, 11, total_dia, font=F(10.5, negrita_t, color=color_t), fill=R(fondo_t),
                 borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
        ws.row_dimensions[r].height = 16.5

    # Totales al pie
    r = 119
    fusionar(ws, "A%d:E%d" % (r, r), "TOTAL HORAS (112 días)", font=F(10.5, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_IZQ_IND)
    for j, p in enumerate(PERSONAS):
        escribir(ws, r, 6 + j, tot_persona[p]["total"], font=F(10.5, True, color=C_VERDE_OSC),
                 fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
    escribir(ws, r, 11, tot_equipo["total"], font=F(10.5, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
    ws.row_dimensions[r].height = 21

    r = 120
    fusionar(ws, "A%d:E%d" % (r, r), "DE ELLAS DyF (domingos + festivos)",
             font=F(10.5, True, color="5C2A04"), fill=R(C_AMBAR), borde=BORDE_TOTAL, align=AL_IZQ_IND)
    for j, p in enumerate(PERSONAS):
        escribir(ws, r, 6 + j, tot_persona[p]["dyf"], font=F(10.5, True, color="5C2A04"),
                 fill=R(C_AMBAR), borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
    escribir(ws, r, 11, tot_equipo["dyf"], font=F(10.5, True, color="5C2A04"),
             fill=R(C_AMBAR), borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
    ws.row_dimensions[r].height = 21

    r = 121
    fusionar(ws, "A%d:E%d" % (r, r), "RESTO NO DyF (lunes a sábado no festivos)",
             font=F(10.5, True, color=C_VERDE_OSC), fill=R(C_VERDE_CLARO),
             borde=BORDE_TOTAL, align=AL_IZQ_IND)
    for j, p in enumerate(PERSONAS):
        escribir(ws, r, 6 + j, tot_persona[p]["nodyf"], font=F(10.5, True, color=C_VERDE_OSC),
                 fill=R(C_VERDE_CLARO), borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
    escribir(ws, r, 11, tot_equipo["nodyf"], font=F(10.5, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_CLARO), borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
    ws.row_dimensions[r].height = 21

    ws.row_dimensions[122].height = 8
    fusionar(ws, "A123:K123",
             "Cada fila es un día natural: las horas se asignan a la fecha (no al inicio de la semana). "
             "Los totales de abajo cuadran con la hoja «Resumen mensual».",
             font=F(9, italic=True, color=C_GRIS), align=AL_ENV)
    ws.row_dimensions[123].height = 20
    fusionar(ws, "A124:K124",
             "Las 4 semanas que cruzan de mes (3, 7, 12 y 16) se reparten por día natural: 29–30/06 van "
             "a junio y 1–5/07 a julio, etc.",
             font=F(9, italic=True, color=C_GRIS), align=AL_ENV)
    ws.row_dimensions[124].height = 20

    ws.auto_filter.ref = "A6:K118"
    ws.freeze_panes = "A7"
    return ws


# ---------------------------------------------------------------------------
# Hoja 4 · Jefa (YO)
# ---------------------------------------------------------------------------
def construir_jefa(wb, semanas, fechas, horas, festivos, calc):
    ws = wb.create_sheet("Jefa (YO)")
    ws.sheet_properties.tabColor = "6D28D9"
    ws.sheet_view.showGridLines = False
    anchos = {"A": 16, "B": 18, "C": 12.5, "D": 11.5, "E": 12.5, "F": 15, "G": 12.5, "H": 12.5}
    for col, w in anchos.items():
        ws.column_dimensions[col].width = w

    yo_mensual = calc["yo_mensual"]
    yo_semanal = calc["yo_semanal"]
    yo_tot = calc["yo_tot"]
    tot_equipo = calc["tot_equipo"]

    fusionar(ws, "A1:H1", "MALATO · Jefa (YO) · horas de verano 2026 (hoja aparte)",
             font=F(18, True, color=C_VERDE), align=AL_IZQ)
    ws.row_dimensions[1].height = 32
    fusionar(ws, "A2:H2",
             "La Jefa (YO) no se mezcla con OP/COORD: su resumen y su detalle están en esta hoja y "
             "no entran en los totales del equipo.",
             font=F(10.5, italic=True, color=C_GRIS), align=AL_IZQ)
    ws.row_dimensions[2].height = 18
    fusionar(ws, "A3:H3",
             "Del 15/06/2026 al 04/10/2026 · 16 semanas · 112 días · solo horas, sin importes · "
             "DyF = domingos y festivos.",
             font=F(10, italic=True, color=C_GRIS), align=AL_IZQ)
    ws.row_dimensions[3].height = 18
    ws.row_dimensions[4].height = 6

    # --- 1 · Resumen mensual ---
    seccion(ws, 5, 1, 6, "1 · RESUMEN MENSUAL · JEFA (YO)")
    cabeceras = ["Mes", "Periodo", "Horas totales", "Horas DyF", "Horas no-DyF", "Días trabajados"]
    for i, t in enumerate(cabeceras, start=1):
        cabecera(ws, 6, i, t, fondo=(C_AMBAR_HEADER if i == 4 else C_VERDE),
                 alin=(AL_IZQ_IND if i == 1 else AL_CAB))
    ws.row_dimensions[6].height = 30
    for k, (m, nombre, periodo) in enumerate(MESES):
        r = 7 + k
        st = yo_mensual[m]
        parcial = periodo.endswith("parcial")
        escribir(ws, r, 1, nombre, font=F(10.5, color=C_TEXTO), fill=R("FFFFFF"),
                 borde=BORDE_CELDA, align=AL_IZQ_IND)
        escribir(ws, r, 2, periodo,
                 font=F(9.5, italic=parcial, color=(C_GRIS if parcial else C_TEXTO)),
                 fill=R("FFFFFF"), borde=BORDE_CELDA, align=AL_CEN)
        escribir(ws, r, 3, st["total"], font=F(10.5, color=C_VERDE_OSC), fill=R(C_VERDE_CLARO),
                 borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
        escribir(ws, r, 4, st["dyf"], font=F(10.5, True, color=C_AMBAR_TEXTO),
                 fill=R(C_AMBAR_CLARO), borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
        escribir(ws, r, 5, st["nodyf"], font=F(10.5, color=C_TEXTO), fill=R("FFFFFF"),
                 borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
        escribir(ws, r, 6, st["dias"], font=F(10.5, color=C_TEXTO), fill=R("FFFFFF"),
                 borde=BORDE_CELDA, align=AL_CEN, formato="0")
        ws.row_dimensions[r].height = 17
    r = 12
    fusionar(ws, "A%d:B%d" % (r, r), "TOTAL YO (16 semanas)", font=F(10.5, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_IZQ_IND)
    escribir(ws, r, 3, yo_tot["total"], font=F(10.5, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
    escribir(ws, r, 4, yo_tot["dyf"], font=F(10.5, True, color="5C2A04"),
             fill=R(C_AMBAR), borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
    escribir(ws, r, 5, yo_tot["nodyf"], font=F(10.5, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
    escribir(ws, r, 6, yo_tot["dias"], font=F(10.5, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_CEN, formato="0")
    ws.row_dimensions[r].height = 20
    ws.row_dimensions[13].height = 8

    # --- 2 · Detalle semanal ---
    seccion(ws, 14, 1, 8, "2 · DETALLE SEMANAL · JEFA (YO)")
    cabeceras = ["Semana", "Fechas", "Horas totales", "Horas DyF", "Horas no-DyF",
                 "Días trabajados", "Horas domingo", "Horas festivo"]
    for i, t in enumerate(cabeceras, start=1):
        cabecera(ws, 15, i, t, fondo=(C_AMBAR_HEADER if i == 4 else C_VERDE),
                 alin=(AL_IZQ_IND if i == 1 else AL_CAB))
    ws.row_dimensions[15].height = 32
    for k, s in enumerate(semanas):
        r = 16 + k
        num = s["numero"]
        st = yo_semanal[num]
        banda = C_VERDE_BANDA if k % 2 == 0 else "FFFFFF"
        escribir(ws, r, 1, num, font=F(10.5, True, color=C_VERDE_OSC), fill=R(banda),
                 borde=BORDE_CELDA, align=AL_CEN, formato="0")
        escribir(ws, r, 2, s["texto"], font=F(10.5, color=C_TEXTO), fill=R(banda),
                 borde=BORDE_CELDA, align=AL_CEN)
        escribir(ws, r, 3, st["total"], font=F(10.5, color=C_VERDE_OSC), fill=R(C_VERDE_CLARO),
                 borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
        escribir(ws, r, 4, st["dyf"], font=F(10.5, True, color=C_AMBAR_TEXTO),
                 fill=R(C_AMBAR_CLARO), borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
        escribir(ws, r, 5, st["nodyf"], font=F(10.5, color=C_TEXTO), fill=R(banda),
                 borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
        escribir(ws, r, 6, st["dias"], font=F(10.5, color=C_TEXTO), fill=R(banda),
                 borde=BORDE_CELDA, align=AL_CEN, formato="0")
        escribir(ws, r, 7, st["domingo"], font=F(10.5, color=C_TEXTO), fill=R("FFF4E2"),
                 borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
        escribir(ws, r, 8, st["festivo"], font=F(10.5, color=C_TEXTO), fill=R("FFF4E2"),
                 borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
        ws.row_dimensions[r].height = 17
    r = 32
    fusionar(ws, "A%d:B%d" % (r, r), "TOTAL YO", font=F(10.5, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_IZQ_IND)
    for j, clave in enumerate(["total", "dyf", "nodyf", "dias", "domingo", "festivo"], start=3):
        if clave == "dyf":
            fondo, color = C_AMBAR, "5C2A04"
        elif clave in ("domingo", "festivo"):
            fondo, color = "F7D9A8", "5C2A04"
        else:
            fondo, color = C_VERDE_TOTAL, C_VERDE_OSC
        escribir(ws, r, j, yo_tot[clave], font=F(10.5, True, color=color), fill=R(fondo),
                 borde=BORDE_TOTAL, align=AL_CEN, formato=("0" if clave == "dias" else "0.00"))
    ws.row_dimensions[r].height = 20
    ws.row_dimensions[33].height = 8

    # --- 3 · Días trabajados de la Jefa ---
    seccion(ws, 34, 1, 6, "3 · DÍAS TRABAJADOS · JEFA (YO) · solo días con horas (el resto son 0 h)")
    cabeceras = ["Fecha", "Día", "Festivo", "¿DyF?", "Horas", "Mes"]
    for i, t in enumerate(cabeceras, start=1):
        if i == 3:
            fondo = C_CORAL_HEADER
        elif i == 4:
            fondo = C_AMBAR_HEADER
        else:
            fondo = C_VERDE
        cabecera(ws, 35, i, t, fondo=fondo, alin=(AL_IZQ_IND if i == 1 else AL_CAB))
    ws.row_dimensions[35].height = 22
    dias_yo = [f for f in fechas if horas[JEFA][f] > 0]
    for k, f in enumerate(dias_yo):
        r = 36 + k
        iso = f.isoformat()
        fest = iso in festivos
        dom = es_domingo(f)
        dyf = dom or fest
        if fest:
            fondo, color_fuerte = C_CORAL, C_CORAL_OSC
        elif dom:
            fondo, color_fuerte = C_AMBAR_DIA, C_AMBAR_OSC
        else:
            fondo, color_fuerte = "FFFFFF", C_TEXTO
        escribir(ws, r, 1, f, font=F(10.5, bool(dyf), color=color_fuerte), fill=R(fondo),
                 borde=BORDE_CELDA, align=AL_CEN, formato="DD/MM/YYYY")
        escribir(ws, r, 2, DIAS_SEMANA[f.weekday()], font=F(10.5, bool(dyf), color=color_fuerte),
                 fill=R(fondo), borde=BORDE_CELDA, align=AL_CEN)
        escribir(ws, r, 3, "Sí" if fest else "No", font=F(10.5, fest, color=(color_fuerte if fest else C_TEXTO)),
                 fill=R(fondo), borde=BORDE_CELDA, align=AL_CEN)
        escribir(ws, r, 4, "Sí" if dyf else "No", font=F(10.5, dyf, color=(color_fuerte if dyf else C_TEXTO)),
                 fill=R(fondo), borde=BORDE_CELDA, align=AL_CEN)
        escribir(ws, r, 5, horas[JEFA][f], font=F(10.5, dyf, color=(color_fuerte if dyf else C_TEXTO)),
                 fill=R(fondo), borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
        escribir(ws, r, 6, NOMBRE_MES[f.month], font=F(10.5, color=C_TEXTO), fill=R(fondo),
                 borde=BORDE_CELDA, align=AL_CEN)
        ws.row_dimensions[r].height = 17

    r = 36 + len(dias_yo)          # 49
    fusionar(ws, "A%d:D%d" % (r, r), "TOTAL YO (%d días trabajados)" % len(dias_yo),
             font=F(10.5, True, color=C_VERDE_OSC), fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL,
             align=AL_IZQ_IND)
    escribir(ws, r, 5, yo_tot["total"], font=F(10.5, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
    escribir(ws, r, 6, None, fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_CEN)
    ws.row_dimensions[r].height = 20

    r += 1                          # 50
    fusionar(ws, "A%d:D%d" % (r, r), "DE ELLAS DyF (domingos + festivos)",
             font=F(10.5, True, color="5C2A04"), fill=R(C_AMBAR), borde=BORDE_TOTAL, align=AL_IZQ_IND)
    escribir(ws, r, 5, yo_tot["dyf"], font=F(10.5, True, color="5C2A04"), fill=R(C_AMBAR),
             borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
    escribir(ws, r, 6, None, fill=R(C_AMBAR), borde=BORDE_TOTAL, align=AL_CEN)
    ws.row_dimensions[r].height = 20

    r += 1                          # 51
    fusionar(ws, "A%d:D%d" % (r, r), "RESTO NO DyF",
             font=F(10.5, True, color=C_VERDE_OSC), fill=R(C_VERDE_CLARO), borde=BORDE_TOTAL,
             align=AL_IZQ_IND)
    escribir(ws, r, 5, yo_tot["nodyf"], font=F(10.5, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_CLARO), borde=BORDE_TOTAL, align=AL_CEN, formato="0.00")
    escribir(ws, r, 6, None, fill=R(C_VERDE_CLARO), borde=BORDE_TOTAL, align=AL_CEN)
    ws.row_dimensions[r].height = 20

    pct = (yo_tot["dyf"] / yo_tot["total"] * 100) if yo_tot["total"] else 0.0
    fusionar(ws, "A54:H54",
             "YO trabaja sobre todo en domingos y festivos: %s de %s h son DyF (%s %%). "
             "Total equipo (OP 1–3 + COORD 1–2) = %s h; Jefa (YO) = %s h; suma = %s h."
             % (es_num(yo_tot["dyf"]), es_num(yo_tot["total"]), es_pct(pct),
                es_num(tot_equipo["total"]), es_num(yo_tot["total"]),
                es_num(tot_equipo["total"] + yo_tot["total"])),
             font=F(9.5, italic=True, color=C_GRIS), align=AL_ENV)
    ws.row_dimensions[54].height = 28
    fusionar(ws, "A55:H55",
             "DyF = horas de domingos y festivos. El resto (lunes a sábado no festivos) no es DyF. "
             "La prueba automática es docs/turnos/prueba-resumen-mensual.py.",
             font=F(9.5, italic=True, color=C_GRIS), align=AL_ENV)
    ws.row_dimensions[55].height = 20

    ws.auto_filter.ref = "A15:H31"
    return ws


# ---------------------------------------------------------------------------
# Hoja «Base nóminas» · datos por trabajadora y mes (alimenta el desplegable)
# ---------------------------------------------------------------------------
def construir_base_nominas(wb, nominas, meses_info, festivos):
    ws = wb.create_sheet(HOJA_BASE)
    ws.sheet_properties.tabColor = "6B7280"
    ws.sheet_view.showGridLines = False
    anchos = {"A": 26, "B": 12, "C": 16, "D": 12, "E": 13, "F": 11, "G": 11, "H": 13,
              "I": 11, "J": 10, "K": 26, "L": 10, "M": 24, "N": 3,
              "O": 16, "P": 24, "Q": 10, "R": 30}
    for col, w in anchos.items():
        ws.column_dimensions[col].width = w

    fusionar(ws, "A1:M1", "MALATO · Base nóminas · datos por trabajadora y mes",
             font=F(16, True, color=C_VERDE), align=AL_IZQ)
    ws.row_dimensions[1].height = 28
    fusionar(ws, "A2:M2",
             "Alimenta el desplegable de la hoja «Resumen del mes» y sirve para comprobar. "
             "Horas por día natural; vacaciones y bajas, por día.",
             font=F(10, italic=True, color=C_GRIS), align=AL_IZQ)
    ws.row_dimensions[2].height = 18
    fusionar(ws, "A3:M3",
             "No se edita a mano: se regenera con docs/turnos/generar-resumen-mensual.py a partir "
             "de docs/turnos/datos-semanas.json.",
             font=F(9.5, italic=True, color=C_GRIS), align=AL_IZQ)
    ws.row_dimensions[3].height = 18
    ws.row_dimensions[4].height = 6

    seccion(ws, 5, 1, 13,
            "DETALLE POR TRABAJADORA Y MES · 6 personas × 5 meses · clave = trabajadora + «|» + mes")
    seccion(ws, 5, 15, 18, "MESES · para el desplegable")
    cabeceras = ["Clave", "Trabajadora", "Mes", "Horas totales", "Horas festivas (DyF)",
                 "· domingos", "· festivos", "Horas laborables", "Días trabajados",
                 "Días vacaciones", "Periodo de vacaciones", "Días de baja", "Periodo de baja"]
    for i, t in enumerate(cabeceras, start=1):
        if i == 5:
            fondo = C_AMBAR_HEADER
        elif i in (6, 7):
            fondo = C_AMBAR_SUB
        elif i in (10, 11):
            fondo = C_ROSA_HEADER
        elif i in (12, 13):
            fondo = C_CORAL_HEADER
        else:
            fondo = C_VERDE
        cabecera(ws, 6, i, t, fondo=fondo, alin=(AL_IZQ_IND if i in (1, 2, 3, 11, 13) else AL_CAB))
    for i, t in [(15, "Mes"), (16, "Periodo en los datos"), (17, "Días del mes"),
                 (18, "Festivos del mes")]:
        cabecera(ws, 6, i, t, fondo=(C_AMBAR_HEADER if i == 18 else C_VERDE),
                 alin=(AL_IZQ_IND if i in (15, 16, 18) else AL_CAB))
    ws.row_dimensions[6].height = 38

    for i, p in enumerate(TODAS):
        banda = C_VERDE_BANDA if i % 2 == 0 else "FFFFFF"
        for k, (m, nombre, _) in enumerate(MESES):
            r = 7 + i * 5 + k
            st = nominas[(p, m)]
            escribir(ws, r, 1, "%s|%s" % (p, nombre), font=F(9.5, color=C_GRIS), fill=R(banda),
                     borde=BORDE_CELDA, align=AL_IZQ_IND)
            escribir(ws, r, 2, p, font=F(10.5, True, color=C_TEXTO), fill=R(banda),
                     borde=BORDE_CELDA, align=AL_IZQ_IND)
            escribir(ws, r, 3, nombre, font=F(10.5, color=C_TEXTO), fill=R(banda),
                     borde=BORDE_CELDA, align=AL_IZQ_IND)
            escribir(ws, r, 4, st["total"], font=F(10.5, color=C_VERDE_OSC),
                     fill=R(C_VERDE_CLARO), borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
            escribir(ws, r, 5, st["dyf"], font=F(10.5, True, color=C_AMBAR_TEXTO),
                     fill=R(C_AMBAR_CLARO), borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
            escribir(ws, r, 6, st["domingo"], font=F(10.5, color=C_AMBAR_TEXTO),
                     fill=R("FFF4E2"), borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
            escribir(ws, r, 7, st["festivo"], font=F(10.5, color=C_AMBAR_TEXTO),
                     fill=R("FFF4E2"), borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
            escribir(ws, r, 8, st["nodyf"], font=F(10.5, color=C_TEXTO), fill=R(banda),
                     borde=BORDE_CELDA, align=AL_CEN, formato="0.00")
            escribir(ws, r, 9, st["dias"], font=F(10.5, color=C_TEXTO), fill=R(banda),
                     borde=BORDE_CELDA, align=AL_CEN, formato="0")
            hay_vac = st["vac_dias"] > 0
            escribir(ws, r, 10, st["vac_dias"],
                     font=F(10.5, hay_vac, color=(C_ROSA_TEXTO if hay_vac else C_GRIS)),
                     fill=R(C_ROSA_CLARO), borde=BORDE_CELDA, align=AL_CEN, formato="0")
            escribir(ws, r, 11, st["vac_periodo"],
                     font=F(10.5, hay_vac, color=(C_ROSA_TEXTO if hay_vac else C_GRIS)),
                     fill=R(C_ROSA_CLARO), borde=BORDE_CELDA, align=AL_IZQ_IND)
            hay_baja = st["baja_dias"] > 0
            escribir(ws, r, 12, st["baja_dias"],
                     font=F(10.5, hay_baja, color=(C_CORAL_OSC if hay_baja else C_GRIS)),
                     fill=R(C_BAJA_CLARO), borde=BORDE_CELDA, align=AL_CEN, formato="0")
            escribir(ws, r, 13, st["baja_periodo"],
                     font=F(10.5, hay_baja, color=(C_CORAL_OSC if hay_baja else C_GRIS)),
                     fill=R(C_BAJA_CLARO), borde=BORDE_CELDA, align=AL_IZQ_IND)
            ws.row_dimensions[r].height = 17

    for k, (m, nombre, _) in enumerate(MESES):
        r = 7 + k
        info = meses_info[m]
        escribir(ws, r, 15, nombre, font=F(10.5, True, color=C_TEXTO), fill=R("FFFFFF"),
                 borde=BORDE_CELDA, align=AL_IZQ_IND)
        escribir(ws, r, 16, info["periodo"], font=F(10, color=C_TEXTO), fill=R("FFFFFF"),
                 borde=BORDE_CELDA, align=AL_IZQ_IND)
        escribir(ws, r, 17, info["dias"], font=F(10.5, color=C_TEXTO), fill=R("FFFFFF"),
                 borde=BORDE_CELDA, align=AL_CEN, formato="0")
        hay_fest = info["festivos"] != "—"
        escribir(ws, r, 18, info["festivos"],
                 font=F(10, hay_fest, color=(C_AMBAR_TEXTO if hay_fest else C_GRIS)),
                 fill=R(C_AMBAR_CLARO if hay_fest else "FFFFFF"), borde=BORDE_CELDA,
                 align=AL_IZQ_IND)

    notas = [
        "Clave = trabajadora + «|» + mes; es lo que buscan las fórmulas INDEX/MATCH de la hoja "
        "«Resumen del mes» (que elige el mes en la celda B5).",
        "Horas festivas = domingos + festivos (las DyF del libro, se pagan diferente); "
        "Horas laborables = lunes a sábado no festivos; Total = Festivas + Laborables.",
        "Vacaciones = días con estado «vac» en datos-semanas.json (los VAC de la hoja original); "
        "Baja = días con estado «baja» o una nota que contenga «baja» (en el periodo no hay ninguna).",
        "Los periodos de vacaciones/baja son solo los días dentro de ese mes; si un tramo cruza de "
        "mes se parte, y varios tramos del mismo mes se separan con «;».",
        "La hoja «Resumen del mes» no edita estos datos: solo los lee. Si se cambia el mes en el "
        "desplegable, se recalcula todo menos esta base.",
    ]
    r = 38
    ws.row_dimensions[37].height = 8
    for texto in notas:
        fusionar(ws, "A%d:M%d" % (r, r), texto, font=F(9, italic=True, color=C_GRIS), align=AL_ENV)
        ws.row_dimensions[r].height = max(17, math.ceil(len(texto) / 230) * 12.5 + 7)
        r += 1

    ws.auto_filter.ref = "A6:M36"
    ws.freeze_panes = "A7"
    return ws


# ---------------------------------------------------------------------------
# Hoja «Resumen del mes» · página para la asesoría (desplegable de mes)
# ---------------------------------------------------------------------------
def construir_resumen_mes(wb, nominas, meses_info, festivos, *, mes_fijo=None, para_pdf=False,
                          nombre_hoja="Resumen del mes"):
    """Página «Resumen del mes» (para la asesoría).

    Modo Excel (por defecto): celda B5 con desplegable y fórmulas INDEX/MATCH contra
    «Base nóminas» (los valores calculados se guardan tras el recalculate de LibreOffice).
    Modo PDF (para_pdf=True + mes_fijo): la misma página con los valores de ese mes ya fijados,
    sin desplegable y con las notas adaptadas para enviar a la asesoría.
    """
    ws = wb.create_sheet(nombre_hoja)
    ws.sheet_properties.tabColor = C_AZUL_TAB
    ws.sheet_view.showGridLines = False
    anchos = {"A": 16, "B": 18, "C": 13, "D": 10, "E": 10, "F": 13, "G": 11,
              "H": 25, "I": 10, "J": 20, "K": 9}
    for col, w in anchos.items():
        ws.column_dimensions[col].width = w

    mes_visible = mes_fijo or MES_DEFECTO
    m_visible = next(m for m, nombre, _ in MESES if nombre == mes_visible)
    info_visible = meses_info[m_visible]

    BORDE_SELECTOR = Border(
        left=Side(style="medium", color=C_AMBAR_HEADER),
        right=Side(style="medium", color=C_AMBAR_HEADER),
        top=Side(style="medium", color=C_AMBAR_HEADER),
        bottom=Side(style="medium", color=C_AMBAR_HEADER),
    )

    fusionar(ws, "A1:K1", "MALATO · Resumen del mes para nóminas",
             font=F(18, True, color=C_VERDE), align=AL_IZQ)
    ws.row_dimensions[1].height = 32
    if para_pdf:
        subtitulo = ("Horas por trabajadora separadas en festivas (domingos y festivos) y laborables; "
                     "días trabajados y periodos de vacaciones y bajas dentro del mes.")
    else:
        subtitulo = ("Elige el mes en el desplegable. Horas por trabajadora separadas en festivas "
                     "(domingos y festivos) y laborables; días trabajados y periodos de vacaciones y "
                     "bajas dentro del mes.")
    fusionar(ws, "A2:K2", subtitulo, font=F(10.5, italic=True, color=C_GRIS), align=AL_IZQ)
    ws.row_dimensions[2].height = 18
    fusionar(ws, "A3:K3",
             "Las horas «festivas» son las mismas DyF del libro (domingos y festivos: se pagan "
             "diferente). El resto, lunes a sábado no festivos, son «laborables».",
             font=F(10, True, color=C_AMBAR_OSC), align=AL_IZQ)
    ws.row_dimensions[3].height = 18
    ws.row_dimensions[4].height = 6

    # --- Selector de mes: celda única B5 (desplegable en el Excel; fija en el PDF) ---
    escribir(ws, 5, 1, "Mes:", font=F(12, True, color=C_VERDE_OSC), align=AL_DER)
    escribir(ws, 5, 2, mes_visible, font=F(13, True, color=C_AMBAR_TEXTO),
             fill=R(C_SELECTOR), borde=BORDE_SELECTOR, align=AL_CEN)
    if para_pdf:
        nota_mes = "Documento para la asesoría · A4 horizontal · una página"
    else:
        nota_mes = ("← elige el mes en la lista desplegable (B5): la tabla y las notas se "
                    "recalculan solas.")
    fusionar(ws, "C5:K5", nota_mes, font=F(9.5, italic=True, color=C_GRIS), align=AL_IZQ_IND)
    ws.row_dimensions[5].height = 27

    meses_txt = ", ".join(nombre for _, nombre, _ in MESES)
    if not para_pdf:
        dv = DataValidation(
            type="list",
            formula1='"%s"' % ",".join(nombre for _, nombre, _ in MESES),
            allow_blank=False,
            showErrorMessage=True,
            showInputMessage=True,
            errorTitle="Mes no válido",
            error="Elige un mes de la lista (Junio–Octubre 2026).",
            promptTitle="Elegir mes",
            prompt="Selecciona el mes del resumen de nóminas.",
        )
        ws.add_data_validation(dv)
        dv.add("B5")

    # --- Periodo y festivos del mes (fórmulas en Excel; fijos en el PDF) ---
    def f_mes(col_base):
        return ("=IFERROR(INDEX('%s'!$%s$7:$%s$11,MATCH($B$5,'%s'!$O$7:$O$11,0)),\"\")"
                % (HOJA_BASE, col_base, col_base, HOJA_BASE))

    val_periodo = info_visible["periodo"] if para_pdf else f_mes("P")
    val_festivos = info_visible["festivos"] if para_pdf else f_mes("R")
    fusionar(ws, "A6:B6", "Periodo en los datos:", font=F(10, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_CLARO), borde=BORDE_CELDA, align=AL_IZQ_IND)
    fusionar(ws, "C6:F6", val_periodo, font=F(10.5, True, color=C_TEXTO), fill=R("FFFFFF"),
             borde=BORDE_CELDA, align=AL_IZQ_IND)
    fusionar(ws, "G6:H6", "Festivos del mes:", font=F(10, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_CLARO), borde=BORDE_CELDA, align=AL_IZQ_IND)
    fusionar(ws, "I6:K6", val_festivos, font=F(10.5, True, color=C_AMBAR_TEXTO),
             fill=R("FFF8EC"), borde=BORDE_CELDA, align=AL_IZQ_IND)
    ws.row_dimensions[6].height = 21
    ws.row_dimensions[7].height = 8

    # --- Cabeceras (dos niveles) de las tablas ---
    def cabeceras(r_g, r_s):
        fusionar(ws, "A%d:A%d" % (r_g, r_s), "Trabajadora", font=F(10.5, True, color="FFFFFF"),
                 fill=R(C_VERDE), borde=BORDE_CABECERA, align=AL_IZQ_IND)
        fusionar(ws, "B%d:B%d" % (r_g, r_s), "Horas totales", font=F(10.5, True, color="FFFFFF"),
                 fill=R(C_VERDE), borde=BORDE_CABECERA, align=AL_CAB)
        fusionar(ws, "C%d:E%d" % (r_g, r_g), "Horas festivas (DyF)",
                 font=F(10.5, True, color="FFFFFF"), fill=R(C_AMBAR_HEADER),
                 borde=BORDE_CABECERA, align=AL_CAB)
        fusionar(ws, "F%d:F%d" % (r_g, r_s), "Horas laborables", font=F(10.5, True, color="FFFFFF"),
                 fill=R(C_VERDE), borde=BORDE_CABECERA, align=AL_CAB)
        fusionar(ws, "G%d:G%d" % (r_g, r_s), "Días trabajados", font=F(10.5, True, color="FFFFFF"),
                 fill=R(C_VERDE), borde=BORDE_CABECERA, align=AL_CAB)
        fusionar(ws, "H%d:I%d" % (r_g, r_g), "Vacaciones en el mes",
                 font=F(10.5, True, color="FFFFFF"), fill=R(C_ROSA_HEADER),
                 borde=BORDE_CABECERA, align=AL_CAB)
        fusionar(ws, "J%d:K%d" % (r_g, r_g), "Baja en el mes",
                 font=F(10.5, True, color="FFFFFF"), fill=R(C_CORAL_HEADER),
                 borde=BORDE_CABECERA, align=AL_CAB)
        cabecera(ws, r_s, 3, "Total", fondo=C_AMBAR_HEADER)
        cabecera(ws, r_s, 4, "Domingos", fondo=C_AMBAR_SUB)
        cabecera(ws, r_s, 5, "Festivos", fondo=C_AMBAR_SUB)
        cabecera(ws, r_s, 8, "Periodo", fondo=C_ROSA_HEADER)
        cabecera(ws, r_s, 9, "Días", fondo=C_ROSA_HEADER)
        cabecera(ws, r_s, 10, "Periodo", fondo=C_CORAL_HEADER)
        cabecera(ws, r_s, 11, "Días", fondo=C_CORAL_HEADER)
        ws.row_dimensions[r_g].height = 22
        ws.row_dimensions[r_s].height = 20

    # --- Columnas B..K de una fila: fórmulas INDEX/MATCH (Excel) o valores fijos (PDF) ---
    PLANTILLA = [
        # col, col_base, formato, fondo, color, negrita, alineación
        (2, "D", "0.00", C_VERDE_CLARO, C_VERDE_OSC, False, AL_CEN),
        (3, "E", "0.00", C_AMBAR_CLARO, C_AMBAR_TEXTO, True, AL_CEN),
        (4, "F", "0.00", "FFF4E2", C_AMBAR_TEXTO, False, AL_CEN),
        (5, "G", "0.00", "FFF4E2", C_AMBAR_TEXTO, False, AL_CEN),
        (6, "H", "0.00", C_VERDE_CLARO, C_VERDE_OSC, False, AL_CEN),
        (7, "I", "0", None, C_TEXTO, False, AL_CEN),
        (8, "K", None, C_ROSA_CLARO, C_ROSA_TEXTO, False, AL_IZQ_IND),
        (9, "J", "0", C_ROSA_CLARO, C_ROSA_TEXTO, False, AL_CEN),
        (10, "M", None, C_BAJA_CLARO, C_CORAL_OSC, False, AL_IZQ_IND),
        (11, "L", "0", C_BAJA_CLARO, C_CORAL_OSC, False, AL_CEN),
    ]
    CLAVE_VALOR = {"D": "total", "E": "dyf", "F": "domingo", "G": "festivo", "H": "nodyf",
                   "I": "dias", "K": "vac_periodo", "J": "vac_dias", "M": "baja_periodo",
                   "L": "baja_dias"}

    def fila_datos(r, clave, *, fondo_dias, valores=None):
        """Escribe las columnas B..K de una fila (fórmulas o valores si valores != None)."""
        for col, base_col, fmt, fondo, color, negrita, alin in PLANTILLA:
            if col == 7:
                fondo = fondo_dias
            if valores is not None:
                v = valores[CLAVE_VALOR[base_col]]
            else:
                v = ("=IFERROR(INDEX('%s'!$%s$7:$%s$36,MATCH(%s&\"|\"&$B$5,"
                     "'%s'!$A$7:$A$36,0)),\"\")" % (HOJA_BASE, base_col, base_col, clave, HOJA_BASE))
            escribir(ws, r, col, v, font=F(10.5, negrita, color=color), fill=R(fondo),
                     borde=BORDE_CELDA, align=alin, formato=fmt)
        ws.row_dimensions[r].height = 18

    # --- Tabla del equipo (OP 1–3 y COORD 1–2) ---
    cabecera_tabla = ("RESUMEN DEL MES · %s · OP 1–3 y COORD 1–2" % mes_visible if para_pdf
                      else "=\"RESUMEN DEL MES · \"&$B$5&\" · OP 1–3 y COORD 1–2\"")
    fusionar(ws, "A8:K8", cabecera_tabla, font=F(11, True, color="FFFFFF"), fill=R(C_VERDE),
             align=Alignment(horizontal="left", vertical="center", indent=1))
    ws.row_dimensions[8].height = 23
    cabeceras(9, 10)
    for i, p in enumerate(PERSONAS):
        r = 11 + i
        banda = C_VERDE_BANDA if i % 2 == 0 else "FFFFFF"
        escribir(ws, r, 1, p, font=F(10.5, True, color=C_TEXTO), fill=R(banda),
                 borde=BORDE_CELDA, align=AL_IZQ_IND)
        fila_datos(r, "$A%d" % r, fondo_dias=banda,
                   valores=(nominas[(p, m_visible)] if para_pdf else None))

    # Total del equipo
    r = 16
    eq_visible = sumar_stats([nominas[(p, m_visible)] for p in PERSONAS])
    total_vals = {
        2: eq_visible["total"], 3: eq_visible["dyf"], 4: eq_visible["domingo"],
        5: eq_visible["festivo"], 6: eq_visible["nodyf"], 7: eq_visible["dias"],
        9: sum(nominas[(p, m_visible)]["vac_dias"] for p in PERSONAS),
        11: sum(nominas[(p, m_visible)]["baja_dias"] for p in PERSONAS),
    }
    escribir(ws, r, 1, "TOTAL EQUIPO (5)", font=F(10.5, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_TOTAL), borde=BORDE_TOTAL, align=AL_IZQ_IND)
    for col, fondo, color, fmt in [
            (2, C_VERDE_TOTAL, C_VERDE_OSC, "0.00"),
            (3, C_AMBAR, "5C2A04", "0.00"),
            (4, "F7D9A8", "5C2A04", "0.00"),
            (5, "F7D9A8", "5C2A04", "0.00"),
            (6, C_VERDE_TOTAL, C_VERDE_OSC, "0.00"),
            (7, C_VERDE_TOTAL, C_VERDE_OSC, "0"),
            (9, C_ROSA_CLARO, C_ROSA_TEXTO, "0"),
            (11, C_BAJA_CLARO, C_CORAL_OSC, "0")]:
        letra = get_column_letter(col)
        v = total_vals[col] if para_pdf else "=SUM(%s11:%s15)" % (letra, letra)
        escribir(ws, r, col, v, font=F(10.5, True, color=color), fill=R(fondo),
                 borde=BORDE_TOTAL, align=AL_CEN, formato=fmt)
    escribir(ws, r, 8, "—", font=F(10.5, True, color=C_GRIS), fill=R(C_ROSA_CLARO),
             borde=BORDE_TOTAL, align=AL_IZQ_IND)
    escribir(ws, r, 10, "—", font=F(10.5, True, color=C_GRIS), fill=R(C_BAJA_CLARO),
             borde=BORDE_TOTAL, align=AL_IZQ_IND)
    ws.row_dimensions[r].height = 21
    ws.row_dimensions[17].height = 8

    # --- Jefa (YO), bloque aparte ---
    fusionar(ws, "A18:K18",
             "JEFA (YO) · bloque aparte · no se mezcla con OP/COORD y no suma en el TOTAL EQUIPO",
             font=F(11, True, color="FFFFFF"), fill=R(C_MORADO),
             align=Alignment(horizontal="left", vertical="center", indent=1))
    ws.row_dimensions[18].height = 23
    cabeceras(19, 20)
    escribir(ws, 21, 1, "YO (Jefa)", font=F(10.5, True, color=C_MORADO), fill=R(C_MORADO_CLARO),
             borde=BORDE_CELDA, align=AL_IZQ_IND)
    fila_datos(21, "\"YO\"", fondo_dias=C_MORADO_CLARO,
               valores=(nominas[(JEFA, m_visible)] if para_pdf else None))
    ws.row_dimensions[22].height = 8

    # --- Comprobación de cuadre ---
    fusionar(ws, "A23:B23", "Comprobación:", font=F(10, True, color=C_VERDE_OSC),
             fill=R(C_VERDE_CLARO), borde=BORDE_CELDA, align=AL_IZQ_IND)
    if para_pdf:
        ok_cuadre = (abs(eq_visible["total"] - (eq_visible["dyf"] + eq_visible["nodyf"])) < 0.005
                     and abs(eq_visible["dyf"] - (eq_visible["domingo"] + eq_visible["festivo"])) < 0.005)
        texto_cuadre = ("Cuadre OK · Total = Festivas + Laborables · Festivas = Domingos + Festivos"
                        if ok_cuadre else "REVISAR: los totales no cuadran")
    else:
        texto_cuadre = ("=IF(AND(ABS($B$16-($C$16+$F$16))<0.005,ABS($C$16-($D$16+$E$16))<0.005),"
                        "\"Cuadre OK · Total = Festivas + Laborables · Festivas = Domingos + Festivos\","
                        "\"REVISAR: los totales no cuadran\")")
    fusionar(ws, "C23:K23", texto_cuadre, font=F(10, True, color=C_VERDE_OSC), fill=R("E8F1E4"),
             borde=BORDE_CELDA, align=AL_IZQ_IND)
    ws.row_dimensions[23].height = 22
    ws.row_dimensions[24].height = 8

    # --- Notas al pie ---
    if para_pdf:
        notas = [
            "Vacaciones y bajas: solo los días dentro del mes. Si un periodo cruza de mes, se parte "
            "(p. ej. 29/06–05/07: en junio 29–30 y en julio 01–05). Varios tramos en un mismo mes se "
            "separan con «;».",
            "Días trabajados = días con más de 0 h. Total = Festivas + Laborables; Festivas = Domingos "
            "+ Festivos. Las horas se asignan al día natural de la fecha (no al inicio de la semana).",
            "Baja: en las 16 semanas de datos (15/06 → 04/10/2026) NO hay ninguna baja registrada; la "
            "columna sale «—» y 0 días.",
            "Meses: junio = 15–30 y octubre = 01–04 (parciales: el resto del mes no está en los datos "
            "de verano).",
            "Jefa (YO): bloque aparte; no se mezcla con OP/COORD y no suma en el TOTAL EQUIPO. Si la "
            "asesoría solo necesita al equipo, puede ignorar ese bloque.",
            "Festivos: calendario de la app. En el periodo: 25/07 Santiago y 15/08 Asunción (sábados).",
            "Datos: horarios de verano 2026 (16 semanas reales, 15/06 → 04/10/2026) · Documento "
            "generado desde el libro «resumen-mensual-horas.xlsx» (hoja «Resumen del mes»).",
        ]
    else:
        notas = [
            "Vacaciones y bajas: solo los días dentro del mes elegido. Si un periodo cruza de mes, se "
            "parte (p. ej. 29/06–05/07: en junio 29–30 y en julio 01–05). Varios tramos en un mismo "
            "mes se separan con «;».",
            "Días trabajados = días con más de 0 h. Total = Festivas + Laborables; Festivas = Domingos "
            "+ Festivos. Las horas se asignan al día natural de la fecha (no al inicio de la semana).",
            "Baja: en las 16 semanas de datos (15/06 → 04/10/2026) NO hay ninguna baja registrada; la "
            "columna sale «—» y 0 días. Si se registra una, añadir el día con estado «baja» (o una "
            "nota que contenga «baja») en datos-semanas.json y regenerar: el periodo saldrá en el mes "
            "que corresponda.",
            "Meses: junio = 15–30 y octubre = 01–04 (parciales: el resto del mes no está en los datos "
            "de verano). El desplegable ofrece los 5 meses de los datos: " + meses_txt + ".",
            "Jefa (YO): bloque aparte; no se mezcla con OP/COORD y no suma en el TOTAL EQUIPO. Si la "
            "asesoría solo necesita al equipo, puede ignorar ese bloque.",
            "Festivos: calendario de la app. En el periodo: 25/07 Santiago y 15/08 Asunción (sábados). "
            "La fila «Festivos del mes» de arriba cambia según el mes elegido.",
            "Datos: docs/turnos/datos-semanas.json · Base: hoja «Base nóminas» · Generador: "
            "docs/turnos/generar-resumen-mensual.py · Prueba: docs/turnos/prueba-resumen-mensual.py · "
            "Para enviar a la asesoría: los PDF de docs/turnos/pdf-nominas/ (uno por mes) o exporta "
            "esta hoja (A4 horizontal, una página).",
        ]
    r = 25
    for texto in notas:
        fusionar(ws, "A%d:K%d" % (r, r), texto, font=F(9, italic=True, color=C_GRIS), align=AL_ENV)
        ws.row_dimensions[r].height = max(17, math.ceil(len(texto) / 205) * 12.5 + 7)
        r += 1

    # Que el cursor caiga en el desplegable al abrir la hoja (solo en el libro Excel)
    if not para_pdf:
        try:
            sel = ws.sheet_view.selection[0]
            sel.activeCell = "B5"
            sel.sqref = "B5"
        except Exception:
            pass
    return ws


# ---------------------------------------------------------------------------
# Hoja 5 · Notas
# ---------------------------------------------------------------------------
def construir_notas(wb, semanas, fechas, horas, festivos, calc, nominas):
    ws = wb.create_sheet("Notas")
    ws.sheet_properties.tabColor = "6B7280"
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 2.5
    ws.column_dimensions["B"].width = 34
    ws.column_dimensions["C"].width = 100

    tot_equipo = calc["tot_equipo"]
    yo_tot = calc["yo_tot"]
    n_semanas = len(semanas)
    n_dias = len(fechas)

    def horas_sabado(personas, festivo_si):
        return round(sum(horas[p][f] for p in personas for f in fechas
                         if f.weekday() == 5 and es_festivo(f, festivos) == festivo_si), 2)

    sab_normal_eq = horas_sabado(PERSONAS, False)
    sab_normal_yo = horas_sabado([JEFA], False)
    sab_fest_eq = horas_sabado(PERSONAS, True)
    sab_fest_yo = horas_sabado([JEFA], True)

    # Vacaciones y bajas del periodo (para el texto de Notas)
    partes_vac = []
    sin_vac = []
    for p in TODAS:
        dias_vac = sum(nominas[(p, m)]["vac_dias"] for m, _, _ in MESES)
        if dias_vac:
            rangos = [nominas[(p, m)]["vac_periodo"] for m, _, _ in MESES
                      if nominas[(p, m)]["vac_dias"] > 0]
            partes_vac.append("%s %d días (%s)" % (p, dias_vac, ", ".join(rangos)))
        else:
            sin_vac.append(p)
    texto_vac = " · ".join(partes_vac)
    if sin_vac:
        texto_vac += (" · sin vacaciones: " + ", ".join(sin_vac))
    bajas = []
    for p in TODAS:
        for m, nombre, _ in MESES:
            st = nominas[(p, m)]
            if st["baja_dias"] > 0:
                bajas.append("%s en %s: %s (%d días)" % (p, nombre, st["baja_periodo"],
                                                         st["baja_dias"]))
    if bajas:
        texto_baja = "Bajas registradas: " + " · ".join(bajas) + "."
    else:
        texto_baja = ("NO hay ninguna baja en las 16 semanas de datos (15/06 → 04/10/2026): la "
                      "columna «Baja en el mes» sale «—» y 0 días. El Excel de origen no trae "
                      "bajas y aquí no se inventan. Si se registra una, añadir el día con estado "
                      "«baja» (o una nota que contenga «baja») en datos-semanas.json y regenerar: "
                      "el periodo y los días saldrán en el mes que corresponda.")

    def sec(fila, titulo):
        fusionar(ws, "B%d:C%d" % (fila, fila), titulo, font=F(11, True, color="FFFFFF"),
                 fill=R(C_VERDE), align=Alignment(horizontal="left", vertical="center", indent=1))
        ws.row_dimensions[fila].height = 23
        return fila + 1

    def par(fila, etiqueta, texto, *, mono=False, resaltar=False):
        fondo_et = C_VERDE_CLARO if resaltar else C_VERDE_BANDA
        fondo_tx = "FFF8E7" if resaltar else "FFFFFF"
        escribir(ws, fila, 2, etiqueta, font=F(10, True, color=C_VERDE_OSC), fill=R(fondo_et),
                 borde=BORDE_SUAVE, align=AL_ENV)
        escribir(ws, fila, 3, texto,
                 font=(F(9.5, color=C_TEXTO, name="Consolas") if mono else F(10, color=C_TEXTO)),
                 fill=R(fondo_tx), borde=BORDE_SUAVE, align=AL_ENV)
        ancho = 96 if mono else 112
        lineas = max(1, math.ceil(len(texto) / ancho))
        ws.row_dimensions[fila].height = max(17, lineas * 13.5 + 5)
        return fila + 1

    fusionar(ws, "B1:C1",
             "Notas · criterio de DyF, nóminas (desplegable), festivos, fuente y regeneración",
             font=F(16, True, color=C_VERDE), align=AL_IZQ)
    ws.row_dimensions[1].height = 30
    fusionar(ws, "B2:C2",
             "Libro: docs/turnos/resumen-mensual-horas.xlsx · %d semanas reales del verano 2026 "
             "(15/06 → 04/10) · solo horas, sin importes." % n_semanas,
             font=F(10, italic=True, color=C_GRIS), align=AL_IZQ)
    ws.row_dimensions[2].height = 18
    ws.row_dimensions[3].height = 8

    f = 4
    f = sec(f, "1 · Criterio de DyF")
    f = par(f, "Definición",
            "DyF = horas trabajadas en domingos y en festivos. El resto de horas (lunes a sábado "
            "no festivos) NO es DyF. Cada tramo cuenta según el día en que cae: un domingo o un "
            "festivo entero es DyF, aunque se trabaje de mañana y de tarde. Solo horas, sin importes.",
            resaltar=True)
    f = par(f, "Diferencia con el «FD» de la demo",
            "La demo de turnos cuenta FD = sábado + domingo + festivos. Este resumen usa "
            "DyF = domingo + festivo, tal como se pidió. Por eso los sábados normales NO son DyF: "
            "en este periodo suman %s h del equipo y %s h de la Jefa. Los sábados 25/07 y 15/08 sí "
            "lo son (%s h del equipo y %s h de la Jefa) porque son festivos."
            % (es_num(sab_normal_eq), es_num(sab_normal_yo),
               es_num(sab_fest_eq), es_num(sab_fest_yo)), resaltar=True)
    f = par(f, "Festivo en domingo",
            "Si un festivo cayera en domingo se cuenta una sola vez (la condición es domingo O "
            "festivo). En este periodo no ocurre: los dos festivos caen en sábado.")
    f = par(f, "Días trabajados",
            "Días con más de 0 horas. Vacaciones y libres = 0 h y no cuentan. «Días-persona» (en "
            "totales por mes) es la suma de días trabajados de las 5 personas, no días naturales.")
    f += 1

    f = sec(f, "2 · Festivos usados (calendario de la app)")
    f = par(f, "Lista de la app",
            ".tools/generar-nube.py → FESTIVOS_2026 / FESTIVOS_FIJOS (los 15 festivos de 2026 de "
            "la app; los de Semana Santa se calculan en la app).")
    lista = ", ".join("%s/%s %s (%s)" % (iso[8:10], iso[5:7], nombre,
                                         DIAS_SEMANA[dt.date.fromisoformat(iso).weekday()])
                      for iso, nombre in sorted(festivos.items()))
    f = par(f, "Dentro del periodo (15/06 → 04/10/2026)", lista + ". Ningún otro festivo de la app cae en el periodo.",
            resaltar=True)
    f = par(f, "Comprobación",
            "El generador y la prueba leen FESTIVOS_2026 del fichero de la app y comprueban que "
            "la lista del periodo coincide con la usada aquí.")
    f += 1

    f = sec(f, "3 · Periodo, meses y días")
    f = par(f, "Periodo",
            "%d semanas reales, de lunes a domingo: 15/06/2026 → 04/10/2026 (%d días)." % (n_semanas, n_dias))
    f = par(f, "Meses",
            "Junio 2026: 15–30 (16 días, parcial) · Julio: 01–31 · Agosto: 01–31 · "
            "Septiembre: 01–30 · Octubre: 01–04 (4 días, parcial).")
    f = par(f, "Semanas que cruzan de mes",
            "Las semanas 3 (29/06–05/07), 7 (27/07–02/08), 12 (31/08–06/09) y 16 (28/09–04/10) "
            "cruzan de mes. Las horas se asignan al día natural de la fecha (no al inicio de la "
            "semana), por eso el reparto mensual es exacto aunque la semana no coincida con el mes.")
    f += 1

    f = sec(f, "4 · Personas y separación de la Jefa")
    f = par(f, "Equipo",
            "OP 1, OP 2, OP 3, COORD 1 y COORD 2: en «Resumen mensual», «Detalle semanal», "
            "«Detalle por día» y en la tabla del equipo de «Resumen del mes».")
    f = par(f, "Jefa (YO)",
            "En hoja aparte «Jefa (YO)» y en un bloque aparte de «Resumen del mes» (después del "
            "TOTAL EQUIPO), para no mezclarla con OP/COORD. No entra en el total del equipo. "
            "Total equipo (5) = %s h; Jefa (YO) = %s h; suma = %s h."
            % (es_num(tot_equipo["total"]), es_num(yo_tot["total"]),
               es_num(tot_equipo["total"] + yo_tot["total"])))
    f += 1

    f = sec(f, "5 · Nóminas: la página «Resumen del mes» (desplegable)")
    f = par(f, "Para la asesoría",
            "Es la primera hoja del libro y la que se envía/imprime (A4 horizontal, una página). "
            "Se elige el mes en el desplegable de la celda B5 (por defecto Agosto 2026) y la tabla "
            "se recalcula sola: las fórmulas INDEX/MATCH leen la hoja «Base nóminas».", resaltar=True)
    f = par(f, "Columnas",
            "Por trabajadora: Horas totales = Horas festivas + Horas laborables. Horas festivas = "
            "domingos + festivos (las mismas DyF del libro; se pagan diferente), desglosadas en "
            "«Domingos» y «Festivos». Horas laborables = lunes a sábado no festivos. Días "
            "trabajados = días con más de 0 h. Vacaciones y baja: periodo dentro del mes y nº de "
            "días.")
    f = par(f, "Vacaciones",
            "Días con estado «vac» en datos-semanas.json (los VAC de la hoja original), con su "
            "periodo dentro del mes: " + texto_vac + ". Si un periodo cruza de mes se parte; "
            "varios tramos del mismo mes se separan con «;». Son días naturales (los marcados VAC, "
            "incluidos domingos si están marcados).")
    f = par(f, "Baja", texto_baja, resaltar=True)
    f = par(f, "Jefa (YO)",
            "En «Resumen del mes» va en un bloque aparte, después del TOTAL EQUIPO, con el mismo "
            "desplegable; no se mezcla con OP/COORD y no suma al total.")
    f = par(f, "Cuadre",
            "La página trae una fila «Comprobación» que muestra «Cuadre OK» cuando Total = "
            "Festivas + Laborables y Festivas = Domingos + Festivos. La prueba automática lo "
            "comprueba también, para el mes que esté elegido en B5.")
    f = par(f, "PDF para la asesoría",
            "docs/turnos/generar-pdfs-nominas.py crea en docs/turnos/pdf-nominas/ un PDF por mes "
            "(misma página y mismas cifras que esta hoja, con el mes fijado y las notas de envío) y "
            "un PDF con los 5 meses seguidos (5 páginas). Es lo que se envía a la asesoría; no hace "
            "falta tocar el desplegable.", resaltar=True)
    f = par(f, "Si el desplegable no aparece",
            "El desplegable de B5 es una lista de datos de Excel: se abre con Excel o LibreOffice en "
            "modo edición. Si el libro viene de un correo o una descarga, pulsa «Habilitar edición». "
            "Si tu visor no permite listas desplegables, usa los PDF (uno por mes) o cambia el mes "
            "en el libro desde Excel/LibreOffice.")
    f += 1

    f = sec(f, "6 · Fuente de los datos")
    f = par(f, "Datos",
            "docs/turnos/datos-semanas.json: 16 semanas reales con las horas por día y persona, "
            "extraídas por docs/turnos/extraer-datos.py de docs/referencia/"
            "horarios-verano-2026-anonimizado.xlsx (hoja VacasTodas2026, sección con etiquetas "
            "OP 1–3 / COORD 1–2 / YO).")
    f = par(f, "Validación previa",
            "Antes de calcular se comprueba la estructura: 16 semanas, 6 personas × 7 días, semana "
            "de lunes a domingo, suma de los 7 días = total de la fila y total = totalHoja. "
            "Sin avisos.")
    f = par(f, "Notas y casillas especiales",
            "Las notas de la hoja ($$$$$, xx, «Venir con SA») no cambian las horas; ninguna dice "
            "«baja», así que no hay bajas que contar. En 3 casillas el horario escrito no dura lo "
            "mismo que las horas de la hoja; se respetan las horas de la hoja (ver "
            "docs/turnos/LEEME.md).")
    f = par(f, "Cálculo",
            "Cada celda de los resúmenes es un valor calculado. La hoja «Resumen del mes» usa "
            "fórmulas (el desplegable) con los valores calculados ya guardados, y la hoja «Base "
            "nóminas» guarda los datos por trabajadora y mes. Se regenera todo con el script "
            "generador.")
    f += 1

    f = sec(f, "7 · Hojas del libro")
    # mini tabla: B = hoja, C = contenido
    escribir(ws, f, 2, "Hoja", font=F(10, True, color="FFFFFF"), fill=R(C_VERDE),
             borde=BORDE_CABECERA, align=AL_IZQ_IND)
    escribir(ws, f, 3, "Qué contiene", font=F(10, True, color="FFFFFF"), fill=R(C_VERDE),
             borde=BORDE_CABECERA, align=AL_IZQ_IND)
    ws.row_dimensions[f].height = 20
    f += 1
    hojas = [
        ("Resumen del mes",
         "La página de nóminas para la asesoría: desplegable de mes (B5) y, por trabajadora, horas "
         "totales = festivas (domingos + festivos) + laborables, días trabajados y periodos de "
         "vacaciones y bajas dentro del mes; Jefa (YO) en bloque aparte; fila de comprobación. "
         "Una página A4 horizontal."),
        ("Resumen mensual",
         "Vista general por trabajadora y mes: horas totales, DyF (ámbar), no-DyF y días "
         "trabajados; totales por trabajadora y por mes; filtro y orden en la tabla; gráfico de "
         "apoyo."),
        ("Detalle semanal",
         "Las 16 semanas: matriz de horas y DyF por trabajadora y semana, y debajo el detalle largo "
         "filtrable (80 filas) con no-DyF, domingos, festivos y días trabajados."),
        ("Detalle por día",
         "Los 112 días: fecha, día de la semana, festivo sí/no, ¿DyF?, horas por trabajadora y total "
         "del día; domingos en ámbar y festivos en coral; totales y fila DyF al pie."),
        ("Jefa (YO)",
         "Resumen mensual, detalle semanal y días trabajados de la Jefa, en hoja aparte para no "
         "mezclarla con OP/COORD."),
        ("Base nóminas",
         "Datos por trabajadora y mes que alimentan el desplegable: horas totales, festivas, "
         "domingos, festivos, laborables, días trabajados, vacaciones y bajas; y la tabla de meses "
         "(periodo en los datos, días y festivos)."),
        ("Notas",
         "Esta hoja: criterio de DyF, nóminas y desplegable, festivos usados, fuente, mapa de hojas "
         "y cómo se regenera y se comprueba."),
    ]
    for k, (hoja, que) in enumerate(hojas):
        fondo = C_VERDE_BANDA if k % 2 == 0 else "FFFFFF"
        escribir(ws, f, 2, hoja, font=F(10, True, color=C_VERDE_OSC), fill=R(fondo),
                 borde=BORDE_CELDA, align=AL_ENV)
        escribir(ws, f, 3, que, font=F(10, color=C_TEXTO), fill=R(fondo),
                 borde=BORDE_CELDA, align=AL_ENV)
        lineas = max(1, math.ceil(len(que) / 112))
        ws.row_dimensions[f].height = max(17, lineas * 13.5 + 5)
        f += 1
    f += 1

    f = sec(f, "8 · Cómo se regenera y cómo se comprueba")
    f = par(f, "Generar el libro",
            "[python-con-openpyxl] docs/turnos/generar-resumen-mensual.py", mono=True)
    f = par(f, "Recalcular el desplegable",
            "Después de escribir el libro, el generador busca el LibreOffice Kit y le pasa su "
            "«recalculate» para dejar las fórmulas del desplegable con su valor calculado (fórmulas "
            "+ valores guardados). Si no lo encuentra, avisa: las fórmulas se calculan al abrir el "
            "libro en Excel o LibreOffice. Con el argumento --sin-recalcular se salta ese paso.")
    f = par(f, "Generar los PDF",
            "[python-con-openpyxl] docs/turnos/generar-pdfs-nominas.py   (opcional: --mes \"Agosto 2026\")",
            mono=True)
    f = par(f, "Qué hacen los PDF",
            "Construye la misma página «Resumen del mes» con los valores de cada mes fijados, la "
            "convierte a PDF con el LibreOffice Kit y la guarda en docs/turnos/pdf-nominas/ (un PDF "
            "por mes + el de los 5 meses seguidos). En el PDF no aparecen el desplegable ni rutas "
            "internas: solo la página de nóminas y las notas para la asesoría.")
    f = par(f, "Pasar la prueba",
            "[python-con-openpyxl] docs/turnos/prueba-resumen-mensual.py", mono=True)
    f = par(f, "Qué comprueba la prueba",
            "Lee este libro y datos-semanas.json (no modifica nada) y comprueba, entre otras cosas:")
    f = par(f, "(a) Semanas = total",
            "La suma de las 16 semanas de cada trabajadora = su total = la suma de sus meses = "
            "la suma de sus días.")
    f = par(f, "(b) DyF = domingos + festivos",
            "Las horas DyF coinciden con la suma de las horas de domingos y festivos, calculada "
            "desde las fechas reales (no se fía de la columna).")
    f = par(f, "(c) Total = DyF + no-DyF",
            "En cada fila, en cada total por trabajadora y en cada total por mes.")
    f = par(f, "Nóminas / desplegable",
            "Comprueba la lista de meses del desplegable (B5), que el mes elegido sea uno de los "
            "cinco, que la fila «Periodo en los datos» y «Festivos del mes» correspondan a ese mes, "
            "y que cada trabajadora (y la Jefa, en su bloque) tenga en el mes elegido las horas "
            "totales, festivas, domingos, festivos, laborables, días trabajados, vacaciones y "
            "bajas que salen de datos-semanas.json. También que Total = Festivas + Laborables, "
            "Festivas = Domingos + Festivos, que el cuadre diga «Cuadre OK» y que las fórmulas "
            "sean INDEX/MATCH contra «Base nóminas» y el mes de B5.")
    f = par(f, "Base nóminas",
            "Comprueba las 30 filas (6 personas × 5 meses): claves, horas, días, periodos de "
            "vacaciones y de bajas; y la tabla de meses (periodo, días y festivos).")
    f = par(f, "Probar el desplegable",
            "La prueba normal lee el mes que esté elegido en B5. Con el argumento --todos-los-meses "
            "cambia B5 a los 5 meses (en copias temporales, con el LibreOffice Kit), recalcula y "
            "comprueba que todas las cifras, vacaciones y la comprobación cuadran en cada mes.")
    f = par(f, "PDFs",
            "La prueba comprueba que están los 6 PDF de docs/turnos/pdf-nominas/ (5 meses + todos), "
            "que cada uno tiene sus páginas y que el texto de cada PDF es de su mes y lleva "
            "«Cuadre OK» (con pypdf, si está instalado).")
    f = par(f, "Además",
            "112 días completos y en orden · festivos leídos del calendario de la app · cada día = "
            "suma de sus trabajadoras · días trabajados · la Jefa separada y sin mezclarse.")
    f = par(f, "Resultado",
            "Imprime «TODO BIEN» y los totales por trabajadora/mes, más el resumen del mes elegido "
            "en B5. Si algo no cuadra, imprime los fallos y sale con error.")
    f += 1

    f = sec(f, "9 · Lo que no se ha tocado")
    f = par(f, "Sin cambios en la app",
            "No se ha modificado la app (docs/nube/, .tools/generar-nube.py), ni datos-semanas.json, "
            "ni las demos / PROPUESTA.md / multisemana.html. Sin commit, sin push y sin despliegue. "
            "Solo se añaden este libro, los scripts, los PDF de docs/turnos/pdf-nominas/ y las "
            "capturas docs/capturas/resumen-mensual-horas.png, "
            "docs/capturas/resumen-del-mes-nominas.png, "
            "docs/capturas/resumen-del-mes-nominas-julio.png y "
            "docs/capturas/resumen-del-mes-nominas-excel.png.")
    return ws


def preparar_impresion(ws, *, landscape=True, titulo_filas=None, area=None, fit_alto=None):
    """Deja la hoja lista para exportar a PDF / imprimir: A4, una página de ancho."""
    ws.page_setup.orientation = "landscape" if landscape else "portrait"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = fit_alto if fit_alto else 0
    ws.page_margins = PageMargins(left=0.3, right=0.3, top=0.4, bottom=0.4,
                                  header=0.2, footer=0.2)
    ws.print_options.horizontalCentered = True
    if titulo_filas:
        ws.print_title_rows = titulo_filas
    if area:
        ws.print_area = area


def _encontrar_kit_libreoffice():
    """Busca node + LibreOffice Kit en el entorno (para recalcular las fórmulas)."""
    cli = os.environ.get("DSH_LIBREOFFICE_CLI") or os.environ.get("DSH_LO_CLI")
    candidatos_cli = []
    if cli:
        candidatos_cli.append(cli)
    la = os.environ.get("LOCALAPPDATA", "")
    if la:
        candidatos_cli.append(str(Path(la) / "Programs" / "DeepSeek Harness" / "resources" /
                                  "app.asar.unpacked" / "dsh" / "node_modules" /
                                  "@deepseek-ai" / "libreoffice-kit" / "lib" / "cli.js"))
    cli = next((c for c in candidatos_cli if c and Path(c).is_file()), None)
    if not cli:
        return None, None
    candidatos_node = []
    for var in ("DSH_NODE", "DSH_NODE_EXE"):
        if os.environ.get(var):
            candidatos_node.append(os.environ[var])
    w = shutil.which("node")
    if w:
        candidatos_node.append(w)
    if la:
        candidatos_node.append(str(Path(la) / "Programs" / "DeepSeek Harness" / "resources" /
                                    "runtime" / "primary-runtime" / "dependencies" / "node" /
                                    "bin" / "node.exe"))
    for base in (os.environ.get("DSH_HOME", ""), os.environ.get("USERPROFILE", "")):
        if base:
            candidatos_node.append(str(Path(base) / "dsh-runtimes" / "dsh-primary-runtime" /
                                        "dependencies" / "node" / "bin" / "node.exe"))
            candidatos_node.append(str(Path(base) / ".dsh" / "dsh-runtimes" /
                                        "dsh-primary-runtime" / "dependencies" / "node" /
                                        "bin" / "node.exe"))
    node = next((n for n in candidatos_node if n and Path(n).is_file()), None)
    return node, cli


def recalcular_con_libreoffice(ruta):
    """Deja calculadas las fórmulas con el «recalculate» del LibreOffice Kit.

    Es opcional: si no encuentra node + kit, avisa y deja el libro tal cual (las fórmulas
    se calculan al abrirlo en Excel/LibreOffice). Devuelve True si ha recalculado.
    """
    node, cli = _encontrar_kit_libreoffice()
    if not node or not cli:
        print("[aviso] No encuentro el LibreOffice Kit: las fórmulas de «Resumen del mes» quedan")
        print("        sin valor calculado hasta abrir el libro en Excel/LibreOffice. Para dejarlas")
        print("        calculadas: node <cli> recalculate --input <libro> --output <salida>, o abre")
        print("        y guarda el libro en Excel. (Con --sin-recalcular no se intenta).")
        return False
    tmp = ruta.with_name(ruta.stem + ".__recalc__.xlsx")
    try:
        if tmp.exists():
            tmp.unlink()
        r = subprocess.run([node, cli, "recalculate", "--input", str(ruta), "--output", str(tmp)],
                           capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.SubprocessError) as e:
        print("[aviso] No he podido recalcular con LibreOffice (%s)." % e)
        print("        Las fórmulas se calcularán al abrir el libro en Excel/LibreOffice.")
        if tmp.exists():
            tmp.unlink()
        return False
    if r.returncode == 0 and tmp.exists() and tmp.stat().st_size > 1000:
        os.replace(tmp, ruta)
        print("  Recalculado con LibreOffice: fórmulas + valores calculados guardados.")
        return True
    print("[aviso] El «recalculate» de LibreOffice no ha ido bien (código %s): %s"
          % (r.returncode, (r.stderr or r.stdout or "").strip()[:300]))
    print("        Las fórmulas se calcularán al abrir el libro en Excel/LibreOffice.")
    if tmp.exists():
        tmp.unlink()
    return False


def main():
    festivos = leer_festivos_app()
    datos, fechas, horas, semanas, estados = cargar_datos()
    calc = calcular(horas, fechas, semanas, festivos)
    nominas = calcular_nominas(horas, estados, fechas, festivos)
    meses_info = datos_meses(fechas, festivos)

    wb = Workbook()
    ws_resumen = construir_resumen(wb, semanas, fechas, horas, festivos, calc)
    ws_semanal = construir_semanal(wb, semanas, horas, festivos, calc)
    ws_diario = construir_diario(wb, semanas, fechas, horas, festivos, calc)
    ws_jefa = construir_jefa(wb, semanas, fechas, horas, festivos, calc)
    ws_base = construir_base_nominas(wb, nominas, meses_info, festivos)
    ws_mes = construir_resumen_mes(wb, nominas, meses_info, festivos)
    ws_notas = construir_notas(wb, semanas, fechas, horas, festivos, calc, nominas)

    preparar_impresion(ws_resumen, landscape=True, area="A1:L41", fit_alto=1)
    preparar_impresion(ws_semanal, landscape=True)
    preparar_impresion(ws_diario, landscape=True, titulo_filas="5:6")
    preparar_impresion(ws_jefa, landscape=True)
    preparar_impresion(ws_base, landscape=True)
    preparar_impresion(ws_mes, landscape=True, area="A1:K31", fit_alto=1)
    preparar_impresion(ws_notas, landscape=False)

    # Orden definitivo de hojas: la página de nóminas primero y activa al abrir
    wb._sheets = [wb[n] for n in ORDEN_HOJAS]
    wb.active = 0
    for n in ORDEN_HOJAS:
        wb[n].sheet_view.tabSelected = (n == "Resumen del mes")

    wb.calculation.fullCalcOnLoad = True
    wb.properties.title = "Malato · Horas de verano 2026 · Resumen mensual y nóminas por trabajadora"
    wb.properties.subject = ("Horas totales, DyF (domingos y festivos), vacaciones y bajas · "
                             "15/06 → 04/10/2026")
    wb.properties.creator = "Malato"
    wb.properties.description = ("Generado por docs/turnos/generar-resumen-mensual.py a partir de "
                                 "docs/turnos/datos-semanas.json. Solo horas, sin importes. Incluye "
                                 "«Resumen del mes» con desplegable para la asesoría.")
    XLSX_SALIDA.parent.mkdir(parents=True, exist_ok=True)
    wb.save(XLSX_SALIDA)

    te = calc["tot_equipo"]
    yo = calc["yo_tot"]
    print("Libro escrito: %s" % XLSX_SALIDA.relative_to(RAIZ))
    print("  Hojas: %s" % ", ".join(wb.sheetnames))
    print("  Festivos del periodo: %s" % ", ".join("%s %s" % (iso, n) for iso, n in sorted(festivos.items())))
    print("  Equipo (5): %.2f h totales · %.2f DyF · %.2f no-DyF · %d días" %
          (te["total"], te["dyf"], te["nodyf"], te["dias"]))
    print("  Jefa (YO):  %.2f h totales · %.2f DyF · %.2f no-DyF · %d días" %
          (yo["total"], yo["dyf"], yo["nodyf"], yo["dias"]))
    m_def = next(m for m, nombre, _ in MESES if nombre == MES_DEFECTO)
    eq_def = sumar_stats([nominas[(p, m_def)] for p in PERSONAS])
    print("  Nóminas · «Resumen del mes» (desplegable; por defecto %s):" % MES_DEFECTO)
    print("    Equipo: %.2f h = %.2f festivas (%.2f domingos + %.2f festivos) + %.2f laborables · %d días" %
          (eq_def["total"], eq_def["dyf"], eq_def["domingo"], eq_def["festivo"],
           eq_def["nodyf"], eq_def["dias"]))
    bajas_tot = sum(nominas[(p, m)]["baja_dias"] for p in TODAS for m, _, _ in MESES)
    print("    Vacaciones en el periodo: %s · bajas: %d días" %
          (" · ".join("%s %d" % (p, sum(nominas[(p, m)]["vac_dias"] for m, _, _ in MESES))
                      for p in TODAS if sum(nominas[(p, m)]["vac_dias"] for m, _, _ in MESES) > 0)
           or "ninguna", bajas_tot))
    if "--sin-recalcular" in sys.argv:
        print("  [--sin-recalcular] No se recalcula con LibreOffice; las fórmulas se calcularán al abrir el libro.")
    else:
        recalcular_con_libreoffice(XLSX_SALIDA)


if __name__ == "__main__":
    main()
