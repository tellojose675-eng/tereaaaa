-- Esquema de base de datos SQLite - Yumar Importaciones (Reto 02)

CREATE TABLE IF NOT EXISTS productos (
    sku TEXT PRIMARY KEY,
    nombre TEXT NOT NULL,
    marca TEXT NOT NULL,
    modelo TEXT NOT NULL,
    categoria TEXT NOT NULL,
    precio_unitario REAL NOT NULL,
    moneda TEXT NOT NULL,
    stock_fisico INTEGER NOT NULL,
    stock_reservado INTEGER NOT NULL,
    stock_minimo INTEGER NOT NULL,
    ubicacion TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS zonas_envio (
    zona TEXT PRIMARY KEY,
    palabras_clave TEXT NOT NULL,
    tarifa REAL NOT NULL,
    gratis_desde REAL,
    tiempo_entrega TEXT NOT NULL,
    detalle TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS movimientos_inventario (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha TEXT NOT NULL,
    sku TEXT NOT NULL,
    tipo TEXT NOT NULL,
    cantidad INTEGER NOT NULL,
    documento TEXT NOT NULL,
    responsable TEXT NOT NULL,
    observacion TEXT,
    FOREIGN KEY (sku) REFERENCES productos(sku)
);
