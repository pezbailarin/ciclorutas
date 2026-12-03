"""Local diagnostics and bounded, explicit photo maintenance; no external calls."""
import datetime
import hashlib
import io
import json
import os
import shutil
import threading
import time
import uuid
import zipfile
from pathlib import Path
from PIL import Image
from limits import MAX_IMAGE_PIXELS, MAX_UPLOAD_IMAGE_BYTES
from photo_service import jpeg, atomic_write

SIZES = {'poi': (1920,1920), 'bike': (800,600), 'avatar': (512,512)}


def optimized(raw, kind):
    if len(raw)>MAX_UPLOAD_IMAGE_BYTES:
        raise ValueError('Imagen supera el límite de lectura')
    with Image.open(io.BytesIO(raw)) as im:
        if im.width*im.height>MAX_IMAGE_PIXELS: raise ValueError('Imagen supera el límite de píxeles')
        width,height=im.size
        if im.getexif().get(274) in (5,6,7,8): width,height=height,width
        if im.format=='JPEG' and width<=SIZES[kind][0] and height<=SIZES[kind][1] and len(raw)<=1024*1024:
            return None
    result=jpeg(io.BytesIO(raw),SIZES[kind],85)
    with Image.open(io.BytesIO(result)) as im:
        im.load()
        if im.format!='JPEG' or im.width>SIZES[kind][0] or im.height>SIZES[kind][1]: raise ValueError('Resultado inválido')
    return result if len(result)<len(raw) else None


def digest(raw): return hashlib.sha256(raw).hexdigest()


