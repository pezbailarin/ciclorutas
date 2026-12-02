"""Names and verified, non-destructive migration of original activities."""
import hashlib
import os
import shutil
import tempfile
from pathlib import Path


def activity_name(name):
    return (isinstance(name,str) and 0 < len(name.encode('utf-8')) <= 255
            and name not in ('.','..') and not name.startswith('.')
            and '/' not in name and '\\' not in name
            and not any(ord(c)<32 or ord(c)==127 for c in name)
            and Path(name).suffix.lower() in ('.fit','.gpx','.tcx'))


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def files(folder):
    if not folder.exists(): return []
    if not folder.is_dir() or folder.is_symlink(): raise ValueError(f'Carpeta inválida: {folder}')
    result=[]
    for p in sorted(folder.iterdir()):
        if p.name.startswith('.') or p.suffix.lower() not in ('.fit','.gpx','.tcx'): continue
        if not activity_name(p.name) or not p.is_file() or p.is_symlink():
            raise ValueError(f'Original no válido: {p}')
        result.append(p)
    return result


def migrate(sources, data):
    """Keep filenames and original source ordering; no DB writes or source deletes."""
    plan=[]
    for source, kind in sources:
        if kind not in ('fits','history'): raise ValueError('Origen desconocido')
        dest=data/kind
        if dest.is_symlink(): raise ValueError('Destino enlazado')
        dest.mkdir(parents=True,exist_ok=True)
        for p in files(source):
            target=dest/p.name; sha=digest(p)
            if target.is_symlink() or (target.exists() and (not target.is_file() or digest(target)!=sha)):
                raise ValueError(f'Conflicto, no se sobrescribe: {target}')
            plan.append((p,target,sha))
    copied=0
    for p,target,sha in plan:
        if not target.exists():
            fd,tmp=tempfile.mkstemp(prefix='.migrate-',dir=target.parent)
            try:
                with os.fdopen(fd,'wb') as out, p.open('rb') as src:
                    shutil.copyfileobj(src,out);out.flush();os.fsync(out.fileno())
                if digest(Path(tmp))!=sha or digest(p)!=sha: raise ValueError(f'Original cambiado: {p}')
                os.link(tmp,target);copied+=1  # no overwrite even with concurrent writer
            finally: Path(tmp).unlink(missing_ok=True)
        if digest(target)!=sha or digest(p)!=sha: raise ValueError(f'Verificación fallida: {p}')
    return len(plan),copied
