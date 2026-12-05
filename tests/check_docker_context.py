"""Preflight for this repository's explicit root-file COPY allowlist.

Docker remains the authority for directory trees and general ignore patterns.
"""
from pathlib import Path
import shlex
import sys


def check(root):
    rules = (root / '.dockerignore').read_text().splitlines()
    if '*' not in rules:
        raise ValueError('Se esperaba la lista de inclusión explícita de .dockerignore')
    allowed = {r[1:] for r in rules if r.startswith('!')}
    errors = []
    for line in (root / 'Dockerfile').read_text().splitlines():
        if not line.startswith('COPY '):
            continue
        for source in shlex.split(line)[1:-1]:
            path = root / source
            if not path.exists():
                errors.append(f'COPY: no existe {source}')
            elif path.is_file() and '/' not in source and source not in allowed:
                errors.append(f'COPY: falta !{source} en .dockerignore')
    return errors


if __name__ == '__main__':
    errors = check(Path(__file__).resolve().parents[1])
    if errors:
        print('\n'.join(errors), file=sys.stderr)
        sys.exit(1)
    print('COPY: archivos fuente y lista de inclusión coherentes')
