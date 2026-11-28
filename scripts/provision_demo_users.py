#!/usr/bin/env python3
"""Server-only demo account provisioning; credentials never enter Git or logs."""
import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from el_valle.auth import provision_demo_users
from el_valle.database import connect, initialize

parser = argparse.ArgumentParser()
parser.add_argument('--database', required=True)
parser.add_argument('--credentials-file', required=True)
parser.add_argument('--mode', required=True, choices=['demo', 'production'])
args = parser.parse_args()
if args.mode != 'demo': raise SystemExit('Las cuentas demo solo se aprovisionan en modo demo.')
connection = connect(args.database); initialize(connection)
created = provision_demo_users(connection); connection.commit(); connection.close()
path = Path(args.credentials_file)
if created:
    path.parent.mkdir(parents=True, exist_ok=True); path.write_text('\n'.join(f'{name}:{password}' for name, password in created.items()) + '\n'); os.chmod(path, 0o600)
print('Cuentas demo listas.' if created else 'Las cuentas demo ya existen; no se sobrescribieron.')
