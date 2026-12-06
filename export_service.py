"""Portable GPX and bounded, sequential catalogue exports."""
import csv
import datetime as dt
import io
import json
import math
import re
import shutil
import threading
import time
import uuid
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

NS='https://github.com/pezbailarin/ciclorutas/gpx/1'
GPX='http://www.topografix.com/GPX/1/1'
GARMIN='http://www.garmin.com/xmlschemas/TrackPointExtension/v1'
ET.register_namespace('cr',NS)
ET.register_namespace('gpxtpx',GARMIN)

def text(parent,tag,value):
    if value is not None:
        ET.SubElement(parent,tag).text=str(value)

def safe(value):
    if isinstance(value,dt.datetime): return value.isoformat()
    if isinstance(value,float) and not math.isfinite(value): return None
    if isinstance(value,dict): return {k:safe(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)): return [safe(v) for v in value]
    return value

def payload(parent,tag,value):
    text(parent,'{'+NS+'}'+tag,json.dumps(safe(value),ensure_ascii=False,allow_nan=False,separators=(',',':')))

def filename(name,rid=''):
    name=re.sub(r'[\\/:*?"<>|\x00-\x1f]','_',str(name)).strip(' .')[:100] or 'ruta'
    return name+(' - '+rid if rid else '')+'.gpx'

def root(): return ET.Element('gpx',version='1.1',creator='Ciclorutas',xmlns=GPX)

def waypoint(root,p):
    w=ET.SubElement(root,'wpt',lat=str(p['lat']),lon=str(p['lon']))
    text(w,'name',p.get('name')); text(w,'desc',p.get('note')); text(w,'sym',p.get('symbol')); text(w,'type',p.get('type',p.get('category')))
    if p.get('category'): text(ET.SubElement(w,'extensions'),'{'+NS+'}category',p['category'])

def activity(route,messages,pois,metadata=True):
    r=root()
    for p in pois: waypoint(r,p)
    tr=ET.SubElement(r,'trk'); text(tr,'name',route['name']); text(tr,'desc',route.get('note'))
    ext=ET.SubElement(tr,'extensions')
    summary={k:v for k,v in route.items() if k not in ('points','sensors','source_provenance','filename','id','bike_id','bike_source','name','note','bike_name')}
    payload(ext,'summary',summary)
    if metadata: payload(ext,'metadata',{k:route.get(k) for k in ('name','note','bike_name','source_provenance')})
    # Non-position records and events retain their original ordering by index.
    seg=None
    for i,(kind,d) in enumerate(messages):
        if kind not in ('record','session','event','device_info'): continue
        lat,lon=d.get('position_lat'),d.get('position_long')
        if kind!='record' or lat is None or lon is None or abs(lat)>2**30 or abs(lon)>2**31:
            payload(ext,'message',[i,kind,d]); continue
        if seg is None or d.get('segment_start'): seg=ET.SubElement(tr,'trkseg')
        p=ET.SubElement(seg,'trkpt',lat=str(lat*180/2**31),lon=str(lon*180/2**31))
        text(p,'ele',d.get('enhanced_altitude') if d.get('enhanced_altitude') is not None else d.get('altitude'))
        t=d.get('timestamp')
        if isinstance(t,dt.datetime): text(p,'time',(t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)).astimezone(dt.timezone.utc).isoformat().replace('+00:00','Z'))
        e=ET.SubElement(p,'extensions'); g=ET.SubElement(e,'{'+GARMIN+'}TrackPointExtension')
        for k,tag in [('temperature','atemp'),('heart_rate','hr'),('cadence','cad')]: text(g,'{'+GARMIN+'}'+tag,d.get(k))
        for k in ('speed','power','distance'): text(e,'{'+NS+'}'+k,d.get('enhanced_speed',d.get(k)) if k=='speed' else d.get(k))
        payload(e,'record',[i,d])
    return ET.tostring(r,encoding='utf-8',xml_declaration=True)

def planned(route,segments,pois,metadata=True):
    r=root()
    for p in pois: waypoint(r,p)
    tr=ET.SubElement(r,'trk'); text(tr,'name',route['name']); text(tr,'desc',route.get('description'))
    if metadata: payload(ET.SubElement(tr,'extensions'),'metadata',{k:route.get(k) for k in ('modality','favorite','tags','revision')})
    for segment in segments:
        s=ET.SubElement(tr,'trkseg')
        for lat,lon,alt,*_ in segment: text(ET.SubElement(s,'trkpt',lat=str(lat),lon=str(lon)),'ele',alt)
    return ET.tostring(r,encoding='utf-8',xml_declaration=True)

