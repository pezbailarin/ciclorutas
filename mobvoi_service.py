"""Strict metadata eligibility; never download an uncertain activity."""
import hashlib
import math
from mobvoi_probe import parse_instant


def remote_key(account, remote_id):
    if not isinstance(remote_id,(str,int)) or isinstance(remote_id,bool) or not str(remote_id) or len(str(remote_id))>256:
        return None
    return hashlib.sha256((account+':'+str(remote_id)).encode()).hexdigest()


def eligibility(row, key, known, intervals, missing):
    if row.get('sport_code') != '3' or not row.get('confirmed_cycling'): return 'Otro deporte o código no confirmado'
    d = row.get('distance_raw')
    if type(d) is not int or d < 15000: return 'Distancia inferior a 15 km o desconocida'
    if not key: return 'Identificador desconocido'
    if key in known: return 'Importada anteriormente'
    a,b = parse_instant(row.get('start')),parse_instant(row.get('end'))
    if not a or not b or b<=a: return 'Intervalo desconocido'
    if any(a.timestamp()<y and b.timestamp()>x for x,y in intervals): return 'Solapamiento temporal'
    if missing: return 'No se puede descartar solapamiento'
    return None


def interval(messages):
    """Use all sessions and timestamped records, not just moving time."""
    bounds=[]; sessions=0
    for kind, v in messages:
        if kind=='session':
            a=v.get('start_time'); elapsed=v.get('total_elapsed_time')
            if hasattr(a,'isoformat'): a=a.isoformat() if a.tzinfo else a.replace(tzinfo=__import__('datetime').timezone.utc).isoformat()
            a=parse_instant(a)
            if not a or type(elapsed) not in (int,float) or not math.isfinite(elapsed) or elapsed<=0: raise ValueError('Intervalo desconocido')
            bounds.extend((a.timestamp(),a.timestamp()+elapsed)); sessions+=1
        elif kind=='record':
            t=v.get('timestamp')
            if hasattr(t,'isoformat'):
                if not t.tzinfo: t=t.replace(tzinfo=__import__('datetime').timezone.utc)
                bounds.append(t.timestamp())
    if not sessions or not bounds or max(bounds)<=min(bounds): raise ValueError('Intervalo desconocido')
    return min(bounds),max(bounds)


