#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Prueba del resumen anual de horas y de los PDF mensuales.

Lee el JSON del cuadrante (preferentemente datos-publicados-2026.json), el libro
resumen-mensual-horas.xlsx y los PDF de pdf-nominas/. No modifica nada.
"""
from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

from openpyxl import load_workbook

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
GEN = AQUI / "generar-resumen-mensual.py"
XLSX = AQUI / "resumen-mensual-horas.xlsx"
PDFS = AQUI / "pdf-nominas"

spec = importlib.util.spec_from_file_location("generar_resumen_mensual", GEN)
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)

fallos = []
checks = 0


def ok(cond, nombre, extra=None):
    global checks
    checks += 1
    if cond:
        print("  ok   " + nombre)
    else:
        fallos.append(nombre)
        print("  FALLA " + nombre + ("" if extra is None else "  -> " + repr(extra)))


def main():
    print("PRUEBA · Resumen anual 2026 ·", gen.JSON_DATOS.name)
    datos, fechas, horas, semanas, estados = gen.cargar_datos()
    festivos = gen.leer_festivos_app()
    calc = gen.calcular(horas, fechas, semanas, festivos)
    nominas = gen.calcular_nominas(horas, estados, fechas, festivos)

    ok(len(fechas) == 365 and fechas[0].isoformat() == "2026-01-01" and fechas[-1].isoformat() == "2026-12-31",
       "365 días, de 01/01 a 31/12/2026", (len(fechas), fechas[0], fechas[-1]))
    ok(len(semanas) == 53, "53 semanas", len(semanas))
    ok(len(gen.MESES) == 12, "12 meses", len(gen.MESES))

    for p in gen.PERSONAS:
        suma_meses = round(sum(calc["mensual"][(p, m)]["total"] for m, _, _ in gen.MESES), 2)
        ok(abs(suma_meses - calc["tot_persona"][p]["total"]) < 0.011,
           "%s: suma de meses = total anual" % p, (suma_meses, calc["tot_persona"][p]["total"]))
        for m, nombre, _ in gen.MESES:
            st = calc["mensual"][(p, m)]
            ok(abs(st["total"] - (st["dyf"] + st["nodyf"])) < 0.011,
               "%s %s: Total = DyF + no-DyF" % (p, nombre), st)
            ok(abs(st["dyf"] - (st["domingo"] + st["festivo"])) < 0.011,
               "%s %s: DyF = Domingos + Festivos (sin doble conteo)" % (p, nombre), st)
        for m, nombre, _ in gen.MESES:
            st = nominas[(p, m)]
            ok(abs(st["total"] - (st["dyf"] + st["nodyf"])) < 0.011,
               "%s %s: nóminas cuadran" % (p, nombre), st)

    if not XLSX.exists():
        ok(False, "existe resumen-mensual-horas.xlsx")
    else:
        wb = load_workbook(XLSX, data_only=False)
        ws = wb["Resumen del mes"]
        meses = [nombre for _, nombre, _ in gen.MESES]
        ok(ws["B5"].value in meses, "Resumen del mes: B5 es un mes de 2026", ws["B5"].value)
        dvs = list(ws.data_validations.dataValidation)
        ok(any(nombre in " ".join(str(x) for x in (dv.formula1 or "").split(",")) for dv in dvs for nombre in meses),
           "Resumen del mes: desplegable con los 12 meses")
        ok("Base nóminas" in str(ws["B11"].value) and "$66" in str(ws["B11"].value),
           "Resumen del mes: fórmulas contra Base nóminas hasta la fila 66", ws["B11"].value)
        base = wb["Base nóminas"]
        ok(base["A66"].value is not None and base["A67"].value is None,
           "Base nóminas: 60 filas (5 × 12)", base["A66"].value)
        ok(base["O18"].value == "Diciembre 2026", "Base nóminas: 12 meses", base["O18"].value)
        ok(base["O19"].value is None, "Base nóminas: sin fila 13 de meses", base["O19"].value)
        rm = wb["Resumen mensual"]
        ok(rm["A67"].value is not None and "53 semanas" in str(rm["A67"].value),
           "Resumen mensual: total con 53 semanas", rm["A67"].value)
        diario = wb["Detalle por día"]
        ok(diario.max_row >= 377, "Detalle por día: 365 días", diario.max_row)
        semanal = wb["Detalle semanal"]
        ok(semanal.max_row >= 332, "Detalle semanal: 53 semanas", semanal.max_row)

    # PDFs
    meses_ok = True
    for m, nombre, _ in gen.MESES:
        slug = {1: "enero", 2: "febrero", 3: "marzo", 4: "abril", 5: "mayo", 6: "junio",
                7: "julio", 8: "agosto", 9: "septiembre", 10: "octubre", 11: "noviembre",
                12: "diciembre"}[m]
        pdf = PDFS / ("resumen-nominas-%s-2026.pdf" % slug)
        if not pdf.exists() or pdf.stat().st_size < 5000:
            ok(False, "PDF %s existe" % nombre)
            meses_ok = False
            continue
        ok(True, "PDF %s existe (%d KB)" % (nombre, pdf.stat().st_size // 1024))
        pdftotext = shutil.which("pdftotext")
        if pdftotext:
            r = subprocess.run([pdftotext, str(pdf), "-"], capture_output=True, text=True)
            texto = r.stdout or ""
            ok(nombre in texto and "Cuadre OK" in texto and "REVISAR" not in texto,
               "PDF %s: mes y cuadre" % nombre)
    todos = PDFS / "resumen-nominas-2026-todos-los-meses.pdf"
    ok(todos.exists() and todos.stat().st_size > 5000, "PDF anual con los 12 meses")
    pdfinfo = shutil.which("pdfinfo")
    if pdfinfo and todos.exists():
        r = subprocess.run([pdfinfo, str(todos)], capture_output=True, text=True)
        ok("Pages:           12" in r.stdout, "PDF anual: 12 páginas", r.stdout[:200])

    print("\n%d comprobaciones · %d fallos" % (checks, len(fallos)))
    if fallos:
        print("FALLOS:", fallos)
        sys.exit(1)
    print("TODO BIEN")


if __name__ == "__main__":
    main()
