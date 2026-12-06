"""Read GPX/TCX without inventing missing sensor or time values."""
import datetime as dt
import math
import export_service
import xml.etree.ElementTree as ET
from limits import MAX_ACTIVITY_BYTES, MAX_ACTIVITY_MESSAGES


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
    with path.open('rb') as stream:
        raw = stream.read(MAX_ACTIVITY_BYTES + 1)
    if len(raw) > MAX_ACTIVITY_BYTES or b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper() or b'\x00' in raw:
        raise ValueError('XML no permitido')
    root = ET.fromstring(raw)
    if tag(root) not in ('gpx','TrainingCenterDatabase'): raise ValueError('Formato XML no reconocido')
    if sum(tag(e)=='Activity' for e in root.iter()) > 1 or sum(tag(e)=='trk' for e in root.iter()) > 1: raise ValueError('Solo una actividad por archivo')
    rows=[]; total=0.; prev=None
    timed_distance=0.; timed_seconds=0.; ascent=descent=0.; anchor=None; point_count=0
    if sum(1 for _ in root.iter()) > MAX_ACTIVITY_MESSAGES * 20: raise ValueError('XML demasiado complejo')
    for e in root.iter():
        kind=tag(e)
        if kind in ('trkseg','Track','rte'):
            prev=None; anchor=None
        if kind not in ('trkpt','rtept','Trackpoint'): continue
        point_count += 1
        if point_count > MAX_ACTIVITY_MESSAGES: raise ValueError('Demasiados registros')
        lat=number(e.get('lat') if kind!='Trackpoint' else value(e,{'latitudedegrees'}))
        lon=number(e.get('lon') if kind!='Trackpoint' else value(e,{'longitudedegrees'}))
        if lat is None or lon is None or abs(lat)>90 or abs(lon)>180:
            heart=next((x for x in e.iter() if tag(x)=='HeartRateBpm'),None)
            hr=number(value(e,{'hr'}))
            if hr is None and heart is not None: hr=number(value(heart,{'value'}))
            sensor=dict(timestamp=timestamp(value(e,{'time'})),position_lat=None,position_long=None,altitude=number(value(e,{'ele','altitudemeters'})),speed=number(value(e,{'speed'})),distance=None,heart_rate=hr,cadence=number(value(e,{'cad','cadence'})),temperature=number(value(e,{'atemp','temperature'})),power=number(value(e,{'power','watts'})))
            if sensor['timestamp'] and any(sensor[k] is not None for k in ('heart_rate','cadence','power','temperature','speed','altitude')): rows.append(sensor)
            continue
        t=timestamp(value(e,{'time'})); alt=number(value(e,{'ele','altitudemeters'})); speed=number(value(e,{'speed'}))
        segment_start = prev is None
        speed_calculated = False
        if prev:
            a,b,c,d=map(math.radians,(*prev[:2],lat,lon)); h=math.sin((c-a)/2)**2+math.cos(a)*math.cos(c)*math.sin((d-b)/2)**2
            delta=12742000*math.asin(math.sqrt(min(1,h))); total+=delta
            if t and prev[2] and t>prev[2]:
                seconds=(t-prev[2]).total_seconds()
                timed_distance+=delta; timed_seconds+=seconds
                if speed is None: speed=delta/seconds; speed_calculated=True
        if alt is not None:
            if anchor is None: anchor=alt
            elif abs(alt-anchor)>=3:
                ascent+=max(0,alt-anchor); descent+=max(0,anchor-alt); anchor=alt
        else: anchor=None
        prev=(lat,lon,t)
        hr=number(value(e,{'hr'}))
        if hr is None:
            heart=next((x for x in e.iter() if tag(x)=='HeartRateBpm'),None)
            if heart is not None: hr=number(value(heart,{'value'}))
        rows.append(dict(recorded_distance=number(value(e,{'distancemeters'})) if kind=='Trackpoint' else None,segment_start=segment_start,speed_calculated=speed_calculated,position_lat=round(lat*2**31/180),position_long=round(lon*2**31/180),timestamp=t,altitude=alt,speed=speed,distance=total,heart_rate=hr,cadence=number(value(e,{'cad','cadence'})),temperature=number(value(e,{'atemp','temperature'})),power=number(value(e,{'power','watts'}))))
    if sum(r.get('position_lat') is not None for r in rows)<2 or total<=0: raise ValueError('Sin recorrido GPS válido')
    times=[r['timestamp'] for r in rows if r['timestamp']]; duration=(max(times)-min(times)).total_seconds() if len(times)>1 else None
    summary=dict(start_time=min(times) if times else None,total_distance=total,total_elapsed_time=duration,total_timer_time=None)
    summary_recorded=[]
    for key,out in [('speed','speed'),('heart_rate','heart_rate'),('cadence','cadence'),('power','power')]:
        vals=[r[key] for r in rows if r[key] is not None]
        if vals: summary['avg_'+out]=sum(vals)/len(vals); summary['max_'+out]=max(vals)
    summary.pop('avg_speed', None)
    if timed_seconds: summary['avg_speed']=timed_distance/timed_seconds
    if sum(r['altitude'] is not None for r in rows)>1:
        summary['total_ascent']=ascent; summary['total_descent']=descent
    if tag(root)=='TrainingCenterDatabase':
        laps=[e for e in root.iter() if tag(e)=='Lap']
        def direct(e,name):
            return next((number(c.text) for c in e if tag(c)==name),None)
        def summed(name):
            vals=[direct(lap,name) for lap in laps]
            return sum(vals) if vals and all(v is not None and v>=0 for v in vals) else None
        activity=next((e for e in root.iter() if tag(e)=='Activity'),None)
        declared_start=next((timestamp(c.text) for c in activity if tag(c)=='Id'),None) if activity is not None else None
        # A declared activity start may precede the first GPS fix. Keep it when
        # plausible, without treating a date in the filename as an observation.
        if declared_start is not None and times and 0<=(min(times)-declared_start).total_seconds()<=86400:
            summary['start_time']=declared_start
            summary['total_elapsed_time']=(max(times)-declared_start).total_seconds()
        distance=summed('DistanceMeters'); timer=summed('TotalTimeSeconds'); calories=summed('Calories')
        if distance is not None and distance>0: summary['total_distance']=distance; summary_recorded.append('total_distance')
        if timer is not None and timer>0 and (summary['total_elapsed_time'] is None or timer<=summary['total_elapsed_time']+2):
            summary['total_timer_time']=timer; summary_recorded.append('total_timer_time')
            if summary.get('total_elapsed_time') is None: summary['total_elapsed_time']=timer
        if calories is not None: summary['total_calories']=calories; summary_recorded.append('total_calories')
        if distance is not None and summary['total_timer_time']: summary['avg_speed']=distance/summary['total_timer_time']
        maxima=[direct(lap,'MaximumSpeed') for lap in laps]
        if maxima and all(v is not None and v>=0 for v in maxima): summary['max_speed']=max(maxima); summary_recorded.append('max_speed')
        # Native cumulative distance can be used if the recorded series is complete
        # and monotonic; lap resets are not joined speculatively.
        gps=[r for r in rows if r.get('position_lat') is not None]
        ds=[r.get('recorded_distance') for r in gps]
        if ds and all(v is not None and v>=0 for v in ds) and all(a<=b for a,b in zip(ds,ds[1:])) and ds[-1]>ds[0]:
            for r in gps: r['distance']=r['recorded_distance']
    portable=export_service.import_messages(root)
    if portable is not None: return portable
    summary['recorded_fields']=summary_recorded
    for r in rows: r.pop('recorded_distance',None)
    return tuple([('record',r) for r in rows]+[('session',summary)])
