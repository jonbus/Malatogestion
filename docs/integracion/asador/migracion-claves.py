import sqlite3

DB = "/home/malato/app-pedidos/data/app.db"
con = sqlite3.connect(DB)
con.execute("BEGIN IMMEDIATE")

cols = [r[1] for r in con.execute("PRAGMA table_info(products)")]
if "clave" not in cols:
    con.execute("ALTER TABLE products ADD COLUMN clave TEXT")
    print("columna clave creada")
if "activo" not in cols:
    con.execute("ALTER TABLE products ADD COLUMN activo INTEGER NOT NULL DEFAULT 1")
    print("columna activo creada")

claves = {
    "Casero Zuaza": "casero",
    "Barra Casera Zuaza": "barra_casera",
    "Pasas/Nueces Zuaza": "pasas_nueces",
    "Cereales Zuaza": "cereales",
    "Maíz Zuaza": "maiz",
    "Integral Zuaza": "integral",
    "Molde Zuaza": "molde",
    "Txoripan Zuaza": "txoripan_zuaza",
    "Barra": "barra",
    "Txapata Tahona": "txapata",
    "Txapatita Tahona": "txapatita",
    "Cuarto Tahona": "cuarto",
    "Txoripan Tahona": "txoripan_tahona",
    "Mediterránea": "mediterranea",
    "Premiere": "premiere",
    "Baguette": "baguette",
    "Txapata Leña": "txapata_lena",
    "Trainera Cereales": "trainera_cereales",
    "Trainera Maíz": "trainera_maiz",
    "Hogaza Trigo Sartaceno": "hogaza_sartaceno",
}
for nombre, clave in claves.items():
    con.execute(
        "UPDATE products SET clave = ?, activo = 1 WHERE category = 'panaderia' AND name = ?",
        (clave, nombre),
    )
con.commit()
print("--- claves ---")
for row in con.execute(
    "SELECT id, name, grupo, clave, activo FROM products WHERE category = 'panaderia' ORDER BY grupo, id"
):
    print(row)
print("sin clave:", con.execute(
    "SELECT COUNT(*) FROM products WHERE category = 'panaderia' AND (clave IS NULL OR clave = '')"
).fetchone()[0])
con.close()
