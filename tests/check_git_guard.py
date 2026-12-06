"""Offline regression checks for local repository protection."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from git_guard import blocked_path, ALLOWED_DEMO

for name in ('.admin-password', '.session-key', '.immich-key', '.onelap-key', '.mobvoi-key'):
    assert blocked_path(name), name
    assert blocked_path('other/' + name), name
for name in ALLOWED_DEMO:
    assert not blocked_path(name), name
print('Git: secretos internos protegidos y ejemplos públicos permitidos')

# Public examples must be present in a clean clone and not excluded by Git.
import shutil
import subprocess
import tempfile
root = Path(__file__).resolve().parents[1]
for name in sorted(ALLOWED_DEMO):
    path = root / name
    assert path.is_file() and path.stat().st_size > 0, f'Falta ejemplo público: {name}'
if shutil.which('git'):
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['git','init','-q',tmp], check=True)
        shutil.copyfile(root/'.gitignore', Path(tmp)/'.gitignore')
        for name in sorted(ALLOWED_DEMO):
            r = subprocess.run(['git','-C',tmp,'check-ignore','--no-index','-q',name])
            assert r.returncode == 1, f'Git: ejemplo excluido o comprobación fallida: {name}'
        r = subprocess.run(['git','-C',tmp,'check-ignore','--no-index','-q','actividad-privada.fit'])
        assert r.returncode == 0, 'Git: FIT privados sin protección'
print('Distribución: ejemplos públicos presentes y excepciones Git correctas')