class MobvoiService:
    """One job at a time; original publication uses the same lock as manual imports."""
    def __init__(self, data, folders, imports, db, photo_lock, invalidate, read_messages, onelap, assign, sensor_keys):
        import threading
        self.data=data; self.folders=folders; self.imports=imports; self.db=db
        self.photo_lock=photo_lock; self.invalidate=invalidate; self.read_messages=read_messages
        self.onelap=onelap; self.assign=assign; self.sensor_keys=sensor_keys
        self.guard=threading.Lock(); self.state_lock=threading.Lock()
        self.pending=None; self.running=False; self.result=None; self.error=''
        with db() as c:
            c.execute('CREATE TABLE IF NOT EXISTS mobvoi_imported (remote_key TEXT PRIMARY KEY, route_id TEXT NOT NULL)')
            c.execute('CREATE TABLE IF NOT EXISTS mobvoi_intervals (path TEXT PRIMARY KEY, stamp TEXT NOT NULL, begin REAL, finish REAL)')

    def snapshot(self):
        with self.state_lock:
            return {'running':self.running,'pending':self.pending is not None,'result':self.result,'job_error':self.error}

    def intervals(self):
        from activity_storage import files
        with self.db() as c:
            cached={r[0]:r[1:] for r in c.execute('SELECT path,stamp,begin,finish FROM mobvoi_intervals')}
            known={r[0] for r in c.execute('SELECT remote_key FROM mobvoi_imported')}
        intervals=[]; missing=0; changes=[]
        for folder in self.folders:
            try: paths=files(folder)
            except (OSError,ValueError): missing+=1; continue
            for path in paths:
                # All originals, including hidden, purged and merged sources.
                match=__import__('re').search(r'--mobvoi-([0-9a-f]{64})\.tcx$',path.name)
                if match: known.add(match.group(1))
                try:
                    st=path.stat(); stamp=f'1:{st.st_dev}:{st.st_ino}:{st.st_size}:{st.st_mtime_ns}:{st.st_ctime_ns}'
                    name=str(path.resolve()); entry=cached.get(name)
                    if entry and entry[0]==stamp: a,b=entry[1:]
                    else:
                        try: a,b=interval(self.read_messages(path))
                        except Exception: a=b=None
                        changes.append((name,stamp,a,b))
                    if a is None or b is None: missing+=1
                    else: intervals.append((a,b))
                except Exception: missing+=1
        if changes:
            with self.db() as c:
                c.executemany('INSERT OR REPLACE INTO mobvoi_intervals VALUES (?,?,?,?)',changes)
        return known,intervals,missing

    def consume(self, account, candidates, download, import_now):
        import os, tempfile, time
        from pathlib import Path
        imported=downloaded=failed=0
        with self.photo_lock():
            known, intervals, missing=self.intervals()
        for remote_id,row in candidates:
            key=remote_key(account,remote_id)
            reason=eligibility(row,key,known,intervals,missing)
            a,b=parse_instant(row.get('start')),parse_instant(row.get('end'))
            row['overlap']=None if not a or not b or b<=a else (True if any(a.timestamp()<y and b.timestamp()>x for x,y in intervals) else (None if missing else False))
            row.update(eligible=reason is None, reason=reason or 'Disponible para importar')
            if reason or not import_now: continue
            # Repeat under the shared publication lock, including the network read.
            # This blocks concurrent manual/Onelap writes until this original is published.
            with self.photo_lock():
                known,intervals,missing=self.intervals()
                reason=eligibility(row,key,known,intervals,missing)
                if reason:
                    row.update(eligible=False,reason=reason); continue
                temp=None; published=False; target=None
                try:
                    raw=download(remote_id); downloaded+=1
                    # The normal XML reader rejects entities, excessive size and invalid GPS.
                    fd,name=tempfile.mkstemp(prefix='.mobvoi-',suffix='.tcx',dir=self.imports); temp=Path(name)
                    with os.fdopen(fd,'wb') as f: f.write(raw); f.flush(); os.fsync(f.fileno())
                    if b'TrainingCenterDatabase' not in raw[:4096]: raise ValueError('Formato TCX no válido')
                    messages=self.read_messages(temp)
                    a,b=interval(messages)
                    sessions=[v for k,v in messages if k=='session']
                    if not sessions or any(type(v.get('total_distance')) not in (int,float) or not math.isfinite(v['total_distance']) for v in sessions) or sum(v['total_distance'] for v in sessions)<15000: raise ValueError('Distancia TCX insuficiente')
                    if any(a<y and b>x for x,y in intervals): raise ValueError('Solapamiento en el TCX')
                    ra,rb=parse_instant(row['start']).timestamp(),parse_instant(row['end']).timestamp()
                    if not (a<rb and b>ra): raise ValueError('El TCX no coincide con el intervalo remoto')
                    digest=hashlib.sha256(raw).hexdigest()
                    target=self.imports/(digest+'--mobvoi-'+key+'.tcx')
                    # No duplicate content, even if a remote ID changed.
                    for folder in self.folders:
                        from activity_storage import files
                        for existing in files(folder):
                            if existing.stat().st_size==len(raw):
                                with existing.open('rb') as f:
                                    if hashlib.file_digest(f,'sha256').hexdigest()==digest: raise ValueError('Contenido existente')
                    rid=hashlib.sha256(target.name.encode()).hexdigest()[:24]
                    with self.db() as c:
                        c.execute('BEGIN IMMEDIATE')
                        self.assign(c,rid,None,self.sensor_keys(messages),True)
                        c.execute('INSERT OR IGNORE INTO route_added VALUES (?,?)',(rid,time.time()))
                        c.execute('INSERT INTO mobvoi_imported VALUES (?,?)',(key,rid))
                        os.link(temp,target); published=True
                    published=False  # transaction committed; never remove a committed original
                    self.invalidate(); imported+=1; known.add(key); intervals.append((a,b))
                    row.update(eligible=False,reason='Importada',imported=True)
                except Exception:
                    if published and target is not None: target.unlink(missing_ok=True)
                    failed+=1; row.update(eligible=False,reason='No se pudo validar o importar el TCX',failed=True)
                finally:
                    if temp is not None: temp.unlink(missing_ok=True)
        return {'downloads':downloaded,'imported':imported,'failed':failed,'local_intervals_unknown':missing}

    def list(self, body, import_now=False):
        from mobvoi_probe import probe
        return probe(body,consume=lambda account, candidates, download:self.consume(account,candidates,download,import_now))

    def sync(self, body):
        # Do not let Mobvoi fill gaps while Onelap is busy or failing.
        with self.onelap.exclusive():
            status=self.onelap.status()
            if status.get('needs_relink'): raise ValueError('Vuelve a vincular OnelapFit antes de sincronizar Mobvoi.')
            if status.get('linked'):
                from datetime import date, datetime, timedelta
                from onelap_service import RECENT
                import time
                cutoff=datetime.fromtimestamp(time.time()-RECENT).date()
                historical=bool(body.get('from') and date.fromisoformat(body['from'])<=cutoff)
                with self.onelap.state_lock:
                    full=historical or self.onelap.pending is True
                    self.onelap.pending=None; self.onelap.running=True; self.onelap.first=False
                try:
                    result=self.onelap._sync(full)
                    if result.get('failed') or self.onelap.status().get('error'): raise ValueError('OnelapFit no se sincronizó correctamente. Mobvoi no ha descargado nada.')
                finally:
                    with self.onelap.state_lock: self.onelap.running=False
            return self.list(body,True)

    def enqueue(self, body):
        with self.state_lock:
            if self.running or self.pending is not None: raise ValueError('Ya hay una sincronización de Mobvoi en curso.')
            self.pending={k:body.get(k) for k in ('from','to')}; self.result=None; self.error=''

    def tick(self):
        import time
        from datetime import datetime,timedelta
        from mobvoi_config import MobvoiConfig, lock
        from mobvoi_probe import ProbeError
        from zoneinfo import ZoneInfo
        import os
        if not self.guard.acquire(False): return
        try:
            with lock:
                cfg=MobvoiConfig(self.data)
                with self.state_lock:
                    request=self.pending; self.pending=None
                    if request is None and not (cfg.value.get('auto') and cfg.value.get('token') and time.time()-cfg.value.get('last_attempt',0)>=86400): return
                    self.running=True; self.error=''; self.result=None
                if not cfg.value.get('token'): raise ValueError('Vincula Mobvoi primero.')
                cfg.update_state(last_attempt=time.time())
                body=dict(cfg.value)
            if request is None:
                today=datetime.now(ZoneInfo(os.getenv('TZ','Europe/Madrid'))).date()
                request={'from':(today-timedelta(days=6)).isoformat(),'to':today.isoformat()}
            result=self.sync({**body,**request})
            with lock:
                cfg.update_state(validated=True,connection_error='',**({'last_success':time.time()} if not result.get('failed') and result.get('complete') else {}))
            with self.state_lock: self.result=result
        except ProbeError as exc:
            import logging
            logging.getLogger('app').warning('event=mobvoi_sync_failed stage=%s code=%s',exc.stage,exc.code)
            with lock:
                if cfg.value.get('token'): cfg.update_state(validated=False,connection_error=str(exc))
            with self.state_lock: self.error=str(exc)
        except Exception as exc:
            import logging
            logging.getLogger('app').warning('event=mobvoi_sync_failed exception=%s',type(exc).__name__)
            from onelap_service import Busy
            with self.state_lock: self.error=str(exc) if isinstance(exc,(ValueError,Busy)) else 'No se pudo completar la sincronización de Mobvoi.'
        finally:
            with self.state_lock: self.running=False
            self.guard.release()

    def loop(self):
        import time
        while True:
            try: self.tick()
            except Exception: pass
            time.sleep(5)
