"""Install only pinned, integrity-checked npm distribution files at build time.
Hashes cross-checked against OpenStreetMap's published yarn.lock.
No npm execution, lifecycle hooks, or untrusted archive extraction.
"""
import base64
import hashlib
import hmac
import io
from pathlib import Path
import tarfile
from urllib.request import urlopen

ROOT = Path('static/vendor/maplibre')
PACKAGES = (
    ('https://registry.npmjs.org/maplibre-gl/-/maplibre-gl-4.7.1.tgz',
     'lgL7XpIwsgICiL82ITplfS7IGwrB1OJIw/pCvprDp2dhmSSEBgmPzYRvwYYYvJGJD7fxUv1Tvpih4nZ6VrLuaA==',
     {'dist/maplibre-gl.js': 'maplibre-gl.js', 'dist/maplibre-gl.css': 'maplibre-gl.css'}, 'maplibre-gl'),
    ('https://registry.npmjs.org/@maplibre/maplibre-gl-leaflet/-/maplibre-gl-leaflet-0.1.3.tgz',
     '9+hp1PSJcxuuj5/Zta9zbQ8+ZvN4doWXPtlY7ikNtUZY1VbkamY0uTqzHp9kxRPqpgeKGrI7MjzXvwzU88wWCw==',
     {'leaflet-maplibre-gl.js': 'leaflet-maplibre-gl.js'}, 'maplibre-gl-leaflet'),
)
LIMIT = 40 * 1024 * 1024

def install(url, expected, files, name):
    with urlopen(url, timeout=90) as response:
        data = response.read(LIMIT + 1)
    actual = base64.b64encode(hashlib.sha512(data).digest()).decode('ascii')
    if len(data) > LIMIT or not hmac.compare_digest(actual, expected):
        raise RuntimeError(f'Integridad SHA-512 incorrecta: {name}')
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
        assets = {}
        for source, target in files.items():
            member = archive.getmember('package/' + source)
            if not member.isfile() or not 0 < member.size <= LIMIT:
                raise RuntimeError(f'Archivo inválido: {source}')
            assets[target] = archive.extractfile(member).read()
        for member in archive.getmembers():
            if member.isfile() and member.name.lower().startswith(('package/license', 'package/notice')) and '/' not in member.name[8:]:
                assets[name + '-' + Path(member.name).name] = archive.extractfile(member).read()
    ROOT.mkdir(parents=True, exist_ok=True)
    for target, content in assets.items():
        (ROOT / target).write_bytes(content)
    print(f'{name}: SHA-512 verificado; recursos locales instalados.')

if __name__ == '__main__':
    for package in PACKAGES:
        install(*package)