CSV_FIELDS='start_time name bike_name note total_distance total_timer_time total_elapsed_time total_moving_time avg_speed max_speed enhanced_avg_speed enhanced_max_speed total_ascent total_descent avg_heart_rate max_heart_rate avg_cadence max_cadence avg_power max_power total_calories'.split()
def cell(v):
    if v is None: return ''
    if isinstance(v,(int,float)): return str(v).replace('.',',')
    s=str(v); return "'"+s if s.lstrip().startswith(('=','+','-','@')) or s.startswith(('\t','\r','\n')) else s

def register(app,data,disabled,activity_loader,planned_loader,allowed):
    from flask import request,jsonify,send_file,abort
    directory=Path(data)/'.exports'; jobs={}; lock=threading.RLock()
    if not disabled:
        directory.mkdir(mode=0o700,exist_ok=True)
        for p in directory.iterdir():
            if p.is_file() and p.suffix in ('.zip','.csv'): p.unlink(missing_ok=True)
    def cleanup():
        with lock:
            for key,j in list(jobs.items()):
                if j['state']!='running' and time.time()-j['finished']>3600:
                    j['path'].unlink(missing_ok=True); del jobs[key]
    def worker(j,ids,kind,fmt,meta):
        errors=[]; count=0
        try:
            loader=activity_loader if kind=='activities' else planned_loader
            with (j['path'].open('w',encoding='utf-8-sig',newline='') if fmt=='csv' else zipfile.ZipFile(j['path'],'w',compression=zipfile.ZIP_DEFLATED,compresslevel=3)) as out:
                if fmt=='csv':
                    writer=csv.writer(out,delimiter=';'); writer.writerow(CSV_FIELDS)
                for rid in ids:
                    if j['cancel']: break
                    if shutil.disk_usage(directory).free<64*1024*1024: raise OSError('Espacio insuficiente')
                    try:
                        route,raw=loader(rid,meta,fmt)
                        if fmt=='csv': writer.writerow([cell(route.get(k)) for k in CSV_FIELDS])
                        else: out.writestr(filename((str(route.get('start_time') or '')[:10]+' '+route['name']).strip(),rid),raw)
                        count+=1
                    except Exception:
                        errors.append(rid); app.logger.exception('Error de exportación %s',rid)
                    finally:
                        with lock: j.update(done=j['done']+1,ok=count,errors=list(errors))
                if errors and fmt!='csv': out.writestr('incidencias.txt','No se pudieron exportar:\n'+'\n'.join(errors))
            state='cancelled' if j['cancel'] else 'ready' if count else 'failed'
        except Exception:
            app.logger.exception('Error de exportación'); state='failed'
        with lock:
            if state!='ready': j['path'].unlink(missing_ok=True)
            j.update(state=state,finished=time.time())
        timer=threading.Timer(3605,cleanup); timer.daemon=True; timer.start()
    @app.post('/api/exports')
    def begin_export():
        if disabled: abort(403)
        body=request.get_json(silent=True)
        if not isinstance(body,dict): return jsonify(error='Datos inválidos'),400
        kind=body.get('kind'); fmt=body.get('format'); ids=body.get('ids')
        if kind not in ('activities','planned') or fmt not in ('gpx','csv','original') or (kind=='planned' and fmt=='csv') or (kind=='activities' and fmt=='original') or not isinstance(ids,list) or not ids or len(ids)>20000 or any(not isinstance(i,str) or not re.fullmatch('[a-f0-9]{24,32}',i) for i in ids): return jsonify(error='Selección inválida'),400
        ids=list(dict.fromkeys(ids)); valid=allowed(kind)
        if not set(ids)<=valid: return jsonify(error='La selección ha cambiado. Actualiza el catálogo.'),409
        cleanup()
        with lock:
            if any(j['state']=='running' for j in jobs.values()): return jsonify(error='Ya hay una exportación en curso'),409
            key=uuid.uuid4().hex; j=dict(path=directory/(key+('.csv' if fmt=='csv' else '.zip')),state='running',done=0,total=len(ids),ok=0,errors=[],cancel=False); jobs[key]=j
            threading.Thread(target=worker,args=(j,ids,kind,fmt,body.get('metadata',True) is True),daemon=True).start()
        return jsonify(id=key),202
    @app.route('/api/exports/<key>',methods=['GET','DELETE'])
    def export_status(key):
        if disabled: abort(403)
        cleanup()
        with lock:
            j=jobs.get(key)
            if not j: abort(404)
            if request.method=='DELETE': j['cancel']=True
            return jsonify({k:j[k] for k in ('state','done','total','ok','errors')})
    @app.get('/api/exports/<key>/download')
    def export_download(key):
        if disabled: abort(403)
        cleanup()
        with lock:
            j=jobs.get(key)
            if not j or j['state']!='ready': abort(404)
            return send_file(j['path'],as_attachment=True,download_name='ciclorutas'+j['path'].suffix,max_age=0)


