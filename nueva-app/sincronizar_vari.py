#!/usr/bin/env python3
"""Pasarela de solo lectura: busca el último VARI.ZIP en GreenVB y lo importa."""
from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importar_vari import importar  # noqa: E402

SHARE = "//192.168.1.49/Greenvb"
SMB_DIR = "backup/Variaciones"
DIR_RE = re.compile(r"^\s*(\d{14})\s+D\s+")


def smb(args: list[str], check=True):
    cmd = ["smbclient", SHARE, "-N", *args]
    return subprocess.run(cmd, text=True, capture_output=True, check=check)


def ultima_variacion() -> tuple[str, str]:
    p = smb(["-c", f"cd {SMB_DIR}; ls"])
    carpetas = [m.group(1) for line in p.stdout.splitlines() if (m := DIR_RE.match(line))]
    if not carpetas:
        raise SystemExit("No hay carpetas de variaciones en GreenVB")
    return max(carpetas), f"{SMB_DIR}/{max(carpetas)}/VARI.ZIP"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path("/opt/malato-nuevo"))
    args = ap.parse_args()
    root = args.root
    incoming = root / "datos" / "incoming"
    backups = root / "datos" / "backups"
    incoming.mkdir(parents=True, exist_ok=True)
    backups.mkdir(parents=True, exist_ok=True)

    try:
        carpeta, remoto = ultima_variacion()
    except Exception as e:
        print(f"No se pudo consultar GreenVB: {e}", file=sys.stderr)
        return 1
    print(f"Última variación: {carpeta}")
    tmp = incoming / f"{carpeta}-VARI.ZIP"
    p = smb(["-c", f"get {remoto} {tmp}"], check=False)
    if p.returncode != 0 or not tmp.is_file():
        print("No se pudo descargar VARI.ZIP: " + (p.stderr or p.stdout)[:300], file=sys.stderr)
        return 1

    digest = sha256(tmp)
    archivo = backups / f"VARI-{carpeta}.zip"
    if archivo.exists() and sha256(archivo) == digest:
        print("El backup ya está archivado.")
    else:
        shutil.copy2(tmp, archivo)
        print(f"Archivado: {archivo}")

    try:
        importar(archivo, root / "datos" / "malato.db", root / "scripts" / "esquema.sql")
    finally:
        tmp.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
