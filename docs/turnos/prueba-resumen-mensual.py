#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Prueba automática de docs/turnos/resumen-mensual-horas.xlsx.

Lee el libro (solo lectura, no modifica nada) y datos-semanas.json, y comprueba:

  (a) que la suma de las 16 semanas de cada trabajadora = su total
      (y = la suma de sus meses = la suma de sus días);
  (b) que las horas DyF = horas de domingos + horas de festivos, calculado
      desde las fechas reales (no se fía de la columna);
  (c) que total = DyF + no-DyF en cada fila y en todos los totales.

Además: 112 días completos y en orden, festivos leídos del calendario de la app
(.tools/generar-nube.py), cada día = suma de sus trabajadoras, días trabajados,
la Jefa (YO) separada de OP/COORD, que las notas explican criterio y fuente, y
la página de nóminas «Resumen del mes»: desplegable (lista de meses en B5), el
mes elegido con sus horas festivas (domingos + festivos), laborables, días,
vacaciones y bajas, la hoja «Base nóminas» que lo alimenta (los 5 meses) y los
PDF de nóminas de docs/turnos/pdf-nominas/ (uno por mes + todos los meses).

Uso:  <python-con-openpyxl> docs/turnos/prueba-resumen-mensual.py
           [--todos-los-meses]
      --todos-los-meses: prueba opcional que cambia B5 a los 5 meses en copias
      temporales, recalcula con el LibreOffice Kit y comprueba que todo cuadra.
