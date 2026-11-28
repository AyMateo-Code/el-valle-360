CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('ADMIN', 'WAITER', 'KITCHEN', 'BAR', 'CASHIER')),
    active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0, 1)),
    created_at TEXT NOT NULL
);

CREATE TABLE auth_sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    csrf_token TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    revoked_at TEXT
);

CREATE TABLE login_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL,
    remote_addr TEXT NOT NULL,
    attempted_at TEXT NOT NULL
);

CREATE INDEX idx_auth_sessions_user ON auth_sessions(user_id, expires_at);
CREATE INDEX idx_login_attempts_window ON login_attempts(username, remote_addr, attempted_at);

ALTER TABLE authorizations RENAME TO authorizations_legacy;
DROP INDEX idx_authorizations_reference;
CREATE TABLE authorizations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    action_type TEXT NOT NULL,
    reference_id TEXT NOT NULL,
    authorized_role TEXT NOT NULL CHECK(authorized_role IN ('dueno', 'jefe', 'cajero', 'ADMIN')),
    authorized_by TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL
);
INSERT INTO authorizations SELECT id, action_type, reference_id, authorized_role, authorized_by, reason, created_at FROM authorizations_legacy;
DROP TABLE authorizations_legacy;
CREATE INDEX idx_authorizations_reference ON authorizations(action_type, reference_id);
