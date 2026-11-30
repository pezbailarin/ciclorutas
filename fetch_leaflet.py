"""Fetch pinned Leaflet assets during image build; verify official CSS/JS SHA256."""
from pathlib import Path
from urllib.request import urlopen
import hashlib
import base64

base = 'https://cdn.jsdelivr.net/npm/leaflet@1.9.4/'
root = Path('static/vendor/leaflet')
files = {
    'dist/leaflet.css': 'p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=',
    'dist/leaflet.js': '20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=',
    'dist/images/layers.png': None,
    'dist/images/layers-2x.png': None,
    'dist/images/marker-icon.png': None,
    'dist/images/marker-icon-2x.png': None,
    'dist/images/marker-shadow.png': None,
    'LICENSE': None,
}
for name, expected in files.items():
    target = root / name.removeprefix('dist/')
    if target.is_file():
        data = target.read_bytes()
    else:
        with urlopen(base + name, timeout=40) as response:
            data = response.read(2_000_000)
    if expected and base64.b64encode(hashlib.sha256(data).digest()).decode() != expected:
        raise RuntimeError(f'Leaflet integrity mismatch: {name}')
    if name.endswith('.png') and not data.startswith(b'\x89PNG\r\n\x1a\n'):
        raise RuntimeError(f'Invalid PNG: {name}')
    if not data: raise RuntimeError(f'Empty Leaflet asset: {name}')
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
