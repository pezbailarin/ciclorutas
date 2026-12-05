#!/usr/bin/env python3
"""Local, offline guard for staged credential files; no secret values printed.
This is deliberately not a replacement for a complete secret scanner.
"""
import os
import re
import subprocess
import sys
from pathlib import PurePosixPath

ALLOWED_DEMO={'demo_assets/carretera-usa.fit','demo_assets/gravel-espana.fit','demo_assets/garmin-edge1050.fit','demo_assets/etxalar.gpx'}
BLOCKED_NAMES={'immich_key','immich_api_key','onelap_key','mobvoi_key','.admin-password','.session-key','.immich-key','.onelap-key','.mobvoi-key'}
BLOCKED_DIRS={'data','backups','fit-history','.venv','__pycache__'}
KEY_ASSIGNMENT=re.compile(rb'''(?im)^[ \t]*(?:export[ \t]+)?(?:IMMICH_(?:API_)?KEY|CARTO_API_KEY|ONELAP_(?:KEY|PASSWORD|TOKEN)|MOBVOI_(?:KEY|PASSWORD|TOKEN)|CICLORUTAS_ADMIN_PASSWORD_HASH)[ \t]*[:=][ \t]*["']?([a-z0-9_./+$=-]{16,})''')
PRIVATE_KEY=re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----')
GITHUB_TOKEN=re.compile(rb'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})\b')


def blocked_path(path):
    if path in ALLOWED_DEMO: return False
    p=PurePosixPath(path);name=p.name.lower()
    return (any(part.lower() in BLOCKED_DIRS or part.lower().startswith(('data-backup-','data-before-restore-')) for part in p.parts[:-1])
            or name in BLOCKED_NAMES or (name.startswith('.env') and name!='.env.example')
            or name.endswith(('.fit','.gpx','.tcx','.sqlite','.sqlite3','.sqlite-wal','.sqlite-shm','.db','.db-wal','.db-shm','.pem','.key','.ini','.zip','.tar.gz','.log')))


def suspicious_content(data):
    if b'\x00' in data[:8192]: return False
    return bool(PRIVATE_KEY.search(data) or GITHUB_TOKEN.search(data) or KEY_ASSIGNMENT.search(data))


def git(*args):
    return subprocess.check_output(['git',*args],stderr=subprocess.DEVNULL)


def main():
    try:
        names=git('diff','--cached','--name-only','--diff-filter=ACMRT','-z').split(b'\x00')
        violations=[]
        for raw in names:
            if not raw: continue
            path=os.fsdecode(raw)
            if blocked_path(path): violations.append((path,'archivo privado'));continue
            # Inspect the staged blob, not the current working tree.
            if int(git('cat-file','-s',':'+path))<=2*1024*1024:
                if suspicious_content(git('cat-file','blob',':'+path)): violations.append((path,'posible credencial'))
        if violations:
            print('Commit bloqueado: revisa los archivos preparados. No se muestran valores de credenciales.',file=sys.stderr)
            for path,reason in violations: print(f'  {path!r}: {reason}',file=sys.stderr)
            print('Retira el archivo del índice con git restore --staged -- RUTA.',file=sys.stderr)
            return 1
    except (OSError,ValueError,subprocess.CalledProcessError):
        print('No se pudo verificar el índice de Git; commit bloqueado.',file=sys.stderr);return 1
    return 0


if __name__=='__main__': sys.exit(main())
