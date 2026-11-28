CREATE TABLE table_sessions (
    id TEXT PRIMARY KEY,
    table_id INTEGER NOT NULL REFERENCES restaurant_tables(id),
    status TEXT NOT NULL CHECK(status IN ('ocupada', 'pagada_presentes', 'pendiente_limpieza', 'liberada')),
    opened_by TEXT NOT NULL,
    opened_at TEXT NOT NULL,
    closed_at TEXT,
    closing_note TEXT
);
CREATE UNIQUE INDEX idx_active_table_session ON table_sessions(table_id) WHERE status != 'liberada';
CREATE INDEX idx_table_sessions_table ON table_sessions(table_id, opened_at DESC);

ALTER TABLE accounts ADD COLUMN table_session_id TEXT REFERENCES table_sessions(id);

-- Existing paid accounts are historical and deliberately do not imply that a
-- table remains occupied.  Open/pending accounts are the only evidence that
-- can safely be migrated into an active physical occupancy session.
INSERT INTO table_sessions (id, table_id, status, opened_by, opened_at)
SELECT 'legacy-table-' || a.table_id,
       a.table_id,
       'ocupada',
       'migracion_006',
       MIN(a.created_at)
FROM accounts a
WHERE a.table_id IS NOT NULL AND a.status IN ('abierta', 'pendiente_cobro')
GROUP BY a.table_id;
UPDATE accounts
SET table_session_id = 'legacy-table-' || table_id
WHERE table_id IS NOT NULL AND status IN ('abierta', 'pendiente_cobro');
CREATE INDEX idx_accounts_table_session ON accounts(table_session_id, created_at);

CREATE TABLE blind_count_sessions (
    id TEXT PRIMARY KEY,
    status TEXT NOT NULL CHECK(status IN ('abierta', 'finalizada', 'cancelada')),
    assigned_to TEXT NOT NULL,
    created_by TEXT NOT NULL,
    station TEXT,
    parent_session_id TEXT REFERENCES blind_count_sessions(id),
    created_at TEXT NOT NULL,
    finalized_at TEXT,
    note TEXT
);
CREATE INDEX idx_blind_count_sessions_assignee ON blind_count_sessions(assigned_to, status, created_at DESC);

CREATE TABLE blind_count_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL REFERENCES blind_count_sessions(id),
    ingredient_id TEXT NOT NULL REFERENCES ingredients(id),
    expected_quantity INTEGER NOT NULL,
    expected_movement_id INTEGER NOT NULL,
    physical_quantity INTEGER,
    observation TEXT,
    submitted_by TEXT,
    submitted_at TEXT,
    count_id INTEGER REFERENCES counts(id),
    UNIQUE(session_id, ingredient_id)
);
CREATE INDEX idx_blind_count_items_session ON blind_count_items(session_id, id);
