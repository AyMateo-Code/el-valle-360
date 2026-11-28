import sqlite3
from pathlib import Path


SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS ingredients (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    unit TEXT NOT NULL CHECK(unit IN ('g', 'ml', 'unid')),
    stock_quantity INTEGER NOT NULL CHECK(stock_quantity >= 0),
    minimum_quantity INTEGER NOT NULL CHECK(minimum_quantity >= 0),
    unit_cost TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    station TEXT NOT NULL CHECK(station IN ('Cocina', 'Barra')),
    category TEXT NOT NULL CHECK(category IN ('plato', 'bebida')),
    sale_price TEXT NOT NULL,
    official_base_cost TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS recipes (
    product_id TEXT NOT NULL REFERENCES products(id),
    ingredient_id TEXT NOT NULL REFERENCES ingredients(id),
    quantity INTEGER NOT NULL CHECK(quantity > 0),
    PRIMARY KEY(product_id, ingredient_id)
);

CREATE TABLE IF NOT EXISTS supplier_prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ingredient_id TEXT NOT NULL REFERENCES ingredients(id),
    supplier_id TEXT NOT NULL,
    unit_cost TEXT NOT NULL,
    effective_at TEXT NOT NULL,
    note TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    id TEXT PRIMARY KEY,
    visible_number TEXT NOT NULL UNIQUE,
    service_mode TEXT NOT NULL CHECK(service_mode IN ('mesa', 'para_llevar')),
    table_number TEXT,
    status TEXT NOT NULL DEFAULT 'confirmado',
    total TEXT NOT NULL,
    idempotency_key TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id TEXT NOT NULL REFERENCES orders(id),
    product_id TEXT NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK(quantity > 0),
    unit_sale_price TEXT NOT NULL,
    unit_cost_snapshot TEXT NOT NULL,
    station TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pendiente'
);

CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id TEXT NOT NULL REFERENCES orders(id),
    station TEXT NOT NULL CHECK(station IN ('Cocina', 'Barra')),
    status TEXT NOT NULL DEFAULT 'pendiente',
    UNIQUE(order_id, station)
);

CREATE TABLE IF NOT EXISTS inventory_movements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ingredient_id TEXT NOT NULL REFERENCES ingredients(id),
    quantity_delta INTEGER NOT NULL,
    movement_type TEXT NOT NULL,
    reference_type TEXT NOT NULL,
    reference_id TEXT NOT NULL,
    reason TEXT NOT NULL,
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS counts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ingredient_id TEXT NOT NULL REFERENCES ingredients(id),
    expected_quantity INTEGER NOT NULL,
    physical_quantity INTEGER NOT NULL CHECK(physical_quantity >= 0),
    counted_by TEXT NOT NULL,
    counted_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pendiente_revision',
    explanation TEXT
);

CREATE TABLE IF NOT EXISTS authorizations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    action_type TEXT NOT NULL,
    reference_id TEXT NOT NULL,
    authorized_role TEXT NOT NULL CHECK(authorized_role IN ('dueno', 'jefe', 'cajero')),
    authorized_by TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def connect(path):
    database_path = Path(path)
    database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(database_path), isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    connection.execute("PRAGMA busy_timeout = 5000")
    return connection


def initialize(connection):
    connection.executescript(SCHEMA)
