#!/usr/bin/env python3
"""Importa VARI.ZIP (GreenVB) a una base SQLite propia. Solo lectura del backup."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import sqlite3
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

REQUIRED = ["articulos.txt", "eans.txt", "familias.txt", "proveedores.txt",
            "ivas.txt", "secciones.txt", "ofertas.txt", "proveart.txt"]


def clean(v):
    return (v or "").strip()


def num(v):
    v = clean(v)
    if not v:
        return None
    if "," in v:
        v = v.replace(".", "").replace(",", ".")
    try:
        return float(v)
    except ValueError:
        return None


def text(raw: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace")


def rows(z, name):
    raw = z.read(name)
    return list(csv.DictReader(io.StringIO(text(raw)), delimiter=";"))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def importar(zip_path: Path, db_path: Path, schema_path: Path, force=False):
    if not zip_path.is_file():
        raise SystemExit(f"No existe {zip_path}")
    digest = sha256(zip_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.executescript(schema_path.read_text(encoding="utf-8"))
    if not force and con.execute(
        "SELECT 1 FROM sync_runs WHERE source_sha256=?", (digest,)
    ).fetchone():
        print(f"Ya importado: {digest[:12]}")
        con.close()
        return

    with zipfile.ZipFile(zip_path) as z:
        missing = [n for n in REQUIRED if n not in z.namelist()]
        if missing:
            raise SystemExit("Faltan ficheros: " + ", ".join(missing))
        a = rows(z, "articulos.txt")
        e = rows(z, "eans.txt")
        f = rows(z, "familias.txt")
        p = rows(z, "proveedores.txt")
        i = rows(z, "ivas.txt")
        s = rows(z, "secciones.txt")
        o = rows(z, "ofertas.txt")
        pa = rows(z, "proveart.txt")

    with con:
        con.execute("DELETE FROM articulos")
        con.execute("DELETE FROM eans")
        con.execute("DELETE FROM familias")
        con.execute("DELETE FROM proveedores")
        con.execute("DELETE FROM ivas")
        con.execute("DELETE FROM secciones")
        con.execute("DELETE FROM ofertas")
        con.execute("DELETE FROM proveart")

        con.executemany("""INSERT OR REPLACE INTO articulos
          (material,desc_larga,desc_corta,pvp,pvc,unidades_caja,unidades_fraccion,
           proveedor,seccion,iva,unidad_expresion,calculo_uniexp,baja_compra,
           fuente_aprovisionamiento,propietario,ref_proveedor,iconos,de_peso,
           familia,tip_art,imprimir_eti,reca,mlt_pltfm,tipo_provision,bloq_facturacion)
          VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", [
          (clean(r.get("MATERIAL")), clean(r.get("DESC_LARGA")), clean(r.get("DESC_CORTA")),
           num(r.get("PVP")), num(r.get("PVC")), num(r.get("UNIDADES_CAJA")), num(r.get("UNIDADES_FRACCION")),
           clean(r.get("PROVEEDOR")), clean(r.get("SECCION")), clean(r.get("IVA")),
           clean(r.get("UNIDAD_EXPRESION")), clean(r.get("CALCULO_UNIEXP")),
           clean(r.get("BAJA_COMPRA")), clean(r.get("FUENTE_APROVISIO")),
           clean(r.get("PROPIETARIO")), clean(r.get("REF_PROVEEDOR")), clean(r.get("ICONOS")),
           clean(r.get("DE_PESO")), clean(r.get("FAMILIA")), clean(r.get("TIP_ART")),
           clean(r.get("IMPRIMIR_ETI")), num(r.get("RECA")), clean(r.get("MLT_PLTFM")),
           clean(r.get("TIPO_PROVISION")), clean(r.get("BLOQ_FACTURACION")))
          for r in a if clean(r.get("MATERIAL"))])

        con.executemany("INSERT OR REPLACE INTO eans (ean,material) VALUES (?,?)",
          [(clean(r.get("EAN")), clean(r.get("MATERIAL"))) for r in e
           if clean(r.get("EAN")) and clean(r.get("MATERIAL"))])

        con.executemany("""INSERT OR REPLACE INTO familias
          (familia,desc_familia,nivel1,desc_nivel1,nivel2,desc_nivel2,nivel3,desc_nivel3)
          VALUES (?,?,?,?,?,?,?,?)""", [
          (clean(r.get("FAMILIA")), clean(r.get("DESC_FAMILIA")), clean(r.get("NIVEL1")),
           clean(r.get("DESC_NIVEL1")), clean(r.get("NIVEL2")), clean(r.get("DESC_NIVEL2")),
           clean(r.get("NIVEL3")), clean(r.get("DESC_NIVEL3")))
          for r in f if clean(r.get("FAMILIA"))])

        con.executemany("INSERT OR REPLACE INTO proveedores (proveedor,descripcion,autoventa) VALUES (?,?,?)",
          [(clean(r.get("PROVEEDOR")), clean(r.get("DESCRIPCION")), clean(r.get("AUTOVENTA")))
           for r in p if clean(r.get("PROVEEDOR"))])

        con.executemany("INSERT OR REPLACE INTO ivas (iva,descripcion,taxa,taxa_req) VALUES (?,?,?,?)",
          [(clean(r.get("IVA")), clean(r.get("DESCRIPCION")), num(r.get("TAXA")), num(r.get("TAXA_REQ")))
           for r in i if clean(r.get("IVA"))])

        con.executemany("""INSERT OR REPLACE INTO secciones
          (seccion,descripcion,material,propietario,iva,margen,facturable,recargo)
          VALUES (?,?,?,?,?,?,?,?)""", [
          (clean(r.get("SECCION")), clean(r.get("DESCRIPCION")), clean(r.get("MATERIAL")),
           clean(r.get("PROPIETARIO")), clean(r.get("IVA")), num(r.get("MARGEN")),
           clean(r.get("FACTURABLE")), num(r.get("RECARGO")))
          for r in s if clean(r.get("SECCION"))])

        con.executemany("""INSERT INTO ofertas
          (material,validez_ini,validez_fin,pvp,pvc,suboferta) VALUES (?,?,?,?,?,?)""", [
          (clean(r.get("MATERIAL")), clean(r.get("VALIDEZ_INI")), clean(r.get("VALIDEZ_FIN")),
           num(r.get("PVP")), num(r.get("PVC")), clean(r.get("SUBOFERTA")))
          for r in o if clean(r.get("MATERIAL"))])

        con.executemany("INSERT OR REPLACE INTO proveart (material,proveedor,ref_pve) VALUES (?,?,?)",
          [(clean(r.get("MATERIAL")), clean(r.get("PROVEEDOR")), clean(r.get("REF_PVE")))
           for r in pa if clean(r.get("MATERIAL")) and clean(r.get("PROVEEDOR"))])

        con.execute("""INSERT INTO sync_runs
          (source_name,source_sha256,loaded_at,articulos,eans,familias,proveedores,ofertas,proveart)
          VALUES (?,?,?,?,?,?,?,?,?)""",
          (zip_path.name, digest, datetime.now(timezone.utc).isoformat(),
           con.execute("SELECT COUNT(*) FROM articulos").fetchone()[0],
           con.execute("SELECT COUNT(*) FROM eans").fetchone()[0],
           con.execute("SELECT COUNT(*) FROM familias").fetchone()[0],
           con.execute("SELECT COUNT(*) FROM proveedores").fetchone()[0],
           con.execute("SELECT COUNT(*) FROM ofertas").fetchone()[0],
           con.execute("SELECT COUNT(*) FROM proveart").fetchone()[0]))

    print("Importado:", db_path)
    for t in ("articulos", "eans", "familias", "proveedores", "ivas", "secciones", "ofertas", "proveart"):
        print(f"  {t}: {con.execute('SELECT COUNT(*) FROM ' + t).fetchone()[0]}")
    con.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("zip", type=Path)
    ap.add_argument("--db", type=Path, default=Path("malato.db"))
    ap.add_argument("--schema", type=Path, default=Path(__file__).with_name("esquema.sql"))
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    importar(args.zip, args.db, args.schema, args.force)
