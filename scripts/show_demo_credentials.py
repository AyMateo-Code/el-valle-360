#!/usr/bin/env python3
"""Explicit server operator command for the locally stored demo credentials."""
import argparse
from pathlib import Path
parser = argparse.ArgumentParser(); parser.add_argument('--credentials-file', required=True)
path = Path(parser.parse_args().credentials_file)
if not path.is_file(): raise SystemExit('No existe un archivo de credenciales demo.')
print(path.read_text(), end='')
