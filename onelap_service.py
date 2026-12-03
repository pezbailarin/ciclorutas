"""Optional Onelap integration; credentials never leave the server except for login."""
import contextlib
import hashlib
import fcntl
import json
import os
import threading
import time
import tempfile
from pathlib import Path
from cryptography.fernet import Fernet, InvalidToken
import onelap_client as client
from activity_storage import activity_name
from limits import MAX_ACTIVITY_BYTES

INTERVALS=(5,15,30,60,360,1440)
DEFAULT={'auto':True,'interval':15,'startup':True,'last_attempt':0,'last_success':0,'last_full':0,
         'region':None,'result':{},'error':None}
RECENT=30*86400
FULL_PERIOD=7*86400

class Busy(Exception): pass
class NotLinked(Exception): pass

class OnelapService:
    def __init__(self,data,fits,history,db,photo_lock,invalidate):
        self.data=Path(data);self.fits=Path(fits);self.history=Path(history)
        self.db=db;self.photo_lock=photo_lock;self.invalidate=invalidate
        self.lock=threading.Lock();self.wake=threading.Event();self.state_lock=threading.RLock()
        self.pending=None;self.running=False;self.started=time.time();self.first=True
        with db() as c:
            c.execute('CREATE TABLE IF NOT EXISTS onelap_config (id INTEGER PRIMARY KEY CHECK(id=1), settings TEXT NOT NULL, credentials BLOB)')
            c.execute('INSERT OR IGNORE INTO onelap_config VALUES (1,?,NULL)',(json.dumps(DEFAULT),))

    @staticmethod
    def _roadbook_table(c):
        c.execute("""CREATE TABLE IF NOT EXISTS onelap_roadbooks (
            account TEXT NOT NULL, digest TEXT NOT NULL, route_id TEXT NOT NULL,
            revision INTEGER NOT NULL, state TEXT NOT NULL, nid TEXT, sent REAL NOT NULL,
            PRIMARY KEY(account,digest))""")

    @staticmethod
    def _roadbook_account(uid,region):
        return hashlib.sha256((str(region)+':'+str(uid)).encode()).hexdigest()

    @staticmethod
    def _roadbook_route(c,rid):
        row=c.execute('SELECT r.name,r.description,r.revision,v.geometry FROM planned_routes r JOIN planned_route_revisions v ON v.route_id=r.id AND v.revision=r.revision WHERE r.id=? AND r.deleted=0',(rid,)).fetchone()
        if row is None: raise ValueError('Ruta no disponible')
        # Hash only the ordered geometry, not descriptive changes or local IDs.
        points=json.loads(row[3])
        digest=hashlib.sha256(json.dumps([[p[:3] for p in seg] for seg in points],separators=(',',':')).encode()).hexdigest()
        return row,points,digest

    def roadbook_status(self,rid):
        settings,secret=self._read()
        try: cred=self._decode(secret)
        except NotLinked: return {'state':'unlinked'}
        account=self._roadbook_account(cred['uid'],settings['region'])
        with self.db() as c:
            self._roadbook_table(c)
            row,points,digest=self._roadbook_route(c,rid)
            existing=c.execute('SELECT state,nid FROM onelap_roadbooks WHERE account=? AND digest=?',(account,digest)).fetchone()
            if existing: return {'state':existing[0],'nid':existing[1]}
            previous=c.execute('SELECT nid,state FROM onelap_roadbooks WHERE account=? AND route_id=? ORDER BY sent DESC LIMIT 1',(account,rid)).fetchone()
            return {'state':('modified' if previous[1]=='sent' else 'uncertain_previous') if previous else 'ready','nid':previous[0] if previous else None}

    def send_roadbook(self,rid,revision,name):
        import planned_gpx
        with self.exclusive():
            settings,secret=self._read();cred=self._decode(secret)
            with self.db() as c:
                self._roadbook_table(c)
                row,points,digest=self._roadbook_route(c,rid)
                if revision!=row[2] or name!=row[0]: raise ValueError('La ruta ha cambiado. Vuelve a abrir la ficha.')
                # Generate a navigation-only GPX with the current catalogue name.
                raw=planned_gpx.export(row[0],row[1],points)
                if len(raw)>20*1024*1024: raise ValueError('GPX supera el límite de OnelapFit (20 MiB)')
                planned_gpx.parse(raw,'route.gpx')
            token,uid,region=client.login(cred['account'],cred['password'])
            if str(uid)!=str(cred['uid']) or str(region)!=str(settings['region']): raise ValueError('Cuenta o región cambiada. Vuelve a vincular OnelapFit.')
            account=self._roadbook_account(uid,region)
            with self.db() as c:
                old=c.execute('SELECT state,nid FROM onelap_roadbooks WHERE account=? AND digest=?',(account,digest)).fetchone()
                if old:
                    if old[0]=='sent': return {'state':'sent','nid':old[1],'duplicate':True}
                    raise ValueError('Envío anterior sin confirmar. Comprueba OnelapFit; no se repetirá automáticamente.')
            client.roadbook_gpx(uid,token,region,raw,save=False)
            with self.db() as c:
                c.execute('BEGIN IMMEDIATE')
                current,_,current_digest=self._roadbook_route(c,rid)
                if current_digest!=digest or current[2]!=revision or current[0]!=name: raise ValueError('La ruta ha cambiado durante la validación')
                c.execute('INSERT INTO onelap_roadbooks VALUES (?,?,?,?,?,?,?)',(account,digest,rid,revision,'uncertain',None,time.time()))
            # Persist the reservation before the only remote write. A timeout,
            # crash or missing nid must not trigger another creation.
            nid=client.roadbook_gpx(uid,token,region,raw,save=True)
            with self.db() as c:
                c.execute("UPDATE onelap_roadbooks SET state='sent',nid=? WHERE account=? AND digest=?",(nid,account,digest))
            return {'state':'sent','nid':nid,'duplicate':False}

    def _read(self):
        with self.db() as c:
            row=c.execute('SELECT settings,credentials FROM onelap_config WHERE id=1').fetchone()
        return {**DEFAULT,**json.loads(row[0])},row[1]

    def _write(self,settings,secret):
        with self.db() as c:
            c.execute('UPDATE onelap_config SET settings=?, credentials=? WHERE id=1',(json.dumps(settings),secret))

    def _cipher(self,create=False):
        path=self.data/'.onelap-key'
        if create and not path.exists():
            try:
                fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
                with os.fdopen(fd,'wb') as f: f.write(Fernet.generate_key());f.flush();os.fsync(f.fileno())
            except FileExistsError: pass
        if path.is_symlink(): raise ValueError('Clave no válida')
        return Fernet(path.read_bytes().strip())

    def _decode(self,secret):
        if not secret: raise NotLinked('Vincula la cuenta primero')
        try: return json.loads(self._cipher().decrypt(secret))
        except (InvalidToken,OSError,ValueError): raise NotLinked('Vuelve a vincular la cuenta') from None

    @contextlib.contextmanager
    def exclusive(self):
        if not self.lock.acquire(blocking=False): raise Busy('Hay una operación de Onelap en curso')
        try:
            with (self.data/'.onelap-sync.lock').open('a+b') as f:
                try: fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
                except BlockingIOError: raise Busy('Hay una operación de Onelap en curso') from None
                yield
        finally: self.lock.release()

    @staticmethod
    def credentials(body):
        a,p=body.get('account'),body.get('password')
        if not isinstance(a,str) or not isinstance(p,str) or not a.strip() or not p or len(a)>254 or len(p)>1024:
            raise ValueError('Introduce la cuenta y la contraseña de Onelap')
        return a.strip(),p

    def test(self,body):
        with self.exclusive():
            if body.get('account') or body.get('password'):
                a,p=self.credentials(body)
            else:
                _,secret=self._read();creds=self._decode(secret);a,p=creds['account'],creds['password']
            _,_,region=client.login(a,p)
            return {'ok':True,'region':region}

    def save(self,body):
        auto,startup,interval=body.get('auto'),body.get('startup'),body.get('interval')
        if type(auto) is not bool or type(startup) is not bool or type(interval) is not int or interval not in INTERVALS:
            raise ValueError('Configuración de sincronización inválida')
        with self.exclusive(),self.state_lock:
            if self.pending is not None: raise Busy('Hay una sincronización pendiente')
            settings,secret=self._read()
            new=bool(body.get('account') or body.get('password'))
            if new:
                a,p=self.credentials(body)
                _,uid,region=client.login(a,p)
                secret=self._cipher(create=True).encrypt(json.dumps({'account':a,'password':p,'uid':uid}).encode())
                settings={**DEFAULT,'region':region}
            else: self._decode(secret)
            settings.update(auto=auto,startup=startup,interval=interval)
            self._write(settings,secret)
            if new and auto: self.pending=True
            self.wake.set()
        return self.status()

    def unlink(self):
        with self.exclusive(),self.state_lock:
            settings,_=self._read()
            self.pending=None
            self._write({**DEFAULT,'auto':settings['auto'],'interval':settings['interval'],'startup':settings['startup']},None)
            self.wake.set()
        return self.status()

    def request_sync(self,full=False):
        with self.state_lock:
            _,secret=self._read();self._decode(secret)
            if self.running or self.pending is not None or self.lock.locked(): raise Busy('Hay una operación de Onelap en curso')
            self.pending=bool(full);self.wake.set()
        return self.status()

    def status(self):
        with self.state_lock:
            settings,secret=self._read();linked=False;account=None;missing_key=False
            if secret:
                try:
                    cred=self._decode(secret);linked=True
                    a=cred['account'];account=a[:1]+'•••'+('@'+a.split('@',1)[1] if '@' in a else '')
                except NotLinked: missing_key=True
            next_at=max(settings['last_attempt'],self.started if not settings['startup'] else 0)+settings['interval']*60 if linked and settings['auto'] else None
            return {**settings,'linked':linked,'account':account,'needs_relink':missing_key,
                    'running':self.running,'pending':self.pending is not None,'next_at':next_at,
                    'files':sum(1 for p in self.fits.glob('*') if activity_name(p.name) and p.is_file() and not p.is_symlink())}

    def _store(self,name,raw):
        client.validate_fit(raw)
        fd,tmp=tempfile.mkstemp(prefix='.onelap-',suffix='.tmp',dir=self.fits)
        try:
            with os.fdopen(fd,'wb') as f: f.write(raw);f.flush();os.fsync(f.fileno())
            with self.photo_lock():
                for folder in (self.fits,self.history):
                    p=folder/name
                    if p.is_symlink(): raise ValueError('Nombre en conflicto')
                    if p.exists():
                        if not p.is_file() or p.stat().st_size>MAX_ACTIVITY_BYTES or p.read_bytes()!=raw: raise ValueError('Original en conflicto')
                        return False
                os.link(tmp,self.fits/name)
            self.invalidate()
            return True
        finally: Path(tmp).unlink(missing_ok=True)

    def _sync(self,full):
        settings,secret=self._read();cred=self._decode(secret)
        now=time.time();full=bool(full or not settings['last_full'] or now-settings['last_full']>=FULL_PERIOD)
        settings['last_attempt']=now;settings['error']=None;self._write(settings,secret)
        result={'listed':0,'downloaded':0,'existing':0,'failed':0,'full':full}
        try:
            token,uid,region=client.login(cred['account'],cred['password'])
            if uid!=cred['uid']: raise ValueError('Cuenta cambiada')
            settings['region']=region
            activities=client.list_activities(uid,token,0 if full else int(max(0,now-RECENT)),region)
            seen=set()
            for key,address in activities:
                try:
                    if not isinstance(key,str): raise ValueError('Nombre inválido')
                    name=key if key.lower().endswith('.fit') else key+'.fit'
                    if not activity_name(name): raise ValueError('Nombre inválido')
                    if name in seen: continue
                    seen.add(name);result['listed']+=1
                    # Preserve migrated filenames/IDs; never overwrite existing originals.
                    existing=next((folder/name for folder in (self.fits,self.history) if (folder/name).exists() or (folder/name).is_symlink()),None)
                    if existing is not None:
                        if existing.is_symlink() or not existing.is_file() or existing.stat().st_size>MAX_ACTIVITY_BYTES: raise ValueError('Original inválido')
                        if full: client.validate_fit(existing.read_bytes())
                        result['existing']+=1;continue
                    if self._store(name,client.download_fit(address)): result['downloaded']+=1
                    else: result['existing']+=1
                except Exception: result['failed']+=1
            if result['failed']: settings['error']='Algunos archivos no se han podido validar o descargar; se reintentará.'
            else:
                settings['last_success']=time.time()
                if full: settings['last_full']=settings['last_success']
        except Exception:
            settings['error']='No se pudo consultar Onelap. Comprueba las credenciales y la conexión.'
        finally:
            settings['result']=result;self._write(settings,secret)
        return result

    def tick(self):
        # Single worker plus file lock; no overlap between automatic/manual runs.
        try:
            with self.exclusive():
                with self.state_lock:
                    settings,secret=self._read()
                    if not secret: self.first=False;return
                    try: self._decode(secret)
                    except NotLinked: self.first=False;return
                    due=settings['auto'] and (self.first and settings['startup'] or time.time()>=max(settings['last_attempt'],self.started if not settings['startup'] else 0)+settings['interval']*60)
                    self.first=False
                    if self.pending is None and not due: return
                    full=self.pending;self.pending=None;self.running=True
                try: self._sync(full)
                finally:
                    with self.state_lock: self.running=False
        except Busy: pass

    def loop(self):
        while True:
            self.wake.clear()
            try: self.tick()
            except Exception: pass  # do not log credentials, signed URLs or server payloads
            self.wake.wait(10)
