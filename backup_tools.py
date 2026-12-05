#!/usr/bin/env python3
"""Local backup/restore, Python standard library only. Run as the service UID."""
import contextlib
import re
import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
from activity_storage import activity_name, files as original_files

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
BACKUPS = ROOT / 'backups'
PATTERN = 'ciclorutas-backup-*.tar.gz'
KEEP = 7


def stamp():
    return datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def photo_names(path):
    with contextlib.closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)) as db:
        if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
            raise ValueError('SQLite no supera integrity_check')
        names = {r[0] for r in db.execute("SELECT photo FROM poi WHERE photo IS NOT NULL AND photo != ''")}
        if any(not isinstance(n,str) or Path(n).name != n or n in ('.','..') for n in names):
            raise ValueError('Nombre de foto inválido en SQLite')
        return names


@contextlib.contextmanager
def exclusive(path):
    with path.open('a+b') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def verify_extract(archive, dest):
    """Extract only regular files with exact allowed paths; reject duplicates and traversal."""
    with tarfile.open(archive, 'r:gz') as tar:
        seen = set()
        for m in tar:
            p = Path(m.name)
            if not m.isfile() or m.name in seen or not (m.name in ('manifest.json','data/map.sqlite') or (len(p.parts)==3 and p.parts[:2]==('data','imports') and re.fullmatch(r'[0-9a-f]{64}--[\w. -]+\.(fit|gpx|tcx)',p.name) and m.name=='data/imports/'+p.name) or (len(p.parts)==3 and p.parts[0]=='data' and p.parts[1] in ('fits','history') and activity_name(p.name) and m.name=='/'.join(p.parts)) or (len(p.parts)==3 and p.parts[:2]==('data','photos') and p.name not in ('.','..') and m.name=='data/photos/'+p.name)):
                raise ValueError(f'Entrada no permitida: {m.name}')
            seen.add(m.name)
            target = dest / p
            target.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(m) as src, target.open('xb') as out:
                shutil.copyfileobj(src,out)
    manifest = json.loads((dest/'manifest.json').read_text())
    if manifest.get('format') not in (1,2):
        raise ValueError('Formato de copia desconocido')
    if manifest['format']==1 and not any(n.startswith(('data/fits/','data/history/')) for n in seen):
        print('AVISO: formato anterior a 3.6.3; puede no incluir actividades externas.',file=sys.stderr)
    files = manifest['sha256']
    if set(files) != seen - {'manifest.json'}:
        raise ValueError('Contenido distinto del manifiesto')
    for name, expected in files.items():
        if digest(dest/name) != expected:
            raise ValueError(f'Hash incorrecto: {name}')
    names = photo_names(dest/'data/map.sqlite')
    missing = manifest.get('missing_photos', [])
    if not isinstance(missing,list) or any(not isinstance(n,str) for n in missing) or len(set(missing)) != len(missing) or not set(missing) <= names:
        raise ValueError('Lista de fotos ausentes inválida')
    if {n for n in files if not n.startswith(('data/imports/','data/fits/','data/history/'))} != {'data/map.sqlite'} | {'data/photos/'+n for n in names-set(missing)}:
        raise ValueError('Las fotos no coinciden con SQLite')
    if missing: print(f'ADVERTENCIA: copia con {len(missing)} fotos ausentes: '+', '.join(missing),file=sys.stderr)
    (dest/'data/photos').mkdir(exist_ok=True)
    return len(names)-len(missing)