Sale con código 0 si todo cuadra («TODO BIEN») y 1 si hay algún fallo.
"""
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from openpyxl import load_workbook

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
XLSX = AQUI / "resumen-mensual-horas.xlsx"
JSON_DATOS = AQUI / "datos-semanas.json"
APP_GENERAR = RAIZ / ".tools" / "generar-nube.py"

PERSONAS = ["OP 1", "OP 2", "OP 3", "COORD 1", "COORD 2"]
JEFA = "YO"
TODAS = PERSONAS + [JEFA]
INICIO = dt.date(2026, 6, 15)
FIN = dt.date(2026, 10, 4)
MESES = [(6, "Junio 2026"), (7, "Julio 2026"), (8, "Agosto 2026"),
         (9, "Septiembre 2026"), (10, "Octubre 2026")]
NOMBRES_MES = dict(MESES)
NOMBRE_A_MES = {nombre: m for m, nombre in MESES}
PERIODOS = {6: "15–30/06 · parcial", 7: "01–31/07 · completo", 8: "01–31/08 · completo",
            9: "01–30/09 · completo", 10: "01–04/10 · parcial"}
DIAS_SEMANA = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
HOJAS = ["Resumen del mes", "Resumen mensual", "Detalle semanal", "Detalle por día",
         "Jefa (YO)", "Base nóminas", "Notas"]
HOJA_MES = "Resumen del mes"
HOJA_BASE = "Base nóminas"
PDF_SLUG = {6: "junio", 7: "julio", 8: "agosto", 9: "septiembre", 10: "octubre"}
PDF_TODOS = "resumen-nominas-verano-2026-todos-los-meses.pdf"
PDF_DIR = AQUI / "pdf-nominas"
FESTIVOS_ESPERADOS = {"2026-07-25": "Santiago", "2026-08-15": "Asunción"}
TOL = 0.005


# ---------------------------------------------------------------------------
# Utilidades de la prueba
# ---------------------------------------------------------------------------
class Prueba:
    def __init__(self):
        self.ok = 0
        self.fallos = []
        self.actual = ""
        self.ok_bloque = 0

    def bloque(self, titulo):
        if self.actual:
            print("  -> %d comprobaciones OK" % (self.ok - self.ok_bloque))
        self.actual = titulo
        self.ok_bloque = self.ok
        print("\n== %s ==" % titulo)

    def check(self, cond, msg):
        if cond:
            self.ok += 1
            return True
        self.fallos.append("%s · %s" % (self.actual, msg))
        print("  [FALLO] %s" % msg)
        return False

    def num(self, leido, esperado, msg, tol=TOL):
        ok = isinstance(leido, (int, float)) and abs(float(leido) - float(esperado)) <= tol
        return self.check(ok, "%s: leído %r, esperado %.2f" % (msg, leido, float(esperado)))

    def entero(self, leido, esperado, msg):
        ok = isinstance(leido, (int, float)) and abs(float(leido) - float(esperado)) <= 1e-9
        return self.check(ok, "%s: leído %r, esperado %d" % (msg, leido, esperado))

    def texto(self, leido, esperado, msg):
        ok = isinstance(leido, str) and leido.strip() == esperado
        return self.check(ok, "%s: leído %r, esperado %r" % (msg, leido, esperado))


def a_fecha(v):
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    if isinstance(v, str):
        s = v.strip()
        try:
            return dt.date.fromisoformat(s[:10])
        except ValueError:
            return None
    return None


def es_domingo(f):
    return f.weekday() == 6


def es_festivo(f, festivos):
    return f.isoformat() in festivos


def es_dyf(f, festivos):
    return es_domingo(f) or es_festivo(f, festivos)


def leer_festivos_app():
    """Festivos de la app dentro del periodo, leídos de FESTIVOS_2026."""
    fallback = dict(FESTIVOS_ESPERADOS)
    if not APP_GENERAR.exists():
        return fallback, "no encuentro .tools/generar-nube.py; uso la lista conocida"
    texto = APP_GENERAR.read_text(encoding="utf-8")
    m = re.search(r"FESTIVOS_2026\s*=\s*\[(.*?)\]", texto, re.S)
    m2 = re.search(r"FESTIVOS_FIJOS\s*=\s*\{(.*?)\}", texto, re.S)
    if not m or not m2:
        return fallback, "no reconozco FESTIVOS_2026/FESTIVOS_FIJOS; uso la lista conocida"
    fechas = re.findall(r'"(\d{4}-\d{2}-\d{2})"', m.group(1))
    nombres = dict(re.findall(r'"(\d{2}-\d{2})"\s*:\s*"([^"]+)"', m2.group(1)))
    en_periodo = {}
    for iso in fechas:
        f = dt.date.fromisoformat(iso)
        if INICIO <= f <= FIN:
            en_periodo[iso] = nombres.get(iso[5:], "festivo")
    return en_periodo, None


def buscar_fila(ws, etiquetas, max_row=400, desde=1):
    for r in range(desde, min(ws.max_row, max_row) + 1):
        ok = True
        for c, t in etiquetas.items():
            v = ws.cell(r, c).value
            if not (isinstance(v, str) and v.strip() == t):
                ok = False
                break
        if ok:
            return r
    return None


def exigir_cabecera(ws, nombre, etiquetas):
    r = buscar_fila(ws, etiquetas)
    if r is None:
        sys.exit("[FALLO] No encuentro la cabecera de «%s» en la hoja «%s»" % (nombre, ws.title))
    return r


def vacio(v):
    return v is None or (isinstance(v, str) and not v.strip())


# ---------------------------------------------------------------------------
# Lectura de las hojas del libro
# ---------------------------------------------------------------------------
def leer_resumen(ws):
    h1 = exigir_cabecera(ws, "Resumen · por trabajadora y mes", {
        1: "Trabajadora", 2: "Mes", 3: "Periodo", 4: "Horas totales", 5: "Horas DyF",
        6: "Horas no-DyF", 7: "Días trabajados"})
    h2 = exigir_cabecera(ws, "Resumen · totales por trabajadora", {
        8: "Trabajadora", 9: "Horas totales", 10: "Horas DyF", 11: "Horas no-DyF",
        12: "Días trabajados"})
    h3 = exigir_cabecera(ws, "Resumen · totales por mes", {
        8: "Mes", 9: "Horas totales", 10: "Horas DyF", 11: "Horas no-DyF", 12: "Días-persona"})

    filas = {}
    r = h1 + 1
    while True:
        a = ws.cell(r, 1).value
        if vacio(a):
            sys.exit("[FALLO] Bloque por trabajadora y mes: hueco inesperado en la fila %d" % r)
        a = str(a).strip()
        if a.upper().startswith("TOTAL"):
            break
        mes = str(ws.cell(r, 2).value or "").strip()
        filas[(a, mes)] = {
            "total": ws.cell(r, 4).value, "dyf": ws.cell(r, 5).value,
            "nodyf": ws.cell(r, 6).value, "dias": ws.cell(r, 7).value,
        }
        r += 1
    if not str(ws.cell(r, 1).value).upper().startswith("TOTAL"):
        sys.exit("[FALLO] No encuentro la fila de total del bloque por trabajadora y mes")
    total_1 = {"total": ws.cell(r, 4).value, "dyf": ws.cell(r, 5).value,
               "nodyf": ws.cell(r, 6).value, "dias": ws.cell(r, 7).value}

    r = h2 + 1
    por_persona = {}
    while True:
        a = ws.cell(r, 8).value
        if vacio(a):
            sys.exit("[FALLO] Bloque totales por trabajadora: hueco en la fila %d" % r)
        a = str(a).strip()
        if a.upper().startswith("TOTAL"):
            break
        por_persona[a] = {"total": ws.cell(r, 9).value, "dyf": ws.cell(r, 10).value,
                          "nodyf": ws.cell(r, 11).value, "dias": ws.cell(r, 12).value}
        r += 1
    total_2 = {"total": ws.cell(r, 9).value, "dyf": ws.cell(r, 10).value,
               "nodyf": ws.cell(r, 11).value, "dias": ws.cell(r, 12).value}

    r = h3 + 1
    por_mes = {}
    while True:
        a = ws.cell(r, 8).value
        if vacio(a):
            sys.exit("[FALLO] Bloque totales por mes: hueco en la fila %d" % r)
        a = str(a).strip()
        if a.upper().startswith("TOTAL"):
            break
        por_mes[a] = {"total": ws.cell(r, 9).value, "dyf": ws.cell(r, 10).value,
                      "nodyf": ws.cell(r, 11).value, "dias": ws.cell(r, 12).value}
        r += 1
    total_3 = {"total": ws.cell(r, 9).value, "dyf": ws.cell(r, 10).value,
               "nodyf": ws.cell(r, 11).value, "dias": ws.cell(r, 12).value}
    return filas, total_1, por_persona, total_2, por_mes, total_3


def leer_semanal(ws):
    """Devuelve (matriz, total_matriz, largo, total_largo)."""
    h = exigir_cabecera(ws, "Detalle semanal · matriz", {1: "Semana", 2: "Fechas", 3: "Horas", 4: "DyF"})
    matriz = {}
    r = h + 1
    while True:
        a = ws.cell(r, 1).value
        if vacio(a) or (isinstance(a, str) and a.strip().upper().startswith("TOTAL")):
            break
        try:
            wk = int(a)
        except (TypeError, ValueError):
            break
        for j, p in enumerate(PERSONAS):
            matriz[(p, wk)] = (ws.cell(r, 3 + 2 * j).value, ws.cell(r, 4 + 2 * j).value)
        matriz[("EQUIPO", wk)] = (ws.cell(r, 13).value, ws.cell(r, 14).value)
        r += 1
    if not (isinstance(ws.cell(r, 1).value, str) and ws.cell(r, 1).value.upper().startswith("TOTAL")):
        sys.exit("[FALLO] No encuentro la fila TOTAL de la matriz semanal")
    total_matriz = {}
    for j, p in enumerate(PERSONAS):
        total_matriz[p] = (ws.cell(r, 3 + 2 * j).value, ws.cell(r, 4 + 2 * j).value)
    total_matriz["EQUIPO"] = (ws.cell(r, 13).value, ws.cell(r, 14).value)

    h2 = exigir_cabecera(ws, "Detalle semanal · detalle largo", {
        1: "Trabajadora", 2: "Semana", 3: "Fechas", 4: "Horas totales", 5: "Horas DyF",
        6: "Horas no-DyF", 7: "Días trabajados", 8: "Horas domingo", 9: "Horas festivo"})
    largo = {}
    r = h2 + 1
    while True:
        a = ws.cell(r, 1).value
        if vacio(a):
            sys.exit("[FALLO] Detalle largo semanal: hueco en la fila %d" % r)
        a = str(a).strip()
        if a.upper().startswith("TOTAL"):
            break
        try:
            wk = int(ws.cell(r, 2).value)
        except (TypeError, ValueError):
            sys.exit("[FALLO] Detalle largo semanal: semana no válida en la fila %d" % r)
        largo[(a, wk)] = {
            "fechas": ws.cell(r, 3).value,
            "total": ws.cell(r, 4).value, "dyf": ws.cell(r, 5).value,
            "nodyf": ws.cell(r, 6).value, "dias": ws.cell(r, 7).value,
            "domingo": ws.cell(r, 8).value, "festivo": ws.cell(r, 9).value,
        }
        r += 1
    total_largo = {}
    for clave, col in (("total", 4), ("dyf", 5), ("nodyf", 6), ("dias", 7),
                       ("domingo", 8), ("festivo", 9)):
        total_largo[clave] = ws.cell(r, col).value
    return matriz, total_matriz, largo, total_largo


def leer_diario(ws, festivos):
    h = exigir_cabecera(ws, "Detalle por día", {
        1: "Fecha", 2: "Día", 3: "Festivo", 4: "Nombre festivo", 5: "¿DyF?",
        6: "OP 1", 7: "OP 2", 8: "OP 3", 9: "COORD 1", 10: "COORD 2", 11: "Total equipo"})
    filas = []
    r = h + 1
    while True:
        v = ws.cell(r, 1).value
        f = a_fecha(v)
        if f is None:
            break
        filas.append({
            "fila": r,
            "fecha": f,
            "dia": ws.cell(r, 2).value,
            "festivo": ws.cell(r, 3).value,
            "nombre": ws.cell(r, 4).value,
            "dyf": ws.cell(r, 5).value,
            "horas": {p: ws.cell(r, 6 + j).value for j, p in enumerate(PERSONAS)},
            "total": ws.cell(r, 11).value,
        })
        r += 1
    totales = {}
    for rr in range(r, min(r + 8, ws.max_row + 1)):
        a = ws.cell(rr, 1).value
        if isinstance(a, str) and a.strip():
            totales[a.strip()] = [ws.cell(rr, c).value for c in range(6, 12)]
    return filas, totales


def leer_jefa(ws):
    h = exigir_cabecera(ws, "Jefa (YO) · resumen mensual", {
        1: "Mes", 2: "Periodo", 3: "Horas totales", 4: "Horas DyF", 5: "Horas no-DyF",
        6: "Días trabajados"})
    mensual = {}
    r = h + 1
    while True:
        a = ws.cell(r, 1).value
        if vacio(a):
            sys.exit("[FALLO] Jefa (YO): hueco en el resumen mensual, fila %d" % r)
        a = str(a).strip()
        if a.upper().startswith("TOTAL"):
            break
        mensual[a] = {"total": ws.cell(r, 3).value, "dyf": ws.cell(r, 4).value,
                      "nodyf": ws.cell(r, 5).value, "dias": ws.cell(r, 6).value}
        r += 1
    total_mensual = {"total": ws.cell(r, 3).value, "dyf": ws.cell(r, 4).value,
                     "nodyf": ws.cell(r, 5).value, "dias": ws.cell(r, 6).value}

    h2 = exigir_cabecera(ws, "Jefa (YO) · detalle semanal", {
        1: "Semana", 2: "Fechas", 3: "Horas totales", 4: "Horas DyF", 5: "Horas no-DyF",
        6: "Días trabajados", 7: "Horas domingo", 8: "Horas festivo"})
    semanal = {}
    r = h2 + 1
    while True:
        a = ws.cell(r, 1).value
        if vacio(a) or (isinstance(a, str) and a.strip().upper().startswith("TOTAL")):
            break
        try:
            wk = int(a)
        except (TypeError, ValueError):
            sys.exit("[FALLO] Jefa (YO): semana no válida en la fila %d" % r)
        semanal[wk] = {
            "fechas": ws.cell(r, 2).value,
            "total": ws.cell(r, 3).value, "dyf": ws.cell(r, 4).value,
            "nodyf": ws.cell(r, 5).value, "dias": ws.cell(r, 6).value,
            "domingo": ws.cell(r, 7).value, "festivo": ws.cell(r, 8).value,
        }
        r += 1
    total_semanal = {}
    for clave, col in (("total", 3), ("dyf", 4), ("nodyf", 5), ("dias", 6),
                       ("domingo", 7), ("festivo", 8)):
        total_semanal[clave] = ws.cell(r, col).value

    h3 = exigir_cabecera(ws, "Jefa (YO) · días trabajados", {
        1: "Fecha", 2: "Día", 3: "Festivo", 4: "¿DyF?", 5: "Horas", 6: "Mes"})
    diario = []
    r = h3 + 1
    while True:
        f = a_fecha(ws.cell(r, 1).value)
        if f is None:
            break
        diario.append({
            "fila": r,
            "fecha": f,
            "dia": ws.cell(r, 2).value,
            "festivo": ws.cell(r, 3).value,
            "dyf": ws.cell(r, 4).value,
            "horas": ws.cell(r, 5).value,
            "mes": ws.cell(r, 6).value,
        })
        r += 1
    totales = {}
    for rr in range(r, min(r + 8, ws.max_row + 1)):
        a = ws.cell(rr, 1).value
        if isinstance(a, str) and a.strip():
            totales[a.strip()] = ws.cell(rr, 5).value
    return mensual, total_mensual, semanal, total_semanal, diario, totales


def es_baja_info(info):
    """¿Día de baja? Estado «baja» o nota que contenga «baja»/«incapacidad»."""
    estado = str(info.get("estado") or "").strip().lower()
    if estado in ("baja", "baja_medica", "baja médica", "incapacidad", "it"):
        return True
    nota = str(info.get("nota") or "").strip().lower()
    return "baja" in nota or "incapacidad" in nota


def texto_rangos(fechas):
    """[date, ...] -> '22/06–28/06; 01/07–03/07' (o '—')."""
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
        partes.append(a.strftime("%d/%m") if a == b
                      else "%s–%s" % (a.strftime("%d/%m"), b.strftime("%d/%m")))
    return "; ".join(partes)


def festivos_mes_txt(m, fechas, festivos):
    fest = [f for f in fechas if f.month == m and es_festivo(f, festivos)]
    if not fest:
        return "—"
    return "; ".join("%s %s (%s)" % (f.strftime("%d/%m"), festivos[f.isoformat()],
                                     DIAS_SEMANA[f.weekday()]) for f in fest)


def leer_resumen_mes(ws):
    """Lee la página «Resumen del mes»: mes elegido, filas, total, YO y comprobación."""
    h1 = exigir_cabecera(ws, "Resumen del mes · cabecera equipo", {
        1: "Trabajadora", 2: "Horas totales", 3: "Horas festivas (DyF)"})
    filas = {}
    r = h1 + 2
    while True:
        a = ws.cell(r, 1).value
        if vacio(a):
            break
        a = str(a).strip()
        if a.upper().startswith("TOTAL"):
            break
        filas[a] = {
            "total": ws.cell(r, 2).value,
            "festivas": ws.cell(r, 3).value,
            "domingo": ws.cell(r, 4).value,
            "festivo": ws.cell(r, 5).value,
            "laborables": ws.cell(r, 6).value,
            "dias": ws.cell(r, 7).value,
            "vac_periodo": ws.cell(r, 8).value,
            "vac_dias": ws.cell(r, 9).value,
            "baja_periodo": ws.cell(r, 10).value,
            "baja_dias": ws.cell(r, 11).value,
        }
        r += 1
    if not (isinstance(ws.cell(r, 1).value, str)
            and ws.cell(r, 1).value.upper().startswith("TOTAL")):
        sys.exit("[FALLO] No encuentro la fila TOTAL EQUIPO de «Resumen del mes»")
    total = {
        "total": ws.cell(r, 2).value, "festivas": ws.cell(r, 3).value,
        "domingo": ws.cell(r, 4).value, "festivo": ws.cell(r, 5).value,
        "laborables": ws.cell(r, 6).value, "dias": ws.cell(r, 7).value,
        "vac_periodo": ws.cell(r, 8).value, "vac_dias": ws.cell(r, 9).value,
        "baja_periodo": ws.cell(r, 10).value, "baja_dias": ws.cell(r, 11).value,
    }
    h2 = buscar_fila(ws, {1: "Trabajadora", 2: "Horas totales", 3: "Horas festivas (DyF)"},
                     desde=r + 1)
    if h2 is None:
        sys.exit("[FALLO] No encuentro la cabecera del bloque de la Jefa en «Resumen del mes»")
    r_yo = h2 + 2
    yo = {
        "nombre": ws.cell(r_yo, 1).value, "total": ws.cell(r_yo, 2).value,
        "festivas": ws.cell(r_yo, 3).value, "domingo": ws.cell(r_yo, 4).value,
        "festivo": ws.cell(r_yo, 5).value, "laborables": ws.cell(r_yo, 6).value,
        "dias": ws.cell(r_yo, 7).value, "vac_periodo": ws.cell(r_yo, 8).value,
        "vac_dias": ws.cell(r_yo, 9).value, "baja_periodo": ws.cell(r_yo, 10).value,
        "baja_dias": ws.cell(r_yo, 11).value,
    }
    f_comp = buscar_fila(ws, {1: "Comprobación:"})
    comprobacion = ws.cell(f_comp, 3).value if f_comp else None
    titulo = ws.cell(h1 - 1, 1).value
    return {
        "mes": ws.cell(5, 2).value,
        "periodo": ws.cell(6, 3).value,
        "festivos": ws.cell(6, 9).value,
        "titulo": titulo,
        "filas": filas,
        "total": total,
        "yo": yo,
        "comprobacion": comprobacion,
        "h1": h1, "h2": h2,
    }


def leer_base(ws):
    """Lee «Base nóminas»: tabla de meses (O–R) y tabla por trabajadora y mes (A–M)."""
    h_meses = buscar_fila(ws, {15: "Mes", 16: "Periodo en los datos"})
    meses = {}
    if h_meses:
        r = h_meses + 1
        while not vacio(ws.cell(r, 15).value):
            nombre = str(ws.cell(r, 15).value).strip()
            meses[nombre] = {"periodo": ws.cell(r, 16).value, "dias": ws.cell(r, 17).value,
                             "festivos": ws.cell(r, 18).value}
            r += 1
    h = exigir_cabecera(ws, "Base nóminas · detalle", {
        1: "Clave", 2: "Trabajadora", 3: "Mes", 4: "Horas totales", 5: "Horas festivas (DyF)",
        6: "· domingos", 7: "· festivos", 8: "Horas laborables", 9: "Días trabajados",
        10: "Días vacaciones", 11: "Periodo de vacaciones", 12: "Días de baja", 13: "Periodo de baja"})
    filas = {}
    r = h + 1
    while True:
        clave = ws.cell(r, 1).value
        if vacio(clave):
            break
        clave = str(clave).strip()
        if clave.upper().startswith("TOTAL"):
            break
        filas[clave] = {
            "trabajadora": ws.cell(r, 2).value, "mes": ws.cell(r, 3).value,
            "total": ws.cell(r, 4).value, "festivas": ws.cell(r, 5).value,
            "domingo": ws.cell(r, 6).value, "festivo": ws.cell(r, 7).value,
            "laborables": ws.cell(r, 8).value, "dias": ws.cell(r, 9).value,
            "vac_dias": ws.cell(r, 10).value, "vac_periodo": ws.cell(r, 11).value,
            "baja_dias": ws.cell(r, 12).value, "baja_periodo": ws.cell(r, 13).value,
        }
        r += 1
    return meses, filas


# ---------------------------------------------------------------------------
# Cálculo esperado a partir de datos-semanas.json
# ---------------------------------------------------------------------------
def stats(horas_p, fechas, festivos):
    total = round(sum(horas_p[f] for f in fechas), 2)
    dyf = round(sum(horas_p[f] for f in fechas if es_dyf(f, festivos)), 2)
    domingo = round(sum(horas_p[f] for f in fechas if es_domingo(f)), 2)
    festivo = round(sum(horas_p[f] for f in fechas if es_festivo(f, festivos)), 2)
    return {"total": total, "dyf": dyf, "nodyf": round(total - dyf, 2),
            "dias": sum(1 for f in fechas if horas_p[f] > 0),
            "domingo": domingo, "festivo": festivo}


def sumar(lista):
    out = {k: round(sum(x[k] for x in lista), 2)
           for k in ("total", "dyf", "nodyf", "domingo", "festivo")}
    out["dias"] = sum(x["dias"] for x in lista)
    return out


def _kit_libreoffice():
    """Busca node + LibreOffice Kit (solo para la prueba opcional de cambiar de mes)."""
    cli = os.environ.get("DSH_LIBREOFFICE_CLI") or os.environ.get("DSH_LO_CLI")
    candidatos = []
    if cli:
        candidatos.append(cli)
    la = os.environ.get("LOCALAPPDATA", "")
    if la:
        candidatos.append(str(Path(la) / "Programs" / "DeepSeek Harness" / "resources" /
                              "app.asar.unpacked" / "dsh" / "node_modules" / "@deepseek-ai" /
                              "libreoffice-kit" / "lib" / "cli.js"))
    cli = next((c for c in candidatos if c and Path(c).is_file()), None)
    if not cli:
        return None, None
    nodos = []
    for var in ("DSH_NODE", "DSH_NODE_EXE"):
        if os.environ.get(var):
            nodos.append(os.environ[var])
    w = shutil.which("node")
    if w:
        nodos.append(w)
    if la:
        nodos.append(str(Path(la) / "Programs" / "DeepSeek Harness" / "resources" / "runtime" /
                          "primary-runtime" / "dependencies" / "node" / "bin" / "node.exe"))
    for base in (os.environ.get("DSH_HOME", ""), os.environ.get("USERPROFILE", "")):
        if base:
            nodos.append(str(Path(base) / "dsh-runtimes" / "dsh-primary-runtime" / "dependencies" /
                               "node" / "bin" / "node.exe"))
            nodos.append(str(Path(base) / ".dsh" / "dsh-runtimes" / "dsh-primary-runtime" /
                               "dependencies" / "node" / "bin" / "node.exe"))
    node = next((n for n in nodos if n and Path(n).is_file()), None)
    return node, cli


def probar_cambio_de_mes(pr, exp_nominas):
    """Prueba opcional (--todos-los-meses): cambia B5 a los 5 meses, recalcula con
    LibreOffice (en copias temporales) y comprueba que la página cuadra en todos."""
    node, cli = _kit_libreoffice()
    if not node or not cli:
        print("  [aviso] No encuentro el LibreOffice Kit; no se prueba el cambio de mes.")
        return
    for m, nombre in MESES:
        tmp = Path(tempfile.mkdtemp(prefix="malato-mes-"))
        try:
            entrada = tmp / "in.xlsx"
            shutil.copy2(XLSX, entrada)
            wb_tmp = load_workbook(entrada)
            wb_tmp[HOJA_MES]["B5"] = nombre
            wb_tmp.save(entrada)
            salida = tmp / "out.xlsx"
            r = subprocess.run([node, cli, "recalculate", "--input", str(entrada),
                                "--output", str(salida)],
                               capture_output=True, text=True, timeout=300)
            if r.returncode != 0 or not salida.exists():
                pr.check(False, "Cambio a %s: falla el recalculate de LibreOffice: %s"
                         % (nombre, (r.stderr or r.stdout or "").strip()[:200]))
                continue
            ws = load_workbook(salida, data_only=True)[HOJA_MES]
            nom = leer_resumen_mes(ws)
            et = "Desplegable → %s" % nombre
            pr.texto(nom["mes"], nombre, et + " · B5")
            pr.texto(nom["titulo"], "RESUMEN DEL MES · %s · OP 1–3 y COORD 1–2" % nombre,
                     et + " · título")
            pr.texto(nom["periodo"], PERIODOS[m], et + " · periodo en los datos")
            pr.texto(nom["festivos"], festivos_mes_txt(m, [INICIO + dt.timedelta(days=i)
                                                           for i in range((FIN - INICIO).days + 1)],
                                                       FESTIVOS_ESPERADOS),
                     et + " · festivos del mes")
            for p in PERSONAS:
                le = nom["filas"].get(p, {})
                ex = exp_nominas[(p, m)]
                pr.num(le.get("total"), ex["total"], "%s · %s · total" % (et, p))
                pr.num(le.get("festivas"), ex["dyf"], "%s · %s · festivas" % (et, p))
                pr.num(le.get("domingo"), ex["domingo"], "%s · %s · domingos" % (et, p))
                pr.num(le.get("festivo"), ex["festivo"], "%s · %s · festivos" % (et, p))
                pr.num(le.get("laborables"), ex["nodyf"], "%s · %s · laborables" % (et, p))
                pr.entero(le.get("dias"), ex["dias"], "%s · %s · días" % (et, p))
                pr.texto(le.get("vac_periodo"), ex["vac_periodo"], "%s · %s · vacaciones" % (et, p))
                pr.entero(le.get("vac_dias"), ex["vac_dias"],
                          "%s · %s · días de vacaciones" % (et, p))
                pr.num(le.get("total"), le.get("festivas") + le.get("laborables"),
                       "%s · %s · total = festivas + laborables" % (et, p))
            le_yo = nom["yo"]
            ex_yo = exp_nominas[(JEFA, m)]
            pr.num(le_yo.get("total"), ex_yo["total"], "%s · YO · total" % et)
            pr.num(le_yo.get("festivas"), ex_yo["dyf"], "%s · YO · festivas" % et)
            pr.entero(le_yo.get("dias"), ex_yo["dias"], "%s · YO · días" % et)
            pr.texto(le_yo.get("vac_periodo"), ex_yo["vac_periodo"], "%s · YO · vacaciones" % et)
            pr.num(nom["total"].get("total"),
                   round(sum(exp_nominas[(p, m)]["total"] for p in PERSONAS), 2),
                   "%s · TOTAL EQUIPO · total" % et)
            pr.num(nom["total"].get("festivas"),
                   round(sum(exp_nominas[(p, m)]["dyf"] for p in PERSONAS), 2),
                   "%s · TOTAL EQUIPO · festivas" % et)
            pr.entero(nom["total"].get("dias"),
                      sum(exp_nominas[(p, m)]["dias"] for p in PERSONAS),
                      "%s · TOTAL EQUIPO · días" % et)
            pr.check(isinstance(nom["comprobacion"], str)
                     and nom["comprobacion"].startswith("Cuadre OK"),
                     "%s · comprobación: %r" % (et, nom["comprobacion"]))
            vacs = " · ".join("%s %s" % (p, nom["filas"][p]["vac_periodo"]) for p in PERSONAS
                              if nom["filas"][p]["vac_dias"] > 0) or "ninguna"
            print("  %-16s → total equipo %.2f · festivas %.2f · laborables %.2f · vacaciones: %s"
                  % (nombre, nom["total"]["total"], nom["total"]["festivas"],
                     nom["total"]["laborables"], vacs))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


def probar_pdfs(pr, exp_mes, exp_nominas):
    """Comprueba los PDF de nóminas de docs/turnos/pdf-nominas/ (uno por mes + todos)."""
    pr.check(PDF_DIR.is_dir(), "Existe la carpeta docs/turnos/pdf-nominas/")
    try:
        from pypdf import PdfReader
        hay = True
    except ImportError:
        hay = False
        print("  [aviso] pypdf no está instalado: solo se comprueba que los PDF existen y pesan.")
    for m, nombre in MESES:
        ruta = PDF_DIR / ("resumen-nominas-%s-2026.pdf" % PDF_SLUG[m])
        pr.check(ruta.is_file(), "Existe el PDF de %s (%s)" % (nombre, ruta.name))
        if not ruta.is_file():
            continue
        pr.check(ruta.stat().st_size > 15000,
                 "PDF %s: pesa más de 15 KB (%d bytes)" % (nombre, ruta.stat().st_size))
        if not hay:
            continue
        lector = PdfReader(str(ruta))
        paginas = [(p.extract_text() or "") for p in lector.pages]
        pr.entero(len(paginas), 1, "PDF %s: páginas" % nombre)
        texto = "\n".join(paginas)
        pr.check(nombre in texto, "PDF %s: contiene el mes «%s»" % (nombre, nombre))
        pr.check("RESUMEN DEL MES" in texto, "PDF %s: título del resumen" % nombre)
        pr.check("Cuadre OK" in texto, "PDF %s: «Cuadre OK»" % nombre)
        for clave, etiqueta in (("total", "total"), ("dyf", "festivas"), ("nodyf", "laborables")):
            valor = exp_mes[m][clave]
            pr.check(("%.2f" % valor) in texto,
                     "PDF %s: %s del equipo (%.2f)" % (nombre, etiqueta, valor))
        for p in PERSONAS:
            ex = exp_nominas[(p, m)]
            pr.check(("%.2f" % ex["total"]) in texto and ("%.2f" % ex["dyf"]) in texto,
                     "PDF %s: horas de %s (%.2f totales, %.2f festivas)"
                     % (nombre, p, ex["total"], ex["dyf"]))
            if ex["vac_dias"] > 0:
                pr.check(ex["vac_periodo"] in texto,
                         "PDF %s: vacaciones de %s (%s, %d días)"
                         % (nombre, p, ex["vac_periodo"], ex["vac_dias"]))
        pr.check("YO (Jefa)" in texto, "PDF %s: bloque de la Jefa (YO)" % nombre)
        pr.check("NO hay ninguna baja" in texto, "PDF %s: nota de que no hay bajas" % nombre)
        pr.check("desplegable" not in texto.lower() and "docs/turnos" not in texto,
                 "PDF %s: limpio para la asesoría (sin «desplegable» ni rutas internas)" % nombre)
    ruta = PDF_DIR / PDF_TODOS
    pr.check(ruta.is_file(), "Existe el PDF con todos los meses (%s)" % PDF_TODOS)
    if ruta.is_file():
        pr.check(ruta.stat().st_size > 30000,
                 "PDF todos los meses: pesa más de 30 KB (%d bytes)" % ruta.stat().st_size)
        if hay:
            lector = PdfReader(str(ruta))
            paginas = [(p.extract_text() or "") for p in lector.pages]
            pr.entero(len(paginas), len(MESES), "PDF todos los meses: páginas")
            for i, (m, nombre) in enumerate(MESES):
                if i >= len(paginas):
                    break
                pr.check(nombre in paginas[i], "PDF todos: página %d es de %s" % (i + 1, nombre))
                pr.check("Cuadre OK" in paginas[i], "PDF todos: página %d con «Cuadre OK»" % (i + 1))
                pr.check(("%.2f" % exp_mes[m]["total"]) in paginas[i],
                         "PDF todos: página %d con el total del equipo (%.2f)"
                         % (i + 1, exp_mes[m]["total"]))


def main():
    print("=" * 80)
    print("PRUEBA · Resumen mensual de horas · docs/turnos/resumen-mensual-horas.xlsx")
    print("=" * 80)

    if not XLSX.exists():
        sys.exit("No encuentro el libro: %s" % XLSX)
    if not JSON_DATOS.exists():
        sys.exit("No encuentro los datos de origen: %s" % JSON_DATOS)

    pr = Prueba()

    # ------------------------------------------------------------------ 0
    pr.bloque("0 · Libro, datos de origen y calendario")
    wb = load_workbook(XLSX, data_only=True)
    wb_f = load_workbook(XLSX, data_only=False)
    pr.check(wb.sheetnames == HOJAS, "Hojas del libro: %r (esperadas %r)" % (wb.sheetnames, HOJAS))
    for hoja in HOJAS:
        pr.check(hoja in wb.sheetnames, "Existe la hoja «%s»" % hoja)

    festivos, aviso = leer_festivos_app()
    if aviso:
        print("  [aviso] %s" % aviso)
    detalle_fest = ", ".join(
        "%s %s (%s)" % (iso, nombre, DIAS_SEMANA[dt.date.fromisoformat(iso).weekday()])
        for iso, nombre in sorted(festivos.items()))
    print("  Festivos de la app dentro del periodo (15/06 → 04/10/2026): %s" % detalle_fest)
    pr.check(festivos == FESTIVOS_ESPERADOS,
             "Festivos del calendario de la app en el periodo: %r (esperados %r)"
             % (festivos, FESTIVOS_ESPERADOS))
    pr.check(dt.date.fromisoformat("2026-07-25").weekday() == 5, "25/07/2026 es sábado")
    pr.check(dt.date.fromisoformat("2026-08-15").weekday() == 5, "15/08/2026 es sábado")

    datos = json.loads(JSON_DATOS.read_text(encoding="utf-8"))
    pr.check((datos.get("meta") or {}).get("personas") == TODAS,
             "Personas del JSON: %r" % ((datos.get("meta") or {}).get("personas"),))
    semanas_json = datos.get("semanas") or []
    pr.check(len(semanas_json) == 16, "Semanas en el JSON: %d (esperadas 16)" % len(semanas_json))

    horas = {p: {} for p in TODAS}
    estados = {p: {} for p in TODAS}
    semanas = []
    errores = []
    for s in semanas_json:
        ini = dt.date.fromisoformat(s["inicio"])
        if ini.weekday() != 0:
            errores.append("semana %s no empieza en lunes" % s.get("id"))
        fin = ini + dt.timedelta(days=6)
        if len(s.get("filas", [])) != 6:
            errores.append("semana %s: %d filas" % (s.get("id"), len(s.get("filas", []))))
        for f in s.get("filas", []):
            p = f.get("persona")
            dias = f.get("dias", [])
            if p not in TODAS:
                errores.append("persona desconocida %r" % (p,))
                continue
            if len(dias) != 7:
                errores.append("%s %s: %d días" % (s.get("id"), p, len(dias)))
                continue
            for i, d in enumerate(dias):
                fecha = ini + dt.timedelta(days=i)
                horas[p][fecha] = round(float(d.get("horas") or 0), 2)
                estados[p][fecha] = {
                    "estado": str(d.get("estado") or "libre").strip().lower(),
                    "nota": str(d.get("nota") or "").strip(),
                }
            suma = round(sum(float(d.get("horas") or 0) for d in dias), 2)
            total = round(float(f.get("total") or 0), 2)
            if abs(suma - total) > 0.011:
                errores.append("%s %s: suma %.2f != total %.2f" % (s.get("id"), p, suma, total))
            th = f.get("totalHoja")
            if th is not None and abs(round(float(th), 2) - total) > 0.011:
                errores.append("%s %s: totalHoja %.2f != total %.2f" % (s.get("id"), p, th, total))
        semanas.append({"numero": int(s["numero"]), "inicio": ini, "fin": fin,
                        "texto": str(s["id"]).replace("-", "–")})
    fechas = [INICIO + dt.timedelta(days=i) for i in range((FIN - INICIO).days + 1)]
    pr.check(not errores, "Estructura del JSON (16 semanas × 6 personas × 7 días, lunes a domingo, "
                          "suma = total = totalHoja): %s" % ("; ".join(errores[:4]) if errores else "correcta"))
    pr.check(sorted(horas[PERSONAS[0]].keys()) == fechas, "Fechas del JSON: 112 días seguidos 15/06 → 04/10/2026")
    pr.check(all(sorted(horas[p].keys()) == fechas for p in TODAS), "Las 6 personas tienen los 112 días")
    pr.check([s["numero"] for s in semanas] == list(range(1, 17)), "Semanas numeradas 1..16")

    # Esperado desde el JSON
    exp_mensual = {}
    for p in TODAS:
        for m, nombre in MESES:
            exp_mensual[(p, m)] = stats(horas[p], [f for f in fechas if f.month == m], festivos)
    exp_semanal = {}
    for p in TODAS:
        for s in semanas:
            fs = [s["inicio"] + dt.timedelta(days=i) for i in range(7)]
            exp_semanal[(p, s["numero"])] = stats(horas[p], fs, festivos)
    exp_persona = {p: sumar([exp_mensual[(p, m)] for m, _ in MESES]) for p in PERSONAS}
    exp_equipo = sumar([exp_persona[p] for p in PERSONAS])
    exp_mes = {m: sumar([exp_mensual[(p, m)] for p in PERSONAS]) for m, _ in MESES}
    exp_yo_mensual = {m: exp_mensual[(JEFA, m)] for m, _ in MESES}
    exp_yo_semanal = {s["numero"]: exp_semanal[(JEFA, s["numero"])] for s in semanas}
    exp_yo_tot = sumar(list(exp_yo_mensual.values()))
    # En este periodo ningún festivo cae en domingo: comprobarlo para poder exigir domingo+festivo == DyF.
    solape = [f.isoformat() for f in fechas if es_domingo(f) and es_festivo(f, festivos)]
    pr.check(not solape, "Ningún festivo del periodo cae en domingo (sin solape): %r" % (solape,))

    # Esperado de nóminas: horas separadas + vacaciones y bajas por persona y mes
    exp_nominas = {}
    for p in TODAS:
        for m, nombre in MESES:
            fs = [f for f in fechas if f.month == m]
            st = stats(horas[p], fs, festivos)
            vac = [f for f in fs if estados[p][f]["estado"] == "vac"]
            baja = [f for f in fs if es_baja_info(estados[p][f])]
            exp_nominas[(p, m)] = dict(
                st, vac_dias=len(vac), vac_periodo=texto_rangos(vac),
                baja_dias=len(baja), baja_periodo=texto_rangos(baja))

    # ------------------------------------------------------------------ 1
    pr.bloque("1 · Resumen mensual (por trabajadora y mes · totales)")
    ws = wb["Resumen mensual"]
    filas, total_1, por_persona, total_2, por_mes, total_3 = leer_resumen(ws)

    claves_esperadas = {(p, nombre) for p in PERSONAS for _, nombre in MESES}
    pr.check(set(filas.keys()) == claves_esperadas,
             "25 filas (5 trabajadoras × 5 meses); leídas %d; claves exactas: %s"
             % (len(filas), set(filas.keys()) == claves_esperadas))
    pr.check(all(w in PERSONAS for w, _ in filas), "El resumen no mezcla a la Jefa (solo OP/COORD)")
    pr.check(set(por_persona.keys()) == set(PERSONAS),
             "Bloque de totales por trabajadora: %r" % (sorted(por_persona),))
    pr.check(set(por_mes.keys()) == set(NOMBRES_MES.values()),
             "Bloque de totales por mes: %r" % (sorted(por_mes),))
    pr.check(not any(str(w).strip() == JEFA for w in list(por_persona) + [w for w, _ in filas]),
             "YO no aparece en la hoja «Resumen mensual» (va en «Jefa (YO)»)")

    for p in PERSONAS:
        for m, nombre in MESES:
            le = filas[(p, nombre)]
            ex = exp_mensual[(p, m)]
            pr.num(le["total"], ex["total"], "%s · %s · horas totales" % (p, nombre))
            pr.num(le["dyf"], ex["dyf"], "%s · %s · horas DyF" % (p, nombre))
            pr.num(le["nodyf"], ex["nodyf"], "%s · %s · horas no-DyF" % (p, nombre))
            pr.entero(le["dias"], ex["dias"], "%s · %s · días trabajados" % (p, nombre))
            pr.num(le["dyf"] + le["nodyf"], le["total"],
                   "%s · %s · (c) total = DyF + no-DyF" % (p, nombre))
            pr.num(le["dyf"], ex["domingo"] + ex["festivo"],
                   "%s · %s · (b) DyF = domingos + festivos" % (p, nombre))

    # Totales del bloque 1
    suma_filas = sumar([{"total": v["total"], "dyf": v["dyf"], "nodyf": v["nodyf"],
                         "dias": v["dias"], "domingo": 0, "festivo": 0} for v in filas.values()])
    pr.num(total_1["total"], exp_equipo["total"], "Total equipo · horas totales")
    pr.num(total_1["dyf"], exp_equipo["dyf"], "Total equipo · horas DyF")
    pr.num(total_1["nodyf"], exp_equipo["nodyf"], "Total equipo · horas no-DyF")
    pr.entero(total_1["dias"], exp_equipo["dias"], "Total equipo · días trabajados")
    pr.num(total_1["total"], suma_filas["total"], "Total equipo = suma de las 25 filas (horas)")
    pr.num(total_1["dyf"], suma_filas["dyf"], "Total equipo = suma de las 25 filas (DyF)")
    pr.num(total_1["nodyf"], suma_filas["nodyf"], "Total equipo = suma de las 25 filas (no-DyF)")
    pr.entero(total_1["dias"], suma_filas["dias"], "Total equipo = suma de las 25 filas (días)")

    # Totales por trabajadora
    for p in PERSONAS:
        le = por_persona[p]
        ex = exp_persona[p]
        pr.num(le["total"], ex["total"], "Total %s · horas" % p)
        pr.num(le["dyf"], ex["dyf"], "Total %s · DyF" % p)
        pr.num(le["nodyf"], ex["nodyf"], "Total %s · no-DyF" % p)
        pr.entero(le["dias"], ex["dias"], "Total %s · días" % p)
        pr.num(le["total"], sum(filas[(p, nombre)]["total"] for _, nombre in MESES),
               "Total %s = suma de sus 5 meses" % p)
        pr.num(le["dyf"], sum(filas[(p, nombre)]["dyf"] for _, nombre in MESES),
               "DyF %s = suma de sus 5 meses" % p)
        pr.num(le["total"], le["dyf"] + le["nodyf"], "%s · (c) total = DyF + no-DyF" % p)
    pr.num(total_2["total"], exp_equipo["total"], "Totales por trabajadora · total equipo")
    pr.num(total_2["dyf"], exp_equipo["dyf"], "Totales por trabajadora · DyF equipo")
    pr.num(total_2["nodyf"], exp_equipo["nodyf"], "Totales por trabajadora · no-DyF equipo")
    pr.entero(total_2["dias"], exp_equipo["dias"], "Totales por trabajadora · días equipo")
    pr.num(total_2["total"], sum(por_persona[p]["total"] for p in PERSONAS),
           "Total equipo = suma de las 5 trabajadoras")
    pr.num(total_2["dyf"], sum(por_persona[p]["dyf"] for p in PERSONAS),
           "DyF equipo = suma de las 5 trabajadoras")

    # Totales por mes
    for m, nombre in MESES:
        le = por_mes[nombre]
        ex = exp_mes[m]
        pr.num(le["total"], ex["total"], "Total %s · horas" % nombre)
        pr.num(le["dyf"], ex["dyf"], "Total %s · DyF" % nombre)
        pr.num(le["nodyf"], ex["nodyf"], "Total %s · no-DyF" % nombre)
        pr.entero(le["dias"], ex["dias"], "Total %s · días-persona" % nombre)
        pr.num(le["total"], sum(filas[(p, nombre)]["total"] for p in PERSONAS),
               "Total %s = suma de las 5 trabajadoras" % nombre)
        pr.num(le["dyf"], sum(filas[(p, nombre)]["dyf"] for p in PERSONAS),
               "DyF %s = suma de las 5 trabajadoras" % nombre)
        pr.num(le["total"], le["dyf"] + le["nodyf"], "%s · (c) total = DyF + no-DyF" % nombre)
    pr.num(total_3["total"], exp_equipo["total"], "Totales por mes · total equipo")
    pr.num(total_3["dyf"], exp_equipo["dyf"], "Totales por mes · DyF equipo")
    pr.num(total_3["nodyf"], exp_equipo["nodyf"], "Totales por mes · no-DyF equipo")
    pr.entero(total_3["dias"], exp_equipo["dias"], "Totales por mes · días-persona equipo")
    pr.num(total_3["total"], sum(por_mes[n]["total"] for _, n in MESES),
           "Total equipo = suma de los 5 meses")
    pr.num(total_3["dyf"], sum(por_mes[n]["dyf"] for _, n in MESES),
           "DyF equipo = suma de los 5 meses")
    pr.check(ws.auto_filter.ref is not None, "El Resumen mensual tiene autofiltro (filtra/ordena)")
    pr.check(ws.freeze_panes is not None, "El Resumen mensual tiene la cabecera fija")

    # ------------------------------------------------------------------ 2
    pr.bloque("2 · Detalle semanal (matriz de 16 semanas + detalle largo filtrable)")
    ws2 = wb["Detalle semanal"]
    matriz, total_matriz, largo, total_largo = leer_semanal(ws2)

    pr.check(len(matriz) == 6 * 16, "Matriz semanal: %d celdas (5 trabajadoras + equipo) × 16 semanas" % len(matriz))
    pr.check(sorted({k[1] for k in matriz}) == list(range(1, 17)), "Matriz semanal: semanas 1..16")
    pr.check(len(largo) == 5 * 16, "Detalle largo: %d filas (esperadas 80)" % len(largo))
    pr.check(set(largo.keys()) == {(p, s["numero"]) for p in PERSONAS for s in semanas},
             "Detalle largo: claves (trabajadora, semana) exactas")
    pr.check(all(w in PERSONAS for w, _ in largo), "El detalle semanal no mezcla a la Jefa (solo OP/COORD)")

    for p in PERSONAS:
        for s in semanas:
            wk = s["numero"]
            ex = exp_semanal[(p, wk)]
            m_tot, m_dyf = matriz[(p, wk)]
            le = largo[(p, wk)]
            pr.num(m_tot, ex["total"], "Matriz · %s · semana %d · horas" % (p, wk))
            pr.num(m_dyf, ex["dyf"], "Matriz · %s · semana %d · DyF" % (p, wk))
            pr.num(le["total"], ex["total"], "Largo · %s · semana %d · horas" % (p, wk))
            pr.num(le["dyf"], ex["dyf"], "Largo · %s · semana %d · DyF" % (p, wk))
            pr.num(le["nodyf"], ex["nodyf"], "Largo · %s · semana %d · no-DyF" % (p, wk))
            pr.entero(le["dias"], ex["dias"], "Largo · %s · semana %d · días" % (p, wk))
            pr.num(le["domingo"], ex["domingo"], "Largo · %s · semana %d · horas domingo" % (p, wk))
            pr.num(le["festivo"], ex["festivo"], "Largo · %s · semana %d · horas festivo" % (p, wk))
            pr.num(le["dyf"], ex["domingo"] + ex["festivo"],
                   "Largo · %s · semana %d · (b) DyF = domingos + festivos" % (p, wk))
            pr.num(le["total"], le["dyf"] + le["nodyf"],
                   "Largo · %s · semana %d · (c) total = DyF + no-DyF" % (p, wk))
            pr.texto(le["fechas"], s["texto"], "Largo · %s · semana %d · fechas" % (p, wk))
            pr.num(m_tot, le["total"], "Matriz = largo · %s · semana %d · horas" % (p, wk))
            pr.num(m_dyf, le["dyf"], "Matriz = largo · %s · semana %d · DyF" % (p, wk))
            # (a) la suma de semanas de cada trabajadora = su total
            if wk == 16:
                pr.num(sum(matriz[(p, w)][0] for w in range(1, 17)), exp_persona[p]["total"],
                       "Matriz · (a) suma de las 16 semanas de %s = su total" % p)
                pr.num(sum(matriz[(p, w)][1] for w in range(1, 17)), exp_persona[p]["dyf"],
                       "Matriz · (a) suma de DyF de las 16 semanas de %s = su DyF" % p)
                pr.num(sum(largo[(p, w)]["total"] for w in range(1, 17)), por_persona[p]["total"],
                       "Largo · (a) suma de las 16 semanas de %s = total del Resumen" % p)
                pr.num(sum(largo[(p, w)]["dyf"] for w in range(1, 17)), por_persona[p]["dyf"],
                       "Largo · (a) suma de DyF de las 16 semanas de %s = DyF del Resumen" % p)

    # Equipo por semana (matriz)
    for s in semanas:
        wk = s["numero"]
        eq = sumar([exp_semanal[(p, wk)] for p in PERSONAS])
        m_tot, m_dyf = matriz[("EQUIPO", wk)]
        pr.num(m_tot, eq["total"], "Matriz · equipo · semana %d · horas" % wk)
        pr.num(m_dyf, eq["dyf"], "Matriz · equipo · semana %d · DyF" % wk)
        pr.num(m_tot, sum(matriz[(p, wk)][0] for p in PERSONAS),
               "Matriz · equipo · semana %d = suma de las 5" % wk)
        pr.num(m_dyf, sum(matriz[(p, wk)][1] for p in PERSONAS),
               "Matriz · equipo · semana %d · DyF = suma de las 5" % wk)
        pr.num(m_tot, m_dyf + sum(largo[(p, wk)]["nodyf"] for p in PERSONAS),
               "Matriz · equipo · semana %d · (c) total = DyF + no-DyF" % wk)

    # Totales matriz y largo
    for p in PERSONAS:
        pr.num(total_matriz[p][0], exp_persona[p]["total"], "Total matriz · %s · horas" % p)
        pr.num(total_matriz[p][1], exp_persona[p]["dyf"], "Total matriz · %s · DyF" % p)
        pr.num(total_matriz[p][0], total_matriz[p][1] + exp_persona[p]["nodyf"],
               "Total matriz · %s · (c) total = DyF + no-DyF" % p)
    pr.num(total_matriz["EQUIPO"][0], exp_equipo["total"], "Total matriz · equipo · horas")
    pr.num(total_matriz["EQUIPO"][1], exp_equipo["dyf"], "Total matriz · equipo · DyF")
    pr.num(total_largo["total"], exp_equipo["total"], "Total largo · horas")
    pr.num(total_largo["dyf"], exp_equipo["dyf"], "Total largo · DyF")
    pr.num(total_largo["nodyf"], exp_equipo["nodyf"], "Total largo · no-DyF")
    pr.entero(total_largo["dias"], exp_equipo["dias"], "Total largo · días")
    pr.num(total_largo["domingo"], exp_equipo["domingo"], "Total largo · horas domingo")
    pr.num(total_largo["festivo"], exp_equipo["festivo"], "Total largo · horas festivo")
    pr.num(total_largo["dyf"], total_largo["domingo"] + total_largo["festivo"],
           "Total largo · (b) DyF = domingos + festivos")
    pr.num(total_largo["total"], total_largo["dyf"] + total_largo["nodyf"],
           "Total largo · (c) total = DyF + no-DyF")
    pr.num(total_largo["total"], sum(largo[(p, s["numero"])]["total"] for p in PERSONAS for s in semanas),
           "Total largo = suma de las 80 filas")
    pr.check(ws2.auto_filter.ref is not None, "El detalle semanal tiene autofiltro")

    # ------------------------------------------------------------------ 3
    pr.bloque("3 · Detalle por día (112 días · domingos y festivos marcados)")
    ws3 = wb["Detalle por día"]
    diario, totales_dia = leer_diario(ws3, festivos)
    pr.check(len(diario) == 112, "Detalle por día: %d filas (esperadas 112)" % len(diario))
    pr.check([d["fecha"] for d in diario] == fechas, "Detalle por día: fechas completas y en orden 15/06 → 04/10/2026")
    festivos_en_diario = [d["fecha"].isoformat() for d in diario if d["festivo"] == "Sí"]
    pr.check(festivos_en_diario == ["2026-07-25", "2026-08-15"],
             "Detalle por día: filas marcadas como festivo = %r" % (festivos_en_diario,))
    dias_dyf = [d["fecha"] for d in diario if d["dyf"] == "Sí"]
    pr.check(len(dias_dyf) == 18, "Detalle por día: %d días DyF (16 domingos + 2 festivos)" % len(dias_dyf))
    pr.check(all(es_domingo(f) or es_festivo(f, festivos) for f in dias_dyf),
             "Detalle por día: todos los días marcados DyF son domingo o festivo")
    pr.check(all(es_dyf(f, festivos) for f in dias_dyf),
             "Detalle por día: todos los domingos y festivos están marcados DyF")

    for d in diario:
        f = d["fecha"]
        et = "Detalle por día · %s" % f.isoformat()
        pr.texto(d["dia"], DIAS_SEMANA[f.weekday()], et + " · día de la semana")
        pr.texto(d["festivo"], "Sí" if es_festivo(f, festivos) else "No", et + " · festivo")
        pr.texto(d["nombre"], festivos.get(f.isoformat(), "—"), et + " · nombre festivo")
        pr.texto(d["dyf"], "Sí" if es_dyf(f, festivos) else "No", et + " · ¿DyF?")
        suma = 0.0
        for p in PERSONAS:
            pr.num(d["horas"][p], horas[p][f], et + " · horas de %s" % p)
            suma += horas[p][f]
        suma = round(suma, 2)
        pr.num(d["total"], suma, et + " · total del día = suma de las 5")
        pr.num(d["total"], sum(d["horas"][p] for p in PERSONAS), et + " · total leído = suma leída")

    # Contraste diario -> resumen (por trabajadora y mes)
    for p in PERSONAS:
        for m, nombre in MESES:
            fs = [f for f in fechas if f.month == m]
            tot = round(sum(d["horas"][p] for d in diario if d["fecha"].month == m), 2)
            dyf = round(sum(d["horas"][p] for d in diario if d["fecha"].month == m
                            and es_dyf(d["fecha"], festivos)), 2)
            dias = sum(1 for d in diario if d["fecha"].month == m and d["horas"][p] > 0)
            pr.num(tot, exp_mensual[(p, m)]["total"], "Diario → Resumen · %s · %s · horas" % (p, nombre))
            pr.num(dyf, exp_mensual[(p, m)]["dyf"], "Diario → Resumen · %s · %s · DyF" % (p, nombre))
            pr.entero(dias, exp_mensual[(p, m)]["dias"], "Diario → Resumen · %s · %s · días" % (p, nombre))

    # Totales del pie del diario
    claves_tot = list(totales_dia.keys())
    def fila_tot(prefijo):
        for k in claves_tot:
            if k.startswith(prefijo):
                return totales_dia[k]
        sys.exit("[FALLO] No encuentro la fila de totales «%s» en Detalle por día" % prefijo)
    tot_h = fila_tot("TOTAL HORAS")
    tot_dyf = fila_tot("DE ELLAS")
    tot_no = fila_tot("RESTO NO")
    for j, p in enumerate(PERSONAS):
        pr.num(tot_h[j], exp_persona[p]["total"], "Diario · TOTAL HORAS · %s" % p)
        pr.num(tot_dyf[j], exp_persona[p]["dyf"], "Diario · DE ELLAS DyF · %s" % p)
        pr.num(tot_no[j], exp_persona[p]["nodyf"], "Diario · RESTO NO DyF · %s" % p)
        pr.num(tot_h[j], tot_dyf[j] + tot_no[j], "Diario · (c) %s: total = DyF + no-DyF" % p)
    pr.num(tot_h[5], exp_equipo["total"], "Diario · TOTAL HORAS · equipo")
    pr.num(tot_dyf[5], exp_equipo["dyf"], "Diario · DE ELLAS DyF · equipo")
    pr.num(tot_no[5], exp_equipo["nodyf"], "Diario · RESTO NO DyF · equipo")
    pr.num(tot_dyf[5], sum(tot_dyf[j] for j in range(5)), "Diario · DyF equipo = suma de las 5")
    pr.check(ws3.auto_filter.ref is not None, "El detalle por día tiene autofiltro")
    pr.check(ws3.freeze_panes is not None, "El detalle por día tiene la cabecera fija")

    # ------------------------------------------------------------------ 4
    pr.bloque("4 · Jefa (YO), en hoja aparte y sin mezclarse")
    ws4 = wb["Jefa (YO)"]
    j_mensual, j_total_mensual, j_semanal, j_total_semanal, j_diario, j_totales = leer_jefa(ws4)
    pr.check(set(j_mensual.keys()) == set(NOMBRES_MES.values()),
             "Jefa (YO) · meses del resumen: %r" % (sorted(j_mensual),))
    pr.check(set(j_semanal.keys()) == set(range(1, 17)), "Jefa (YO) · 16 semanas en el detalle semanal")
    pr.check(len(j_diario) == exp_yo_tot["dias"],
             "Jefa (YO) · %d días trabajados listados (esperados %d)" % (len(j_diario), exp_yo_tot["dias"]))
    for m, nombre in MESES:
        le = j_mensual[nombre]
        ex = exp_yo_mensual[m]
        pr.num(le["total"], ex["total"], "Jefa (YO) · %s · horas" % nombre)
        pr.num(le["dyf"], ex["dyf"], "Jefa (YO) · %s · DyF" % nombre)
        pr.num(le["nodyf"], ex["nodyf"], "Jefa (YO) · %s · no-DyF" % nombre)
        pr.entero(le["dias"], ex["dias"], "Jefa (YO) · %s · días" % nombre)
        pr.num(le["total"], le["dyf"] + le["nodyf"], "Jefa (YO) · %s · (c) total = DyF + no-DyF" % nombre)
    pr.num(j_total_mensual["total"], exp_yo_tot["total"], "Jefa (YO) · total")
    pr.num(j_total_mensual["dyf"], exp_yo_tot["dyf"], "Jefa (YO) · DyF")
    pr.num(j_total_mensual["nodyf"], exp_yo_tot["nodyf"], "Jefa (YO) · no-DyF")
    pr.entero(j_total_mensual["dias"], exp_yo_tot["dias"], "Jefa (YO) · días")
    pr.num(j_total_mensual["total"], sum(j_mensual[n]["total"] for _, n in MESES),
           "Jefa (YO) · total = suma de los 5 meses")
    pr.num(j_total_mensual["dyf"], sum(j_mensual[n]["dyf"] for _, n in MESES),
           "Jefa (YO) · DyF = suma de los 5 meses")
    for s in semanas:
        wk = s["numero"]
        le = j_semanal[wk]
        ex = exp_yo_semanal[wk]
        pr.num(le["total"], ex["total"], "Jefa (YO) · semana %d · horas" % wk)
        pr.num(le["dyf"], ex["dyf"], "Jefa (YO) · semana %d · DyF" % wk)
        pr.num(le["nodyf"], ex["nodyf"], "Jefa (YO) · semana %d · no-DyF" % wk)
        pr.entero(le["dias"], ex["dias"], "Jefa (YO) · semana %d · días" % wk)
        pr.num(le["domingo"], ex["domingo"], "Jefa (YO) · semana %d · horas domingo" % wk)
        pr.num(le["festivo"], ex["festivo"], "Jefa (YO) · semana %d · horas festivo" % wk)
        pr.num(le["dyf"], ex["domingo"] + ex["festivo"],
               "Jefa (YO) · semana %d · (b) DyF = domingos + festivos" % wk)
        pr.num(le["total"], le["dyf"] + le["nodyf"],
               "Jefa (YO) · semana %d · (c) total = DyF + no-DyF" % wk)
        pr.texto(le["fechas"], s["texto"], "Jefa (YO) · semana %d · fechas" % wk)
    pr.num(sum(j_semanal[w]["total"] for w in range(1, 17)), j_total_mensual["total"],
           "Jefa (YO) · (a) suma de las 16 semanas = su total")
    pr.num(sum(j_semanal[w]["dyf"] for w in range(1, 17)), j_total_mensual["dyf"],
           "Jefa (YO) · (a) suma de DyF de las 16 semanas = su DyF")
    pr.num(j_total_semanal["total"], exp_yo_tot["total"], "Jefa (YO) · total semanal")
    pr.num(j_total_semanal["dyf"], exp_yo_tot["dyf"], "Jefa (YO) · DyF semanal")
    pr.num(j_total_semanal["nodyf"], exp_yo_tot["nodyf"], "Jefa (YO) · no-DyF semanal")
    pr.entero(j_total_semanal["dias"], exp_yo_tot["dias"], "Jefa (YO) · días semanal")
    pr.num(j_total_semanal["domingo"], exp_yo_tot["domingo"], "Jefa (YO) · horas domingo (total)")
    pr.num(j_total_semanal["festivo"], exp_yo_tot["festivo"], "Jefa (YO) · horas festivo (total)")
    pr.num(j_total_semanal["dyf"], j_total_semanal["domingo"] + j_total_semanal["festivo"],
           "Jefa (YO) · (b) DyF total = domingos + festivos")

    dias_yo_esperados = [f for f in fechas if horas[JEFA][f] > 0]
    pr.check([d["fecha"] for d in j_diario] == dias_yo_esperados,
             "Jefa (YO) · detalle diario = días con horas (en orden)")
    for d in j_diario:
        f = d["fecha"]
        et = "Jefa (YO) · %s" % f.isoformat()
        pr.num(d["horas"], horas[JEFA][f], et + " · horas")
        pr.check(horas[JEFA][f] > 0, et + " · solo días con horas")
        pr.texto(d["dia"], DIAS_SEMANA[f.weekday()], et + " · día")
        pr.texto(d["festivo"], "Sí" if es_festivo(f, festivos) else "No", et + " · festivo")
        pr.texto(d["dyf"], "Sí" if es_dyf(f, festivos) else "No", et + " · ¿DyF?")
        pr.texto(d["mes"], NOMBRES_MES.get(f.month, ""), et + " · mes")
    claves_j = list(j_totales.keys())
    def tot_j(prefijo):
        for k in claves_j:
            if k.startswith(prefijo):
                return j_totales[k]
        sys.exit("[FALLO] No encuentro la fila de totales «%s» en Jefa (YO)" % prefijo)
    pr.num(tot_j("TOTAL YO"), exp_yo_tot["total"], "Jefa (YO) · total de días trabajados")
    pr.num(tot_j("DE ELLAS"), exp_yo_tot["dyf"], "Jefa (YO) · DyF de días trabajados")
    pr.num(tot_j("RESTO NO"), exp_yo_tot["nodyf"], "Jefa (YO) · no-DyF de días trabajados")
    pr.num(tot_j("TOTAL YO"), tot_j("DE ELLAS") + tot_j("RESTO NO"),
           "Jefa (YO) · (c) total = DyF + no-DyF (días)")
    pr.num(sum(d["horas"] for d in j_diario), exp_yo_tot["total"], "Jefa (YO) · suma de días = total")
    pr.num(sum(d["horas"] for d in j_diario if es_dyf(d["fecha"], festivos)), exp_yo_tot["dyf"],
           "Jefa (YO) · (b) DyF = suma de horas de domingos/festivos")
    for m, nombre in MESES:
        tot_m = round(sum(d["horas"] for d in j_diario if d["fecha"].month == m), 2)
        dyf_m = round(sum(d["horas"] for d in j_diario if d["fecha"].month == m
                          and es_dyf(d["fecha"], festivos)), 2)
        pr.num(tot_m, j_mensual[nombre]["total"], "Jefa (YO) · diario → %s · horas" % nombre)
        pr.num(dyf_m, j_mensual[nombre]["dyf"], "Jefa (YO) · diario → %s · DyF" % nombre)
    pr.check(ws4.auto_filter.ref is not None, "Jefa (YO) · detalle semanal con autofiltro")

    # ------------------------------------------------------------------ 5
    pr.bloque("5 · Resumen del mes (nóminas · desplegable de mes)")
    ws_mes = wb[HOJA_MES]
    ws_mes_f = wb_f[HOJA_MES]
    pr.check(not any("B5" in str(r) for r in ws_mes.merged_cells.ranges),
             "B5 no está combinada (celda de desplegable estándar, más compatible)")
    nom = leer_resumen_mes(ws_mes)
    mes_sel = nom["mes"]
    if not isinstance(mes_sel, str) or mes_sel.strip() not in NOMBRE_A_MES:
        sys.exit("[FALLO] El desplegable de mes (B5) no tiene un mes válido: %r" % (mes_sel,))
    mes_sel = mes_sel.strip()
    m_sel = NOMBRE_A_MES[mes_sel]
    print("  Mes elegido en el desplegable (B5): %s" % mes_sel)

    # Desplegable (validación de datos en B5)
    dvs = ws_mes.data_validations.dataValidation
    dv_b5 = [dv for dv in dvs if "B5" in str(dv.sqref)]
    pr.check(len(dv_b5) == 1, "Desplegable: validación de datos en B5 (encontradas %d)" % len(dv_b5))
    if dv_b5:
        dv = dv_b5[0]
        pr.texto(dv.type, "list", "Desplegable: tipo lista")
        lista_xl = [x.strip() for x in str(dv.formula1 or "").strip('"').split(",")]
        lista_esp = [n for _, n in MESES]
        pr.check(lista_xl == lista_esp,
                 "Desplegable: lista de meses %r (esperada %r)" % (lista_xl, lista_esp))
    pr.check(ws_mes_f["B5"].value == mes_sel, "B5 contiene el mes elegido (dato de entrada, no fórmula)")

    # Título dinámico y datos del mes elegido
    pr.texto(nom["titulo"], "RESUMEN DEL MES · %s · OP 1–3 y COORD 1–2" % mes_sel,
             "Título del bloque con el mes elegido")
    pr.texto(nom["periodo"], PERIODOS[m_sel], "Periodo en los datos del mes elegido")
    pr.texto(nom["festivos"], festivos_mes_txt(m_sel, fechas, festivos),
             "Festivos del mes elegido")

    # Tabla del equipo (5 trabajadoras, sin YO)
    pr.check(set(nom["filas"].keys()) == set(PERSONAS),
             "Tabla del equipo: %r (5 trabajadoras, sin YO)" % (sorted(nom["filas"]),))
    for p in PERSONAS:
        le = nom["filas"].get(p, {})
        ex = exp_nominas[(p, m_sel)]
        et = "%s · %s" % (p, mes_sel)
        pr.num(le.get("total"), ex["total"], et + " · horas totales")
        pr.num(le.get("festivas"), ex["dyf"], et + " · horas festivas (DyF)")
        pr.num(le.get("domingo"), ex["domingo"], et + " · domingo")
        pr.num(le.get("festivo"), ex["festivo"], et + " · festivo")
        pr.num(le.get("laborables"), ex["nodyf"], et + " · horas laborables")
        pr.entero(le.get("dias"), ex["dias"], et + " · días trabajados")
        pr.texto(le.get("vac_periodo"), ex["vac_periodo"], et + " · periodo de vacaciones")
        pr.entero(le.get("vac_dias"), ex["vac_dias"], et + " · días de vacaciones")
        pr.texto(le.get("baja_periodo"), ex["baja_periodo"], et + " · periodo de baja")
        pr.entero(le.get("baja_dias"), ex["baja_dias"], et + " · días de baja")
        pr.num(le.get("total"), le.get("festivas") + le.get("laborables"),
               et + " · total = festivas + laborables")
        pr.num(le.get("festivas"), le.get("domingo") + le.get("festivo"),
               et + " · festivas = domingos + festivos")
        # Cotejo con el «Resumen mensual»
        pr.num(le.get("total"), filas[(p, mes_sel)]["total"], et + " = total del «Resumen mensual»")
        pr.num(le.get("festivas"), filas[(p, mes_sel)]["dyf"],
               et + " · festivas = DyF del «Resumen mensual»")
        pr.num(le.get("laborables"), filas[(p, mes_sel)]["nodyf"],
               et + " · laborables = no-DyF del «Resumen mensual»")
        pr.entero(le.get("dias"), filas[(p, mes_sel)]["dias"],
                  et + " · días = los del «Resumen mensual»")

    # Total del equipo
    eq_ex = exp_mes[m_sel]
    tot = nom["total"]
    et = "TOTAL EQUIPO · %s" % mes_sel
    pr.num(tot["total"], eq_ex["total"], et + " · horas")
    pr.num(tot["festivas"], eq_ex["dyf"], et + " · festivas")
    pr.num(tot["domingo"], eq_ex["domingo"], et + " · domingo")
    pr.num(tot["festivo"], eq_ex["festivo"], et + " · festivo")
    pr.num(tot["laborables"], eq_ex["nodyf"], et + " · laborables")
    pr.entero(tot["dias"], eq_ex["dias"], et + " · días")
    pr.entero(tot["vac_dias"], sum(exp_nominas[(p, m_sel)]["vac_dias"] for p in PERSONAS),
              et + " · días de vacaciones")
    pr.entero(tot["baja_dias"], sum(exp_nominas[(p, m_sel)]["baja_dias"] for p in PERSONAS),
              et + " · días de baja")
    pr.texto(tot["vac_periodo"], "—", et + " · periodo de vacaciones (—)")
    pr.texto(tot["baja_periodo"], "—", et + " · periodo de baja (—)")
    for campo in ("total", "festivas", "domingo", "festivo", "laborables"):
        pr.num(tot[campo], sum(nom["filas"][p][campo] for p in PERSONAS),
               et + " · %s = suma de las 5" % campo)
    pr.entero(tot["dias"], sum(nom["filas"][p]["dias"] for p in PERSONAS),
              et + " · días = suma de las 5")
    pr.num(tot["total"], tot["festivas"] + tot["laborables"],
           et + " · total = festivas + laborables")
    pr.num(tot["festivas"], tot["domingo"] + tot["festivo"],
           et + " · festivas = domingos + festivos")

    # Bloque de la Jefa (YO), aparte y sin sumar al equipo
    pr.check(nom["yo"]["nombre"] == "YO (Jefa)", "Bloque de la Jefa: nombre %r" % (nom["yo"]["nombre"],))
    pr.check("YO" not in nom["filas"], "La Jefa no está mezclada en la tabla del equipo")
    yo_ex = exp_nominas[(JEFA, m_sel)]
    yo = nom["yo"]
    et = "YO (Jefa) · %s" % mes_sel
    pr.num(yo["total"], yo_ex["total"], et + " · horas totales")
    pr.num(yo["festivas"], yo_ex["dyf"], et + " · horas festivas")
    pr.num(yo["domingo"], yo_ex["domingo"], et + " · domingo")
    pr.num(yo["festivo"], yo_ex["festivo"], et + " · festivo")
    pr.num(yo["laborables"], yo_ex["nodyf"], et + " · laborables")
    pr.entero(yo["dias"], yo_ex["dias"], et + " · días trabajados")
    pr.texto(yo["vac_periodo"], yo_ex["vac_periodo"], et + " · periodo de vacaciones")
    pr.entero(yo["vac_dias"], yo_ex["vac_dias"], et + " · días de vacaciones")
    pr.texto(yo["baja_periodo"], yo_ex["baja_periodo"], et + " · periodo de baja")
    pr.entero(yo["baja_dias"], yo_ex["baja_dias"], et + " · días de baja")
    pr.num(yo["total"], yo["festivas"] + yo["laborables"], et + " · total = festivas + laborables")
    pr.num(yo["festivas"], yo["domingo"] + yo["festivo"], et + " · festivas = domingos + festivos")
    pr.check(mes_sel in j_mensual, "La hoja «Jefa (YO)» tiene el mes %r" % mes_sel)
    if mes_sel in j_mensual:
        pr.num(yo["total"], j_mensual[mes_sel]["total"], et + " = total del «Jefa (YO)»")
        pr.num(yo["festivas"], j_mensual[mes_sel]["dyf"], et + " · festivas = DyF del «Jefa (YO)»")
    pr.num(tot["total"], sum(nom["filas"][p]["total"] for p in PERSONAS),
           "El TOTAL EQUIPO no incluye a la Jefa (solo las 5)")

    # Fila de comprobación visible
    pr.check(isinstance(nom["comprobacion"], str) and nom["comprobacion"].startswith("Cuadre OK"),
             "Fila «Comprobación»: %r" % (nom["comprobacion"],))
    pr.check("Total = Festivas + Laborables" in (nom["comprobacion"] or "")
             and "Festivas = Domingos + Festivos" in (nom["comprobacion"] or ""),
             "La comprobación menciona las dos igualdades")

    # Fórmulas (no valores fijos): el desplegable (B5) y «Base nóminas» alimentan la tabla
    r_tot = nom["h1"] + 7
    r_yo = nom["h2"] + 2
    f_b11 = ws_mes_f.cell(nom["h1"] + 2, 2).value
    pr.check(isinstance(f_b11, str) and f_b11.startswith("=") and "INDEX(" in f_b11
             and "Base nóminas" in f_b11 and "$B$5" in f_b11,
             "Fórmula de una celda de trabajadora: INDEX/MATCH contra «Base nóminas» y $B$5")
    for col in range(2, 12):
        fs = ws_mes_f.cell(nom["h1"] + 2, col).value
        pr.check(isinstance(fs, str) and fs.startswith("=") and "INDEX(" in fs
                 and "Base nóminas" in fs and "$B$5" in fs,
                 "Fórmula de la columna %d de una trabajadora: INDEX/MATCH con $B$5" % col)
    f_tot = ws_mes_f.cell(r_tot, 2).value
    pr.check(isinstance(f_tot, str) and f_tot.upper().startswith("=SUM("),
             "Fila TOTAL EQUIPO: fórmula =SUM(...) (no un valor fijo)")
    f_yo = ws_mes_f.cell(r_yo, 2).value
    pr.check(isinstance(f_yo, str) and "INDEX(" in f_yo and "\"YO\"" in f_yo and "$B$5" in f_yo,
             "Fila de la Jefa: fórmula INDEX/MATCH con la clave \"YO\" y $B$5")
    f_tit = ws_mes_f.cell(nom["h1"] - 1, 1).value
    pr.check(isinstance(f_tit, str) and "RESUMEN DEL MES" in f_tit and "$B$5" in f_tit,
             "Cabecera del bloque: fórmula que usa el mes de $B$5")
    f_per = ws_mes_f.cell(6, 3).value
    pr.check(isinstance(f_per, str) and "INDEX(" in f_per and "Base nóminas" in f_per,
             "Periodo en los datos: fórmula INDEX/MATCH contra la tabla de meses")
    f_fest = ws_mes_f.cell(6, 9).value
    pr.check(isinstance(f_fest, str) and "INDEX(" in f_fest and "Base nóminas" in f_fest,
             "Festivos del mes: fórmula INDEX/MATCH contra la tabla de meses")
    f_comp = None
    fc = buscar_fila(ws_mes_f, {1: "Comprobación:"})
    if fc:
        f_comp = ws_mes_f.cell(fc, 3).value
    pr.check(isinstance(f_comp, str) and "IF(" in f_comp and "ABS(" in f_comp,
             "Comprobación: fórmula IF/ABS que calcula el cuadre")

    # ------------------------------------------------------------------ 6
    pr.bloque("6 · Base nóminas (datos por trabajadora y mes que alimentan el desplegable)")
    ws_base = wb[HOJA_BASE]
    meses_xl, base_xl = leer_base(ws_base)
    pr.check(set(meses_xl.keys()) == set(NOMBRES_MES.values()),
             "Base · tabla de meses: %r" % (sorted(meses_xl),))
    for m, nombre in MESES:
        info = meses_xl.get(nombre, {})
        pr.texto(info.get("periodo"), PERIODOS[m], "Base · %s · periodo en los datos" % nombre)
        pr.entero(info.get("dias"), len([f for f in fechas if f.month == m]),
                  "Base · %s · días del mes" % nombre)
        pr.texto(info.get("festivos"), festivos_mes_txt(m, fechas, festivos),
                 "Base · %s · festivos" % nombre)
    pr.check(len(base_xl) == 30, "Base · %d filas (esperadas 30 = 6 personas × 5 meses)" % len(base_xl))
    claves_base = {"%s|%s" % (p, nombre) for p in TODAS for _, nombre in MESES}
    pr.check(set(base_xl.keys()) == claves_base, "Base · claves trabajadora|mes exactas")
    for p in TODAS:
        for m, nombre in MESES:
            clave = "%s|%s" % (p, nombre)
            le = base_xl.get(clave, {})
            ex = exp_nominas[(p, m)]
            et = "Base · %s" % clave
            pr.texto(le.get("trabajadora"), p, et + " · trabajadora")
            pr.texto(le.get("mes"), nombre, et + " · mes")
            pr.num(le.get("total"), ex["total"], et + " · horas totales")
            pr.num(le.get("festivas"), ex["dyf"], et + " · festivas")
            pr.num(le.get("domingo"), ex["domingo"], et + " · domingos")
            pr.num(le.get("festivo"), ex["festivo"], et + " · festivos")
            pr.num(le.get("laborables"), ex["nodyf"], et + " · laborables")
            pr.entero(le.get("dias"), ex["dias"], et + " · días trabajados")
            pr.entero(le.get("vac_dias"), ex["vac_dias"], et + " · días de vacaciones")
            pr.texto(le.get("vac_periodo"), ex["vac_periodo"], et + " · periodo de vacaciones")
            pr.entero(le.get("baja_dias"), ex["baja_dias"], et + " · días de baja")
            pr.texto(le.get("baja_periodo"), ex["baja_periodo"], et + " · periodo de baja")
            pr.num(le.get("total"), le.get("festivas") + le.get("laborables"),
                   et + " · total = festivas + laborables")
            pr.num(le.get("festivas"), le.get("domingo") + le.get("festivo"),
                   et + " · festivas = domingos + festivos")
            if p == JEFA:
                pr.num(le.get("total"), j_mensual[nombre]["total"],
                       et + " = total del «Jefa (YO)»")
                pr.num(le.get("festivas"), j_mensual[nombre]["dyf"],
                       et + " · festivas = DyF del «Jefa (YO)»")
            else:
                pr.num(le.get("total"), filas[(p, nombre)]["total"],
                       et + " = total del «Resumen mensual»")
                pr.num(le.get("festivas"), filas[(p, nombre)]["dyf"],
                       et + " · festivas = DyF del «Resumen mensual»")
                pr.num(le.get("laborables"), filas[(p, nombre)]["nodyf"],
                       et + " · laborables = no-DyF del «Resumen mensual»")
                pr.entero(le.get("dias"), filas[(p, nombre)]["dias"],
                          et + " · días = los del «Resumen mensual»")
    # Vacaciones y bajas: totales del periodo y casos concretos
    vac_json = {p: sum(exp_nominas[(p, m)]["vac_dias"] for m, _ in MESES) for p in TODAS}
    vac_xl = {p: sum(base_xl["%s|%s" % (p, n)]["vac_dias"] for _, n in MESES) for p in TODAS}
    pr.check(vac_json == vac_xl, "Base · vacaciones por trabajadora = JSON: %r" % (vac_json,))
    pr.entero(sum(vac_xl.values()),
              sum(1 for p in TODAS for f in fechas if estados[p][f]["estado"] == "vac"),
              "Base · total de días de vacaciones = días VAC del JSON")
    pr.entero(sum(base_xl["%s|%s" % (p, n)]["baja_dias"] for p in TODAS for _, n in MESES),
              sum(1 for p in TODAS for f in fechas if es_baja_info(estados[p][f])),
              "Base · total de días de baja = días de baja del JSON (0: no hay bajas)")
    pr.texto(base_xl["OP 3|Junio 2026"]["vac_periodo"], "22/06–30/06",
             "Base · OP 3 · vacaciones de junio (tramo partido)")
    pr.texto(base_xl["OP 3|Julio 2026"]["vac_periodo"], "01/07–05/07",
             "Base · OP 3 · vacaciones de julio (tramo partido)")
    pr.texto(base_xl["OP 1|Agosto 2026"]["vac_periodo"], "17/08–31/08",
             "Base · OP 1 · vacaciones de agosto")
    pr.texto(base_xl["COORD 1|Agosto 2026"]["vac_periodo"], "—",
             "Base · COORD 1 · sin vacaciones")
    pr.texto(base_xl["YO|Agosto 2026"]["vac_periodo"], "—",
             "Base · YO · sin vacaciones")
    pr.texto(base_xl["OP 3|Septiembre 2026"]["baja_periodo"], "—",
             "Base · OP 3 · sin baja")
    pr.texto(ws_base["J6"].value, "Días vacaciones", "Base · cabecera de días de vacaciones")
    pr.texto(ws_base["K6"].value, "Periodo de vacaciones", "Base · cabecera de periodo de vacaciones")
    pr.texto(ws_base["L6"].value, "Días de baja", "Base · cabecera de días de baja")
    pr.texto(ws_base["M6"].value, "Periodo de baja", "Base · cabecera de periodo de baja")

    # ------------------------------------------------------------------ 7
    pr.bloque("7 · Notas (criterio, nóminas, festivos, fuente y regeneración)")
    ws5 = wb["Notas"]
    textos = [str(c.value) for fila in ws5.iter_rows() for c in fila
              if isinstance(c.value, str)]
    todo = "\n".join(textos)
    fragmentos = [
        ("DyF = horas trabajadas en domingos y en festivos", "definición de DyF"),
        ("25/07", "festivo 25/07 en las notas"),
        ("Santiago", "nombre Santiago en las notas"),
        ("15/08", "festivo 15/08 en las notas"),
        ("Asunción", "nombre Asunción en las notas"),
        ("datos-semanas.json", "fuente datos-semanas.json"),
        ("generar-resumen-mensual.py", "script generador"),
        ("prueba-resumen-mensual.py", "script de prueba"),
        ("Sin commit", "nota de que no hay commit/push"),
        ("solo horas, sin importes", "nota de solo horas"),
        ("Resumen del mes", "hoja «Resumen del mes»"),
        ("Base nóminas", "hoja «Base nóminas»"),
        ("desplegable", "desplegable de mes"),
        ("recalculate", "paso de recalculate con LibreOffice"),
        ("Cuadre OK", "fila de comprobación «Cuadre OK»"),
        ("pdf-nominas", "carpeta de PDF de nóminas"),
        ("generar-pdfs-nominas.py", "script que genera los PDF"),
        ("Habilitar edición", "aviso de abrir en modo edición si no sale el desplegable"),
    ]
    for frag, desc in fragmentos:
        pr.check(frag in todo, "Notas: contiene %s («%s»)" % (desc, frag))
    pr.check("Diferencia con el «FD» de la demo" in todo and "sábados normales" in todo,
             "Notas: aclara la diferencia entre DyF y el FD de la demo (los sábados normales no son DyF)")
    pr.check("semanas que cruzan de mes" in todo.lower() or "cruzan de mes" in todo,
             "Notas: aclara que las semanas que cruzan de mes se reparten por día natural")
    pr.check("vacaciones" in todo.lower(), "Notas: habla de las vacaciones y sus periodos")
    pr.check("no hay ninguna baja" in todo.lower(),
             "Notas: dice que en el periodo no hay ninguna baja")
    pr.check("estado «baja»" in todo,
             "Notas: explica cómo registrar una baja (estado «baja» / nota) y regenerar")
    pr.check("Agosto 2026" in todo, "Notas: indica el mes por defecto del desplegable (Agosto 2026)")
    pr.check("B5" in todo, "Notas: indica que el desplegable está en la celda B5")
    pr.check("asesoría" in todo.lower(), "Notas: indica que la página es la que se envía a la asesoría")
    pr.check("un pdf por mes" in todo.lower(),
             "Notas: explica que hay un PDF por mes para la asesoría")
    pr.check("--todos-los-meses" in todo, "Notas: menciona la opción --todos-los-meses de la prueba")

    # ------------------------------------------------------------------ 8
    pr.bloque("8 · Cuadre global (a) (b) (c)")
    # (a) semanas = total, también contra el Resumen
    for p in PERSONAS:
        pr.num(sum(matriz[(p, w)][0] for w in range(1, 17)), por_persona[p]["total"],
               "(a) %s: suma de semanas (matriz) = total del Resumen" % p)
        pr.num(sum(j_semanal[w]["total"] for w in range(1, 17)), j_total_mensual["total"],
               "(a) Jefa (YO): suma de semanas = total")
    # (b) DyF = domingos + festivos, en totales
    dyf_diario_equipo = round(sum(d["horas"][p] for d in diario for p in PERSONAS
                                  if es_dyf(d["fecha"], festivos)), 2)
    pr.num(total_1["dyf"], dyf_diario_equipo,
           "(b) DyF equipo del Resumen = horas de domingos + festivos del día a día")
    pr.num(total_1["dyf"], exp_equipo["domingo"] + exp_equipo["festivo"],
           "(b) DyF equipo = horas domingo + horas festivo (desde el JSON)")
    pr.num(j_total_mensual["dyf"], exp_yo_tot["domingo"] + exp_yo_tot["festivo"],
           "(b) DyF Jefa (YO) = horas domingo + horas festivo")
    # (c) total = DyF + no-DyF en todos los niveles
    pr.num(total_1["total"], total_1["dyf"] + total_1["nodyf"], "(c) equipo: total = DyF + no-DyF")
    pr.num(total_2["total"], total_2["dyf"] + total_2["nodyf"], "(c) totales por trabajadora")
    pr.num(total_3["total"], total_3["dyf"] + total_3["nodyf"], "(c) totales por mes")
    pr.num(total_matriz["EQUIPO"][0], total_matriz["EQUIPO"][1] + exp_equipo["nodyf"],
           "(c) equipo (matriz semanal): total = DyF + no-DyF")
    pr.num(j_total_mensual["total"], j_total_mensual["dyf"] + j_total_mensual["nodyf"],
           "(c) Jefa (YO): total = DyF + no-DyF")

    # ------------------------------------------------------------------ 9
    pr.bloque("9 · PDFs de nóminas para la asesoría (docs/turnos/pdf-nominas/)")
    probar_pdfs(pr, exp_mes, exp_nominas)

    # ------------------------------------------------------------------ 10 (opcional)
    if "--todos-los-meses" in sys.argv:
        pr.bloque("10 · Desplegable: cambio de mes (con LibreOffice, copias temporales)")
        probar_cambio_de_mes(pr, exp_nominas)

    pr.bloque("Resumen de totales leídos del libro")
    # Tabla 1: por trabajadora
    print("\n  HORAS POR TRABAJADORA (16 semanas · 15/06 → 04/10/2026)")
    print("  %-14s %10s %10s %12s %6s" % ("Trabajadora", "Total", "DyF", "No-DyF", "Días"))
    print("  " + "-" * 58)
    for p in PERSONAS:
        le = por_persona[p]
        print("  %-14s %10.2f %10.2f %12.2f %6d"
              % (p, le["total"], le["dyf"], le["nodyf"], int(le["dias"])))
    print("  " + "-" * 58)
    print("  %-14s %10.2f %10.2f %12.2f %6d"
          % ("TOTAL EQUIPO", total_2["total"], total_2["dyf"], total_2["nodyf"], int(total_2["dias"])))
    print("  %-14s %10.2f %10.2f %12.2f %6d"
          % ("Jefa (YO)", j_total_mensual["total"], j_total_mensual["dyf"],
             j_total_mensual["nodyf"], int(j_total_mensual["dias"])))
    print("  %-14s %10.2f %10.2f %12.2f %6d"
          % ("TOTAL + YO", total_2["total"] + j_total_mensual["total"],
             total_2["dyf"] + j_total_mensual["dyf"],
             total_2["nodyf"] + j_total_mensual["nodyf"],
             int(total_2["dias"] + j_total_mensual["dias"])))

    # Tabla 2: trabajadora × mes (total (DyF))
    print("\n  HORAS POR TRABAJADORA Y MES · formato: total (DyF)")
    print("  %-14s" % "Trabajadora" + "".join("%-17s" % n for _, n in MESES))
    print("  " + "-" * (14 + 17 * len(MESES)))
    for p in PERSONAS:
        linea = "  %-14s" % p
        for _, nombre in MESES:
            le = filas[(p, nombre)]
            linea += "%-17s" % ("%.2f (%.2f)" % (le["total"], le["dyf"]))
        print(linea)
    print("  " + "-" * (14 + 17 * len(MESES)))
    for etiqueta in ("TOTAL EQUIPO",):
        linea = "  %-14s" % etiqueta
        for _, nombre in MESES:
            le = por_mes[nombre]
            linea += "%-17s" % ("%.2f (%.2f)" % (le["total"], le["dyf"]))
        print(linea)

    print("\n  TOTALES POR MES · equipo (OP 1–3 + COORD 1–2)")
    print("  %-16s %10s %10s %12s %8s" % ("Mes", "Total", "DyF", "No-DyF", "Días-per."))
    print("  " + "-" * 62)
    for _, nombre in MESES:
        le = por_mes[nombre]
        print("  %-16s %10.2f %10.2f %12.2f %8d"
              % (nombre, le["total"], le["dyf"], le["nodyf"], int(le["dias"])))
    print("  " + "-" * 62)
    print("  %-16s %10.2f %10.2f %12.2f %8d"
          % ("TOTAL", total_3["total"], total_3["dyf"], total_3["nodyf"], int(total_3["dias"])))

    # Tabla del mes elegido en el desplegable de «Resumen del mes»
    print("\n  RESUMEN DEL MES (nóminas) · mes elegido en B5: %s" % mes_sel)
    print("  %-16s %9s %9s %9s %9s %10s %5s  %-22s %5s  %-14s %5s"
          % ("Trabajadora", "Total", "Festivas", "Domingos", "Festivos", "Laborables", "Días",
             "Vacaciones (periodo)", "Días", "Baja (periodo)", "Días"))
    print("  " + "-" * 124)

    def linea_nom(etiqueta, d):
        print("  %-16s %9.2f %9.2f %9.2f %9.2f %10.2f %5d  %-22s %5d  %-14s %5d"
              % (etiqueta, d["total"], d["festivas"], d["domingo"], d["festivo"],
                 d["laborables"], int(d["dias"]), d["vac_periodo"], int(d["vac_dias"]),
                 d["baja_periodo"], int(d["baja_dias"])))

    for p in PERSONAS:
        linea_nom(p, nom["filas"][p])
    linea_nom("TOTAL EQUIPO (5)", nom["total"])
    linea_nom("YO (Jefa)", nom["yo"])
    print("  " + "-" * 124)
    print("  Comprobación: %s" % nom["comprobacion"])

    print("\n" + "=" * 80)
    if pr.fallos:
        print("HAY %d FALLOS de %d comprobaciones:" % (len(pr.fallos), pr.ok + len(pr.fallos)))
        for f in pr.fallos:
            print("  - %s" % f)
        print("RESULTADO: HAY FALLOS")
        sys.exit(1)
    print("Comprobaciones superadas: %d" % pr.ok)
    print("[OK] (a) suma de las 16 semanas de cada trabajadora = su total")
    print("[OK] (b) DyF = horas de domingos + horas de festivos (25/07 Santiago y 15/08 Asunción)")
    print("[OK] (c) total = DyF + no-DyF en todas las filas y totales")
    print("[OK] desplegable de mes + festivas/laborables + vacaciones/bajas: «Resumen del mes» y «Base nóminas»")
    print("[OK] PDFs de nóminas: 5 por mes (1 página) + todos los meses (5 páginas) en docs/turnos/pdf-nominas/")
    print("RESULTADO: TODO BIEN")


if __name__ == "__main__":
    main()
