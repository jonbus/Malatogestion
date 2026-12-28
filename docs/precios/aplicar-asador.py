#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Aplica al asador los precios de VENTA vigentes del pan de Zuaza (D-425).

Uso:
  python3 aplicar-asador.py
  python3 aplicar-asador.py --fecha 2027-01-01 --dry-run
  python3 aplicar-asador.py --db /ruta/copia.db --backups-dir /ruta/backups

Qué hace:
  · Lee el fichero único docs/precios/tarifas-pan-zuaza.json (o el de --tarifas).
  · Calcula el precio de VENTA vigente el día indicado: el tramo con «desde»
    más reciente que sea <= la fecha (si no hay ninguno, el más antiguo).
  · Busca los 8 panes de Zuaza en la tabla products del asador:
        category = 'panaderia' AND grupo = 'zuaza'
    y su precio de venta en products.price. El emparejamiento es por
    products.clave (el alias txoripan -> txoripan_zuaza está en el JSON).
  · Si los 8 precios ya son los que tocan, no hace NADA (idempotente).
  · Si hay cambios: primero guarda una copia de seguridad consistente de toda
    la base (API de backup de SQLite: vale con la app abierta y con WAL),
    después actualiza los 8 precios dentro de una transacción y, por último,
    vuelve a leer la base y comprueba que los 8 quedan como deben.
  · No toca pedidos, stock, ni ningún otro producto.

Códigos de salida: 0 bien (con o sin cambios), 1 error.
Solo usa la biblioteca estándar de Python 3.
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from datetime import date, datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
TARIFAS_POR_DEFECTO = AQUI / "tarifas-pan-zuaza.json"
DB_POR_DEFECTO = Path("/home/malato/app-pedidos/data/app.db")
FECHA_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# En Windows la consola no siempre es UTF-8; en la Pi no cambia nada.
for _flujo in (sys.stdout, sys.stderr):
    try:
        _flujo.reconfigure(encoding="utf-8")
    except Exception:
        pass


class ErrorTarifa(Exception):
    """Error que se enseña tal cual y termina con código 1."""


def fecha_valida(texto: str) -> str:
    texto = str(texto or "").strip()
    if not FECHA_RE.match(texto):
        raise ErrorTarifa("Fecha no válida: %r (se espera AAAA-MM-DD)" % texto)
    try:
        datetime.strptime(texto, "%Y-%m-%d")
    except ValueError:
        raise ErrorTarifa("Fecha no válida: %r (no existe en el calendario)" % texto)
    return texto


def cargar_tarifas(ruta: Path) -> dict:
    try:
        with open(ruta, encoding="utf-8") as f:
            datos = json.load(f)
    except FileNotFoundError:
        raise ErrorTarifa("No encuentro el fichero de tarifas: %s" % ruta)
    except json.JSONDecodeError as e:
        raise ErrorTarifa("El fichero de tarifas no es JSON válido (%s): %s" % (ruta, e))
    if not isinstance(datos, dict):
        raise ErrorTarifa("El fichero de tarifas no tiene la forma esperada.")
    panes = datos.get("panes")
    if not isinstance(panes, dict) or not panes:
        raise ErrorTarifa("El fichero de tarifas no trae 'panes'.")
    for clave, pan in panes.items():
        if not isinstance(pan, dict):
            raise ErrorTarifa("El pan %r no es un objeto." % clave)
        if not str(pan.get("nombre") or "").strip():
            raise ErrorTarifa("Al pan %r le falta el nombre." % clave)
        for cual in ("compra", "venta"):
            tramos = pan.get(cual)
            if not isinstance(tramos, list) or not tramos:
                raise ErrorTarifa("Al pan %r le falta la tarifa de %s." % (clave, cual))
            fechas = set()
            for t in tramos:
                if not isinstance(t, dict):
                    raise ErrorTarifa("Tramo de %s de %r con forma no válida." % (cual, clave))
                fecha_valida(t.get("desde"))
                if t["desde"] in fechas:
                    raise ErrorTarifa("Tramo de %s de %r repetido: %s" % (cual, clave, t["desde"]))
                fechas.add(t["desde"])
                precio = t.get("precio")
                if isinstance(precio, bool) or not isinstance(precio, (int, float)):
                    raise ErrorTarifa("Precio de %s de %r no numérico: %r" % (cual, clave, precio))
                if precio < 0 or precio > 1000:
                    raise ErrorTarifa("Precio de %s de %r fuera de rango: %r" % (cual, clave, precio))
    return datos


def claves_de_pan(clave: str, pan: dict) -> list[str]:
    """La clave del JSON y sus alias (p. ej. txoripan -> txoripan_zuaza)."""
    salida = [str(clave)]
    for alias in pan.get("alias") or []:
        alias = str(alias or "").strip()
        if alias and alias not in salida:
            salida.append(alias)
    return salida


def tramo_vigente(tramos: list[dict], fecha: str) -> dict:
    ordenados = sorted(tramos, key=lambda t: str(t["desde"]))
    elegido = None
    for t in ordenados:
        if str(t["desde"]) <= fecha:
            elegido = t
    return elegido if elegido is not None else ordenados[0]


