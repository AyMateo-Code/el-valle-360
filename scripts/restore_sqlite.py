#!/usr/bin/env python3
"""Guarded restore; the operator must stop El Valle 360 first."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from el_valle.backups import restore_database

parser = argparse.ArgumentParser()
parser.add_argument('--source', required=True)
parser.add_argument('--database', required=True)
parser.add_argument('--service-stopped', action='store_true')
parser.add_argument('--confirm-restore', action='store_true')
args = parser.parse_args()
print(restore_database(args.source, args.database, service_stopped=args.service_stopped, confirmed=args.confirm_restore))
