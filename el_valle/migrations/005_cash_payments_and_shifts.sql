CREATE TABLE cash_shifts (
    id TEXT PRIMARY KEY,
    cashier_username TEXT NOT NULL,
    opening_cash TEXT NOT NULL,
    opened_at TEXT NOT NULL,
    closed_at TEXT,
    counted_cash TEXT,
    closing_note TEXT,
    status TEXT NOT NULL DEFAULT 'abierta' CHECK(status IN ('abierta', 'cerrada'))
);
CREATE UNIQUE INDEX idx_open_cash_shift ON cash_shifts(cashier_username) WHERE status = 'abierta';
CREATE TABLE payments (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES accounts(id),
    shift_id TEXT NOT NULL REFERENCES cash_shifts(id),
    method TEXT NOT NULL CHECK(method IN ('efectivo','qr','transferencia')),
    amount TEXT NOT NULL,
    received_amount TEXT,
    change_amount TEXT NOT NULL DEFAULT '0',
    idempotency_key TEXT NOT NULL UNIQUE,
    cashier_username TEXT NOT NULL,
    created_at TEXT NOT NULL,
    reversed_at TEXT,
    reversed_by TEXT,
    reversal_reason TEXT
);
CREATE INDEX idx_payments_shift ON payments(shift_id, created_at);