def precio_venta(pan: dict, fecha: str) -> tuple[float, dict]:
    tramo = tramo_vigente(pan["venta"], fecha)
    return round(float(tramo["precio"]), 2), tramo


def abrir_db(ruta: Path, solo_lectura: bool = False) -> sqlite3.Connection:
    if solo_lectura:
        conn = sqlite3.connect(ruta.resolve().as_uri() + "?mode=ro", uri=True,
                               timeout=15, isolation_level=None)
    else:
        conn = sqlite3.connect(str(ruta), timeout=15, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 15000")
    return conn


def filas_zuaza(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT id, name, price, clave, activo FROM products "
        "WHERE category = 'panaderia' AND grupo = 'zuaza' ORDER BY id"
    ).fetchall()


def construir_plan(filas: list[sqlite3.Row], tarifas: dict, fecha: str):
    """Empareja cada pan del JSON con UNA fila de products y calcula su precio."""
    plan, usados, avisos = [], set(), []
    for clave, pan in tarifas["panes"].items():
        aceptadas = claves_de_pan(clave, pan)
        encontradas = [r for r in filas if str(r["clave"] or "") in aceptadas]
        if not encontradas:
            raise ErrorTarifa(
                "No encuentro en products el pan %r (claves buscadas: %s). "
                "En la base hay: %s"
                % (clave, ", ".join(aceptadas),
                   ", ".join(sorted({str(r["clave"]) for r in filas})) or "(ninguna)")
            )
        if len(encontradas) > 1:
            raise ErrorTarifa(
                "Hay más de un producto para %r (claves: %s). No se toca nada."
                % (clave, ", ".join(str(r["clave"]) for r in encontradas))
            )
        fila = encontradas[0]
        if fila["id"] in usados:
            raise ErrorTarifa("El producto %r está asignado a dos panes del JSON." % fila["clave"])
        usados.add(fila["id"])
        nuevo, tramo = precio_venta(pan, fecha)
        actual = round(float(fila["price"]), 2)
        if not fila["activo"]:
            avisos.append("El pan %r está desactivado en el asador; se le pone el precio igualmente."
                          % fila["name"])
        plan.append({
            "clave": clave,
            "clave_db": str(fila["clave"]),
            "id": fila["id"],
            "nombre": str(fila["name"]),
            "activo": bool(fila["activo"]),
            "actual": actual,
            "nuevo": nuevo,
            "tramo": tramo,
        })
    extras = [r for r in filas if r["id"] not in usados]
    for r in extras:
        avisos.append("Producto de Zuaza que no está en el fichero de tarifas: %r (clave %r); no se toca."
                      % (r["name"], r["clave"]))
    return plan, extras, avisos


def cambios_de(plan: list[dict]) -> list[dict]:
    return [p for p in plan if abs(p["actual"] - p["nuevo"]) >= 0.005]


def verificar(filas: list[sqlite3.Row], plan: list[dict], fecha: str) -> None:
    por_id = {r["id"]: r for r in filas}
    fallos = []
    for p in plan:
        r = por_id.get(p["id"])
        if r is None:
            fallos.append("%s: ya no existe (id %s)" % (p["nombre"], p["id"]))
        elif abs(float(r["price"]) - p["nuevo"]) >= 0.005:
            fallos.append("%s: queda en %s y debería quedar en %s"
                          % (p["nombre"], r["price"], p["nuevo"]))
    if fallos:
        raise ErrorTarifa("La verificación de los precios ha fallado: " + "; ".join(fallos))


def nombre_copia(backups_dir: Path) -> tuple[str, Path]:
    base = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    nombre, n = base, 1
    while (backups_dir / nombre / "app.db").exists():
        nombre = "%s-%d" % (base, n)
        n += 1
    destino = backups_dir / nombre
    destino.mkdir(parents=True, exist_ok=False)
    return nombre, destino


def crear_copia(db: Path, backups_dir: Path, plan: list[dict]) -> Path:
    """Copia consistente (API de backup de SQLite) antes de tocar nada."""
    backups_dir.mkdir(parents=True, exist_ok=True)
    nombre, destino_dir = nombre_copia(backups_dir)
    destino = destino_dir / "app.db"
    src = abrir_db(db, solo_lectura=True)
    dst = sqlite3.connect(str(destino), isolation_level=None, timeout=15)
    try:
        src.backup(dst)
        # La copia nace en modo WAL (como la base original). Se pasa a modo
        # clásico para que sea UN solo fichero autocontenido: así el asador
        # puede restaurarla aunque se mueva o se copie sin el -wal.
        dst.execute("PRAGMA journal_mode = DELETE")
    finally:
        dst.close()
        src.close()
    # La copia tiene que abrirse, pasar el control de integridad y traer los
    # precios de ANTES: si no, no se sigue.
    comp = abrir_db(destino, solo_lectura=True)
    try:
        integridad = comp.execute("PRAGMA integrity_check").fetchone()[0]
        if integridad != "ok":
            raise ErrorTarifa("La copia de seguridad no pasa integrity_check: %s" % integridad)
        filas_copia = filas_zuaza(comp)
        por_id = {r["id"]: r for r in filas_copia}
        for p in plan:
            r = por_id.get(p["id"])
            if r is None or abs(float(r["price"]) - p["actual"]) >= 0.005:
                raise ErrorTarifa("La copia de seguridad no tiene los precios de antes de %s."
                                  % p["nombre"])
    finally:
        comp.close()
    return destino


def aplicar(db: Path, plan: list[dict], fecha: str) -> None:
    cambios = cambios_de(plan)
    conn = abrir_db(db)
    try:
        conn.execute("BEGIN IMMEDIATE")
        for p in cambios:
            cur = conn.execute(
                "UPDATE products SET price = ? WHERE id = ? AND clave = ?",
                (p["nuevo"], p["id"], p["clave_db"]),
            )
            if cur.rowcount != 1:
                raise ErrorTarifa("No se actualizó %s (id %s, filas %s)."
                                  % (p["nombre"], p["id"], cur.rowcount))
        # Se comprueba DENTRO de la transacción, antes de confirmar.
        verificar(filas_zuaza(conn), plan, fecha)
        conn.execute("COMMIT")
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        raise
    finally:
        conn.close()
    # Y se vuelve a comprobar DESPUÉS, leyendo la base ya confirmada.
    comp = abrir_db(db, solo_lectura=True)
    try:
        integridad = comp.execute("PRAGMA integrity_check").fetchone()[0]
        if integridad != "ok":
            raise ErrorTarifa("Tras el cambio, integrity_check dice: %s" % integridad)
        verificar(filas_zuaza(comp), plan, fecha)
    finally:
        comp.close()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Aplica al asador los precios de venta vigentes del pan de Zuaza.")
    ap.add_argument("--db", default=str(DB_POR_DEFECTO),
                    help="Base de datos del asador (por defecto %s)" % DB_POR_DEFECTO)
    ap.add_argument("--tarifas", default=str(TARIFAS_POR_DEFECTO),
                    help="Fichero de tarifas (por defecto el que está junto a este script)")
    ap.add_argument("--fecha", default=date.today().isoformat(),
                    help="Día con el que se elige la tarifa (AAAA-MM-DD; por defecto, hoy)")
    ap.add_argument("--backups-dir", default="",
                    help="Carpeta de copias (por defecto <carpeta de la base>/backups)")
    ap.add_argument("--dry-run", action="store_true",
                    help="Enseña lo que haría, sin copia, sin transacción y sin tocar la base")
    args = ap.parse_args(argv)

    try:
        fecha = fecha_valida(args.fecha)
        tarifas = cargar_tarifas(Path(args.tarifas))
        db = Path(args.db)
        if not db.is_file():
            raise ErrorTarifa("No encuentro la base de datos del asador: %s" % db)
        backups_dir = Path(args.backups_dir) if args.backups_dir else db.resolve().parent / "backups"

        print("Tarifa del pan de Zuaza · fecha objetivo %s" % fecha)
        print("  tarifas: %s" % Path(args.tarifas).resolve())
        print("  base de datos: %s" % db.resolve())

        lector = abrir_db(db, solo_lectura=True)
        try:
            filas = filas_zuaza(lector)
            if not filas:
                raise ErrorTarifa(
                    "La base no tiene productos de Zuaza (category='panaderia', grupo='zuaza'). "
                    "¿Es la base del asador?")
            plan, extras, avisos = construir_plan(filas, tarifas, fecha)
        finally:
            lector.close()

        for aviso in avisos:
            print("  AVISO: " + aviso)

        cambios = cambios_de(plan)
        if not cambios:
            print("Sin cambios: los %d precios de venta ya son los de la tarifa vigente el %s."
                  % (len(plan), fecha))
            for p in plan:
                print("  %-18s %6.2f €  (%s)" % (p["nombre"], p["actual"], p["clave_db"]))
            return 0

        print("Cambios de precio de VENTA (%d de %d):" % (len(cambios), len(plan)))
        for p in cambios:
            print("  %-18s %5.2f -> %5.2f €  (clave %s · tramo desde %s)"
                  % (p["nombre"], p["actual"], p["nuevo"], p["clave_db"], p["tramo"]["desde"]))
        if args.dry_run:
            print("SIMULACIÓN (--dry-run): no se ha tocado la base ni se ha hecho copia.")
            return 0

        copia = crear_copia(db, backups_dir, plan)
        print("Copia de seguridad: %s" % copia)

        aplicar(db, plan, fecha)
        print("Aplicados %d cambios y verificados los %d precios de Zuaza." % (len(cambios), len(plan)))
        for p in plan:
            print("  %-18s %5.2f €  (%s)" % (p["nombre"], p["nuevo"], p["clave_db"]))
        return 0
    except ErrorTarifa as e:
        print("ERROR: %s" % e, file=sys.stderr)
        return 1
    except sqlite3.Error as e:
        print("ERROR de SQLite: %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
