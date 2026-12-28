#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Genera los PDF de nóminas para enviar a la asesoría: un PDF por mes (misma
página y mismas cifras que la hoja «Resumen del mes» del libro
docs/turnos/resumen-mensual-horas.xlsx, con el mes fijado) y otro con los 5
meses seguidos (una página por mes, 12 meses).

Salida (docs/turnos/pdf-nominas/):
    resumen-nominas-enero-2026.pdf ... resumen-nominas-diciembre-2026.pdf
    resumen-nominas-2026-todos-los-meses.pdf

Usa la misma lógica y el mismo diseño que generar-resumen-mensual.py (lo
importa), el LibreOffice Kit para convertir a PDF y, si está instalado, pypdf
para comprobar páginas y texto de cada PDF. No modifica el libro Excel.

Uso:  <python> docs/turnos/generar-pdfs-nominas.py [--mes "Agosto 2026"]
"""
import importlib.util
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from openpyxl import Workbook

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
SALIDA = AQUI / "pdf-nominas"
GEN = AQUI / "generar-resumen-mensual.py"
AREA = "A1:K26"
SLUG = {1: "enero", 2: "febrero", 3: "marzo", 4: "abril", 5: "mayo", 6: "junio",
        7: "julio", 8: "agosto", 9: "septiembre", 10: "octubre", 11: "noviembre", 12: "diciembre"}
TODOS = "resumen-nominas-2026-todos-los-meses.pdf"


def cargar_generador():
    spec = importlib.util.spec_from_file_location("generar_resumen_mensual", GEN)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def nombre_mes_pdf(m):
    return "resumen-nominas-%s-2026.pdf" % SLUG[m]


def kit(gen):
    node, cli = gen._encontrar_kit_libreoffice()
    if node and cli:
        return node, cli
    # En Linux/Windows también puede estar el LibreOffice del sistema.
    sistema = shutil.which("libreoffice") or shutil.which("soffice")
    if sistema:
        return sistema, None
    sys.exit("No encuentro el LibreOffice Kit (node + libreoffice-kit) ni LibreOffice del sistema: "
             "sin él no puedo convertir a PDF.\nEjecútalo desde este equipo con DeepSeek Harness o "
             "exporta a PDF desde Excel/LibreOffice.")


def convertir(node, cli, xlsx, pdf):
    if cli is None:
        # LibreOffice del sistema: escribe el PDF con el mismo nombre en la carpeta de salida.
        r = subprocess.run([node, "--headless", "--convert-to", "pdf", "--outdir", str(Path(pdf).parent),
                            str(xlsx)], capture_output=True, text=True, timeout=300)
        generado = Path(pdf)
        if r.returncode == 0 and not generado.exists():
            otro = Path(pdf).with_suffix(".pdf")
            if otro.exists():
                generado = otro
        if r.returncode != 0 or not generado.exists():
            raise RuntimeError("Fallo al convertir %s a PDF: %s"
                               % (xlsx, (r.stderr or r.stdout or "").strip()[:400]))
        if generado != Path(pdf):
            shutil.copy2(generado, pdf)
        return
    r = subprocess.run([node, cli, "convert", "--input", str(xlsx), "--output", str(pdf)],
                       capture_output=True, text=True, timeout=300)
    if r.returncode != 0 or not Path(pdf).exists():
        raise RuntimeError("Fallo al convertir %s a PDF: %s"
                           % (xlsx, (r.stderr or r.stdout or "").strip()[:400]))


def wb_mes(gen, nominas, meses_info, festivos, nombre):
    """Libro temporal con una sola hoja: «Resumen del mes» del mes pedido (valores fijos)."""
    wb = Workbook()
    ws = gen.construir_resumen_mes(wb, nominas, meses_info, festivos, mes_fijo=nombre,
                                   para_pdf=True, nombre_hoja="Resumen del mes")
    gen.preparar_impresion(ws, landscape=True, area=AREA, fit_alto=1)
    del wb["Sheet"]
    wb.active = 0
    wb.properties.title = "Malato · Resumen del mes para nóminas · %s" % nombre
    wb.properties.subject = ("Horas festivas (domingos y festivos) y laborables; vacaciones y bajas "
                             "dentro del mes")
    wb.properties.creator = "Malato"
    return wb


def wb_todos(gen, nominas, meses_info, festivos):
    """Libro temporal con 5 hojas (junio → octubre), una página por mes."""
    wb = Workbook()
    for m, nombre, _ in gen.MESES:
        ws = gen.construir_resumen_mes(wb, nominas, meses_info, festivos, mes_fijo=nombre,
                                       para_pdf=True, nombre_hoja=nombre)
        gen.preparar_impresion(ws, landscape=True, area=AREA, fit_alto=1)
    del wb["Sheet"]
    wb.active = 0
    wb.properties.title = "Malato · Resumen del mes para nóminas · 2026 (todos los meses)"
    wb.properties.creator = "Malato"
    return wb


def texto_pdf(ruta):
    """(nº de páginas, [texto por página]) con pypdf; (None, None) si no está instalado."""
    try:
        from pypdf import PdfReader
    except ImportError:
        return None, None
    lector = PdfReader(str(ruta))
    return len(lector.pages), [(p.extract_text() or "") for p in lector.pages]


def main():
    gen = cargar_generador()
    node, cli = kit(gen)
    festivos = gen.leer_festivos_app()
    datos, fechas, horas, semanas, estados = gen.cargar_datos()
    nominas = gen.calcular_nominas(horas, estados, fechas, festivos)
    meses_info = gen.datos_meses(fechas, festivos)

    solo = None
    if "--mes" in sys.argv:
        try:
            solo = sys.argv[sys.argv.index("--mes") + 1]
        except IndexError:
            sys.exit("Falta el nombre del mes después de --mes. Usa: %s"
                     % ", ".join(n for _, n, _ in gen.MESES))
        if solo not in [n for _, n, _ in gen.MESES]:
            sys.exit("Mes no válido: %r. Usa: %s" % (solo, ", ".join(n for _, n, _ in gen.MESES)))

    SALIDA.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="malato-pdf-"))
    ok = True
    hay_pypdf = False
    try:
        print("Generando PDF de nóminas en %s" % SALIDA.relative_to(RAIZ))
        generados = []
        for m, nombre, _ in gen.MESES:
            if solo and nombre != solo:
                continue
            wb = wb_mes(gen, nominas, meses_info, festivos, nombre)
            xlsx = tmp / ("%s.xlsx" % SLUG[m])
            wb.save(xlsx)
            pdf_tmp = tmp / ("%s.pdf" % SLUG[m])
            convertir(node, cli, xlsx, pdf_tmp)
            destino = SALIDA / nombre_mes_pdf(m)
            shutil.copy2(pdf_tmp, destino)
            n_pag, paginas = texto_pdf(destino)
            total_mes = round(sum(nominas[(p, m)]["total"] for p in gen.PERSONAS), 2)
            if n_pag is not None:
                hay_pypdf = True
                bien = (n_pag == 1 and nombre in paginas[0] and "RESUMEN DEL MES" in paginas[0]
                        and "Cuadre OK" in paginas[0] and ("%.2f" % total_mes) in paginas[0]
                        and "desplegable" not in paginas[0].lower()
                        and not re.search(r"(?i)jefa", paginas[0])
                        and not re.search(r"\bYO\b", paginas[0]))
            else:
                bien = True
            ok = ok and bien
            generados.append((m, nombre, destino, n_pag, bien))
            print("  %-16s → %-48s %3d KB · %s"
                  % (nombre, str(destino.relative_to(RAIZ)), destino.stat().st_size // 1024,
                     "OK" if bien else "REVISAR"))

        if not solo:
            wb = wb_todos(gen, nominas, meses_info, festivos)
            xlsx = tmp / "todos.xlsx"
            wb.save(xlsx)
            pdf_tmp = tmp / "todos.pdf"
            convertir(node, cli, xlsx, pdf_tmp)
            destino = SALIDA / TODOS
            shutil.copy2(pdf_tmp, destino)
            n_pag, paginas = texto_pdf(destino)
            if n_pag is not None:
                nombres = [n for _, n, _ in gen.MESES]
                bien = (n_pag == len(nombres)
                        and all(nombres[i] in paginas[i] and "Cuadre OK" in paginas[i]
                                and not re.search(r"(?i)jefa", paginas[i])
                                and not re.search(r"\bYO\b", paginas[i])
                                for i in range(len(nombres))))
            else:
                bien = True
            ok = ok and bien
            print("  %-16s → %-48s %3d KB · %s (%s páginas)"
                  % ("Todos los meses", str(destino.relative_to(RAIZ)),
                     destino.stat().st_size // 1024, "OK" if bien else "REVISAR",
                     n_pag if n_pag is not None else "?"))

        if not hay_pypdf:
            print("  [aviso] pypdf no está instalado: no se han comprobado páginas ni texto de los PDF.")
        if not ok:
            sys.exit("Alguna comprobación de los PDF no ha pasado (ver REVISAR arriba).")
        print("Listo: %d PDF por mes%s." % (len(generados), "" if solo else " + 1 con todos los meses"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
