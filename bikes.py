"""Bicycle metadata, sensor rules and persistent assignments. No network access."""
import datetime
import math
import re
import uuid


EXTRA = {'weight':'REAL', 'chainrings':'TEXT', 'cassette':'TEXT', **{f'{side}_{key}': typ for side in ('front','rear') for key,typ in [('brand','TEXT'),('model','TEXT'),('etrto','TEXT'),('mount','TEXT'),('circumference','REAL')]}}
HISTORY_TYPES = ('Reparación','Accesorios','Consumibles','Otros')

def init(conn):
    conn.executescript('''
    CREATE TABLE IF NOT EXISTS bikes (id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL DEFAULT '', color TEXT NOT NULL, acquired TEXT NOT NULL DEFAULT '', price REAL, serial TEXT NOT NULL DEFAULT '', seller TEXT NOT NULL DEFAULT '', pressure_front REAL, pressure_rear REAL, initial_km REAL NOT NULL DEFAULT 0, initial_date TEXT NOT NULL DEFAULT '', archived INTEGER NOT NULL DEFAULT 0, is_default INTEGER NOT NULL DEFAULT 0, photo BLOB);
    CREATE TABLE IF NOT EXISTS route_bikes (id TEXT PRIMARY KEY, bike_id TEXT, source TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS bike_sensors (sensor TEXT PRIMARY KEY, bike_id TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS bike_history (id TEXT PRIMARY KEY, bike_id TEXT NOT NULL, date TEXT NOT NULL, item TEXT NOT NULL, price REAL);
    CREATE INDEX IF NOT EXISTS route_bikes_bike ON route_bikes(bike_id);
    CREATE INDEX IF NOT EXISTS bike_history_bike ON bike_history(bike_id);
    ''')
    for table, columns in [('bikes', EXTRA), ('bike_history', {'type': "TEXT NOT NULL DEFAULT 'Otros'"})]:
        existing = {r[1] for r in conn.execute('PRAGMA table_info('+table+')')}
        for col, typ in columns.items():
            if col not in existing: conn.execute(f'ALTER TABLE {table} ADD COLUMN {col} {typ}')


def text(value, limit=200):
    if not isinstance(value, str) or len(value)>limit: raise ValueError('Texto inválido')
    return value.strip()


def number(value, maximum=1e9):
    if value is None or value=='': return None
    if isinstance(value,bool): raise ValueError('Número inválido')
    value=float(value)
    if not math.isfinite(value) or not 0<=value<=maximum: raise ValueError('Número fuera de rango')
    return value


def date(value):
    value=text(value,10)
    if value and datetime.date.fromisoformat(value).isoformat()!=value: raise ValueError('Fecha inválida')
    return value


def get_bikes(conn):
    return [dict(row) for row in conn.execute('SELECT id,name,kind,color,acquired,price,serial,seller,pressure_front,pressure_rear,initial_km,initial_date,archived,is_default,photo IS NOT NULL AS has_photo,' + ','.join(EXTRA) + ' FROM bikes ORDER BY archived,is_default DESC,name COLLATE NOCASE')]


def save(conn, body, bid=None):
    if not isinstance(body,dict): raise ValueError('Datos inválidos')
    name=text(body.get('name','')); color=text(body.get('color','#32846b'),7)
    if not name or not re.fullmatch(r'#[0-9a-fA-F]{6}',color): raise ValueError('Nombre o color inválido')
    archived=int(body.get('archived') is True); default=int(body.get('is_default') is True and not archived)
    previous = conn.execute('SELECT * FROM bikes WHERE id=?',(bid,)).fetchone() if bid else None
    vals=(name,text(body.get('kind','')),color,date(body.get('acquired','')),number(body.get('price')),text(body.get('serial','')),text(body.get('seller','')),number(body.get('pressure_front'),30),number(body.get('pressure_rear'),30),number(body.get('initial_km', previous['initial_km'] if previous else 0)) or 0,date(body.get('initial_date', previous['initial_date'] if previous else '')),archived,default)
    if bid and not conn.execute('SELECT 1 FROM bikes WHERE id=?',(bid,)).fetchone(): raise ValueError('Bicicleta no encontrada')
    if default: conn.execute('UPDATE bikes SET is_default=0')
    cols='name,kind,color,acquired,price,serial,seller,pressure_front,pressure_rear,initial_km,initial_date,archived,is_default'
    extra=[]
    for key, typ in EXTRA.items():
        value=body.get(key, previous[key] if previous else None)
        if typ=='REAL':
            value=number(value, 100 if key=='weight' else 4000)
            if value is not None and value<=0: raise ValueError('Medida inválida')
        else:
            value=text(value or '',200)
            if key in ('chainrings','cassette') and value:
                if not re.fullmatch(r'\d{1,3}(?:[-/]\d{1,3}){0,19}',value) or any(not 5<=int(x)<=100 for x in re.split('[-/]',value)): raise ValueError('Dentado inválido')
            if key.endswith('_etrto') and value:
                commercial=re.fullmatch(r'700\s*c?\s*[x×]\s*([1-9]\d{1,2})\s*c?',value,re.I)
                if commercial: value=commercial[1]+'-622'
            if key.endswith('_etrto') and value and not re.fullmatch(r'[1-9]\d{1,2}-[1-9]\d{2}',value): raise ValueError('ETRTO inválido (ej. 40-622)')
            if key.endswith('_mount') and value not in ('','Tubeless','Cámara','Cámara con autosellante'): raise ValueError('Montaje inválido')
        extra.append(value)
    cols+=','+','.join(EXTRA); vals+=tuple(extra)
    if bid: conn.execute('UPDATE bikes SET '+','.join(c+'=?' for c in cols.split(','))+' WHERE id=?',(*vals,bid))
    else:
        bid=uuid.uuid4().hex
        conn.execute('INSERT INTO bikes(id,'+cols+') VALUES ('+','.join(['?']*(len(vals)+1))+')',(bid,*vals))
    return bid


