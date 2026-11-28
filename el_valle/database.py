"""SQLite connection and deterministic, verified schema migrations."""

from __future__ import annotations

import hashlib
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


MIGRATIONS_DIR = Path(__file__).with_name('migrations')
REQUIRED_V1_COLUMNS = {
    'ingredients': {'id', 'name', 'unit', 'stock_quantity', 'minimum_quantity', 'unit_cost'},
    'products': {'id', 'name', 'station', 'category', 'sale_price', 'official_base_cost'},
    'recipes': {'product_id', 'ingredient_id', 'quantity'},
    'supplier_prices': {'id', 'ingredient_id', 'supplier_id', 'unit_cost', 'effective_at', 'note'},
    'orders': {'id', 'visible_number', 'service_mode', 'table_number', 'status', 'total', 'idempotency_key', 'created_at'},
    'order_items': {'id', 'order_id', 'product_id', 'quantity', 'unit_sale_price', 'unit_cost_snapshot', 'station', 'status'},
    'tickets': {'id', 'order_id', 'station', 'status'},
    'inventory_movements': {'id', 'ingredient_id', 'quantity_delta', 'movement_type', 'reference_type', 'reference_id', 'reason', 'actor', 'created_at'},
    'counts': {'id', 'ingredient_id', 'expected_quantity', 'physical_quantity', 'counted_by', 'counted_at', 'status', 'explanation'},
    'authorizations': {'id', 'action_type', 'reference_id', 'authorized_role', 'authorized_by', 'reason', 'created_at'},
}
REQUIRED_V2_COLUMNS = {'counts': {'expected_movement_id', 'reviewed_at', 'reviewed_by'}}


class MigrationError(RuntimeError):
    pass


def connect(path):
    database_path = Path(path)
    database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(database_path), isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute('PRAGMA foreign_keys = ON')
    connection.execute('PRAGMA journal_mode = WAL')
    connection.execute('PRAGMA busy_timeout = 5000')
    return connection


def migration_files(directory=MIGRATIONS_DIR):
    files = sorted(Path(directory).glob('[0-9][0-9][0-9]_*.sql'))
    versions = [path.name.split('_', 1)[0] for path in files]
    if len(versions) != len(set(versions)):
        raise MigrationError('Existen versiones de migración duplicadas.')
    return [(path.name.split('_', 1)[0], path) for path in files]


def _schema_columns(connection, table):
    return {row['name'] for row in connection.execute(f'PRAGMA table_info({table})')}


def _table_names(connection):
    return {row['name'] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}


def verify_migration_requirements(connection, version):
    required = REQUIRED_V1_COLUMNS if version == '001' else REQUIRED_V2_COLUMNS if version == '002' else {}
    tables = _table_names(connection)
    for table, columns in required.items():
        if table not in tables or not columns.issubset(_schema_columns(connection, table)):
            return False
    if version == '001':
        foreign_keys = connection.execute('PRAGMA foreign_keys').fetchone()[0]
        return foreign_keys == 1
    return True


def _checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _execute_sql(connection, source):
    statement = ''
    for line in source.splitlines(keepends=True):
        statement += line
        if sqlite3.complete_statement(statement):
            if statement.strip():
                connection.execute(statement)
            statement = ''
    if statement.strip():
        raise MigrationError('La migración contiene una sentencia SQL incompleta.')


def _ensure_migration_table(connection):
    connection.execute(
        '''CREATE TABLE IF NOT EXISTS schema_migrations (
               version TEXT PRIMARY KEY,
               checksum TEXT NOT NULL,
               applied_at TEXT NOT NULL,
               adoption TEXT NOT NULL CHECK(adoption IN ('applied', 'verified_legacy'))
           )'''
    )


def _adopt_verified_legacy_schema(connection, files):
    if connection.execute('SELECT COUNT(*) FROM schema_migrations').fetchone()[0]:
        return
    existing = _table_names(connection) - {'schema_migrations', 'sqlite_sequence'}
    if not existing:
        return
    initial = next(((version, path) for version, path in files if version == '001'), None)
    if initial is None or not verify_migration_requirements(connection, '001'):
        raise MigrationError('La base heredada no coincide con los requisitos de la migración inicial; no se adoptó.')
    version, path = initial
    connection.execute(
        'INSERT INTO schema_migrations (version, checksum, applied_at, adoption) VALUES (?, ?, ?, ?)',
        (version, _checksum(path), datetime.now(timezone.utc).isoformat(), 'verified_legacy'),
    )


def initialize(connection, migrations_directory=MIGRATIONS_DIR):
    """Apply numbered migrations or safely adopt a compatible legacy schema."""
    files = migration_files(migrations_directory)
    if not files:
        raise MigrationError('No se encontraron migraciones SQL.')
    connection.execute('BEGIN IMMEDIATE')
    try:
        _ensure_migration_table(connection)
        _adopt_verified_legacy_schema(connection, files)
        applied = {row['version']: row for row in connection.execute('SELECT * FROM schema_migrations')}
        for version, path in files:
            checksum = _checksum(path)
            if version in applied:
                if applied[version]['checksum'] != checksum:
                    raise MigrationError(f'La migración {version} cambió después de aplicarse.')
                if not verify_migration_requirements(connection, version):
                    raise MigrationError(f'La migración registrada {version} no coincide con el esquema actual.')
                continue
            _execute_sql(connection, path.read_text())
            if not verify_migration_requirements(connection, version):
                raise MigrationError(f'La migración {version} terminó sin cumplir sus requisitos.')
            connection.execute(
                'INSERT INTO schema_migrations (version, checksum, applied_at, adoption) VALUES (?, ?, ?, ?)',
                (version, checksum, datetime.now(timezone.utc).isoformat(), 'applied'),
            )
        connection.execute('COMMIT')
    except Exception:
        connection.execute('ROLLBACK')
        raise


def migration_status(connection):
    _ensure_migration_table(connection)
    return [dict(row) for row in connection.execute('SELECT * FROM schema_migrations ORDER BY version')]
