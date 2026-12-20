#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Saca los turnos REALES de la hoja «VacasTodas2026» del Excel de verano
(docs/referencia/horarios-verano-2026-anonimizado.xlsx, sección con etiquetas
genéricas OP 1-3 / COORD 1-2 / YO) y los deja en:

    docs/turnos/datos-semanas.json      (datos en claro, para consultar)
    docs/turnos/demo-turnos.html        (los inyecta entre los marcadores
                                         /* DATOS:INICIO */ ... /* DATOS:FIN */)

No modifica el Excel ni nada de la app. Solo lee y escribe en docs/turnos/.

Uso:  <python> docs/turnos/extraer-datos.py
"""
import json
import re
import sys
from pathlib import Path

import openpyxl

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
XLSX = RAIZ / "docs" / "referencia" / "horarios-verano-2026-anonimizado.xlsx"
JSON_SALIDA = AQUI / "datos-semanas.json"
HTML = AQUI / "demo-turnos.html"
HOJA = "VacasTodas2026"

# B = persona · C/E/G/I/K/M/O = horario (se reparte entre las dos filas de
# cada persona) · D/F/H/J/L/N/P = horas del día · Q = marca · R = total semanal
COLS_HORARIO = [3, 5, 7, 9, 11, 13, 15]
COLS_HORAS = [4, 6, 8, 10, 12, 14, 16]
COL_MARCA, COL_TOTAL = 17, 18
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
PERSONAS = ["OP 1", "OP 2", "OP 3", "COORD 1", "COORD 2", "YO"]

RE_SEMANA = re.compile(r"^\s*(\d{2})/(\d{2})-(\d{2})/(\d{2})\s*$")
RE_TRAMO = re.compile(r"^\s*(\d{1,2})(?:[,:](\d{2}))?\s*-\s*(\d{1,2})(?:[,:](\d{2}))?\s*$")
RE_MARCA_SEMANA = re.compile(r"^\s*(\d)\s*[\u00aa\u00ba\ufffd?]\s*$")


def a_minutos(h, m):
    return int(h) * 60 + int(m or 0)


def parse_tramo(texto):
    """'17,30-21,30' -> ('17:30', '21:30')  ·  '9-15' -> ('09:00', '15:00')."""
    m = RE_TRAMO.match(texto)
    if not m:
        return None
    h1, m1, h2, m2 = m.groups()
    ini, fin = a_minutos(h1, m1), a_minutos(h2, m2)
    if not (0 <= ini < fin <= 24 * 60):
        return None
    return ("%02d:%02d" % (ini // 60, ini % 60), "%02d:%02d" % (fin // 60, fin % 60))


def duracion(tramos):
    total = 0
    for t in tramos:
        a, b = t["ini"].split(":"), t["fin"].split(":")
        total += a_minutos(*b) - a_minutos(*a)
    return round(total / 60, 2)


def limpiar_marca(valor):
    """La marca de la hoja: FD / M / T / 1ª / 2ª ... (el original trae el
    carácter «ª» mal codificado; se normaliza)."""
    if valor is None:
        return ""
    s = str(valor).strip()
    if not s:
        return ""
    m = RE_MARCA_SEMANA.match(s)
    if m:
        return m.group(1) + "ª"
    return s


def leer_celda(ws, r1, dia, es_yo):
    """Devuelve la casilla de una persona un día, tal como está en la hoja."""
    oc, ec = COLS_HORARIO[dia], COLS_HORAS[dia]
    textos = []
    for rr in (r1, r1 + 1):
        v = ws.cell(rr, oc).value
        if isinstance(v, str):
            s = v.strip()
            if s and s not in textos:
                textos.append(s)
    crudo = ws.cell(r1, ec).value
    horas = float(crudo) if isinstance(crudo, (int, float)) else None

    tramos, notas = [], []
    hay_libre = hay_vac = False
    for s in textos:
        t = parse_tramo(s)
        if t is not None:
            tramos.append({"ini": t[0], "fin": t[1]})
        elif s.strip().upper() == "VAC":
            hay_vac = True
        elif s.strip().lower() == "libre":
            hay_libre = True
        elif es_yo:
            # En la fila YO hay texto que son nombres propios: no se copian.
            pass
        else:
            notas.append(s)

    if hay_vac:
        return {"estado": "vac", "tramos": [], "horas": 0, "nota": ""}
    if tramos:
        if horas is not None:
            h = round(horas, 2)
        else:
            h = duracion(tramos)          # fila YO: no trae horas, se calculan
        if horas is not None and horas == 0:
            # En la hoja quedan horarios «de adorno» con 0 h (p. ej. la semana
            # del 28/09 en OP 3). El total manda: ese día no se trabaja.
            return {"estado": "libre", "tramos": [], "horas": 0, "nota": ""}
        return {"estado": "turno", "tramos": tramos, "horas": h,
                "nota": " · ".join(notas)}
    if hay_libre:
        return {"estado": "libre", "tramos": [], "horas": 0, "nota": ""}
    if horas is not None and horas > 0:
        # No pasa en esta hoja, pero si pasara: horas sin horario.
        return {"estado": "turno", "tramos": [], "horas": round(horas, 2),
                "nota": " · ".join(notas)}
    return {"estado": "libre", "tramos": [], "horas": 0, "nota": " · ".join(notas)}


def main():
    if not XLSX.exists():
        sys.exit("No encuentro el Excel: %s" % XLSX)
    wb = openpyxl.load_workbook(XLSX, data_only=True)
    ws = wb[HOJA]

    cabeceras = []
    for r in range(1, 320):
        b = ws.cell(r, 2).value
        if isinstance(b, str) and RE_SEMANA.match(b):
            cabeceras.append((r, b.strip()))
    # La sección con etiquetas genéricas son las 16 primeras semanas
    # (las siguientes empiezan en la fila 437 y llevan nombres propios).
    cabeceras = [(r, s) for r, s in cabeceras if r < 400]
    if len(cabeceras) % 2:
        sys.exit("Cabeceras impares: no sé emparejar las semanas")
    semanas = []
    avisos = []
    for i in range(0, len(cabeceras), 2):
        ho, etiqueta = cabeceras[i]
        hc, etiqueta2 = cabeceras[i + 1]
        if etiqueta != etiqueta2:
            sys.exit("Emparejamiento raro: %s / %s" % (etiqueta, etiqueta2))
        dd, mm, _, _ = RE_SEMANA.match(etiqueta).groups()
        anio = 2026
        inicio = "%04d-%02d-%02d" % (anio, int(mm), int(dd))
        filas = []
        posiciones = [(ho + 1, "OP 1"), (ho + 3, "OP 2"), (ho + 5, "OP 3"),
                      (hc + 1, "COORD 1"), (hc + 3, "COORD 2"), (hc + 5, "YO")]
        for r1, persona in posiciones:
            nombre = ws.cell(r1, 2).value
            if isinstance(nombre, str) and nombre.strip() and nombre.strip() != persona:
                avisos.append("fila %d: pone %r y esperaba %r" % (r1, nombre, persona))
            dias = [leer_celda(ws, r1, d, persona == "YO") for d in range(7)]
            suma = round(sum(c["horas"] for c in dias), 2)
            total_hoja = ws.cell(r1, COL_TOTAL).value
            if isinstance(total_hoja, (int, float)):
                if abs(suma - total_hoja) > 0.011:
                    avisos.append("%s %s: suma %.2f y la hoja dice %.2f"
                                  % (etiqueta, persona, suma, total_hoja))
            filas.append({
                "persona": persona,
                "marca": limpiar_marca(ws.cell(r1, COL_MARCA).value),
                "total": suma,
                "totalHoja": round(float(total_hoja), 2) if isinstance(total_hoja, (int, float)) else None,
                "dias": dias,
            })
        semanas.append({
            "id": etiqueta,
            "numero": len(semanas) + 1,
            "inicio": inicio,
            "filas": filas,
        })

    datos = {
        "meta": {
            "titulo": "Horarios de verano 2026",
            "fuente": "docs/referencia/horarios-verano-2026-anonimizado.xlsx · hoja VacasTodas2026 · sección con etiquetas OP 1-3 / COORD 1-2 / YO",
            "personas": PERSONAS,
            "dias": DIAS,
        },
        "semanas": semanas,
    }
    JSON_SALIDA.write_text(json.dumps(datos, ensure_ascii=False, indent=1),
                           encoding="utf-8")
    print("semanas: %d · celdas: %d" % (len(semanas), len(semanas) * 6 * 7))
    for s in semanas[:2]:
        print("  %s:" % s["id"], " · ".join("%s %.2f" % (f["persona"], f["total"])
                                          for f in s["filas"]))
    if avisos:
        print("avisos:")
        for a in avisos:
            print("  -", a)
    else:
        print("avisos: ninguno (los totales calculados cuadran con la hoja)")

    # Inyectar en la demo, si existe y tiene los marcadores.
    if HTML.exists():
        html = HTML.read_text(encoding="utf-8")
        ini, fin = "<!-- DATOS:INICIO -->", "<!-- DATOS:FIN -->"
        if ini in html and fin in html:
            compacto = json.dumps(datos, ensure_ascii=False, separators=(",", ":"))
            compacto = compacto.replace("</", "<\\/")   # por si alguna nota trae </script>
            bloque = ('<script id="datos-reales" type="application/json">\n'
                      + compacto + "\n</script>")
            a, b = html.index(ini) + len(ini), html.index(fin)
            html = html[:a] + "\n" + bloque + "\n" + html[b:]
            HTML.write_text(html, encoding="utf-8")
            print("inyectado en %s (%d KB)" % (HTML.name, len(compacto.encode("utf-8")) // 1024))
        else:
            print("la demo no tiene los marcadores; no se inyecta")
    else:
        print("demo-turnos.html todavía no existe; solo se escribió el JSON")


if __name__ == "__main__":
    main()
