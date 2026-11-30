"""Read GPX/TCX without inventing missing sensor or time values."""
import datetime as dt
import math
import xml.etree.ElementTree as ET


def tag(e): return e.tag.rsplit('}', 1)[-1]
def value(e, names):
    return next((x.text for x in e.iter() if tag(x).lower() in names and x.text), None)
def number(v):
    try:
        n = float(v)
        return n if math.isfinite(n) else None
    except (ValueError, TypeError): return None

def timestamp(v):
    try:
        t = dt.datetime.fromisoformat(v.replace('Z', '+00:00'))
        return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)
    except (ValueError, TypeError, AttributeError): return None

def read_xml(path):
    raw = path.read_bytes()
    if len(raw) > 32*1024*1024 or b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper() or b'\x00' in raw:
        raise ValueError('XML no permitido')
    root = ET.fromstring(raw)
    if tag(root) not in ('gpx','TrainingCenterDatabase'): raise ValueError('Formato XML no reconocido')
    if sum(tag(e)=='Activity' for e in root.iter()) > 1 or sum(tag(e)=='trk' for e in root.iter()) > 1: raise ValueError('Solo una actividad por archivo')
    rows=[]; total=0.; prev=None
    for e in root.iter():
        kind=tag(e)
        if kind not in ('trkpt','rtept','Trackpoint'): continue
        lat=number(e.get('lat') if kind!='Trackpoint' else value(e,{'latitudedegrees'}))
        lon=number(e.get('lon') if kind!='Trackpoint' else value(e,{'longitudedegrees'}))
        if lat is None or lon is None or abs(lat)>90 or abs(lon)>180: continue
        t=timestamp(value(e,{'time'})); alt=number(value(e,{'ele','altitudemeters'})); speed=number(value(e,{'speed'}))
        if prev:
            a,b,c,d=map(math.radians,(*prev[:2],lat,lon)); h=math.sin((c-a)/2)**2+math.cos(a)*math.cos(c)*math.sin((d-b)/2)**2
            delta=12742000*math.asin(math.sqrt(min(1,h))); total+=delta
            if speed is None and t and prev[2] and t>prev[2]: speed=delta/(t-prev[2]).total_seconds()
        prev=(lat,lon,t)
        hr=number(value(e,{'hr'}))
        if hr is None:
            heart=next((x for x in e.iter() if tag(x)=='HeartRateBpm'),None)
            if heart is not None: hr=number(value(heart,{'value'}))
        rows.append(dict(position_lat=round(lat*2**31/180),position_long=round(lon*2**31/180),timestamp=t,altitude=alt,speed=speed,distance=total,heart_rate=hr,cadence=number(value(e,{'cad','cadence'})),temperature=number(value(e,{'atemp','temperature'})),power=number(value(e,{'power','watts'}))))
    if len(rows)<2 or total<=0: raise ValueError('Sin recorrido GPS válido')
    times=[r['timestamp'] for r in rows if r['timestamp']]; duration=(max(times)-min(times)).total_seconds() if len(times)>1 else None
    summary=dict(start_time=min(times) if times else None,total_distance=total,total_elapsed_time=duration,total_timer_time=None)
    for key,out in [('speed','speed'),('heart_rate','heart_rate'),('cadence','cadence'),('power','power')]:
        vals=[r[key] for r in rows if r[key] is not None]
        if vals: summary['avg_'+out]=sum(vals)/len(vals); summary['max_'+out]=max(vals)
    alts=[r['altitude'] for r in rows if r['altitude'] is not None]
    if len(alts)>1:
        summary['total_ascent']=sum(max(0,b-a) for a,b in zip(alts,alts[1:])); summary['total_descent']=sum(max(0,a-b) for a,b in zip(alts,alts[1:]))
    return tuple([('record',r) for r in rows]+[('session',summary)])
