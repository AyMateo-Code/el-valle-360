"""Persistent session authentication and deny-by-default authorization."""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from werkzeug.security import check_password_hash, generate_password_hash

ROLES = {'ADMIN', 'WAITER', 'KITCHEN', 'BAR', 'CASHIER'}
SESSION_HOURS = 12
LOGIN_WINDOW_MINUTES = 15
LOGIN_MAX_ATTEMPTS = 5


def now():
    return datetime.now(timezone.utc)


def token_hash(value):
    return hashlib.sha256(value.encode()).hexdigest()


def create_user(connection, username, password, role, active=True):
    if role not in ROLES:
        raise ValueError('Rol inválido.')
    connection.execute(
        'INSERT INTO users (username, password_hash, role, active, created_at) VALUES (?, ?, ?, ?, ?)',
        (username, generate_password_hash(password), role, int(active), now().isoformat()),
    )


def provision_demo_users(connection):
    """Create missing demo identities and return one-time generated credentials."""
    accounts = {'admin_demo': 'ADMIN', 'mesero_demo': 'WAITER', 'cocina_demo': 'KITCHEN', 'barra_demo': 'BAR', 'caja_demo': 'CASHIER'}
    created = {}
    for username, role in accounts.items():
        if connection.execute('SELECT 1 FROM users WHERE username = ?', (username,)).fetchone() is None:
            password = secrets.token_urlsafe(18)
            create_user(connection, username, password, role)
            created[username] = password
    return created


def configure_demo_users(connection):
    """MVP-only fixed credentials; never call this in production."""
    accounts = {'admin': 'ADMIN', 'mesero': 'WAITER', 'cocina': 'KITCHEN', 'barra': 'BAR', 'caja': 'CASHIER'}
    for username, role in accounts.items():
        row = connection.execute('SELECT id FROM users WHERE username = ?', (username,)).fetchone()
        if row:
            connection.execute('UPDATE users SET password_hash = ?, role = ?, active = 1 WHERE id = ?', (generate_password_hash('123'), role, row['id']))
        else:
            create_user(connection, username, '123', role)
    connection.commit()


def _locked(connection, username, remote_addr):
    since = (now() - timedelta(minutes=LOGIN_WINDOW_MINUTES)).isoformat()
    return connection.execute(
        'SELECT COUNT(*) FROM login_attempts WHERE username = ? AND remote_addr = ? AND attempted_at >= ?',
        (username, remote_addr, since),
    ).fetchone()[0] >= LOGIN_MAX_ATTEMPTS


def authenticate(connection, username, password, remote_addr):
    username = str(username or '').strip()
    if not username or _locked(connection, username, remote_addr):
        return None
    user = connection.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
    valid = user is not None and user['active'] and check_password_hash(user['password_hash'], str(password or ''))
    if not valid:
        connection.execute('INSERT INTO login_attempts (username, remote_addr, attempted_at) VALUES (?, ?, ?)', (username, remote_addr, now().isoformat()))
        return None
    connection.execute('DELETE FROM login_attempts WHERE username = ? AND remote_addr = ?', (username, remote_addr))
    return dict(user)


def create_session(connection, user_id):
    raw = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(24)
    expires = now() + timedelta(hours=SESSION_HOURS)
    connection.execute(
        'INSERT INTO auth_sessions (token_hash, user_id, csrf_token, expires_at, created_at) VALUES (?, ?, ?, ?, ?)',
        (token_hash(raw), user_id, csrf, expires.isoformat(), now().isoformat()),
    )
    return raw, csrf


def current_session(connection, raw_token):
    if not raw_token:
        return None
    row = connection.execute(
        '''SELECT s.token_hash, s.csrf_token, s.expires_at, u.id, u.username, u.role, u.active
           FROM auth_sessions s JOIN users u ON u.id = s.user_id
           WHERE s.token_hash = ? AND s.revoked_at IS NULL''', (token_hash(raw_token),)
    ).fetchone()
    if row is None or not row['active'] or row['expires_at'] <= now().isoformat():
        return None
    return dict(row)


def revoke_session(connection, raw_token):
    if raw_token:
        connection.execute('UPDATE auth_sessions SET revoked_at = ? WHERE token_hash = ?', (now().isoformat(), token_hash(raw_token)))
