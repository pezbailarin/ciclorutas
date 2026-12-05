"""Bounded elevation repair for planned routes; never changes valid elevations."""
import io
import math
import time
import threading
import urllib.request
from PIL import Image
import planned_gpx

_lock = threading.BoundedSemaphore(1)
class ElevationError(Exception): pass
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise OSError('Unexpected redirect')


def tile_pixel(lat, lon, z):
    n = 2 ** z
    x = min(n - 1e-9, max(0, (lon + 180) / 360 * n))
    y = min(n - 1e-9, max(0, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n))
    return int(x), int(y), x % 1, y % 1


def sample_dem(p, cache, budget, opener):
    lat, lon = p[:2]
    if abs(lat) > 85.05112878: return None
    spain = (-10 <= lon <= 4.5 and 35.5 <= lat <= 44) or (-18.5 <= lon <= -13 and 27 <= lat <= 30)
    sources = [('ign', 14)] if spain else []
    sources.append(('global', 12))
    for source, z in sources:
        x,y,u,v = tile_pixel(lat,lon,z)
        key = source,z,x,y
        if key not in cache:
            if budget[0] >= 24 or time.monotonic() >= budget[1]: continue
            budget[0] += 1
            url = f'https://xyz-mdt.idee.es/1.0.0/raster-dem/{z}/{x}/{y}.png' if source=='ign' else f'https://tiles.mapterhorn.com/{z}/{x}/{y}.webp'
            cache[key] = None
            try:
                request=urllib.request.Request(url,headers={'User-Agent':'Ciclorutas (personal route planner)'})
                with opener(request,timeout=min(5,max(0.1,budget[1]-time.monotonic()))) as response:
                    raw=response.read(2*1024*1024+1)
                if len(raw)>2*1024*1024: continue
                with Image.open(io.BytesIO(raw)) as im:
                    if im.size not in ((256,256),(512,512)): continue
                    cache[key]=im.convert('RGBA')
            except (OSError,ValueError,TimeoutError,Image.DecompressionBombError): continue
        im=cache[key]
        if im is None: continue
        r,g,b,a=im.getpixel((int(u*im.width),int(v*im.height)))
        if a!=255: continue
        h=-10000+(r*65536+g*256+b)*.1 if source=='ign' else r*256+g+b/256-32768
        if -500<=h<=9000: return round(h,1)
    return None


def complete_local(segments):
    """Repair exact duplicates and short bracketed gaps, without network access."""
    result=[[p[:3] for p in group] for group in segments]
    known={tuple(p[:2]):p[2] for group in result for p in group if p[2] is not None}
    original_missing=sum(p[2] is None for group in result for p in group)
    for group in result:
        for p in group:
            if p[2] is None: p[2]=known.get(tuple(p[:2]))
        i=0
        while i<len(group):
            if group[i][2] is not None: i+=1; continue
            start=i
            while i<len(group) and group[i][2] is None: i+=1
            if start==0 or i==len(group): continue
            distances=[0.0]
            for j in range(start,i+1): distances.append(distances[-1]+planned_gpx.distance(group[j-1],group[j]))
            if 0<distances[-1]<=100:
                a,b=group[start-1][2],group[i][2]
                for j in range(start,i): group[j][2]=round(a+(b-a)*distances[j-start+1]/distances[-1],1)
    return result, known, original_missing


def complete(segments, sampler=None):
    """Copy geometry, repair exact duplicates and small bracketed gaps, then sample DEM."""
    if not _lock.acquire(blocking=False): raise ElevationError('Ya se están completando elevaciones. Inténtalo más tarde.')
    try:
        result,known,original_missing = complete_local(segments)
        cache={}; budget=[0,time.monotonic()+35]; opener=urllib.request.build_opener(NoRedirect()).open
        for group in result:
            for p in group:
                if p[2] is None:
                    key=tuple(p[:2])
                    if key not in known: known[key]=sampler(p) if sampler else sample_dem(p,cache,budget,opener)
                    p[2]=known[key]
        remaining=sum(p[2] is None for group in result for p in group)
        return result,original_missing-remaining,remaining
    finally: _lock.release()
