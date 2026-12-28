#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Aplica al asador los precios de VENTA vigentes del pan (D-425 · D-428).

Uso:
  python3 aplicar-asador.py
  python3 aplicar-asador.py --fecha 2027-01-01 --dry-run
  python3 aplicar-asador.py --db /ruta/copia.db --backups-dir /ruta/backups
  python3 aplicar-asador.py --tarifas tarifas-pan-zuaza.json

Qué hace:
  · Lee los ficheros de tarifas docs/precios/tarifas-pan-*.json que estén
    junto a este script (o los que se pasen con --tarifas, que se puede
    repetir). Cada fichero dice su grupo en "grupo": zuaza · tahona ·
    panmalato (si no lo dice, se saca del nombre del fichero).
  · Calcula, para cada pan, el precio de VENTA vigente el día indicado: el
    tramo con «desde» más reciente que sea <= la fecha (si no hay ninguno,
    el más antiguo). El precio de compra no se aplica aquí.
  · Busca los panes de ese grupo en la tabla products del asador:
        category = 'panaderia' AND grupo = '<grupo>'
    y su precio de venta en products.price. El emparejamiento es por
    products.clave (los alias, como txoripan -> txoripan_zuaza o
    txoripan -> txoripan_tahona, están en el JSON).
  · Si TODOS los precios ya son los que tocan, no hace NADA (idempotente).
  · Si hay cambios: primero guarda UNA copia de seguridad consistente de toda
    la base (API de backup de SQLite: vale con la app abierta y con WAL),
    después actualiza todos los precios que cambian dentro de UNA transacción
    y, por último, vuelve a leer la base y comprueba que quedan como deben.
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
DB_POR_DEFECTO = Path("/home/malato/app-pedidos/data/app.db")
FECHA_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
GRUPOS = ("zuaza", "tahona", "panmalato")
NOMBRE_GRUPO = {"zuaza": "Zuaza", "tahona": "Tahona", "panmalato": "PanMalato"}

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
    """Lee y valida un fichero de tarifas. venta es obligatoria (es lo que se
    aplica al asador); compra es opcional (PanMalato no tiene precios de
    compra en Gestión y no se inventan)."""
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
        if not pan.get("venta"):
            raise ErrorTarifa("Al pan %r le falta la tarifa de venta." % (clave,))
        for cual in ("compra", "venta"):
            tramos = pan.get(cual)
            if tramos is None and cual == "compra":
                continue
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


def grupo_de(tarifas: dict, ruta: Path) -> str:
    """El grupo del asador al que se aplica este fichero (zuaza/tahona/panmalato)."""
    grupo = str(tarifas.get("grupo") or "").strip().lower()
    if not grupo:
        m = re.match(r"tarifas-pan-([a-z0-9_]+)\.json$", Path(ruta).name)
        grupo = m.group(1) if m else ""
    if not grupo:
        raise ErrorTarifa("El fichero de tarifas %s no dice a qué grupo del asador se aplica "
                          "(falta \"grupo\" y el nombre no es tarifas-pan-<grupo>.json)." % ruta)
    if grupo not in GRUPOS:
        raise ErrorTarifa("Grupo desconocido en %s: %r (se espera %s)."
                          % (ruta, grupo, ", ".join(GRUPOS)))
    return grupo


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


def filas_grupo(conn: sqlite3.Connection, grupo: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT id, name, price, clave, activo FROM products "
        "WHERE category = 'panaderia' AND grupo = ? ORDER BY id", (grupo,)
    ).fetchall()