class SystemService:
    def __init__(self,data,db,photo_lock,version,logger,backup_dir=None):
        self.data=Path(data); self.db=db; self.photo_lock=photo_lock; self.version=version; self.logger=logger
        self.backup_dir=Path(backup_dir or os.environ.get('CICLORUTAS_BACKUP_STATUS_DIR','/backups'))
        self.started=time.monotonic()
        self.lock=threading.Lock(); self.state={'running':False,'phase':'idle'}

    def entries(self):
        with self.db() as c:
            names=[r[0] for r in c.execute("SELECT DISTINCT photo FROM poi WHERE COALESCE(photo,'')!=''")]
            bikes=[r[0] for r in c.execute('SELECT id FROM bikes WHERE photo IS NOT NULL AND length(photo)>0')]
            avatar=c.execute("SELECT 1 FROM user_settings WHERE key='avatar' AND length(value)>0").fetchone()
        return [('poi',n) for n in names]+[('bike',n) for n in bikes]+([('avatar','avatar')] if avatar else [])

    def read(self,kind,key):
        if kind=='poi':
            if not key or Path(key).name!=key or key in ('.','..'): raise ValueError('Nombre inválido')
            p=self.data/'photos'/key
            if p.is_symlink(): raise ValueError('Enlace no permitido')
            with p.open('rb') as f: return f.read(MAX_UPLOAD_IMAGE_BYTES+1)
        with self.db() as c:
            row=c.execute('SELECT substr(photo,1,?) FROM bikes WHERE id=?',(MAX_UPLOAD_IMAGE_BYTES+1,key)).fetchone() if kind=='bike' else c.execute("SELECT substr(value,1,?) FROM user_settings WHERE key='avatar'",(MAX_UPLOAD_IMAGE_BYTES+1,)).fetchone()
        if not row or not isinstance(row[0],bytes): raise ValueError('Imagen no disponible')
        return row[0]

    def replace(self,kind,key,old,new):
        # Caller holds the same lock as POI writes and host backups. Blob updates
        # additionally compare the old bytes in SQL to avoid racing profile edits.
        if kind=='poi':
            with self.db() as c:
                if not c.execute('SELECT 1 FROM poi WHERE photo=?',(key,)).fetchone(): return False
            if self.read(kind,key)!=old: return False
            atomic_write(self.data/'photos'/key,new); return True
        with self.db() as c:
            q='UPDATE bikes SET photo=? WHERE id=? AND photo=?' if kind=='bike' else 'UPDATE user_settings SET value=? WHERE key=? AND value=?'
            return c.execute(q,(new,key,old)).rowcount==1

    def status(self):
        with self.lock: return dict(self.state)

    def update(self,**kw):
        with self.lock: self.state.update(kw)

    def diagnostics(self):
        disk=shutil.disk_usage(self.data)
        folders={}
        for name in ('photos','fits','history','imports','photo-optimization-backups'):
            p=self.data/name; count=total=0
            if p.is_dir():
                for f in p.iterdir():
                    try:
                        if f.is_file() and not f.is_symlink(): count+=1; total+=f.stat().st_size
                    except OSError: continue
            folders[name]={'files':count,'bytes':total}
        with self.db() as c:
            counts={t:c.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('route_summary','route_overview','cache','poi','bikes')}
            blobs=c.execute('SELECT COALESCE(sum(length(photo)),0),count(photo) FROM bikes').fetchone()
            avatar=c.execute("SELECT length(value) FROM user_settings WHERE key='avatar'").fetchone()
            counts['photo_bytes']=folders['photos']['bytes']+blobs[0]+(avatar[0] if avatar else 0)
        backups=[]
        for p in self.backup_dir.glob('ciclorutas-backup-*.tar.gz'):
            try:
                if p.is_file() and not p.is_symlink(): backups.append({'name':p.name,'bytes':p.stat().st_size,'mtime':p.stat().st_mtime})
            except OSError: continue
        backups.sort(key=lambda x:x['name'],reverse=True)
        last_success=None
        try:
            marker=json.loads((self.backup_dir/'.last-success.json').read_text())
            if any(b['name']==marker['name'] for b in backups):
                age=max(0,int(time.time()-float(marker['completed'])))
                last_success={'name':marker['name'],'age_seconds':age,'stale':age>36*3600}
        except (OSError,ValueError,TypeError,KeyError,OverflowError): pass
        db_bytes=0
        for p in (self.data/'map.sqlite',self.data/'map.sqlite-wal',self.data/'map.sqlite-shm'):
            try: db_bytes+=p.stat().st_size
            except FileNotFoundError: pass
        return {'version':self.version,'uptime_seconds':int(time.monotonic()-self.started),'disk':{'total':disk.total,'free':disk.free},'folders':folders,'database_bytes':db_bytes,'counts':counts,'backups':backups[:7],'backup_count':len(backups),'last_success':last_success,'backup_visible':self.backup_dir.is_dir(),'job':self.status()}

    def start(self,action):
        if action not in ('analyze','optimize'): raise ValueError('Operación inválida')
        with self.lock:
            if self.state['running']: return False
            self.state={'running':True,'phase':'analyzing','action':action,'total':0,'processed':0,'candidates':0,'saved':0,'errors':0,'optimized':0,'skipped':0,'bytes_before':0,'estimated':0}
        threading.Thread(target=self.run,args=(action,),daemon=True).start(); return True

    def run(self,action):
        folder=self.data/'photo-optimization-backups'; tmp=None
        try:
            entries=self.entries(); self.update(total=len(entries)); candidates=[]; before=estimate=errors=0
            for i,(kind,key) in enumerate(entries,1):
                try:
                    with self.photo_lock(): raw=self.read(kind,key)
                    before+=len(raw); new=optimized(raw,kind)
                    if new is not None: candidates.append((kind,key,digest(raw),len(raw),digest(new))); estimate+=len(raw)-len(new)
                except Exception as exc:
                    errors+=1; self.logger.warning('event=photo_maintenance_read_failed kind=%s error=%s',kind,type(exc).__name__)
                self.update(processed=i,candidates=len(candidates),bytes_before=before,estimated=estimate,errors=errors)
            if action=='analyze' or not candidates:
                self.update(phase='done'); return
            self.update(phase='backup',processed=0,total=len(candidates))
            # Dedicated reversible snapshot of affected photos only, no credentials.
            folder.mkdir(mode=0o700,exist_ok=True)
            if shutil.disk_usage(folder).free < sum(x[3] for x in candidates)+16*1024*1024: raise OSError('Espacio insuficiente para la copia')
            target=folder/('fotos-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:8]+'.zip'); tmp=target.with_suffix('.tmp')
            manifest=[]
            with zipfile.ZipFile(tmp,'x',compression=zipfile.ZIP_STORED) as z:
                for i,(kind,key,sha,_,new_sha) in enumerate(candidates,1):
                    with self.photo_lock(): raw=self.read(kind,key)
                    if digest(raw)!=sha: raise ValueError('Una fotografía cambió durante el análisis; vuelve a intentarlo')
                    member=f'originales/{i:06d}.bin'; z.writestr(member,raw); manifest.append({'kind':kind,'key':key,'sha256':sha,'new_sha256':new_sha,'member':member})
                    self.update(processed=i)
                z.writestr('manifest.json',json.dumps(manifest,ensure_ascii=False))
            with zipfile.ZipFile(tmp) as z:
                if z.testzip() is not None: raise OSError('Copia de fotos inválida')
                for item in manifest:
                    if digest(z.read(item['member']))!=item['sha256']: raise OSError('Copia de fotos inválida')
            os.chmod(tmp,0o600); os.replace(tmp,target); tmp=None
            self.update(phase='optimizing',processed=0,backup=target.name)
            saved=changed=skipped=0
            for i,item in enumerate(manifest,1):
                kind,key=item['kind'],item['key']
                try:
                    with self.photo_lock(): raw=self.read(kind,key)
                    if digest(raw)!=item['sha256']: skipped+=1
                    else:
                        new=optimized(raw,kind)
                        if new is None or digest(new)!=item['new_sha256']: skipped+=1
                        else:
                            with self.photo_lock(): ok=self.replace(kind,key,raw,new)
                            if ok: saved+=len(raw)-len(new); changed+=1
                            else: skipped+=1
                except Exception as exc:
                    errors+=1; self.logger.warning('event=photo_maintenance_write_failed kind=%s error=%s',kind,type(exc).__name__)
                self.update(processed=i,saved=saved,optimized=changed,errors=errors,skipped=skipped)
            self.update(phase='done')
        except Exception as exc:
            self.logger.warning('event=photo_maintenance_failed error=%s',type(exc).__name__)
            self.update(phase='failed',error='No se pudo completar la operación. Las fotos ya modificadas conservan su copia previa.')
        finally:
            try:
                if tmp is not None: tmp.unlink(missing_ok=True)
            finally: self.update(running=False)
