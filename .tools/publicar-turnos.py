#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Publica la versión aprobada de la tabla de turnos de la Jefa.

1. Lee el estado central (GET /api/turnos) del entorno indicado.
2. Aplica las ediciones publicadas sobre la base anual
   (docs/turnos/datos-cuadrante-2026.json) y escribe
   docs/turnos/datos-publicados-2026.json.
3. Regenera el Excel y los 12 PDF mensuales (mismo formato que antes).
4. Reconstruye la app con los ficheros nuevos incrustados.
5. Opcionalmente despliega con wrangler (--deploy).

Uso:
  python3 .tools/publicar-turnos.py --url http://127.0.0.1:8099
  python3 .tools/publicar-turnos.py --url https://app.supermalato.workers.dev --deploy
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BASE = RAIZ / "docs" / "turnos" / "datos-cuadrante-2026.json"
PUBLICADO = RAIZ / "docs" / "turnos" / "datos-publicados-2026.json"


def r2(n):
    return round(float(n) + 1e-9, 2)


def normalizar_celda(c):
    if not isinstance(c, dict):
        raise SystemExit("Celda inválida en las ediciones publicadas")
    estado = str(c.get("estado") or "")
    if estado not in ("turno", "libre", "vac", "festivo"):
        raise SystemExit("Estado de celda inválido: %r" % estado)
    horas = r2(c.get("horas") or 0)
    tramos = []
    for t in c.get("tramos") or []:
        if not isinstance(t, dict):
            continue
        ini, fin = str(t.get("ini") or ""), str(t.get("fin") or "")
        if ini and fin and ini < fin:
            tramos.append({"ini": ini, "fin": fin})
    return {"estado": estado, "tramos": tramos[:2], "horas": horas,
            "nota": str(c.get("nota") or "")[:60]}


def aplicar_ediciones(base, ediciones):
    """Aplica {semana: {persona: {dia: celda}}} sobre el cuadrante base."""
    n = 0
    for w in base.get("semanas") or []:
        cambios_semana = (ediciones or {}).get(w.get("id"))
        if not cambios_semana:
            continue
        for fila in w.get("filas") or []:
            por_dia = cambios_semana.get(fila.get("persona"))
            if not por_dia:
                continue
            dias = fila.get("dias") or []
            for clave, celda in por_dia.items():
                try:
                    i = int(clave)
                except (TypeError, ValueError):
                    continue
                if 0 <= i < len(dias):
                    dias[i] = normalizar_celda(celda)
                    n += 1
    # Recalcula los totales de todas las filas (las editadas y las que no).
    for w in base.get("semanas") or []:
        for fila in w.get("filas") or []:
            total = r2(sum(float(d.get("horas") or 0) for d in (fila.get("dias") or [])))
            fila["total"] = total
            fila["totalHoja"] = total
    return n


def run(cmd, env=None):
    print("  $", " ".join(str(x) for x in cmd))
    r = subprocess.run(cmd, cwd=str(RAIZ), env=env)
    if r.returncode != 0:
        raise SystemExit("Falló: %s (código %d)" % (" ".join(map(str, cmd)), r.returncode))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url", default=os.environ.get("MALATO_URL", "https://app.supermalato.workers.dev"))
    ap.add_argument("--solo-datos", action="store_true", help="solo escribe el JSON publicado")
    ap.add_argument("--sin-app", action="store_true", help="no reconstruye la app")
    ap.add_argument("--deploy", action="store_true", help="ejecuta wrangler deploy al final")
    args = ap.parse_args()

    url = args.url.rstrip("/") + "/api/turnos"
    print("Leyendo estado de turnos:", url)
    with urllib.request.urlopen(url, timeout=30) as r:
        estado = json.load(r)
    if not estado.get("ok"):
        raise SystemExit("El servidor no devolvió un estado válido")
    publicado = estado.get("publicado")
    ediciones = (publicado or {}).get("ediciones") or {}

    base = json.loads(BASE.read_text(encoding="utf-8"))
    n = aplicar_ediciones(base, ediciones)
    base.setdefault("meta", {})["publicado"] = {
        "version": (publicado or {}).get("version"),
        "publicadoEl": (publicado or {}).get("publicadoEl"),
        "publicadoPor": (publicado or {}).get("publicadoPor"),
        "edicionesAplicadas": n,
    }
    PUBLICADO.write_text(json.dumps(base, ensure_ascii=False, indent=1), encoding="utf-8")
    print("Escrito %s · %d celdas publicadas aplicadas" % (PUBLICADO.relative_to(RAIZ), n))
    if args.solo_datos:
        return

    env = dict(os.environ)
    env["MALATO_DATOS"] = str(PUBLICADO)
    run([sys.executable, "docs/turnos/generar-resumen-mensual.py"], env=env)
    run([sys.executable, "docs/turnos/generar-pdfs-nominas.py"], env=env)
    if not args.sin_app:
        run([sys.executable, ".tools/generar-nube.py"], env=env)
    if args.deploy:
        npx = shutil.which("npx")
        if not npx:
            raise SystemExit("No encuentro npx; no puedo desplegar. Ejecuta el despliegue a mano.")
        run([npx, "--yes", "wrangler", "deploy", "--config", "docs/nube/wrangler.toml"])
    print("Publicación terminada. JSON, Excel, PDFs y app regenerados.")


if __name__ == "__main__":
    main()
