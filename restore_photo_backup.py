#!/usr/bin/env python3
"""Offline rollback of a verified photo-maintenance snapshot (standard library)."""
import argparse
import contextlib
import fcntl
import hashlib
import json
import os
import re
import sqlite3
import tempfile
import zipfile
from pathlib import Path


def digest(raw): return hashlib.sha256(raw).hexdigest()


def rollback(data, archive, apply=False):
    """Restore only existing photos which still match the optimized derivative.

    Stop the service and run a complete backup before applying. Never extract
    arbitrary paths from the archive or restore deleted/edited photos.
    """
    data=Path(data); archive=Path(archive)
    if not (data/'map.sqlite').is_file(): raise ValueError('No existe map.sqlite')
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None: raise ValueError('Copia de fotos dañada')
        manifest=json.loads(z.read('manifest.json')); seen=set(); members=set()
        if not isinstance(manifest,list): raise ValueError('Manifiesto inválido')
        for item in manifest:
            kind,key,member=item['kind'],item['key'],item['member']
            if kind not in ('poi','bike','avatar') or not isinstance(key,str) or not key or (kind,key) in seen or member in members or not re.fullmatch(r'originales/\d{6}\.bin',member): raise ValueError('Entrada inválida')
            if kind=='poi' and (Path(key).name!=key or key in ('.','..')): raise ValueError('Nombre inválido')
            if kind=='avatar' and key!='avatar': raise ValueError('Avatar inválido')
            if not all(re.fullmatch(r'[0-9a-f]{64}',item[k]) for k in ('sha256','new_sha256')) or digest(z.read(member))!=item['sha256']: raise ValueError('Suma de verificación inválida')
            seen.add((kind,key)); members.add(member)
        stats={'restorable':0,'restored':0,'unchanged':0,'skipped':0}
        with (data/'.photo-backup.lock').open('a+b') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            with contextlib.closing(sqlite3.connect(data/'map.sqlite',timeout=15)) as c, c:
                for item in manifest:
                    kind,key=item['kind'],item['key']; original=z.read(item['member']); path=None
                    if kind=='poi':
                        path=data/'photos'/key
                        if not c.execute('SELECT 1 FROM poi WHERE photo=?',(key,)).fetchone() or not path.is_file() or path.is_symlink(): stats['skipped']+=1; continue
                        current=path.read_bytes()
                    else:
                        row=c.execute('SELECT photo FROM bikes WHERE id=?',(key,)).fetchone() if kind=='bike' else c.execute("SELECT value FROM user_settings WHERE key='avatar'").fetchone()
                        if not row or not isinstance(row[0],bytes): stats['skipped']+=1; continue
                        current=row[0]
                    sha=digest(current)
                    if sha==item['sha256']: stats['unchanged']+=1; continue
                    if sha!=item['new_sha256']: stats['skipped']+=1; continue
                    stats['restorable']+=1
                    if not apply: continue
                    if path:
                        fd,temp=tempfile.mkstemp(prefix='.restore-photo-',dir=path.parent)
                        try:
                            with os.fdopen(fd,'wb') as f: f.write(original)
                            os.replace(temp,path)
                        finally:
                            if os.path.exists(temp): os.unlink(temp)
                    else:
                        q='UPDATE bikes SET photo=? WHERE id=? AND photo=?' if kind=='bike' else 'UPDATE user_settings SET value=? WHERE key=? AND value=?'
                        if c.execute(q,(original,key,current)).rowcount!=1: stats['skipped']+=1; continue
                    stats['restored']+=1
        return stats


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path);parser.add_argument('--apply',action='store_true',help='Aplicar tras detener Ciclorutas y hacer backup completo')
    args=parser.parse_args(); data=Path(__file__).resolve().parent/'data'
    if args.apply:
        print('Antes de continuar: ejecuta ./backup.sh y docker compose stop ciclorutas. Solo se recuperarán imágenes que sigan coincidiendo con la versión optimizada.')
        if input('Escribe RESTAURAR para continuar: ')!='RESTAURAR': return
    result=rollback(data,args.archive,args.apply)
    print(('Restauración' if args.apply else 'Simulación sin cambios')+': '+json.dumps(result,ensure_ascii=False))


if __name__=='__main__': main()
