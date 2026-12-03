"""Bounded two-point BRouter requests. No credentials or existing tracks sent."""
import math
import threading
import urllib.parse
import urllib.request
from urllib.error import URLError
import planned_gpx

URL = 'https://brouter.de/brouter'
PROFILES = {'Gravel':'gravel','Carretera':'fastbike','MTB':'mtb','Cicloturismo':'trekking'}
MAX_RESPONSE = 8 * 1024 * 1024
_lock = threading.BoundedSemaphore(1)

class RoutingError(Exception): pass

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise RoutingError('Redirección inesperada de BRouter')


def point(value):
    if not isinstance(value,list) or len(value)!=2 or any(type(x) not in (int,float) or not math.isfinite(x) or abs(x)>limit for x,limit in zip(value,(90,180))):
        raise ValueError('Coordenadas inválidas')
    return value


def calculate(body, opener=None):
    if not isinstance(body,dict): raise ValueError('Datos inválidos')
    profile=body.get('profile')
    if not isinstance(profile,str) or profile not in PROFILES: raise ValueError('Perfil inválido')
    a,b=point(body.get('start')),point(body.get('end'))
    d=planned_gpx.distance(a,b)
    if not 1<=d<=100000: raise ValueError('Selecciona puntos separados entre 1 m y 100 km')
    query=urllib.parse.urlencode({'lonlats':f'{a[1]:.7f},{a[0]:.7f}|{b[1]:.7f},{b[0]:.7f}','profile':PROFILES[profile],'alternativeidx':0,'format':'gpx','timode':0})
    req=urllib.request.Request(URL+'?'+query,headers={'User-Agent':'Ciclorutas/3.9 (personal route planner)','Accept':'application/gpx+xml, application/xml, text/xml'})
    if not _lock.acquire(blocking=False): raise RoutingError('BRouter ocupado. Inténtalo de nuevo.')
    try:
        try:
            with (opener or urllib.request.build_opener(NoRedirect()).open)(req,timeout=20) as response:
                raw=response.read(MAX_RESPONSE+1)
            if len(raw)>MAX_RESPONSE: raise ValueError('Respuesta demasiado grande')
            result=planned_gpx.parse(raw,'brouter.gpx')
            if len(result['segments'])!=1: raise ValueError('Tramo discontinuo')
            pts=[p[:3] for p in result['segments'][0]]
            if planned_gpx.distance(a,pts[0])>100 or planned_gpx.distance(b,pts[-1])>100: raise ValueError('Puntos demasiado alejados de la vía')
            return {'points':pts}
        except (URLError, OSError, ValueError, TimeoutError) as e:
            raise RoutingError('No se pudo calcular el tramo con BRouter. Prueba otro punto o el modo Manual.') from e
    finally:
        _lock.release()
