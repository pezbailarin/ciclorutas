"""Planned GPX geometry, with no activity or telemetry semantics."""
import math
import xml.etree.ElementTree as ET
from limits import MAX_ACTIVITY_BYTES, MAX_ACTIVITY_MESSAGES
from pathlib import Path


def tag(e):
    return e.tag.rsplit('}', 1)[-1]


def direct(e, name):
    return next((c.text for c in e if tag(c) == name and c.text), '')


def distance(a, b):
    x, y, u, v = map(math.radians, (*a[:2], *b[:2]))
    h = math.sin((u-x)/2)**2 + math.cos(x)*math.cos(u)*math.sin((v-y)/2)**2
    return 12742000 * math.asin(math.sqrt(min(1., max(0., h))))


def parse(raw, filename):
    if not raw or len(raw)>MAX_ACTIVITY_BYTES or b'\x00' in raw or b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():
        raise ValueError('GPX vacío, demasiado grande o XML no permitido')
    try:
        root = ET.fromstring(raw)
    except (ET.ParseError, ValueError, LookupError) as e:
        raise ValueError('GPX mal formado') from e
    if tag(root) != 'gpx' or root.get('version','1.1') not in ('1.0','1.1'):
        raise ValueError('Formato GPX no admitido')
    if sum(1 for _ in root.iter()) > MAX_ACTIVITY_MESSAGES*20:
        raise ValueError('GPX demasiado complejo')
    tracks = [c for c in root if tag(c) in ('trk','rte')]
    if len(tracks)!=1:
        raise ValueError('Se necesita un único recorrido (track o route) por GPX')
    track=tracks[0]; kind=tag(track)
    groups=[c for c in track if tag(c)=='trkseg'] if kind=='trk' else [track]
    if len(groups)>1000: raise ValueError('Demasiados segmentos GPX')
    segments=[]; total=0.; ascent=descent=0.; count=0; complete=True; low=high=None
    for group in groups:
        points=[]; anchor=None
        for e in group:
            if tag(e)!=('trkpt' if kind=='trk' else 'rtept'): continue
            count+=1
            if count>MAX_ACTIVITY_MESSAGES: raise ValueError('Demasiados puntos GPX')
            try:
                lat,lon=float(e.get('lat','')),float(e.get('lon',''))
                if not (-90<=lat<=90 and -180<=lon<=180): raise ValueError()
            except (TypeError, ValueError): raise ValueError('Coordenadas GPX inválidas') from None
            try:
                alt=float(direct(e,'ele'))
                if not math.isfinite(alt) or abs(alt)>100000: alt=None
            except (TypeError,ValueError): alt=None
            if points: total+=distance(points[-1],(lat,lon))
            if alt is None: complete=False; anchor=None
            else:
                low=alt if low is None else min(low,alt); high=alt if high is None else max(high,alt)
                if anchor is None: anchor=alt
                elif abs(alt-anchor)>=3:
                    ascent+=max(0,alt-anchor); descent+=max(0,anchor-alt); anchor=alt
            points.append([lat,lon,alt,total])
        if points: segments.append(points)
    if count<2 or total<=0: raise ValueError('Sin recorrido GPS válido')
    metadata=next((c for c in root if tag(c)=='metadata'),root)
    name=(direct(track,'name') or direct(metadata,'name') or Path(filename).stem or 'Sin nombre').strip()[:200]
    description=(direct(track,'desc') or direct(metadata,'desc')).strip()[:4000]
    # Do not infer a circular route across discontinuous segments.
    circular=len(segments)==1 and distance(segments[0][0],segments[0][-1])<=50
    return dict(name=name or 'Sin nombre',description=description,distance=total,ascent=ascent if complete else None,descent=descent if complete else None,alt_min=low,alt_max=high,alt_complete=complete,circular=circular,segments=segments,point_count=count)


def overview(segments, limit=1800):
    """Display-only sampling; never used for metrics, export or editing."""
    count=sum(map(len,segments)); step=max(1,math.ceil(count/limit))
    return [[p[:2] for p in (s[::step]+([s[-1]] if (len(s)-1)%step else []))] for s in segments]


def export(name, description, segments):
    ns='http://www.topografix.com/GPX/1/1'
    root=ET.Element('gpx',{'xmlns':ns,'version':'1.1','creator':'Ciclorutas'})
    track=ET.SubElement(root,'trk'); ET.SubElement(track,'name').text=name
    if description: ET.SubElement(track,'desc').text=description
    for segment in segments:
        group=ET.SubElement(track,'trkseg')
        for lat,lon,alt,_ in segment:
            point=ET.SubElement(group,'trkpt',{'lat':str(lat),'lon':str(lon)})
            if alt is not None: ET.SubElement(point,'ele').text=str(alt)
    return ET.tostring(root, encoding='utf-8', xml_declaration=True)
