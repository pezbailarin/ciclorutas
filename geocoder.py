"""Bounded, authenticated planner search against the public Photon API."""
import json, logging, threading, time
from urllib.error import HTTPError
from collections import OrderedDict
from urllib.parse import urlencode
from urllib.request import Request, urlopen

_cache = OrderedDict()
_lock = threading.Lock()
_last = -10.0

class SearchError(Exception): pass

def search(query, lat, lon):
    global _last
    query = query.strip() if isinstance(query, str) else ''
    if not 3 <= len(query) <= 160 or any(ord(c)<32 or 0xD800<=ord(c)<=0xDFFF for c in query):
        raise ValueError('Introduce entre 3 y 160 caracteres')
    try: lat, lon = float(lat), float(lon)
    except (ValueError, TypeError): raise ValueError('Centro del mapa inválido')
    if not (-90 <= lat <= 90 and -180 <= lon <= 180): raise ValueError('Centro del mapa inválido')
    key = (query, round(lat, 2), round(lon, 2))
    with _lock:
        now = time.monotonic()
        hit = _cache.get(key)
        if hit and now-hit[0]<600:
            _cache.move_to_end(key)
            return hit[1]
        if now-_last < 1: raise SearchError('Espera un segundo antes de volver a buscar')
        _last = now
    params = urlencode(dict(q=query,lat=key[1],lon=key[2],limit=8,lang='default'))
    try:
        req = Request('https://photon.komoot.io/api/?'+params, headers={'User-Agent':'Ciclorutas geographic planner','Accept':'application/json'})
        with urlopen(req, timeout=7) as res:
            raw = res.read(512001)
        if len(raw)>512000: raise ValueError('Respuesta excesiva')
        data = json.loads(raw)
        out = []
        for f in data['features'][:8]:
            if f['geometry']['type']!='Point': continue
            x,y = f['geometry']['coordinates'][:2]
            if type(x) not in (int,float) or type(y) not in (int,float) or not (-180<=x<=180 and -90<=y<=90): continue
            p=f['properties']
            def field(k):
                v=p.get(k,''); return v[:200] if isinstance(v,str) else ''
            street=' '.join(filter(None,[field('street'),field('housenumber')]))
            name=field('name') or street or field('city') or field('locality')
            if not name: continue
            context=', '.join(dict.fromkeys(v for v in (street,field('district'),field('city'),field('county'),field('state'),field('country')) if v and v!=name))
            out.append(dict(name=name,context=context,lat=y,lon=x))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as e:
        # Do not log request URLs: they contain the search text and map centre.
        logging.getLogger(__name__).warning('Photon: %s%s', type(e).__name__, f' HTTP {e.code}' if isinstance(e, HTTPError) else '')
        raise SearchError('Buscador geográfico no disponible. Inténtalo más tarde.') from e
    with _lock:
        _cache[key]=(time.monotonic(),out)
        _cache.move_to_end(key)
        while len(_cache)>128: _cache.popitem(last=False)
    return out
