#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Construye el cuadrante base de 2026 a partir de:
  - la rotación base de .tools/generar-nube.py (PlantillasHorarios.xlsx),
  - las 16 semanas reales del verano (docs/turnos/datos-semanas.json),
  - ausencias y festivos del propio generador.

Escribe:
  docs/turnos/datos-cuadrante-2026.json    (53 semanas, de 29/12/2025 a 03/01/2027)
  docs/turnos/propuesta-dias-A.html        (su bloque de datos y textos de cabecera)

No toca la app ni el JSON de verano: solo genera la base anual para la tabla A y
para el futuro estado central de turnos.
"""
from __future__ import annotations

import ast
import copy
import datetime as dt
import json
import re
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
GEN = RAIZ / ".tools" / "generar-nube.py"
VERANO = RAIZ / "docs" / "turnos" / "datos-semanas.json"
SALIDA = RAIZ / "docs" / "turnos" / "datos-cuadrante-2026.json"
SALIDA_2027 = RAIZ / "docs" / "turnos" / "datos-cuadrante-2027.json"
SALIDA_COMBI = RAIZ / "docs" / "turnos" / "datos-cuadrante-2026-2027.json"
A_HTML = RAIZ / "docs" / "turnos" / "propuesta-dias-A.html"

PERSONAS = [
    ("OP 1", "tienda", 1),
    ("OP 2", "tienda", 2),
    ("OP 3", "tienda", 3),
    ("COORD 1", "coordinacion", 1),
    ("COORD 2", "coordinacion", 2),
    ("YO", "gerencia", 1),
]
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]

# Los mismos tramos que la leyenda de la app (horas -> hora de entrada/salida).
TRAMOS_TIENDA = {
    "A": {3.5: [("11:00", "14:30")], 5: [("09:30", "14:30")], 4.5: [("10:30", "15:00")]},
    "B": {3.5: [("11:00", "14:30")], 4.5: [("17:00", "21:30")]},
    "C": {4.5: [("17:00", "21:30")], 10.5: [("09:00", "15:00"), ("17:00", "21:30")]},
}
TRAMOS_COORD = {
    7.5: [("07:00", "14:30")], 6.5: [("07:00", "13:30")], 6: [("09:00", "15:00")],
    7: [("08:00", "15:00")], 5: [("10:00", "15:00")], 3: [("09:00", "12:00")],
}
TRAMOS_GER = {7.5: [("07:00", "14:30")], 7: [("08:00", "15:00")], 2: [("08:00", "10:00")]}


def leer_constantes():
    """Lee las asignaciones literales del generador sin ejecutarlo."""
    arbol = ast.parse(GEN.read_text(encoding="utf-8"))
    nombres = {
        "TURNOS_TIENDA", "TIENDA_ANCLA", "TIENDA_SEMANA_ANCLA", "TIENDA_SEMANAS",
        "COORD_SEMANAS", "OFICINA_SEMANAS", "AUSENCIAS", "CICLO_ANCLA",
        "FESTIVOS_FIJOS", "FESTIVOS_2026",
    }
    salida = {}
    for nodo in arbol.body:
        if not isinstance(nodo, ast.Assign):
            continue
        for objetivo in nodo.targets:
            if isinstance(objetivo, ast.Name) and objetivo.id in nombres:
                salida[objetivo.id] = ast.literal_eval(nodo.value)
    faltan = nombres - set(salida)
    if faltan:
        raise SystemExit("Faltan constantes en generar-nube.py: " + ", ".join(sorted(faltan)))
    return salida


C = leer_constantes()
TURNOS_TIENDA = C["TURNOS_TIENDA"]
TIENDA_ANCLA = dt.date.fromisoformat(C["TIENDA_ANCLA"])
TIENDA_SEMANA_ANCLA = C["TIENDA_SEMANA_ANCLA"]
TIENDA_SEMANAS = C["TIENDA_SEMANAS"]
COORD_SEMANAS = C["COORD_SEMANAS"]
OFICINA_SEMANAS = C["OFICINA_SEMANAS"]
AUSENCIAS = C["AUSENCIAS"]
CICLO_ANCLA = dt.date.fromisoformat(C["CICLO_ANCLA"])
FESTIVOS_2026 = set(C["FESTIVOS_2026"])


def domingo_pascua(anio):
    """Domingo de Pascua (algoritmo de la app)."""
    a = anio % 19
    b = anio // 100
    c = anio % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = ((h + l - 7 * m + 114) % 31) + 1
    return dt.date(anio, mes, dia)


def festivos_de(anio):
    """Festivos de la app para cualquier año: fijos + Semana Santa."""
    if anio == 2026:
        return set(C["FESTIVOS_2026"])
    salida = set()
    for mmdd in C["FESTIVOS_FIJOS"]:
        mes, dia = mmdd.split("-")
        salida.add("%04d-%s-%s" % (anio, mes, dia))
    pascua = domingo_pascua(anio)
    for desplazamiento in (-3, -2, 1):
        salida.add((pascua + dt.timedelta(days=desplazamiento)).isoformat())
    return salida


def r2(n):
    return round(float(n) + 1e-9, 2)


def lunes_de(fecha):
    return fecha - dt.timedelta(days=fecha.weekday())


def es_verano(fecha):
    return fecha.month in (6, 7, 8) or (fecha.month == 9 and fecha.day <= 15)


def dia_cerrado(fecha):
    return (fecha.month, fecha.day) in ((12, 25), (1, 1))


def ausencia_de(puesto, numero, fecha):
    for a in AUSENCIAS:
        if a.get("puesto") != puesto or int(a.get("numero", 0)) != numero:
            continue
        if str(a.get("desde", "")) <= fecha.isoformat() <= str(a.get("hasta", "")):
            return a
    return None


def ciclo_tienda(fecha):
    semanas = (fecha - TIENDA_ANCLA).days // 7
    return ((semanas + (TIENDA_SEMANA_ANCLA - 1)) % 3) + 1


def ciclo_cuatro(fecha):
    semanas = (fecha - CICLO_ANCLA).days // 7
    return (semanas % 4) + 1


def base_del_dia(puesto, numero, fecha):
    """Devuelve (turno_tienda, horas, marca) de la rotación base."""
    wd = fecha.weekday()
    if puesto == "tienda":
        sem = ciclo_tienda(fecha)
        turno = TIENDA_SEMANAS[sem][numero]
        horas = TURNOS_TIENDA[turno]["dias"].get(wd, 0)
        marca = {"A": "M", "B": "T", "C": "FD"}[turno]
        return turno, r2(horas), marca
    sem = ciclo_cuatro(fecha)
    if puesto == "coordinacion":
        horas = COORD_SEMANAS[sem][numero].get(wd, 0)
    else:
        horas = OFICINA_SEMANAS[sem].get(wd, 0)
    return None, r2(horas), {"1": "1ª", "2": "2ª", "3": "3ª", "4": "4ª"}[str(sem)]


def tramos_base(puesto, turno, horas, fecha, es_festivo):
    """Tramos de la rotación base, con los ajustes de verano y el lunes de Tienda 1."""
    if puesto == "tienda":
        tramos = list((TRAMOS_TIENDA.get(turno) or {}).get(horas, []))
    elif puesto == "coordinacion":
        tramos = list(TRAMOS_COORD.get(horas, []))
    else:
        tramos = list(TRAMOS_GER.get(horas, []))
    if not tramos:
        return []
    # D-332: la Tienda 1, el lunes de mañana, entra a las 11:30.
    if puesto == "tienda" and turno == "A" and fecha.weekday() == 0 and tramos[0][0] == "11:00":
        tramos[0] = ("11:30", tramos[0][1])
    if not es_festivo and es_verano(fecha):
        if puesto == "tienda":
            if fecha.weekday() != 6 and tramos[0][0] == "17:00":
                tramos[0] = ("17:30", tramos[0][1])
        elif fecha.weekday() < 5 and tramos[0][0] == "07:00":
            tramos[0] = ("08:00", tramos[0][1])
    return tramos


def tipo_de_dia(puesto, turno, horas, fecha):
    """Tipo de día que usa la app para decidir el horario de un festivo."""
    if puesto != "tienda":
        return "coordinacion"
    if fecha.weekday() == 6:
        return "finde"
    if turno in ("B", "C"):
        return "tarde"
    return "manana"


def horario_festivo(puesto, tipo):
    if puesto == "tienda":
        if tipo == "finde":
            return [("09:00", "15:00"), ("17:00", "21:30")]
        if tipo == "tarde":
            return [("17:00", "21:30")]
        return [("09:00", "15:00")]
    return [("08:00", "15:00")]


def celda(puesto, numero, turno, horas, fecha, festivo):
    """Convierte la rotación de un día en una celda de la tabla A."""
    if dia_cerrado(fecha):
        return {"estado": "libre", "tramos": [], "horas": 0.0, "nota": ""}
    if ausencia_de(puesto, numero, fecha):
        return {"estado": "vac", "tramos": [], "horas": 0.0, "nota": ""}
    if horas <= 0:
        return {"estado": "libre", "tramos": [], "horas": 0.0, "nota": ""}
    if festivo:
        tipo = tipo_de_dia(puesto, turno, horas, fecha)
        tramos = horario_festivo(puesto, tipo)
        return {
            "estado": "festivo",
            "tramos": [{"ini": a, "fin": b} for a, b in tramos],
            "horas": r2(sum((dt.datetime.strptime(b, "%H:%M") - dt.datetime.strptime(a, "%H:%M")).seconds / 3600 for a, b in tramos)),
            "nota": "",
        }
    tramos = tramos_base(puesto, turno, horas, fecha, False)
    if not tramos:
        return {"estado": "libre", "tramos": [], "horas": 0.0, "nota": ""}
    return {
        "estado": "turno",
        "tramos": [{"ini": a, "fin": b} for a, b in tramos],
        "horas": r2(horas),
        "nota": "",
    }


def semana_base(inicio, festivos):
    filas = []
    for persona, puesto, numero in PERSONAS:
        dias = []
        for i in range(7):
            fecha = inicio + dt.timedelta(days=i)
            turno, horas, marca = base_del_dia(puesto, numero, fecha)
            dias.append(celda(puesto, numero, turno, horas, fecha, fecha.isoformat() in festivos))
        total = r2(sum(d["horas"] for d in dias))
        # La marca de la tabla A: M/T/FD en tienda; 1ª–4ª en coordinación/Jefa.
        _, _, marca = base_del_dia(puesto, numero, inicio)
        filas.append({"persona": persona, "marca": marca, "total": total,
                      "totalHoja": total, "dias": dias})
    return filas


def construir_rango(anio, inicio, fin, festivos, por_inicio=None, titulo="Cuadrante"):
    semanas = []
    numero = 0
    cursor = inicio
    while cursor <= fin:
        numero += 1
        if por_inicio and cursor.isoformat() in por_inicio:
            w = copy.deepcopy(por_inicio[cursor.isoformat()])
            w["numero"] = numero
        else:
            w = {
                "id": "%02d/%02d-%02d/%02d" % (cursor.day, cursor.month,
                                               (cursor + dt.timedelta(days=6)).day,
                                               (cursor + dt.timedelta(days=6)).month),
                "numero": numero,
                "inicio": cursor.isoformat(),
                "filas": semana_base(cursor, festivos),
            }
        semanas.append(w)
        cursor += dt.timedelta(days=7)
    return semanas


def main():
    fuente = json.loads(VERANO.read_text(encoding="utf-8"))
    por_inicio = {w["inicio"]: w for w in fuente["semanas"]}

    # 2026: rotación base + verano real + festivos de 2026.
    semanas_2026 = construir_rango(2026, dt.date(2025, 12, 29), dt.date(2027, 1, 3),
                                  festivos_de(2026), por_inicio)
    datos_2026 = {
        "meta": {
            "titulo": "Cuadrante 2026",
            "fuente": "Rotación base de PlantillasHorarios.xlsx (copiada a .tools/generar-nube.py) + 16 semanas reales de verano",
            "personas": [p for p, _, _ in PERSONAS],
            "dias": DIAS,
            "anio": 2026,
            "desde": "2025-12-29",
            "hasta": "2027-01-03",
            "nota": "Las semanas del verano (15/06 a 04/10) conservan los datos reales; el resto sale de la rotación base. Los festivos y las ausencias se aplican a la base.",
        },
        "semanas": semanas_2026,
    }
    SALIDA.write_text(json.dumps(datos_2026, ensure_ascii=False, indent=1), encoding="utf-8")

    # 2027: solo rotación base (el verano real de 2027 aún no está cargado).
    semanas_2027 = construir_rango(2027, dt.date(2026, 12, 28), dt.date(2028, 1, 2),
                                  festivos_de(2027))
    datos_2027 = {
        "meta": {
            "titulo": "Cuadrante 2027",
            "fuente": "Rotación base de PlantillasHorarios.xlsx (copiada a .tools/generar-nube.py)",
            "personas": [p for p, _, _ in PERSONAS],
            "dias": DIAS,
            "anio": 2027,
            "desde": "2026-12-28",
            "hasta": "2028-01-02",
            "nota": "Año 2027 generado con la rotación base y los festivos calculados. El verano real de 2027 se cargará cuando esté disponible.",
        },
        "semanas": semanas_2027,
    }
    SALIDA_2027.write_text(json.dumps(datos_2027, ensure_ascii=False, indent=1), encoding="utf-8")

    # Vista combinada para la tabla A y la app: 2026 + 2027 sin duplicar la semana
    # 28/12/2026–03/01/2027 (ya está en el final de 2026).
    # La numeración es POR AÑO, no continua (D-423): cada semana conserva el
    # número que tiene en su cuadrante de origen. 2026 va de la 1 (29/12/2025)
    # a la 53 (28/12/2026); 2027 vuelve a empezar en su semana 1 (la del
    # 28/12/2026, ya incluida en 2026), así que la del 4/1/2027 es la 2 — no
    # la 54. No se renumera en continuo: eso es lo que hacía salir «Semana 54».
    semanas_combi = [copy.deepcopy(w) for w in semanas_2026]
    for w in semanas_2027:
        if w["inicio"] > "2026-12-28":
            semanas_combi.append(copy.deepcopy(w))
    datos_combi = {
        "meta": {
            "titulo": "Cuadrante 2026-2027",
            "fuente": "Rotación base de PlantillasHorarios.xlsx; 2026 incluye las 16 semanas reales de verano; 2027 es rotación base",
            "personas": [p for p, _, _ in PERSONAS],
            "dias": DIAS,
            "anio": 2026,
            "anios": [2026, 2027],
            "desde": "2025-12-29",
            "hasta": "2028-01-02",
            "nota": "Vista conjunta para la tabla A y el calendario. 2026 conserva el verano real; 2027 usa la rotación base y los festivos calculados.",
        },
        "semanas": semanas_combi,
    }
    SALIDA_COMBI.write_text(json.dumps(datos_combi, ensure_ascii=False, indent=1), encoding="utf-8")

    # Actualiza la tabla A: datos combinados y textos de cabecera.
    html = A_HTML.read_text(encoding="utf-8")
    compacto = json.dumps(datos_combi, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    patron = re.compile(r'(<script id="datos-reales" type="application/json">)(.*?)(</script>)', re.S)
    html, n = patron.subn(lambda m: m.group(1) + "\n" + compacto + "\n" + m.group(3), html, count=1)
    if n != 1:
        raise SystemExit("No se encontró el bloque de datos de la tabla A")
    cambios = {
        "Año 2026 · 53 semanas (rotación base + verano real)":
            "Año 2026-2027 · 105 semanas (rotación base; verano real de 2026)",
        "<li><b>53 semanas de 2026</b> (29/12/2025 → 03/01/2027)":
            "<li><b>105 semanas de 2026-2027</b> (29/12/2025 → 02/01/2028)",
        '<button type="button" class="v-rapido" data-n="53">Todo el año</button>':
            '<button type="button" class="v-rapido" data-n="105">Todo el cuadrante</button>',
        "o 2, 4 o todo el año": "o 2, 4 o todo el cuadrante",
        "Datos: 53 semanas de 2026. Las 16 semanas del verano (15/06 → 04/10) son reales; el resto se genera con la rotación base de PlantillasHorarios.xlsx.":
            "Datos: 105 semanas de 2026-2027. En 2026, las 16 semanas del verano (15/06 → 04/10) son reales; el resto (y todo 2027) se genera con la rotación base de PlantillasHorarios.xlsx.",
        "53 semanas (año 2026)": "105 semanas (2026-2027)",
        "DATOS DEL CUADRANTE (53 semanas, incrustadas)": "DATOS DEL CUADRANTE (105 semanas, incrustadas)",
        "así las etiquetas cuadran con la marca de la hoja original (M / T / FD / 1ª–4ª) en el verano.":
            "así las etiquetas cuadran con la marca de la hoja original (M / T / FD / 1ª–4ª) en el verano; 2027 usa la rotación base.",
    }
    for viejo, nuevo in cambios.items():
        if viejo in html:
            html = html.replace(viejo, nuevo)
    A_HTML.write_text(html, encoding="utf-8")

    # Comprobaciones básicas.
    assert len(semanas_2026) == 53, len(semanas_2026)
    assert len(semanas_2027) == 53, len(semanas_2027)
    assert len(semanas_combi) == 105, len(semanas_combi)
    assert semanas_combi[0]["inicio"] == "2025-12-29"
    assert semanas_combi[-1]["inicio"] == "2027-12-27"
    # Numeración por año (D-423): 2026 acaba en la 53 y 2027 sigue en la 2
    # (su semana 1 es la del 28/12/2026, que ya va al final de 2026).
    por_inicio_combi = {w["inicio"]: w for w in semanas_combi}
    assert por_inicio_combi["2025-12-29"]["numero"] == 1
    assert por_inicio_combi["2026-12-28"]["numero"] == 53
    assert por_inicio_combi["2027-01-04"]["numero"] == 2
    assert por_inicio_combi["2027-12-27"]["numero"] == 53
    assert max(w["numero"] for w in semanas_combi) == 53
    assert [w["numero"] for w in semanas_combi[:53]] == list(range(1, 54))
    assert [w["numero"] for w in semanas_combi[53:]] == list(range(2, 54))
    for datos in (datos_2026, datos_2027, datos_combi):
        for w in datos["semanas"]:
            assert len(w["filas"]) == 6, w["id"]
            for f in w["filas"]:
                assert len(f["dias"]) == 7, (w["id"], f["persona"])
                assert abs(f["total"] - sum(d["horas"] for d in f["dias"])) < 0.011, (w["id"], f["persona"])
    for w in semanas_2026:
        if w["inicio"] in por_inicio:
            assert w["filas"] == por_inicio[w["inicio"]]["filas"], "El verano cambió en " + w["inicio"]
    print("cuadrante 2026: %d semanas" % len(semanas_2026))
    print("cuadrante 2027: %d semanas" % len(semanas_2027))
    print("vista combinada: %d semanas (%s -> %s)" % (len(semanas_combi), semanas_combi[0]["inicio"], semanas_combi[-1]["inicio"]))
    print("escritos:", SALIDA, SALIDA_2027, SALIDA_COMBI)
    print("actualizada:", A_HTML)


if __name__ == "__main__":
    main()
