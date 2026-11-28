CREATE TABLE restaurant_tables (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    label TEXT NOT NULL UNIQUE,
    active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0, 1))
);

CREATE TABLE accounts (
    id TEXT PRIMARY KEY,
    table_id INTEGER REFERENCES restaurant_tables(id),
    service_mode TEXT NOT NULL CHECK(service_mode IN ('mesa', 'para_llevar')),
    waiter_username TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'abierta' CHECK(status IN ('abierta', 'pendiente_cobro', 'pagada')),
    payment_requested_at TEXT,
    created_at TEXT NOT NULL,
    closed_at TEXT
);
CREATE UNIQUE INDEX idx_open_account_per_table ON accounts(table_id) WHERE table_id IS NOT NULL AND status IN ('abierta', 'pendiente_cobro');
CREATE INDEX idx_accounts_status ON accounts(status, created_at);

ALTER TABLE orders ADD COLUMN account_id TEXT REFERENCES accounts(id);
ALTER TABLE orders ADD COLUMN waiter_username TEXT;
ALTER TABLE orders ADD COLUMN order_note TEXT;
CREATE INDEX idx_orders_account ON orders(account_id, created_at);