def import_metadata(raw):
    """Only called after the existing size and XML safety validation."""
    r=ET.fromstring(raw); q='{'+GPX+'}'; c='{'+NS+'}'
    track=r.find(q+'trk')
    if track is None: return {},[]
    encoded=track.findtext(q+'extensions/'+c+'metadata'); meta=json.loads(encoded) if encoded else {}
    if not isinstance(meta,dict): raise ValueError('Metadatos GPX inválidos')
    pois=[]
    for w in r.findall(q+'wpt'):
        lat,lon=float(w.get('lat','nan')),float(w.get('lon','nan'))
        if not (-90<=lat<=90 and -180<=lon<=180): continue
        pois.append(dict(lat=lat,lon=lon,name=w.findtext(q+'name') or '',note=w.findtext(q+'desc') or '',category=w.findtext(q+'extensions/'+c+'category') or 'general'))
        if len(pois)>10000: raise ValueError('Demasiados POI')
    return meta,pois


def import_messages(root):
    """Recover portable records without inventing GPS positions or recalculating samples."""
    q='{'+GPX+'}'; c='{'+NS+'}'; track=root.find(q+'trk')
    if track is None or track.find(q+'extensions/'+c+'summary') is None: return None
    from limits import MAX_ACTIVITY_MESSAGES
    entries=[]
    for e in track.findall(q+'extensions/'+c+'message'):
        i,kind,d=json.loads(e.text); entries.append((i,kind,d))
    for pt in track.findall(q+'trkseg/'+q+'trkpt'):
        e=pt.find(q+'extensions/'+c+'record')
        if e is None: raise ValueError('Registro portable ausente')
        i,d=json.loads(e.text)
        if abs(d['position_lat']*180/2**31-float(pt.attrib['lat']))>1e-8 or abs(d['position_long']*180/2**31-float(pt.attrib['lon']))>1e-8: raise ValueError('Coordenadas inconsistentes')
        entries.append((i,'record',d))
    if not entries or len(entries)>MAX_ACTIVITY_MESSAGES or len({e[0] for e in entries})!=len(entries): raise ValueError('Registros portables inválidos')
    allowed={
        'record':set('distance position_lat position_long enhanced_altitude altitude enhanced_speed speed timestamp temperature heart_rate cadence power segment_start speed_calculated'.split()),
        'session':set('start_time total_distance total_timer_time total_elapsed_time total_moving_time avg_speed enhanced_avg_speed max_speed enhanced_max_speed avg_heart_rate max_heart_rate avg_cadence max_cadence total_ascent total_descent total_calories avg_power max_power recorded_fields'.split()),
        'event':{'timestamp','event','event_type'}, 'device_info':set('device_type source_type ant_device_number ant_transmission_type serial_number manufacturer'.split())}
    result=[]
    for i,kind,d in sorted(entries,key=lambda e:e[0]):
        if type(i) is not int or i<0 or kind not in allowed or not isinstance(d,dict): raise ValueError('Registro portable inválido')
        clean={}
        for k,v in d.items():
            if k not in allowed[kind]: continue
            if k in ('timestamp','start_time') and v is not None:
                v=dt.datetime.fromisoformat(v.replace('Z','+00:00'))
                if v.tzinfo is None: v=v.replace(tzinfo=dt.timezone.utc)
            elif k=='recorded_fields':
                if not isinstance(v,list) or any(not isinstance(x,str) for x in v): raise ValueError('Registro portable inválido')
            elif v is not None and (not isinstance(v,(str,int,float,bool)) or isinstance(v,float) and not math.isfinite(v)):
                raise ValueError('Registro portable inválido')
            elif v is not None and isinstance(v,str) and k not in ('event','event_type','source_type','device_type','manufacturer'):
                raise ValueError('Registro numérico inválido')
            clean[k]=v
        result.append((kind,clean))
    if not any(k=='session' for k,d in result): raise ValueError('Resumen portable ausente')
    return tuple(result)
