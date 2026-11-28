"""Consistent SQLite backup and deliberately guarded restore helpers."""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


class BackupError(RuntimeError):
    pass


def verify_database(path):
    with sqlite3.connect(f'file:{Path(path).resolve()}?mode=ro', uri=True) as connection:
        result = connection.execute('PRAGMA integrity_check').fetchone()[0]
    if result != 'ok':
        raise BackupError(f'La integridad SQLite no es válida: {result}')


def backup_database(source, destination_directory, label='backup'):
    source, destination_directory = Path(source), Path(destination_directory)
    if not source.is_file():
        raise BackupError('La base de origen no existe.')
    destination_directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    destination_directory.chmod(0o700)
    timestamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    destination = destination_directory / f'{label}-{timestamp}.db'
    if destination.exists():
        raise BackupError('El destino de respaldo ya existe.')
    try:
        with sqlite3.connect(str(source)) as origin, sqlite3.connect(str(destination)) as copy:
            origin.backup(copy)
        destination.chmod(0o600)
        verify_database(destination)
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    return destination


def restore_database(source, destination, *, service_stopped=False, confirmed=False):
    """Restore only after two explicit acknowledgements from an operator."""
    source, destination = Path(source), Path(destination)
    if not confirmed or not service_stopped:
        raise BackupError('La restauración exige --confirm-restore y --service-stopped.')
    if not source.is_file() or not destination.is_file():
        raise BackupError('La base de origen o destino no existe.')
    verify_database(source)
    recovery = backup_database(destination, destination.parent, label='pre-restore')
    temporary = destination.with_suffix(destination.suffix + '.restore-tmp')
    temporary.unlink(missing_ok=True)
    with sqlite3.connect(str(source)) as origin, sqlite3.connect(str(temporary)) as copy:
        origin.backup(copy)
    temporary.chmod(0o600)
    verify_database(temporary)
    os.replace(temporary, destination)
    return recovery
