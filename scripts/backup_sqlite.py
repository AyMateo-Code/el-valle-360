#!/usr/bin/env python3
"""Create and verify a consistent backup; run only on the server."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from el_valle.backups import backup_database

parser = argparse.ArgumentParser()
parser.add_argument('--database', required=True)
parser.add_argument('--destination', required=True)
args = parser.parse_args()
print(backup_database(args.database, args.destination))