def construir_plan(filas: list[sqlite3.Row], tarifas: dict, fecha: str, grupo: str):
    """Empareja cada pan del JSON con UNA fila de products y calcula su precio."""
    plan, usados, avisos = [], set(), []
    nombre_grupo = NOMBRE_GRUPO.get(grupo, grupo)
    for clave, pan in tarifas["panes"].items():
        aceptadas = claves_de_pan(clave, pan)
        encontradas = [r for r in filas if str(r["clave"] or "") in aceptadas]
        if not encontradas:
            raise ErrorTarifa(
                "No encuentro en products el pan %r de %s (claves buscadas: %s). "
                "En la base hay: %s"
                % (clave, nombre_grupo, ", ".join(aceptadas),
                   ", ".join(sorted({str(r["clave"]) for r in filas})) or "(ninguna)")
            )
        if len(encontradas) > 1:
            raise ErrorTarifa(
                "Hay más de un producto para %r de %s (claves: %s). No se toca nada."
                % (clave, nombre_grupo, ", ".join(str(r["clave"]) for r in encontradas))
            )
        fila = encontradas[0]
        if fila["id"] in usados:
            raise ErrorTarifa("El producto %r está asignado a dos panes del JSON." % fila["clave"])
        usados.add(fila["id"])
        nuevo, tramo = precio_venta(pan, fecha)
        actual = round(float(fila["price"]), 2)
        if not fila["activo"]:
            avisos.append("El pan %r de %s está desactivado en el asador; se le pone el precio igualmente."
                          % (fila["name"], nombre_grupo))
        plan.append({
            "grupo": grupo,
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
        avisos.append("Producto de %s que no está en el fichero de tarifas: %r (clave %r); no se toca."
                      % (nombre_grupo, r["name"], r["clave"]))
    return plan, extras, avisos


def cambios_de(plan: list[dict]) -> list[dict]:
    return [p for p in plan if abs(p["actual"] - p["nuevo"]) >= 0.005]


def verificar(conn: sqlite3.Connection, proveedores: list[dict]) -> None:
    """Comprueba que TODOS los planes están como deben en la base."""
    fallos = []
    for pr in proveedores:
        por_id = {r["id"]: r for r in filas_grupo(conn, pr["grupo"])}
        for p in pr["plan"]:
            r = por_id.get(p["id"])
            if r is None:
                fallos.append("%s (%s): ya no existe (id %s)"
                              % (p["nombre"], NOMBRE_GRUPO.get(pr["grupo"], pr["grupo"]), p["id"]))
            elif abs(float(r["price"]) - p["nuevo"]) >= 0.005:
                fallos.append("%s (%s): queda en %s y debería quedar en %s"
                              % (p["nombre"], NOMBRE_GRUPO.get(pr["grupo"], pr["grupo"]),
                                 r["price"], p["nuevo"]))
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


def crear_copia(db: Path, backups_dir: Path, proveedores: list[dict]) -> Path:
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
    # precios de ANTES de todos los proveedores: si no, no se sigue.
    comp = abrir_db(destino, solo_lectura=True)
    try:
        integridad = comp.execute("PRAGMA integrity_check").fetchone()[0]
        if integridad != "ok":
            raise ErrorTarifa("La copia de seguridad no pasa integrity_check: %s" % integridad)
        for pr in proveedores:
            por_id = {r["id"]: r for r in filas_grupo(comp, pr["grupo"])}
            for p in pr["plan"]:
                r = por_id.get(p["id"])
                if r is None or abs(float(r["price"]) - p["actual"]) >= 0.005:
                    raise ErrorTarifa("La copia de seguridad no tiene los precios de antes de %s."
                                      % p["nombre"])
    finally:
        comp.close()
    return destino


def aplicar(db: Path, proveedores: list[dict]) -> None:
    """Una sola transacción para todos los proveedores; si algo falla, nada cambia."""
    conn = abrir_db(db)
    try:
        conn.execute("BEGIN IMMEDIATE")
        for pr in proveedores:
            for p in cambios_de(pr["plan"]):
                cur = conn.execute(
                    "UPDATE products SET price = ? WHERE id = ? AND clave = ?",
                    (p["nuevo"], p["id"], p["clave_db"]),
                )
                if cur.rowcount != 1:
                    raise ErrorTarifa("No se actualizó %s (id %s, filas %s)."
                                      % (p["nombre"], p["id"], cur.rowcount))
        # Se comprueba DENTRO de la transacción, antes de confirmar.
        verificar(conn, proveedores)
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
        verificar(comp, proveedores)
    finally:
        comp.close()


def rutas_por_defecto() -> list[Path]:
    """Todos los tarifas-pan-*.json que estén junto a este script."""
    return sorted(AQUI.glob("tarifas-pan-*.json"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Aplica al asador los precios de venta vigentes del pan "
                    "(Zuaza, Tahona y PanMalato).")
    ap.add_argument("--db", default=str(DB_POR_DEFECTO),
                    help="Base de datos del asador (por defecto %s)" % DB_POR_DEFECTO)
    ap.add_argument("--tarifas", action="append", default=None,
                    help="Fichero de tarifas; se puede repetir (por defecto, todos los "
                         "tarifas-pan-*.json que estén junto a este script)")
    ap.add_argument("--fecha", default=date.today().isoformat(),
                    help="Día con el que se elige la tarifa (AAAA-MM-DD; por defecto, hoy)")
    ap.add_argument("--backups-dir", default="",
                    help="Carpeta de copias (por defecto <carpeta de la base>/backups)")
    ap.add_argument("--dry-run", action="store_true",
                    help="Enseña lo que haría, sin copia, sin transacción y sin tocar la base")
    args = ap.parse_args(argv)

    try:
        fecha = fecha_valida(args.fecha)
        rutas = [Path(x) for x in args.tarifas] if args.tarifas else rutas_por_defecto()
        if not rutas:
            raise ErrorTarifa("No encuentro ningún fichero tarifas-pan-*.json junto a %s "
                              "(o pásalos con --tarifas)." % AQUI)
        db = Path(args.db)
        if not db.is_file():
            raise ErrorTarifa("No encuentro la base de datos del asador: %s" % db)
        backups_dir = Path(args.backups_dir) if args.backups_dir else db.resolve().parent / "backups"

        proveedores = []
        vistos = set()
        for ruta in rutas:
            datos = cargar_tarifas(ruta)
            grupo = grupo_de(datos, ruta)
            if grupo in vistos:
                raise ErrorTarifa("Hay dos ficheros de tarifas para el grupo %r." % grupo)
            vistos.add(grupo)
            proveedores.append({"ruta": ruta, "tarifas": datos, "grupo": grupo})

        print("Tarifas del pan · fecha objetivo %s" % fecha)
        print("  tarifas: %s" % ", ".join(str(p["ruta"].resolve()) for p in proveedores))
        print("  base de datos: %s" % db.resolve())

        lector = abrir_db(db, solo_lectura=True)
        try:
            for pr in proveedores:
                nombre_grupo = NOMBRE_GRUPO.get(pr["grupo"], pr["grupo"])
                try:
                    filas = filas_grupo(lector, pr["grupo"])
                except sqlite3.OperationalError as e:
                    raise ErrorTarifa(
                        "La base no tiene las columnas grupo/clave de panadería (%s). "
                        "¿Es la base del asador? No se toca nada." % e)
                if not filas:
                    raise ErrorTarifa(
                        "La base no tiene productos de %s (category='panaderia', grupo='%s'). "
                        "¿Es la base del asador?" % (nombre_grupo, pr["grupo"]))
                plan, extras, avisos = construir_plan(filas, pr["tarifas"], fecha, pr["grupo"])
                pr["plan"], pr["extras"], pr["avisos"] = plan, extras, avisos
        finally:
            lector.close()

        for pr in proveedores:
            for aviso in pr["avisos"]:
                print("  AVISO: " + aviso)

        total_cambios = sum(len(cambios_de(pr["plan"])) for pr in proveedores)
        total_precios = sum(len(pr["plan"]) for pr in proveedores)

        if not total_cambios:
            print("Sin cambios: los %d precios de venta ya son los de la tarifa vigente el %s."
                  % (total_precios, fecha))
            for pr in proveedores:
                nombre_grupo = NOMBRE_GRUPO.get(pr["grupo"], pr["grupo"])
                print("  [%s] sin cambios: %d precios" % (nombre_grupo, len(pr["plan"])))
                for p in pr["plan"]:
                    print("    %-26s %6.2f €  (%s)" % (p["nombre"], p["actual"], p["clave_db"]))
            return 0

        for pr in proveedores:
            nombre_grupo = NOMBRE_GRUPO.get(pr["grupo"], pr["grupo"])
            cambios = cambios_de(pr["plan"])
            if not cambios:
                print("[%s] Sin cambios: los %d precios ya son los de la tarifa vigente."
                      % (nombre_grupo, len(pr["plan"])))
                continue
            print("[%s] Cambios de precio de VENTA (%d de %d):"
                  % (nombre_grupo, len(cambios), len(pr["plan"])))
            for p in cambios:
                print("  %-26s %5.2f -> %5.2f €  (clave %s · tramo desde %s)"
                      % (p["nombre"], p["actual"], p["nuevo"], p["clave_db"], p["tramo"]["desde"]))
        if args.dry_run:
            print("SIMULACIÓN (--dry-run): no se ha tocado la base ni se ha hecho copia.")
            return 0

        copia = crear_copia(db, backups_dir, proveedores)
        print("Copia de seguridad: %s" % copia)

        aplicar(db, proveedores)
        for pr in proveedores:
            nombre_grupo = NOMBRE_GRUPO.get(pr["grupo"], pr["grupo"])
            cambios = cambios_de(pr["plan"])
            if cambios:
                print("Aplicados %d cambios y verificados los %d precios de %s."
                      % (len(cambios), len(pr["plan"]), nombre_grupo))
                for p in pr["plan"]:
                    print("  %-26s %5.2f €  (%s)" % (p["nombre"], p["nuevo"], p["clave_db"]))
        print("Aplicados %d cambios y verificados los %d precios." % (total_cambios, total_precios))
        return 0
    except ErrorTarifa as e:
        print("ERROR: %s" % e, file=sys.stderr)
        return 1
    except sqlite3.Error as e:
        print("ERROR de SQLite: %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
