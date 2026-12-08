import sqlite3

DB = "/home/malato/app-pedidos/data/app.db"
con = sqlite3.connect(DB)
con.execute("BEGIN IMMEDIATE")

cols = [r[1] for r in con.execute("PRAGMA table_info(products)")]
if "grupo" not in cols:
    con.execute("ALTER TABLE products ADD COLUMN grupo TEXT NOT NULL DEFAULT 'varios'")
    print("columna grupo creada")

nuevos = [
    ("Molde Zuaza", 3.65, "zuaza"),
    ("Txoripan Zuaza", 1.85, "zuaza"),
    ("Txapatita Tahona", 1.10, "tahona"),
    ("Cuarto Tahona", 1.20, "tahona"),
    ("Txoripan Tahona", 1.80, "tahona"),
]
for nombre, precio, grupo in nuevos:
    cur = con.execute(
        "INSERT OR IGNORE INTO products (name, price, category, grupo) VALUES (?, ?, ?, ?)",
        (nombre, precio, "panaderia", grupo),
    )
    print(nombre, "insertado" if cur.rowcount else "ya existía")

con.execute("UPDATE products SET grupo = 'varios' WHERE category = 'panaderia'")
con.execute("UPDATE products SET grupo = 'zuaza' WHERE category = 'panaderia' AND name LIKE '% Zuaza'")
con.execute(
    "UPDATE products SET grupo = 'tahona' WHERE category = 'panaderia' "
    "AND name IN ('Barra', 'Txapata Tahona', 'Txapatita Tahona', 'Cuarto Tahona', 'Txoripan Tahona')"
)
con.commit()

print("--- panaderia ---")
for row in con.execute(
    "SELECT id, name, price, grupo FROM products WHERE category = 'panaderia' ORDER BY grupo, id"
):
    print(row)

print("--- conteo ---")
for row in con.execute(
    "SELECT grupo, COUNT(*) FROM products WHERE category = 'panaderia' GROUP BY grupo"
):
    print(row)

con.close()
