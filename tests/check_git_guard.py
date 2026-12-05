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