# ANT+ standardized device types; never use the head unit or HR strap.
SENSOR_KINDS={11:'Potencia',121:'Velocidad y cadencia',122:'Cadencia',123:'Velocidad'}


def sensor_keys(messages):
    found=set()
    for kind,v in messages:
        if kind!='device_info': continue
        # Raw ANT+ source/device types are used because enum labels vary by decoder.
        source=v.get('source_type'); dtype=v.get('device_type')
        if source not in (1,'antplus','ant_plus'): continue
        if dtype not in SENSOR_KINDS: continue
        ant=v.get('ant_device_number'); tx=v.get('ant_transmission_type')
        if isinstance(ant,int) and 0<ant<65535 and isinstance(tx,int) and 0<=tx<255:
            found.add(f'ant:{dtype}:{ant}:{tx}')
        else:
            serial=v.get('serial_number'); manufacturer=v.get('manufacturer')
            if isinstance(serial,int) and 0<serial<4294967295 and isinstance(manufacturer,int) and 0<=manufacturer<65535:
                found.add(f'serial:{dtype}:{manufacturer}:{serial}')
    return sorted(found)


def sensor_label(key):
    return SENSOR_KINDS.get(int(key.split(':')[1]),'Sensor')


def valid_sensor(key):
    return isinstance(key,str) and bool(re.fullmatch(r'(?:ant|serial):(?:11|121|122|123):[0-9]{1,10}:[0-9]{1,10}',key))


def rules(conn):
    return {r[0]:r[1] for r in conn.execute('SELECT s.sensor,s.bike_id FROM bike_sensors s JOIN bikes b ON b.id=s.bike_id WHERE b.archived=0')}


def automatic(sensors, links, default=None):
    matches={links[s] for s in sensors if s in links}
    if len(matches)>1: return None,'conflict'
    if matches: return next(iter(matches)),'sensor'
    return (default,'default') if default else (None,'unknown')


def assign(conn, rid, bid, sensors=(), auto=False):
    if auto:
        default=conn.execute('SELECT id FROM bikes WHERE is_default=1 AND archived=0').fetchone()
        bid,source=automatic(sensors,rules(conn),default[0] if default else None)
    else:
        if bid is not None and not conn.execute('SELECT 1 FROM bikes WHERE id=?',(bid,)).fetchone(): raise ValueError('Bicicleta no encontrada')
        source='manual'
    conn.execute('INSERT OR REPLACE INTO route_bikes VALUES (?,?,?)',(rid,bid,source))
    return bid,source


def annotate(conn, routes):
    # Persist first assignment; later defaults cannot relabel historical rides.
    existing={r[0]:(r[1],r[2]) for r in conn.execute('SELECT * FROM route_bikes')}
    links=rules(conn)
    default=conn.execute('SELECT id FROM bikes WHERE is_default=1 AND archived=0').fetchone()
    for r in routes:
        rid=r['id']; old=existing.get(rid)
        if old is None or old[1] == 'unknown':
            new=automatic(r.get('sensors',[]),links,default[0] if default and old is None else None)
            if new!=old:
                # Avoid overwriting a concurrent manual edit.
                if old is None: conn.execute('INSERT OR IGNORE INTO route_bikes VALUES (?,?,?)',(rid,*new))
                else: conn.execute("UPDATE route_bikes SET bike_id=?,source=? WHERE id=? AND source='unknown'",(*new,rid))
                row=conn.execute('SELECT bike_id,source FROM route_bikes WHERE id=?',(rid,)).fetchone()
                old=tuple(row) if row else new
        r['bike_id'],r['bike_source']=old
