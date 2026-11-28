#!/usr/bin/env python3
"""Remote-only candidate-image smoke test. It never mounts production data or publishes a port."""
import argparse
import subprocess
import sys
import time

parser = argparse.ArgumentParser()
parser.add_argument('--image', required=True)
args = parser.parse_args()
paths = ('/', '/api/health', '/static/css/tokens.css', '/static/css/base.css', '/static/css/components.css', '/static/css/layouts.css', '/static/css/reconciliation.css', '/static/js/app.js')
program = '''import urllib.request
paths = %r
for path in paths:
    response = urllib.request.urlopen('http://127.0.0.1:8080' + path)
    if response.status != 200:
        raise SystemExit(path + ' returned ' + str(response.status))
    print(path, response.headers.get_content_type())
''' % (paths,)
name = 'el-valle-asset-check'
subprocess.run(['docker', 'rm', '-f', name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
try:
    subprocess.run(['docker', 'run', '-d', '--rm', '--name', name, '--network', 'none', '-e', 'EL_VALLE_MODE=demo', '-e', 'EL_VALLE_DATABASE=/data/check.db', args.image], check=True)
    for _ in range(15):
        health = subprocess.run(['docker', 'inspect', '-f', '{{.State.Health.Status}}', name], capture_output=True, text=True, check=True).stdout.strip()
        if health == 'healthy':
            break
        time.sleep(1)
    else:
        raise SystemExit('El contenedor candidato no alcanzó estado healthy.')
    subprocess.run(['docker', 'exec', name, 'python', '-c', program], check=True)
finally:
    subprocess.run(['docker', 'rm', '-f', name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