def backup():
    if not (DATA/'map.sqlite').is_file():
        raise FileNotFoundError('No existe data/map.sqlite')
    final = BACKUPS / f'ciclorutas-backup-{stamp()}.tar.gz'
    with tempfile.TemporaryDirectory(dir=BACKUPS,prefix='.backup-') as tmp:
        stage = Path(tmp)/'snapshot'
        photos = stage/'data/photos'; photos.mkdir(parents=True)
        target = stage/'data/map.sqlite'
        print('Creando copia consistente de SQLite, fotografías y actividades…',flush=True)
        missing = []
        with exclusive(DATA/'.photo-backup.lock'):
            with contextlib.closing(sqlite3.connect((DATA/'map.sqlite').as_uri()+'?mode=ro',uri=True,timeout=30)) as src, contextlib.closing(sqlite3.connect(target)) as dst:
                src.backup(dst, pages=256, sleep=.05)
                dst.execute('PRAGMA journal_mode=DELETE')
            names = photo_names(target)
            for name in sorted(names):
                src = DATA/'photos'/name
                if not src.is_file() or src.is_symlink():
                    missing.append(name)
                    print(f'ADVERTENCIA: foto referenciada ausente o inválida: {name}',file=sys.stderr)
                    continue
                # Images are immutable; link under lock, compress after releasing it.
                try: os.link(src,photos/name)
                except OSError: shutil.copy2(src,photos/name)
            if (DATA/'imports').exists():
                imported = stage/'data/imports'; imported.mkdir()
                for src in (DATA/'imports').iterdir():
                    if src.is_file() and not src.is_symlink() and re.fullmatch(r'[0-9a-f]{64}--[\w. -]+\.(fit|gpx|tcx)',src.name):
                        before=digest(src); shutil.copy2(src,imported/src.name)
                        if digest(imported/src.name)!=before or digest(src)!=before: raise ValueError(f'Original cambiado: {src.name}')
            for kind in ('fits','history'):
                folder=stage/'data'/kind; folder.mkdir()
                for src in original_files(DATA/kind):
                    # No hard links: verify a detached copy of each original.
                    before=digest(src); shutil.copy2(src,folder/src.name)
                    if digest(folder/src.name)!=before or digest(src)!=before: raise ValueError(f'Original cambiado: {src.name}')
        # Only the detached snapshot is modified, outside the photo lock.
        with contextlib.closing(sqlite3.connect(target)) as dst:
            tables = {r[0] for r in dst.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            with dst:
                if 'onelap_config' in tables:
                    # No credential ciphertext or encryption key in portable backups.
                    dst.execute('PRAGMA secure_delete=ON')
                    dst.execute('UPDATE onelap_config SET credentials=NULL')
                for table in ('cache','route_overview','route_summary','fit_hash','activity_fingerprints','mobvoi_intervals'):
                    if table in tables: dst.execute('DELETE FROM '+table)
            dst.execute('VACUUM')
        files = {str(p.relative_to(stage)):digest(p) for p in (stage/'data').rglob('*') if p.is_file()}
        (stage/'manifest.json').write_text(json.dumps({'format':2,'created':datetime.datetime.now(datetime.timezone.utc).isoformat(),'sha256':files,'missing_photos':missing},indent=2))
        archive = Path(tmp)/'backup.tar.gz'
        with tarfile.open(archive,'w:gz',compresslevel=3) as tar:
            for name in ['manifest.json',*sorted(files)]:tar.add(stage/name,arcname=name,recursive=False)
        check = Path(tmp)/'verify';check.mkdir()
        count = verify_extract(archive,check)
        archive.chmod(0o600);os.replace(archive,final)
    print(f'Copia verificada: {final} ({count} fotos)')
    for old in sorted(BACKUPS.glob(PATTERN),reverse=True)[KEEP:]:
        old.unlink();print(f'Copia antigua eliminada: {old.name}')
    external_copy(final)
    if not missing:
        # Publish only after successful verification and configured external copy.
        marker=BACKUPS/'.last-success.json'
        with tempfile.NamedTemporaryFile(mode='w',dir=BACKUPS,delete=False) as f:
            json.dump({'name':final.name,'completed':datetime.datetime.now(datetime.timezone.utc).timestamp()},f)
            temp=Path(f.name)
        os.replace(temp,marker)
    if missing: print(f'Copia realizada con advertencias: {len(missing)} fotos ausentes',file=sys.stderr)
    else: print('Copia correcta.')


def backup_setting(key):
    if key in os.environ: return os.environ[key].strip()
    env = ROOT/'.env'
    if env.is_file():
        for line in env.read_text().splitlines():
            k, sep, value = line.strip().partition('=')
            if sep and k.strip()==key:
                value = value.strip()
                if len(value)>=2 and value[0]==value[-1] and value[0] in ('\"', "'"): value=value[1:-1]
                return value
    return ''


def external_copy(archive):
    mount_value = backup_setting('BACKUP_EXTERNAL_MOUNT')
    dest_value = backup_setting('BACKUP_EXTERNAL_DIR')
    if not mount_value and not dest_value: return
    # A local verified backup survives all external failures.
    if not mount_value or not dest_value: raise ValueError('Copia local válida; configurar BACKUP_EXTERNAL_MOUNT y BACKUP_EXTERNAL_DIR')
    mount = Path(mount_value).resolve(); dest = Path(dest_value).resolve()
    if mount == Path('/') or not mount.is_mount() or not dest.is_relative_to(mount) or dest == mount:
        raise ValueError('Copia local válida; destino externo no montado o fuera del montaje configurado')
    dest.mkdir(parents=True,exist_ok=True)
    if not mount.is_mount() or dest.stat().st_dev != mount.stat().st_dev:
        raise ValueError('Copia local válida; montaje externo no disponible')
    # Hold an open directory FD so writes cannot fall back to the system disk
    # if the mount disappears after validation (Linux host).
    fd = os.open(dest,os.O_RDONLY | os.O_DIRECTORY)
    try:
        anchored = Path(f'/proc/self/fd/{fd}')
        if os.fstat(fd).st_dev != mount.stat().st_dev or not mount.is_mount(): raise ValueError('Montaje externo cambiado')
        temp = anchored/('.'+archive.name+'.tmp')
        try:
            shutil.copy2(archive,temp)
            if digest(temp)!=digest(archive): raise ValueError('Hash incorrecto en copia externa')
            os.replace(temp,anchored/archive.name)
        finally: temp.unlink(missing_ok=True)
        for old in sorted(anchored.glob(PATTERN),reverse=True)[KEEP:]: old.unlink()
        print(f'Copia externa verificada: {dest/archive.name}')
    finally: os.close(fd)


def compose(*args):
    subprocess.run(['docker','compose',*args],cwd=ROOT,check=True)


def restore():
    archives=sorted(BACKUPS.glob(PATTERN),reverse=True)
    if not archives: raise ValueError('No hay copias en backups/')
    print('Se verificará la copia, se detendrá Ciclorutas y se sustituirá data/.\nLa carpeta actual se conservará íntegra en backups/.\nSe restauran los originales incluidos en la copia. Las copias anteriores a 3.6.3 pueden no contener los FIT externos. Endurain, Immich y .env no se modifican. Deberás vincular Onelap e Immich nuevamente (Immich puede recuperar la configuración heredada si sigue en .env).')
    for i,p in enumerate(archives,1): print(f'{i}. {p.name} ({p.stat().st_size/1048576:.1f} MiB)')
    choice=input('Número de copia (Enter cancela): ').strip()
    if not choice:return
    if not choice.isdigit() or not 1<=int(choice)<=len(archives):raise ValueError('Selección inválida')
    with tempfile.TemporaryDirectory(dir=ROOT,prefix='.restore-') as tmp:
        stage=Path(tmp);count=verify_extract(archives[int(choice)-1],stage)
        print(f'Copia verificada, {count} fotos.')
        if input('Escribe RESTAURAR para continuar: ').strip()!='RESTAURAR':return
        previous=BACKUPS/f'data-before-restore-{stamp()}'
        compose('stop','ciclorutas')
        moved=False; installed=False
        try:
            if DATA.exists():DATA.rename(previous);moved=True
            (stage/'data').rename(DATA);installed=True
            compose('up','-d','--no-deps','ciclorutas')
        except BaseException:
            # Do not overwrite the original; leave it recoverable even if Docker fails.
            if installed:
                try:compose('stop','ciclorutas')
                except Exception:
                    print(f'No se pudo detener el servicio; datos previos en {previous}',file=sys.stderr);raise
                DATA.rename(BACKUPS/f'data-failed-restore-{stamp()}')
            if moved:previous.rename(DATA)
            try:compose('up','-d','--no-deps','ciclorutas')
            except Exception:pass
            raise
        print(f'Restauración instalada. Datos anteriores: {previous}' if moved else 'Restauración instalada.')
        print('Comprueba docker compose ps y la interfaz; el arranque no garantiza todavía estado healthy.')


def main():
    os.umask(0o077)
    BACKUPS.mkdir(exist_ok=True)
    if len(sys.argv)!=2 or sys.argv[1] not in ('backup','restore'):
        raise ValueError('Uso: backup.sh o restore.sh')
    with exclusive(BACKUPS/'.maintenance.lock'):
        (backup if sys.argv[1]=='backup' else restore)()


if __name__=='__main__':
    try:main()
    except (Exception,KeyboardInterrupt) as e:
        print(f'Operación interrumpida: {e}',file=sys.stderr);sys.exit(1)
