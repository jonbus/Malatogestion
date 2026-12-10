PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=OFF;

CREATE TABLE IF NOT EXISTS sync_runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source_name TEXT NOT NULL,
  source_sha256 TEXT NOT NULL,
  loaded_at TEXT NOT NULL,
  articulos INTEGER NOT NULL,
  eans INTEGER NOT NULL,
  familias INTEGER NOT NULL,
  proveedores INTEGER NOT NULL,
  ofertas INTEGER NOT NULL,
  proveart INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS articulos (
  material TEXT PRIMARY KEY,
  desc_larga TEXT,
  desc_corta TEXT,
  pvp REAL,
  pvc REAL,
  unidades_caja REAL,
  unidades_fraccion REAL,
  proveedor TEXT,
  seccion TEXT,
  iva TEXT,
  unidad_expresion TEXT,
  calculo_uniexp TEXT,
  baja_compra TEXT,
  fuente_aprovisionamiento TEXT,
  propietario TEXT,
  ref_proveedor TEXT,
  iconos TEXT,
  de_peso TEXT,
  familia TEXT,
  tip_art TEXT,
  imprimir_eti TEXT,
  reca REAL,
  mlt_pltfm TEXT,
  tipo_provision TEXT,
  bloq_facturacion TEXT
);
CREATE INDEX IF NOT EXISTS idx_articulos_desc ON articulos(desc_larga);
CREATE INDEX IF NOT EXISTS idx_articulos_familia ON articulos(familia);
CREATE INDEX IF NOT EXISTS idx_articulos_proveedor ON articulos(proveedor);
CREATE INDEX IF NOT EXISTS idx_articulos_ean ON articulos(material);

CREATE TABLE IF NOT EXISTS eans (
  ean TEXT NOT NULL,
  material TEXT NOT NULL,
  PRIMARY KEY (ean, material)
);
CREATE INDEX IF NOT EXISTS idx_eans_material ON eans(material);
CREATE INDEX IF NOT EXISTS idx_eans_ean ON eans(ean);

CREATE TABLE IF NOT EXISTS familias (
  familia TEXT PRIMARY KEY,
  desc_familia TEXT,
  nivel1 TEXT,
  desc_nivel1 TEXT,
  nivel2 TEXT,
  desc_nivel2 TEXT,
  nivel3 TEXT,
  desc_nivel3 TEXT
);

CREATE TABLE IF NOT EXISTS proveedores (
  proveedor TEXT PRIMARY KEY,
  descripcion TEXT,
  autoventa TEXT
);

CREATE TABLE IF NOT EXISTS ivas (
  iva TEXT PRIMARY KEY,
  descripcion TEXT,
  taxa REAL,
  taxa_req REAL
);

CREATE TABLE IF NOT EXISTS secciones (
  seccion TEXT PRIMARY KEY,
  descripcion TEXT,
  material TEXT,
  propietario TEXT,
  iva TEXT,
  margen REAL,
  facturable TEXT,
  recargo REAL
);

CREATE TABLE IF NOT EXISTS ofertas (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  material TEXT NOT NULL,
  validez_ini TEXT,
  validez_fin TEXT,
  pvp REAL,
  pvc REAL,
  suboferta TEXT
);
CREATE INDEX IF NOT EXISTS idx_ofertas_material ON ofertas(material);

CREATE TABLE IF NOT EXISTS proveart (
  material TEXT NOT NULL,
  proveedor TEXT NOT NULL,
  ref_pve TEXT,
  PRIMARY KEY (material, proveedor)
);
