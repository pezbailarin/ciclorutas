from flask import Flask, jsonify, request, render_template, send_from_directory, abort, send_file
from pathlib import Path
import os
import sqlite3
import fcntl
from functools import wraps
from contextlib import contextmanager
import math
import logging
import hashlib
import json
import uuid
import gzip
import threading
import time
import datetime
import io
import re
import urllib.request
import urllib.error
import urllib.parse
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import xml.etree.ElementTree as ET
from fit_data import read_fit_messages
import bikes
import duplicates
import comparisons
import records
import performance
import planned_elevation
from PIL import Image
from limits import MAX_ACTIVITY_BYTES, MAX_IMAGE_PIXELS, MAX_UPLOAD_IMAGE_BYTES
from photo_service import jpeg, atomic_write

VERSION = '4.2.1'
DEMO_ROOT = globals().get('DEMO_ROOT')
POI_TYPES = {'general':'General','photo':'Fotografía','water':'Fuente','monument':'Monumento','viewpoint':'Mirador','danger':'Peligro','crossing':'Indicaciones','food':'Avituallamiento','interest':'Lugar de interés'}
POI_SYMBOLS = {'general':'Waypoint','photo':'Camera','water':'Drinking Water','monument':'Building','viewpoint':'Scenic Area','danger':'Danger Area','crossing':'Crossing','food':'Food','interest':'Flag'}

def poi_type(row):
    return row['category'] if row['category'] in POI_TYPES else ('photo' if row['photo'] else 'general')

try:
    LOCAL_ZONE = ZoneInfo(os.environ.get('TZ', 'Europe/Madrid'))
except (ZoneInfoNotFoundError, ValueError):
    LOCAL_ZONE = ZoneInfo('Europe/Madrid')
MONTHS = ('enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre')

def default_route_name(route):
    try:
        d = route_local_date(route)
        if d is None: return route['filename']
        return f'Salida del {d.day} de {MONTHS[d.month-1]}'
    except (KeyError, ValueError, TypeError):
        return route['filename']

def route_local_date(route):
    try:
        d = datetime.datetime.fromisoformat(route['start_time'])
        if d.tzinfo is None: d = d.replace(tzinfo=datetime.timezone.utc)
        return d.astimezone(LOCAL_ZONE)
    except (KeyError, TypeError, ValueError): return None

def automatic_names(routes, custom):
    groups = {}; result = {}
    for route in routes:
        rid = route['id']
        if rid in custom: continue
        result[rid] = default_route_name(route)
        d = route_local_date(route)
        if d: groups.setdefault(d.date(), []).append((d,rid))
    for group in groups.values():
        if len(group) < 2: continue
        minutes = {}
        for d,rid in group: minutes.setdefault(d.strftime('%H:%M'), []).append((d,rid))
        for minute, items in minutes.items():
            for i,(d,rid) in enumerate(sorted(items),1):
                result[rid] += ' · '+minute + (f' ({i})' if len(items)>1 else '')
    return result

def resolved_route_name(route, with_base=False):
    files = all_route_files()
    with db() as conn:
        custom = dict(conn.execute('SELECT id,name FROM route_names'))
        summaries = {r['id']:json.loads(r['payload']) for r in conn.execute('SELECT id,payload FROM route_summary') if r['id'] in files}
    rid = route['id']
    if rid in custom: return (custom[rid], custom[rid]) if with_base else custom[rid]
    summaries[rid] = route
    # Listing normally populates the summaries; fill only missing entries on direct access.
    for key,path in files.items():
        if key not in summaries and key not in custom:
            try: summaries[key] = compact_summary(key,path)
            except Exception: pass
    name = automatic_names([r for r in summaries.values() if not r.get('zero_distance')],custom).get(rid,default_route_name(route))
    return (name, None) if with_base else name

app = Flask(__name__)
app.logger.setLevel(logging.INFO)
# Log only fixed event names, counts and exception classes, never payloads.
_logged_fit_errors = set()
_last_logged_files = None
_fit_error_lock = threading.Lock()

def log_fit_error(route_id, exc):
    with _fit_error_lock:
        key = (route_id, type(exc).__name__)
        if key in _logged_fit_errors:
            return
        if len(_logged_fit_errors) >= 1024:
            _logged_fit_errors.clear()
        _logged_fit_errors.add(key)
    app.logger.warning('event=fit_read_failed error=%s', type(exc).__name__)

app.config['MAX_CONTENT_LENGTH'] = MAX_ACTIVITY_BYTES + 1024 * 1024


def json_object():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        abort(400, 'Se esperaba un objeto JSON')
    return body


@app.errorhandler(413)
def too_large(error):
    return jsonify(error='Petición demasiado grande'), 413


@app.after_request
def public_asset_release(response):
    if request.endpoint == 'static' and request.path.startswith(('/static/js/', '/static/css/')):
        response.headers['X-Ciclorutas-Release'] = VERSION
    return response


@app.after_request
def compress_json(response):
    if response.mimetype == 'application/json' and not response.direct_passthrough and not response.headers.get('Content-Encoding'):
        response.vary.add('Accept-Encoding')
        # Compare the actual representation, not a guessed database revision.
        # The weak validator is identical for compressed and uncompressed JSON.
        if (request.method == 'GET' and response.status_code == 200
                and request.path in ('/api/routes', '/api/poi', '/api/planned-routes')):
            revision = hashlib.sha256(response.get_data()).hexdigest()
            response.set_etag(revision, weak=True)
            if request.args.get('refresh') != '1' and request.if_none_match.contains_weak(revision):
                response.status_code = 304
                response.set_data(b'')
                return response
        if request.accept_encodings['gzip'] > 0 and len(response.get_data()) >= 4096:
            data = gzip.compress(response.get_data(), compresslevel=3, mtime=0)
            response.set_data(data)
            response.headers['Content-Encoding'] = 'gzip'
    return response


DATA = DEMO_ROOT / 'data' if DEMO_ROOT else Path(os.environ.get('CICLORUTAS_DATA_DIR', '/data'))
FIT = DEMO_ROOT / 'fits' if DEMO_ROOT else Path(os.environ.get('CICLORUTAS_FIT_DIR', str(DATA/'fits')))
HISTORY = DEMO_ROOT / 'history' if DEMO_ROOT else Path(os.environ.get('CICLORUTAS_HISTORY_DIR', str(DATA/'history')))
BACKGROUND_ENABLED = not DEMO_ROOT and os.environ.get('CICLORUTAS_BACKGROUND', '1') != '0'
# Capture the initial state before any application tables or directories are created.
FRESH_INSTALL = not DATA.exists() or not any(DATA.iterdir())
DATA.mkdir(exist_ok=True)
FIT.mkdir(exist_ok=True)
HISTORY.mkdir(exist_ok=True)
PHOTOS = DATA / 'photos'
PHOTOS.mkdir(exist_ok=True)
IMPORTS = DATA / 'imports'
IMPORTS.mkdir(exist_ok=True)


@contextmanager
def photo_lock():
    # Shared with the host backup utility; never hold across Immich downloads.
    with (DATA / '.photo-backup.lock').open('a+b') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def photo_write(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        with photo_lock():
            return fn(*args, **kwargs)
    return wrapped


@contextmanager
def db():
    conn = sqlite3.connect(DATA / 'map.sqlite', timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


with db() as conn:
    conn.execute('PRAGMA journal_mode=WAL')
    bikes.init(conn)
    conn.execute('CREATE TABLE IF NOT EXISTS route_added (id TEXT PRIMARY KEY, added REAL NOT NULL)')
    conn.execute('CREATE TABLE IF NOT EXISTS route_summary (id TEXT PRIMARY KEY, stamp TEXT NOT NULL, payload TEXT NOT NULL)')
    conn.execute('CREATE TABLE IF NOT EXISTS route_overview (id TEXT PRIMARY KEY, stamp TEXT NOT NULL, payload TEXT NOT NULL)')
    conn.execute(
        'CREATE TABLE IF NOT EXISTS poi ('
        'id TEXT PRIMARY KEY, route TEXT NOT NULL, lat REAL, lon REAL, '
        'name TEXT, note TEXT, photo TEXT)'
    )
    conn.execute(
        'CREATE TABLE IF NOT EXISTS cache ('
        'id TEXT PRIMARY KEY, stamp TEXT, payload TEXT)'
    )
    conn.execute(
        'CREATE TABLE IF NOT EXISTS route_names ('
        'id TEXT PRIMARY KEY, name TEXT NOT NULL)'
    )
    conn.execute(
        'CREATE TABLE IF NOT EXISTS route_notes ('
        'id TEXT PRIMARY KEY, note TEXT NOT NULL)'
    )
    conn.execute(
        'CREATE TABLE IF NOT EXISTS hidden_routes ('
        'id TEXT PRIMARY KEY)'
    )


with db() as conn:
    conn.execute("CREATE TABLE IF NOT EXISTS purged_routes (id TEXT PRIMARY KEY)")

with db() as conn:
    if 'category' not in {r[1] for r in conn.execute('PRAGMA table_info(poi)')}:
        conn.execute("ALTER TABLE poi ADD COLUMN category TEXT NOT NULL DEFAULT 'auto'")
    conn.execute('CREATE INDEX IF NOT EXISTS poi_route_idx ON poi(route)')
    conn.execute('CREATE TABLE IF NOT EXISTS route_weather (id TEXT PRIMARY KEY, stamp TEXT NOT NULL, payload TEXT NOT NULL, retry REAL NOT NULL DEFAULT 0)')
    conn.execute('CREATE TABLE IF NOT EXISTS fit_hash (path TEXT PRIMARY KEY, stamp TEXT NOT NULL, digest TEXT NOT NULL)')

with db() as conn:
    conn.execute('CREATE TABLE IF NOT EXISTS duplicate_rejections (a TEXT NOT NULL,b TEXT NOT NULL, PRIMARY KEY(a,b))')
    conn.execute('CREATE TABLE IF NOT EXISTS duplicate_candidates (a TEXT NOT NULL,b TEXT NOT NULL,payload TEXT NOT NULL, PRIMARY KEY(a,b))')
    conn.execute('CREATE TABLE IF NOT EXISTS activity_fingerprints (id TEXT PRIMARY KEY,stamp TEXT NOT NULL,payload TEXT NOT NULL)')
    conn.execute('CREATE TABLE IF NOT EXISTS activity_sources (member TEXT PRIMARY KEY, canonical TEXT NOT NULL, snapshot TEXT NOT NULL, sequence INTEGER NOT NULL)')
    conn.execute('CREATE INDEX IF NOT EXISTS activity_sources_canonical ON activity_sources(canonical,sequence)')
    conn.execute('CREATE TABLE IF NOT EXISTS duplicate_seen (id TEXT PRIMARY KEY, stamp TEXT NOT NULL)')
    conn.execute('CREATE TABLE IF NOT EXISTS comparison_geometry (id TEXT PRIMARY KEY,stamp TEXT NOT NULL,payload TEXT NOT NULL)')
    conn.execute('CREATE TABLE IF NOT EXISTS duplicate_config (key TEXT PRIMARY KEY, value TEXT NOT NULL)')


def hidden_ids():
    with db() as conn:
        return {row[0] for row in conn.execute('SELECT id FROM hidden_routes')}


def route_name(route_id, default_name):
    with db() as conn:
        row = conn.execute('SELECT name FROM route_names WHERE id=?', (route_id,)).fetchone()
    return row[0] if row else default_name


def route_note(route_id):
    with db() as conn:
        row = conn.execute('SELECT note FROM route_notes WHERE id=?', (route_id,)).fetchone()
    return row[0] if row else ''


def poi_flags_map(include_hidden=False):
    query = (
        'SELECT route, '
        'MAX(CASE WHEN COALESCE(photo, "") <> "" THEN 1 ELSE 0 END) AS has_photo, '
        'MAX(CASE WHEN COALESCE(photo, "") = "" THEN 1 ELSE 0 END) AS has_text_only '
        'FROM poi'
    )
    if not include_hidden:
        query += ' WHERE route NOT IN (SELECT id FROM hidden_routes)'
    query += ' GROUP BY route'
    with db() as conn:
        rows = conn.execute(query).fetchall()
    return {
        row['route']: {
            'poi_has_photo': bool(row['has_photo']),
            'poi_text_only': bool(row['has_text_only']),
        }
        for row in rows
    }


_inventory_lock = threading.RLock()
_inventory = None

def invalidate_inventory():
    global _inventory
    with _inventory_lock:
        _inventory = None

def directory_stamp(folder):
    try: return folder.stat().st_mtime_ns
    except OSError: return None

def all_route_files(include_hidden=False):
    global _inventory, _last_logged_files
    with _inventory_lock:
        dirs = tuple(directory_stamp(p) for p in (HISTORY, FIT, IMPORTS))
        now = time.monotonic()
        if _inventory is None or _inventory[0] != dirs or now - _inventory[1] >= 15:
            files, hidden = _scan_route_files()
            if _last_logged_files is not None:
                added = len(set(files) - _last_logged_files)
                if added:
                    app.logger.info('event=routes_discovered count=%d', added)
            _last_logged_files = set(files)
            _inventory = (dirs, now, files, hidden)
        _, _, files, hidden = _inventory
        return {rid:path for rid,path in files.items() if include_hidden or rid not in hidden}

_collision_state = set()
_collision_lock = threading.Lock()

def raw_route_files():
    global _collision_state
    files = {}; collisions = set()
    for folder in (HISTORY, FIT, IMPORTS):
        for path in sorted(folder.iterdir() if folder.exists() else []):
            if not path.is_file() or path.is_symlink() or path.suffix.lower() not in ('.fit','.gpx','.tcx') or path.name.startswith('.'):
                continue
            rid = hashlib.sha256(path.name.encode()).hexdigest()[:24]
            if rid in files and files[rid] != path: collisions.add(rid)
            files[rid] = path
    with _collision_lock:
        if collisions != _collision_state:
            if collisions: app.logger.warning('event=activity_filename_collision count=%d',len(collisions))
            _collision_state = collisions
    return files


def _scan_route_files():
    files = raw_route_files()
    with db() as conn:
        merged = dict(conn.execute('SELECT member,canonical FROM activity_sources'))
        purged = {row[0] for row in conn.execute("SELECT id FROM purged_routes")}
        hidden = {row[0] for row in conn.execute("SELECT id FROM hidden_routes")}
        protected = {row[0] for row in conn.execute("SELECT id FROM route_names UNION SELECT id FROM route_notes UNION SELECT route FROM poi UNION SELECT route FROM immich_imports UNION SELECT id FROM personalized_routes UNION SELECT id FROM route_bikes WHERE bike_id IS NOT NULL OR source='manual'")} | hidden | purged | set(merged) | set(merged.values())
        known = {row[0] for row in conn.execute('SELECT id FROM route_summary UNION SELECT id FROM route_added')}
        hashes = {row['path']: (row['stamp'], row['digest']) for row in conn.execute('SELECT * FROM fit_hash')}
    groups = {}; updates = []
    for rid, path in files.items():
        try:
            stamp = fit_stamp(path); key = str(path)
            cached = hashes.get(key)
            if cached and cached[0] == stamp: digest = cached[1]
            else:
                with path.open('rb') as f: digest = hashlib.file_digest(f, 'sha256').hexdigest()
                if fit_stamp(path) != stamp: raise OSError('FIT changed')
                updates.append((key, stamp, digest))
            groups.setdefault(digest, []).append(rid)
        except OSError:
            groups.setdefault('unreadable:'+rid, []).append(rid)
    if updates:
        with db() as conn: conn.executemany('INSERT OR REPLACE INTO fit_hash VALUES (?,?,?)', updates)
    keep = set()
    for ids in groups.values():
        owned = [rid for rid in ids if rid in protected]
        if owned: keep.update(owned)  # Never hide two independently annotated copies.
        else: keep.add(min(ids, key=lambda rid: (rid not in known, files[rid].parent != FIT, files[rid].name)))
    result = {rid:path for rid,path in files.items() if rid in keep and rid not in purged and rid not in merged}
    # Register first discovery once, even when summaries are regenerated.
    with db() as conn:
        recorded = {row[0] for row in conn.execute('SELECT id FROM route_added')}
        rows = []
        for rid, path in result.items():
            if rid in recorded: continue
            try:
                added = min(path.stat().st_mtime, time.time()) if rid in known else time.time()
            except OSError:
                continue
            rows.append((rid, added))
        conn.executemany('INSERT OR IGNORE INTO route_added VALUES (?,?)', rows)
    return result, hidden


def fit_stamp(path):
    st = path.stat()
    return f"{'v6' if path.suffix.lower() != '.fit' else 'v3'}:{st.st_mtime_ns}:{st.st_size}"


def group_paths(rid,path):
    with db() as conn:
        members=[r[0] for r in conn.execute('SELECT member FROM activity_sources WHERE canonical=? ORDER BY sequence',(rid,))]
    if not members: return [(rid,path)]
    raw=raw_route_files()
    if any(m not in raw for m in members): raise ValueError('Falta un archivo de origen de la actividad fusionada')
    return [(rid,path)]+[(m,raw[m]) for m in members]


def activity_stamp(rid,path):
    sources=group_paths(rid,path)
    if len(sources)==1: return fit_stamp(path)
    return 'merge2:'+hashlib.sha256(json.dumps([(m, str(p),fit_stamp(p)) for m,p in sources]).encode()).hexdigest()


_merged_lock=threading.RLock()
_merged_cache=None

def activity_messages(rid,path):
    global _merged_cache
    sources=group_paths(rid,path)
    if len(sources)==1: return read_fit_messages(path),{'primary':rid}
    key=tuple((m,str(p),fit_stamp(p)) for m,p in sources)
    with _merged_lock:
        if _merged_cache is not None and _merged_cache[0]==key: return _merged_cache[1]
        result=duplicates.combine([(m,p,read_fit_messages(p)) for m,p in sources])
        if sum(k=='record' for k,r in result[0])<=30000: _merged_cache=(key,result)
        return result


def parse_fit(route_id, path):
    stamp = activity_stamp(route_id,path)
    with db() as conn:
        row = conn.execute(
            'SELECT payload FROM cache WHERE id=? AND stamp=?',
            (route_id, stamp)
        ).fetchone()
    if row:
        cached=json.loads(row[0])
        if 'sensors' in cached: return cached

    points = []
    summary = {}
    session_distances = []
    record_movement = False
    wanted = (
        'start_time', 'total_distance', 'total_timer_time', 'total_elapsed_time',
        'total_moving_time', 'avg_speed', 'enhanced_avg_speed', 'max_speed',
        'enhanced_max_speed', 'avg_heart_rate', 'max_heart_rate', 'avg_cadence',
        'max_cadence', 'total_ascent', 'total_descent', 'total_calories',
        'avg_power', 'max_power'
    )

    messages, provenance = activity_messages(route_id,path)
    for message_name, values in messages:
        if message_name == 'record':
            distance = values.get('distance')
            if isinstance(distance, (int, float)) and distance > 0:
                record_movement = True
            lat = values.get('position_lat')
            lon = values.get('position_long')
            if lat is not None and lon is not None:
                lat = lat * 180 / 2**31
                lon = lon * 180 / 2**31
                if abs(lat) <= 90 and abs(lon) <= 180:
                    points.append([lat, lon])
        elif message_name == 'session':
            session_distances.append(values.get('total_distance'))
            for key in wanted:
                value = values.get(key)
                if isinstance(value, datetime.datetime):
                    if value.tzinfo is None:
                        value = value.replace(tzinfo=datetime.timezone.utc)
                    value = value.isoformat()
                summary[key] = value

    zero_distance = bool(session_distances) and all(d == 0 for d in session_distances) and not record_movement
    result = {'id': route_id, 'filename': path.name.split('--',1)[-1] if path.parent == IMPORTS else path.name, 'points': points, 'zero_distance': zero_distance, 'sensors': bikes.sensor_keys(messages), **summary}
    if len(provenance)>1: result['source_provenance']=provenance
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        if not conn.execute('SELECT 1 FROM purged_routes WHERE id=?',(route_id,)).fetchone():
            conn.execute('INSERT OR REPLACE INTO cache VALUES (?,?,?)',(route_id, stamp, json.dumps(result)))
    return result


def compact_summary(route_id, path, cached_rows=None, include_revision=False):
    stamp = activity_stamp(route_id,path)
    if cached_rows is None:
        with db() as conn:
            row = conn.execute('SELECT payload FROM route_summary WHERE id=? AND stamp=?', (route_id, stamp)).fetchone()
    else:
        entry=cached_rows.get(route_id)
        row=(entry[1],) if entry and entry[0]==stamp else None
    if row:
        cached=json.loads(row[0])
        if 'sensors' in cached: return dict(cached, statistics_revision=hashlib.sha256(stamp.encode()).hexdigest()) if include_revision else cached
    route = parse_fit(route_id, path)
    summary = {k: v for k, v in route.items() if k != 'points'}
    with db() as conn:
        conn.execute('INSERT OR REPLACE INTO route_summary VALUES (?,?,?)', (route_id, stamp, json.dumps(summary)))
    return dict(summary, statistics_revision=hashlib.sha256(stamp.encode()).hexdigest()) if include_revision else summary


def projected(point):
    lat, lon = point
    lat = max(-85.0511287798, min(85.0511287798, lat))
    return (6378137 * math.radians(lon), 6378137 * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


def simplify(points, xy, tolerance=12):
    # Iterative Douglas-Peucker in projected metres, preserving endpoints.
    if len(points) < 3:
        return points
    keep = {0, len(points)-1}; stack = [(0, len(points)-1)]
    while stack:
        a, b = stack.pop(); x, y = xy[a]; u, v = xy[b]; dx, dy = u-x, v-y
        length = dx*dx+dy*dy; best = tolerance*tolerance; index = None
        for i in range(a+1,b):
            px, py = xy[i]; t = max(0,min(1,((px-x)*dx+(py-y)*dy)/length)) if length else 0
            d = (px-x-t*dx)**2+(py-y-t*dy)**2
            if d > best: best, index = d, i
        if index is not None:
            keep.add(index); stack.extend(((a,index),(index,b)))
    return [points[i] for i in sorted(keep)]


_overview_lock = threading.Lock()
OVERVIEW_VERSION = 'overview2:'
HEAT_CELL_SIZE = 25

def overview(route_id, path):
    with _overview_lock:
        return _overview(route_id, path)

def _overview(route_id, path):
    stamp = OVERVIEW_VERSION + activity_stamp(route_id,path)
    with db() as conn:
        row = conn.execute('SELECT payload FROM route_overview WHERE id=? AND stamp=?', (route_id, stamp)).fetchone()
    if row: return json.loads(row[0])
    route = parse_fit(route_id,path); points = route['points']; xy = [projected(p) for p in points]
    cells = sorted({(math.floor(x/HEAT_CELL_SIZE),math.floor(y/HEAT_CELL_SIZE)) for x,y in xy})
    result = {'id':route_id, 'points':simplify(points,xy), 'cells':cells, 'zero_distance':route.get('zero_distance',False)}
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        if not conn.execute('SELECT 1 FROM purged_routes WHERE id=?',(route_id,)).fetchone():
            conn.execute('INSERT OR REPLACE INTO route_overview VALUES (?,?,?)',(route_id,stamp,json.dumps(result)))
    return result


@app.post('/api/tracks')
def tracks_batch():
    body = json_object()
    ids = body.get('ids') if isinstance(body,dict) else None
    if not isinstance(ids,list) or any(not isinstance(i,str) for i in ids): abort(400)
    files = all_route_files(); result=[]; errors=[]
    heat = body.get('heat') is True
    fine_heat = body.get('heat_resolution') == HEAT_CELL_SIZE
    for rid in dict.fromkeys(ids):
        if rid not in files: continue
        try:
            item = overview(rid,files[rid])
            if not item['zero_distance']:
                result.append({'id':rid,'points':item['points'], **({'cells':item['cells'] if fine_heat else sorted({(x//4,y//4) for x,y in item['cells']}), 'cell_size':HEAT_CELL_SIZE if fine_heat else 100} if heat else {})})
        except Exception as exc:
            log_fit_error(rid, exc)
            errors.append(rid)
    return jsonify(tracks=result,errors=errors)


@app.get('/manifest.webmanifest')
def pwa_manifest():
    return send_from_directory(app.static_folder, 'pwa/manifest.webmanifest', mimetype='application/manifest+json')


@app.get('/sw.js')
def pwa_worker():
    # Root scope, without templating or session/CSRF data. The release value
    # changes the worker bytes even when its implementation has not changed.
    source = (Path(app.static_folder) / 'pwa' / 'sw.js').read_text(encoding='utf-8')
    assets = sorted('/static/' + path.relative_to(app.static_folder).as_posix()
                    for folder, suffix in (('js', '*.js'), ('css', '*.css'))
                    for path in (Path(app.static_folder) / folder).glob(suffix))
    source = source.replace('/*__PWA_CONFIG__*/', 'const RELEASE = ' + json.dumps(VERSION)
                            + '; const ASSETS = new Set(' + json.dumps(assets) + ');')
    response = app.response_class(source, mimetype='application/javascript')
    response.headers['Service-Worker-Allowed'] = '/'
    response.headers['Cache-Control'] = 'no-store'
    return response


@app.get('/')
def index():
    return render_template('index.html', carto_key='' if DEMO_ROOT else os.environ.get('CARTO_API_KEY', ''), immich_dark_style='https://tiles.immich.cloud/v1/style/dark.json' if DEMO_ROOT else os.environ.get('CICLORUTAS_IMMICH_DARK_STYLE', 'https://tiles.immich.cloud/v1/style/dark.json'), immich_light_style='https://tiles.immich.cloud/v1/style/light.json' if DEMO_ROOT else os.environ.get('CICLORUTAS_IMMICH_LIGHT_STYLE', 'https://tiles.immich.cloud/v1/style/light.json'), version=VERSION)



def duplicate_fingerprint(rid,path):
    stamp='fingerprint3:'+activity_stamp(rid,path)
    with db() as conn:
        row=conn.execute('SELECT payload FROM activity_fingerprints WHERE id=? AND stamp=?',(rid,stamp)).fetchone()
    if row: return json.loads(row[0])
    points=duplicates.fingerprint(activity_messages(rid,path)[0])
    reduced=duplicates.reduce_track(points)
    with db() as conn: conn.execute('INSERT OR REPLACE INTO activity_fingerprints VALUES (?,?,?)',(rid,stamp,json.dumps(reduced,separators=(',',':'))))
    return reduced


def scan_duplicates(only=None, incoming=None):
    files=all_route_files()
    tracks={}; errors=0
    for rid,path in files.items():
        try: tracks[rid]=duplicate_fingerprint(rid,path)
        except Exception as exc:
            errors+=1; log_fit_error(rid,exc)
    if incoming is not None: tracks['incoming']=duplicates.reduce_track(duplicates.fingerprint(incoming))
    with db() as conn:
        rejected={tuple(r) for r in conn.execute('SELECT a,b FROM duplicate_rejections')}
        members={rid:{rid} for rid in tracks}
        for member,canonical in conn.execute('SELECT member,canonical FROM activity_sources'):
            if canonical in members: members[canonical].add(member)
    found=[]
    ordered=sorted((v[0][0],v[-1][0],rid) for rid,v in tracks.items() if duplicates.timed(v))
    pairs=[]
    for i,(start,end,rid) in enumerate(ordered):
        for other_start,other_end,other in ordered[i+1:]:
            if other_start>=end: break
            if only is None or only in (rid,other): pairs.append(tuple(sorted((rid,other))))
    for rid,v in tracks.items():
        if len(v)<2 or duplicates.timed(v): continue
        for other,w in tracks.items():
            if rid==other or len(w)<2 or (not duplicates.timed(w) and other<rid): continue
            if only is None or only in (rid,other): pairs.append(tuple(sorted((rid,other))))
    for a,b in pairs:
        if any(tuple(sorted((x,y))) in rejected for x in members[a] for y in members[b]): continue
        result=duplicates.compare(tracks[a],tracks[b])
        if result: found.append(dict(a=a,b=b,**result))
    if incoming is None:
        with db() as conn:
            if only is None: conn.execute('DELETE FROM duplicate_candidates')
            else: conn.execute('DELETE FROM duplicate_candidates WHERE a=? OR b=?',(only,only))
            conn.executemany('INSERT OR REPLACE INTO duplicate_candidates SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM duplicate_rejections WHERE a=? AND b=?)',[(r['a'],r['b'],json.dumps(r),r['a'],r['b']) for r in found])
    return found,errors



_discovery_lock=threading.Lock()

def check_new_duplicates():
    if not _discovery_lock.acquire(blocking=False): return
    try:
        files=all_route_files()
        stamps={rid:fit_stamp(path) for rid,path in files.items()}
        with db() as conn:
            initialized=conn.execute("SELECT 1 FROM duplicate_config WHERE key='baseline'").fetchone()
            known=dict(conn.execute('SELECT id,stamp FROM duplicate_seen'))
            if not initialized:
                conn.executemany('INSERT OR IGNORE INTO duplicate_seen VALUES (?,?)',stamps.items())
                conn.execute("INSERT OR IGNORE INTO duplicate_config VALUES ('baseline','1')")
                return
        for rid,stamp in stamps.items():
            if known.get(rid)==stamp: continue
            scan_duplicates(only=rid)
            with db() as conn: conn.execute('INSERT OR REPLACE INTO duplicate_seen VALUES (?,?)',(rid,stamp))
    finally: _discovery_lock.release()


def duplicate_loop():
    while True:
        try: check_new_duplicates()
        except Exception as exc: app.logger.warning('event=duplicate_scan_failed error=%s',type(exc).__name__)
        time.sleep(60)

@app.route('/api/duplicates',methods=['GET','POST'])
def duplicate_list():
    errors=0
    if request.method=='POST': _,errors=scan_duplicates()
    files=all_route_files()
    with db() as conn: rows=[json.loads(r[0]) for r in conn.execute('SELECT payload FROM duplicate_candidates')]
    result=[]
    for r in rows:
        if r['a'] not in files or r['b'] not in files: continue
        for key in ('a','b'):
            rid=r[key]
            try: route=compact_summary(rid,files[rid])
            except Exception as exc:
                log_fit_error(rid,exc); route={'filename':files[rid].name,'error':'Archivo no disponible'}
            r[key+'_name']=route_name(rid,default_route_name(route)); r[key+'_file']=route['filename']; r[key+'_start']=route.get('start_time'); r[key+'_summary']={k:route.get(k) for k in ('total_distance','total_elapsed_time','total_timer_time','avg_heart_rate','max_heart_rate','avg_cadence','total_ascent','avg_speed','total_calories')}
            with db() as conn:
                r[key+'_bike']=next((dict(x) for x in conn.execute('SELECT rb.source, rb.bike_id, b.name FROM route_bikes rb LEFT JOIN bikes b ON rb.bike_id=b.id WHERE rb.id=?',(rid,))),None)
                r[key+'_poi']=conn.execute('SELECT COUNT(*) FROM poi WHERE route=?',(rid,)).fetchone()[0]
                r[key+'_group']=conn.execute('SELECT COUNT(*) FROM activity_sources WHERE canonical=?',(rid,)).fetchone()[0]
                added=conn.execute('SELECT added FROM route_added WHERE id=?',(rid,)).fetchone(); r[key+'_added']=added[0] if added else None
        result.append(r)
    return jsonify(candidates=result,clusters=duplicates.candidate_clusters((r['a'],r['b']) for r in result),groups=duplicate_groups(),errors=errors)


@app.get('/api/duplicates/count')
def duplicate_count():
    files=all_route_files()
    with db() as conn: count=len(duplicates.candidate_clusters((a,b) for a,b in conn.execute('SELECT a,b FROM duplicate_candidates') if a in files and b in files))
    return jsonify(count=count)


@app.post('/api/duplicates/reject')
def duplicate_reject():
    body=json_object(); a=body.get('a'); b=body.get('b')
    if not isinstance(a,str) or not isinstance(b,str) or a==b: return jsonify(error='Coincidencia inválida'),400
    a,b=sorted((a,b))
    with db() as conn:
        if not conn.execute('SELECT 1 FROM duplicate_candidates WHERE a=? AND b=?',(a,b)).fetchone(): return jsonify(error='Coincidencia no encontrada'),404
        conn.execute('INSERT OR IGNORE INTO duplicate_rejections VALUES (?,?)',(a,b))
        conn.execute('DELETE FROM duplicate_candidates WHERE a=? AND b=?',(a,b))
    return jsonify(ok=True)


def clear_activity_caches(conn,rid):
    for table in ('route_summary','route_overview','route_weather','activity_fingerprints','comparison_geometry'):
        conn.execute(f'DELETE FROM {table} WHERE id=?',(rid,))
    conn.execute('DELETE FROM cache WHERE id IN (?,?)',(rid,'elevation:'+rid))
    conn.execute('DELETE FROM cache WHERE id IN (?,?)',('records:'+rid,'performance:'+rid))
    conn.execute('DELETE FROM immich_scans WHERE route=?',(rid,))


@app.post('/api/duplicates/merge')
@photo_write
def duplicate_merge():
    body=json_object(); keep=body.get('keep'); ids=body.get('ids',[body.get('a'),body.get('b')])
    if not isinstance(ids,list) or not 2<=len(ids)<=20 or any(not isinstance(i,str) for i in ids) or len(set(ids))!=len(ids) or keep not in ids: return jsonify(error='Selección inválida'),400
    drops=sorted(i for i in ids if i!=keep)
    files=all_route_files()
    if any(i not in files for i in ids): return jsonify(error='Actividad no disponible'),409
    pairs=[tuple(sorted((a,b))) for i,a in enumerate(ids) for b in ids[i+1:]]
    try:
        tracks={i:duplicate_fingerprint(i,files[i]) for i in ids}
        if any(not duplicates.compare(tracks[a],tracks[b]) for a,b in pairs): return jsonify(error='No todas las coincidencias son válidas; analiza de nuevo'),409
        paths=[item for i in ids for item in group_paths(i,files[i])]
        if len(set(m for m,p in paths))!=len(paths): return jsonify(error='Fuentes repetidas'),409
        duplicates.combine([(m,p,read_fit_messages(p)) for m,p in paths])
    except Exception as exc:
        log_fit_error(keep,exc); return jsonify(error='No se pueden leer todos los archivos de origen'),409
    try:
        with db() as conn:
            conn.execute('BEGIN IMMEDIATE')
            for a,b in pairs:
                if not conn.execute('SELECT 1 FROM duplicate_candidates WHERE a=? AND b=?',(a,b)).fetchone(): return jsonify(error='No todas las coincidencias están pendientes'),409
            for rid in ids:
                if conn.execute('SELECT 1 FROM activity_sources WHERE member=?',(rid,)).fetchone() or conn.execute('SELECT 1 FROM hidden_routes WHERE id=? UNION SELECT 1 FROM purged_routes WHERE id=?',(rid,rid)).fetchone(): return jsonify(error='Actividad no disponible'),409
            # Respect a previous manual rejection even across groups of sources.
            groups={i:[i]+[r[0] for r in conn.execute('SELECT member FROM activity_sources WHERE canonical=?',(i,))] for i in ids}
            for a,b in pairs:
                if any(conn.execute('SELECT 1 FROM duplicate_rejections WHERE a=? AND b=?',tuple(sorted((x,y)))).fetchone() for x in groups[a] for y in groups[b]): return jsonify(error='Existe una coincidencia descartada entre archivos de estos grupos'),409
            choice=body.get('bike_choice')
            if len(ids)>2:
                manual={i:duplicates.metadata(conn,i)['route_bikes'] for i in ids}
                manual={i:v for i,v in manual.items() if v and v[1]=='manual'}
                if len({v[0] for v in manual.values()})>1 and choice not in manual: raise duplicates.BikeConflict('Selecciona qué bicicleta manual conservar')
                selected=manual.get(choice)
                if selected:
                    # Merge the selected manual assignment first, then preserve it.
                    if choice!=keep: drops.remove(choice); drops.insert(0,choice)
            for drop in drops:
                decision=choice if len(ids)==2 else (drop if drop==choice else keep if choice else None)
                duplicates.merge_metadata(conn,keep,drop,decision)
            for rid in ids: clear_activity_caches(conn,rid)
    except duplicates.BikeConflict as exc: return jsonify(error=str(exc),bike_conflict=True),409

    invalidate_inventory()
    try: scan_duplicates(only=keep)
    except Exception as exc: log_fit_error(keep,exc)
    return jsonify(ok=True,id=keep)


@app.post('/api/duplicates/undo')
@photo_write
def duplicate_undo():
    rid=json_object().get('id')
    if not isinstance(rid,str): return jsonify(error='Actividad inválida'),400
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        row=conn.execute('SELECT * FROM activity_sources WHERE canonical=? ORDER BY sequence DESC LIMIT 1',(rid,)).fetchone()
        if not row: return jsonify(error='No hay fusiones que deshacer'),404
        snap=json.loads(row['snapshot']); member=row['member']
        if any(i not in raw_route_files() for i in [rid,member]+snap.get('children',[])): return jsonify(error='Falta un archivo original; recupéralo antes de separar'),409
        duplicates.undo_metadata(conn,rid,row)
        for item in (rid,member): clear_activity_caches(conn,item)
    invalidate_inventory()
    try:
        scan_duplicates(only=rid)
        scan_duplicates(only=member)
    except Exception as exc: log_fit_error(member,exc)
    return jsonify(ok=True,id=rid,separated=member)


def duplicate_groups():
    raw=raw_route_files(); groups={}
    with db() as conn:
        for row in conn.execute('SELECT member,canonical,sequence FROM activity_sources ORDER BY sequence'):
            groups.setdefault(row['canonical'],[]).append(row['member'])
    out=[]
    for rid,members in groups.items():
        ids=[rid]+members; sources=[dict(id=i,filename=raw[i].name.split('--',1)[-1] if i in raw else '(archivo ausente)') for i in ids]
        provenance={}
        if all(i in raw for i in ids):
            try: _,provenance=activity_messages(rid,raw[rid])
            except Exception as exc: log_fit_error(rid,exc)
        out.append(dict(id=rid,name=route_name(rid,sources[0]['filename']),sources=sources,provenance=provenance))
    return out

@app.post('/api/import')
def import_activity():
    upload = request.files.get('file')
    if not upload: return jsonify(error='Selecciona un archivo'), 400
    name = Path(upload.filename or '').name
    suffix = Path(name).suffix.lower()
    if suffix not in ('.fit','.gpx','.tcx'): return jsonify(error='Formato no admitido'), 400
    raw = upload.stream.read(MAX_ACTIVITY_BYTES+1)
    if len(raw)>MAX_ACTIVITY_BYTES: return jsonify(error='Archivo superior a 32 MB'), 413
    digest = hashlib.sha256(raw).hexdigest()
    safe = re.sub(r'[^\w. -]', '_', Path(name).stem)[:100] or 'actividad'
    target = IMPORTS / (digest+'--'+safe+suffix)
    temp = IMPORTS / ('.'+uuid.uuid4().hex+suffix)
    preview = request.form.get('preview') == '1'
    try:
        with photo_lock():
            # Include hidden and purged originals in exact-content deduplication.
            for folder in (FIT,HISTORY,IMPORTS):
                if not folder.exists(): continue
                for path in folder.iterdir():
                    if path.is_file() and not path.is_symlink() and path.suffix.lower() in ('.fit','.gpx','.tcx') and not path.name.startswith('.') and path.stat().st_size==len(raw):
                        with path.open('rb') as f:
                            if hashlib.file_digest(f,'sha256').hexdigest()==digest: return jsonify(status='duplicate')
            temp.write_bytes(raw)
            records = read_fit_messages(temp)
            points = [v for k,v in records if k=='record' and v.get('position_lat') is not None and v.get('position_long') is not None and abs(v['position_lat'])<=2**30 and abs(v['position_long'])<=2**31]
            if len(points)<2 or len({(v['position_lat'],v['position_long']) for v in points})<2: raise ValueError('Sin recorrido GPS válido')
            sessions = [v.get('total_distance') for k,v in records if k=='session']
            if sessions and all(d == 0 for d in sessions) and not any(k=='record' and isinstance(v.get('distance'), (int,float)) and v['distance']>0 for k,v in records):
                raise ValueError('Distancia cero')
            if preview:
                summary = next((v for k,v in reversed(records) if k=='session'), {})
                matches,_=scan_duplicates(only='incoming',incoming=records)
                return jsonify(status='ready', distance=summary.get('total_distance'), duration=summary.get('total_elapsed_time'), matches=len(matches))
            rid=hashlib.sha256(target.name.encode()).hexdigest()[:24]
            choice=request.form.get('bike_id','auto')
            published = False
            try:
                with db() as conn:
                    conn.execute('BEGIN IMMEDIATE')
                    if choice not in ('auto','none') and not conn.execute('SELECT 1 FROM bikes WHERE id=? AND archived=0',(choice,)).fetchone():
                        return jsonify(error='Bicicleta no disponible'),400
                    bikes.assign(conn,rid,None if choice in ('auto','none') else choice,bikes.sensor_keys(records),choice=='auto')
                    if suffix=='.gpx':
                        meta,pois=export_service.import_metadata(raw)
                        if meta:
                            name=meta.get('name'); note=meta.get('note')
                            if isinstance(name,str) and name.strip(): conn.execute('INSERT OR REPLACE INTO route_names VALUES (?,?)',(rid,name[:200]))
                            if isinstance(note,str): conn.execute('INSERT OR REPLACE INTO route_notes VALUES (?,?)',(rid,note[:5000]))
                            if choice=='auto' and isinstance(meta.get('bike_name'),str):
                                matches=conn.execute('SELECT id FROM bikes WHERE name=? AND archived=0',(meta['bike_name'],)).fetchall()
                                if len(matches)==1: bikes.assign(conn,rid,matches[0][0])
                        for poi in pois:
                            category=poi.get('category'); category=category if category in POI_TYPES else 'general'
                            conn.execute('INSERT INTO poi (id,route,lat,lon,name,note,photo,category) VALUES (?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,rid,poi['lat'],poi['lon'],poi['name'][:200],poi['note'][:5000],None,category))
                        if meta or pois: conn.execute('INSERT OR IGNORE INTO personalized_routes VALUES (?)',(rid,))
                    conn.execute('INSERT OR IGNORE INTO route_added VALUES (?,?)', (rid, time.time()))
                    temp.replace(target)
                    published = True
            except Exception:
                if published:
                    target.unlink(missing_ok=True)
                raise
        invalidate_inventory()
        app.logger.info('event=activity_imported format=%s',suffix)
        try: matches,_=scan_duplicates(only=rid)
        except Exception as exc:
            log_fit_error(rid,exc); matches=[]
        return jsonify(status='imported', id=rid, matches=len(matches))
    except Exception:
        return jsonify(error='Archivo inválido o no se pudo cargar'), 400
    finally: temp.unlink(missing_ok=True)


@app.get('/api/bikes')
def list_bikes():
    with db() as conn:
        return jsonify(bikes.get_bikes(conn))


@app.post('/api/bikes')
@app.put('/api/bikes/<bid>')
def update_bike(bid=None):
    try:
        with db() as conn:
            conn.execute('BEGIN IMMEDIATE')
            payload=json_object()
            if bid and 'expected_bike' in payload:
                current=next((b for b in bikes.get_bikes(conn) if b['id']==bid),None)
                if current!=payload['expected_bike']: return jsonify(error='La ficha de bicicleta ha cambiado en otro dispositivo.'),409
            bid=bikes.save(conn,payload,bid)
        return jsonify(id=bid)
    except (ValueError,TypeError,OverflowError) as exc:
        return jsonify(error=str(exc)),400


@app.route('/api/bikes/<bid>/photo', methods=['GET','POST','DELETE'])
def bike_photo(bid):
    with db() as conn:
        row=conn.execute('SELECT photo FROM bikes WHERE id=?',(bid,)).fetchone()
        if row is None: abort(404)
        if request.method=='GET':
            if row[0] is None: abort(404)
            return send_file(io.BytesIO(row[0]),mimetype='image/jpeg',max_age=0)
        if request.method=='DELETE':
            conn.execute('UPDATE bikes SET photo=NULL WHERE id=?',(bid,))
        else:
            file=request.files.get('photo')
            if not file: return jsonify(error='Selecciona una fotografía'),400
            try:
                conn.execute('UPDATE bikes SET photo=? WHERE id=?',(jpeg(file.stream, (800,600), 84),bid))
            except Exception: return jsonify(error='Fotografía inválida o demasiado grande'),400
    return jsonify(ok=True)


@app.route('/api/bikes/<bid>/history',methods=['GET','POST'])
@app.route('/api/bikes/<bid>/history/<hid>',methods=['PUT','DELETE'])
def bike_history(bid,hid=None):
    try:
        with db() as conn:
            if not conn.execute('SELECT 1 FROM bikes WHERE id=?',(bid,)).fetchone(): abort(404)
            if request.method=='GET': return jsonify([dict(r) for r in conn.execute('SELECT id,date,item,price,type FROM bike_history WHERE bike_id=? ORDER BY date DESC,id',(bid,))])
            if hid and not conn.execute('SELECT 1 FROM bike_history WHERE id=? AND bike_id=?',(hid,bid)).fetchone(): abort(404)
            if request.method=='DELETE': conn.execute('DELETE FROM bike_history WHERE id=? AND bike_id=?',(hid,bid))
            else:
                body=json_object(); date=bikes.date(body.get('date','')); item=bikes.text(body.get('item',''),500); price=bikes.number(body.get('price'))
                kind=body.get('type','Otros')
                if kind not in bikes.HISTORY_TYPES: raise ValueError('Tipo inválido')
                if not date or not item: raise ValueError('Fecha y concepto obligatorios')
                if hid: conn.execute('UPDATE bike_history SET date=?,item=?,price=?,type=? WHERE id=? AND bike_id=?',(date,item,price,kind,hid,bid))
                else:
                    hid=uuid.uuid4().hex
                    conn.execute('INSERT INTO bike_history(id,bike_id,date,item,price,type) VALUES (?,?,?,?,?,?)',(hid,bid,date,item,price,kind))
        return jsonify(ok=True,id=hid)
    except (ValueError,TypeError,OverflowError) as exc: return jsonify(error=str(exc)),400


@app.get('/api/bike-sensors')
def list_bike_sensors():
    detected={}
    for rid,path in all_route_files().items():
        try:
            for key in compact_summary(rid,path).get('sensors',[]): detected[key]=detected.get(key,0)+1
        except Exception as exc: log_fit_error(rid,exc)
    with db() as conn:
        links=dict(conn.execute('SELECT sensor,bike_id FROM bike_sensors'))
    return jsonify([dict(key=k,label=bikes.sensor_label(k),count=detected.get(k,0),bike_id=links.get(k)) for k in sorted(detected.keys()|links.keys())])


@app.put('/api/bike-sensors')
def set_bike_sensor():
    body=json_object(); key=body.get('key'); bid=body.get('bike_id')
    if not bikes.valid_sensor(key): return jsonify(error='Sensor inválido'),400
    with db() as conn:
        if bid is None: conn.execute('DELETE FROM bike_sensors WHERE sensor=?',(key,))
        elif isinstance(bid,str) and conn.execute('SELECT 1 FROM bikes WHERE id=? AND archived=0',(bid,)).fetchone():
            conn.execute('INSERT OR REPLACE INTO bike_sensors VALUES (?,?)',(key,bid))
        else: return jsonify(error='Bicicleta no disponible'),400
    return jsonify(ok=True)


@app.put('/api/route-bikes')
def assign_route_bikes():
    body=json_object(); ids=body.get('ids'); bid=body.get('bike_id'); auto=body.get('auto') is True
    if not isinstance(ids,list) or len(ids)>20000 or any(not isinstance(i,str) for i in ids) or (bid is not None and not isinstance(bid,str)):
        return jsonify(error='Asignación inválida'),400
    files=all_route_files()
    if any(i not in files for i in ids): return jsonify(error='Ruta no disponible'),400
    try:
        sensor_data={i:compact_summary(i,files[i]).get('sensors',[]) for i in ids} if auto else {}
        with db() as conn:
            conn.execute('BEGIN IMMEDIATE')
            for rid in dict.fromkeys(ids): bikes.assign(conn,rid,bid,sensor_data.get(rid,()),auto)
        invalidate_inventory()
        return jsonify(ok=True)
    except (ValueError,TypeError) as exc: return jsonify(error=str(exc)),400


@app.get('/api/routes')
def routes_listing():
    if request.args.get('refresh') == '1': invalidate_inventory()
    trash = request.args.get('trash') == '1'
    hidden = hidden_ids() if trash else set()
    output = []
    flags = poi_flags_map(include_hidden=trash)
    with db() as conn:
        names = dict(conn.execute("SELECT id,name FROM route_names"))
        notes = dict(conn.execute("SELECT id,note FROM route_notes"))
        personalized = {r[0] for r in conn.execute('SELECT id FROM personalized_routes')}
        poi_search = {}
        for row in conn.execute("SELECT route,name,note FROM poi"):
            poi_search.setdefault(row["route"], []).extend((row["name"] or "", row["note"] or ""))
    files = all_route_files(include_hidden=trash)
    with db() as conn:
        added = dict(conn.execute('SELECT id,added FROM route_added'))
        cached_rows={r[0]:(r[1],r[2]) for r in conn.execute('SELECT id,stamp,payload FROM route_summary')}
    for route_id, path in files.items():
        if trash and route_id not in hidden:
            continue
        try:
            route = compact_summary(route_id, path, cached_rows, include_revision=True)
            if not trash and route.get('zero_distance'):
                continue
            route['name'] = names.get(route_id,default_route_name(route))
            route['poi_search'] = ' '.join(poi_search.get(route_id, []))
            route['note'] = notes.get(route_id,'')
            route['personalized'] = route_id in personalized
            route['added_at'] = added.get(route_id)
            route.update(flags.get(route_id, {'poi_has_photo': False, 'poi_text_only': False}))
            output.append({key: value for key, value in route.items() if key != 'points'})
        except Exception as exc:
            log_fit_error(route_id, exc)
            output.append({'id': route_id, 'filename': path.name.split('--',1)[-1] if path.parent == IMPORTS else path.name, 'error': str(exc)})
    auto = automatic_names([r for r in output if not r.get('error')], names)
    for r in output:
        if r['id'] in auto: r['name'] = auto[r['id']]
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        bikes.annotate(conn, [r for r in output if not r.get('error')])
    output.sort(key=lambda item: item.get('start_time') or item['filename'], reverse=True)
    return jsonify(output)


@app.get('/api/routes/<route_id>')
def route_detail(route_id):
    path = all_route_files().get(route_id)
    if not path:
        abort(404)
    route = parse_fit(route_id, path)
    route['name'], route['base_name'] = resolved_route_name(route, with_base=True)
    if 'source_provenance' in route:
        route['sources']=[dict(id=i,filename=p.name.split('--',1)[-1]) for i,p in group_paths(route_id,path)]
    route['note'] = route_note(route_id)
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        bikes.annotate(conn,[route])
    route.update(poi_flags_map().get(route_id, {'poi_has_photo': False, 'poi_text_only': False}))
    return jsonify(route)


@app.get('/api/routes/<route_id>/planned-draft')
def planned_draft(route_id):
    path=all_route_files().get(route_id)
    if not path: abort(404)
    route=parse_fit(route_id,path)
    segments=[]
    modality='Sin clasificar'
    for kind,d in activity_messages(route_id,path)[0]:
        if kind=='session':
            modality={'gravel_cycling':'Gravel','road':'Carretera','road_cycling':'Carretera','mountain':'MTB','mountain_biking':'MTB','touring':'Cicloturismo'}.get(str(d.get('sub_sport')).lower(),modality)
        if kind!='record': continue
        lat,lon=d.get('position_lat'),d.get('position_long')
        if lat is None or lon is None: continue
        lat,lon=lat*180/2**31,lon*180/2**31
        if abs(lat)>90 or abs(lon)>180: continue
        alt=d.get('enhanced_altitude')
        if alt is None: alt=d.get('altitude')
        if not isinstance(alt,(int,float)) or not math.isfinite(alt): alt=None
        if not segments or d.get('segment_start'): segments.append([])
        segments[-1].append([lat,lon,alt])
    with db() as conn:
        pois=[dict(r) for r in conn.execute("SELECT lat,lon,name,note,category FROM poi WHERE route=? AND (photo IS NULL OR photo='') AND category!='photo' AND id NOT IN (SELECT poi FROM immich_imports)",(route_id,))]
        if modality=='Sin clasificar':
            bike=conn.execute('SELECT b.kind FROM bikes b JOIN route_bikes rb ON rb.bike_id=b.id WHERE rb.id=?',(route_id,)).fetchone()
            if bike: modality=next((m for m in ('Gravel','Carretera','MTB','Cicloturismo') if m.casefold()==bike[0].casefold()),modality)
    segments, _, _ = planned_elevation.complete_local(segments)
    return jsonify(name=resolved_route_name(route),description=route_note(route_id),modality=modality,segments=segments,pois=pois)


def comparison_geometry(rid,path):
    stamp='comparison2:'+activity_stamp(rid,path)
    with db() as conn:
        row=conn.execute('SELECT payload FROM comparison_geometry WHERE id=? AND stamp=?',(rid,stamp)).fetchone()
    if row: return json.loads(row[0])
    result=comparisons.samples(comparisons.geometry(activity_messages(rid,path)[0]))
    with db() as conn:
        conn.execute('INSERT OR REPLACE INTO comparison_geometry VALUES (?,?,?)',(rid,stamp,json.dumps(result,separators=(',',':'))))
    return result


@app.get('/api/comparisons/<rid>/similar')
def comparison_similar(rid):
    files=all_route_files()
    if rid not in files: abort(404)
    reference=comparison_geometry(rid,files[rid]); matches=[]; skipped=0
    # Optional bounded pages for interactive requests on large archives.
    candidates=sorted(other for other in files if other!=rid)
    after=request.args.get('after',''); limit=request.args.get('limit',type=int)
    if limit is not None and not 1<=limit<=50: return jsonify(error='Límite fuera de rango'),400
    candidates=[other for other in candidates if other>after]
    batch=candidates[:limit] if limit is not None else candidates
    for other in batch:
        path=files[other]
        try:
            match=comparisons.similarity(reference,comparison_geometry(other,path))
            if match: matches.append(dict(id=other,**match))
        except Exception as exc:
            skipped+=1; log_fit_error(other,exc)
    matches.sort(key=lambda m:(min(m['coverage_a'],m['coverage_b']),m['common_m']),reverse=True)
    return jsonify(matches=matches,skipped=skipped,processed=len(batch),next_after=batch[-1] if len(batch)<len(candidates) else None)


_records_lock=threading.Lock()

@app.get('/api/records')
def personal_records():
    # One cold activity per request, or up to twenty cached activities.
    # This avoids blocking a worker for a whole historical scan on a Pi.
    files=all_route_files()
    after=request.args.get('after','')
    ids=sorted(rid for rid in files if rid>after)
    processed=[]; output={}; errors=[]
    with _records_lock:
        for rid in ids[:20]:
            cold=False
            try:
                path=files[rid]; stamp=records.VERSION+activity_stamp(rid,path); key='records:'+rid
                with db() as conn:
                    cached=conn.execute('SELECT payload FROM cache WHERE id=? AND stamp=?',(key,stamp)).fetchone()
                if cached: result=json.loads(cached[0])
                else:
                    cold=True
                    messages,provenance=activity_messages(rid,path)
                    primary=next((p for i,p in group_paths(rid,path) if i==provenance.get('primary')),path)
                    result=records.calculate(messages,provenance,primary.suffix.lower())
                    # Reject results if the input changed during computation.
                    if records.VERSION+activity_stamp(rid,path)!=stamp: raise ValueError('Actividad modificada durante el cálculo')
                    with db() as conn:
                        if not conn.execute('SELECT 1 FROM purged_routes WHERE id=?',(rid,)).fetchone():
                            conn.execute('INSERT OR REPLACE INTO cache VALUES (?,?,?)',(key,stamp,json.dumps(result,allow_nan=False)))
                output[rid]=result
            except Exception as exc:
                log_fit_error(rid,exc); errors.append(rid)
            processed.append(rid)
            if cold: break
    return jsonify(results=output,errors=errors,processed=len(processed),next_after=processed[-1] if len(processed)<len(ids) else None)


@app.get('/api/performance/<rid>')
def activity_performance(rid):
    path=all_route_files().get(rid)
    if path is None: abort(404)
    key='performance:'+rid
    with _records_lock:
        stamp=performance.VERSION+activity_stamp(rid,path)
        with db() as conn:
            cached=conn.execute('SELECT payload FROM cache WHERE id=? AND stamp=?',(key,stamp)).fetchone()
        if cached: return jsonify(json.loads(cached[0]))
        try:
            messages,provenance=activity_messages(rid,path)
            primary=next((p for i,p in group_paths(rid,path) if i==provenance.get('primary')),path)
            result=performance.calculate(messages,primary.suffix.lower(),provenance)
            if activity_stamp(rid,path)!=stamp[len(performance.VERSION):] or rid not in all_route_files():
                return jsonify(error='Actividad modificada durante el cálculo'),409
            with db() as conn:
                if not conn.execute('SELECT 1 FROM purged_routes WHERE id=? UNION SELECT 1 FROM activity_sources WHERE member=?',(rid,rid)).fetchone():
                    conn.execute('INSERT OR REPLACE INTO cache VALUES (?,?,?)',(key,stamp,json.dumps(result,allow_nan=False)))
            return jsonify(result)
        except Exception as exc:
            log_fit_error(rid,exc)
            return jsonify(error='No se pudo analizar la actividad'),422


@app.get('/api/comparisons/<rid>/profile')
def comparison_profile(rid):
    path=all_route_files().get(rid)
    if path is None: abort(404)
    messages,provenance=activity_messages(rid,path)
    primary=next((p for i,p in group_paths(rid,path) if i==provenance.get('primary')),path)
    rows=comparisons.profile(messages,primary.suffix.lower(),provenance)
    summary=compact_summary(rid,path)
    origins={}
    native=next((r for k,r in reversed(messages) if k=='session'),{})
    xml_recorded=native.get('recorded_fields',[])
    for key in ('total_distance','total_timer_time','total_elapsed_time','total_moving_time','avg_speed','enhanced_avg_speed','max_speed','enhanced_max_speed','avg_heart_rate','avg_cadence','total_ascent','total_descent','avg_power','total_calories'):
        if summary.get(key) is None: continue
        origin='registrado (sesión FIT)' if primary.suffix.lower()=='.fit' else 'registrado (resumen TCX)' if key in xml_recorded else 'calculado (XML)'
        channel={'avg_heart_rate':'heart_rate','avg_cadence':'cadence','avg_power':'power','avg_speed':'speed','enhanced_avg_speed':'speed','max_speed':'speed','enhanced_max_speed':'speed','total_ascent':'altitude','total_descent':'altitude'}.get(key)
        if channel in provenance and provenance[channel]!=provenance.get('primary'): origin='fuente fusionada / mixta'
        origins[key]=origin
    elapsed,timer=summary.get('total_elapsed_time'),summary.get('total_timer_time')
    if comparisons.finite(elapsed) and comparisons.finite(timer) and elapsed>=timer>=0:
        summary['pause_time']=elapsed-timer; origins['pause_time']='calculado (total − activo)'
    return jsonify(rows=rows,summary=summary,origins=origins)


@app.get('/api/routes/<route_id>/elevation')
def elevation(route_id):
    path = all_route_files().get(route_id)
    if not path: abort(404)
    stamp = 'elevation11:' + activity_stamp(route_id,path)
    key = 'elevation:' + route_id
    with db() as conn:
        row = conn.execute('SELECT payload FROM cache WHERE id=? AND stamp=?', (key, stamp)).fetchone()
    if row: return jsonify(json.loads(row[0]))
    samples = []
    records = []
    previous = None
    gps_distance = 0.0
    for message_name, d in activity_messages(route_id,path)[0]:
        if message_name != 'record': continue
        if d.get('segment_start'): previous = None
        lat, lon = d.get('position_lat'), d.get('position_long')
        coord = None
        if lat is not None and lon is not None:
            lat, lon = lat * 180 / 2**31, lon * 180 / 2**31
            if abs(lat) <= 90 and abs(lon) <= 180:
                coord = [lat, lon]
                if previous:
                    a,b = map(math.radians, previous); c,e = map(math.radians, coord)
                    h = math.sin((c-a)/2)**2 + math.cos(a)*math.cos(c)*math.sin((e-b)/2)**2
                    gps_distance += 12742000 * math.asin(math.sqrt(min(1,max(0,h))))
                previous = coord
        alt = d.get('enhanced_altitude')
        if alt is None: alt = d.get('altitude')
        dist = d.get('distance')
        speed = d.get('enhanced_speed')
        if speed is None: speed = d.get('speed')
        speed = speed * 3.6 if isinstance(speed, (int, float)) and math.isfinite(speed) and speed >= 0 else None
        timestamp = d.get('timestamp')
        timestamp = (timestamp if timestamp.tzinfo else timestamp.replace(tzinfo=datetime.timezone.utc)).timestamp() if isinstance(timestamp, datetime.datetime) else None
        valid_alt = isinstance(alt,(int,float)) and math.isfinite(alt)
        temperature = d.get('temperature')
        temperature = temperature if isinstance(temperature,(int,float)) and math.isfinite(temperature) else None
        if coord is not None or valid_alt:
            dist = dist if isinstance(dist,(int,float)) and math.isfinite(dist) else None
            if valid_alt: samples.append((dist, gps_distance))
            records.append([[round(x,6) for x in coord] if coord is not None else None, speed, timestamp, alt if valid_alt else None, d.get('heart_rate'), d.get('cadence'), round(gps_distance,3), dist, temperature, d.get('power')])
    use_fit = bool(samples) and all(x[0] is not None for x in samples) and all(b[0]>=a[0] for a,b in zip(samples,samples[1:])) and samples[-1][0]>samples[0][0]
    # Column arrays avoid repeating sample coordinates and per-row structural overhead.
    result = {'format': 3, 'source': 'FIT' if use_fit else 'GPS', 'length': len(records), 'columns': [list(c) if any(v is not None for v in c) else None for c in zip(*records)] if records else [None]*10}

    with db() as conn: conn.execute('INSERT OR REPLACE INTO cache VALUES (?,?,?)',(key,stamp,json.dumps(result,separators=(',',':'))))
    return jsonify(result)


@app.put('/api/routes/<route_id>/name')
def rename_route(route_id):
    if route_id not in all_route_files():
        abort(404)
    payload = json_object()
    name = payload.get('name')
    if not isinstance(name, str) or not name.strip() or len(name) > 250:
        abort(400, 'Nombre inválido')
    name = name.strip()
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        current = conn.execute('SELECT name FROM route_names WHERE id=?',(route_id,)).fetchone()
        if 'base_name' in payload and payload['base_name'] != (current[0] if current else None):
            return jsonify(error='El nombre ha cambiado en otro dispositivo. Cancela y vuelve a abrir la actividad.'),409
        conn.execute('INSERT OR REPLACE INTO route_names VALUES (?,?)', (route_id, name))
        conn.execute('INSERT OR IGNORE INTO personalized_routes VALUES (?)', (route_id,))
    invalidate_inventory()
    return jsonify(name=name,base_name=name)


@app.put('/api/routes/<route_id>/note')
def save_route_note(route_id):
    if route_id not in all_route_files():
        abort(404)
    payload = json_object()
    note = payload.get('note', '')
    if not isinstance(note, str) or len(note) > max(5000,len(route_note(route_id))):
        abort(400, 'Anotación inválida')
    note = note.strip()
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        current = conn.execute('SELECT note FROM route_notes WHERE id=?',(route_id,)).fetchone()
        if 'base_note' in payload and payload['base_note'] != (current[0] if current else ''):
            return jsonify(error='Las anotaciones han cambiado en otro dispositivo. Se conserva tu borrador.'),409
        if note:
            conn.execute('INSERT OR REPLACE INTO route_notes VALUES (?,?)', (route_id, note))
            conn.execute('INSERT OR IGNORE INTO personalized_routes VALUES (?)', (route_id,))
        else:
            conn.execute('DELETE FROM route_notes WHERE id=?', (route_id,))
    invalidate_inventory()
    return jsonify(note=note)


@app.delete('/api/routes/<route_id>')
def hide_route(route_id):
    if route_id not in all_route_files(include_hidden=True):
        abort(404)
    with db() as conn:
        conn.execute('INSERT OR IGNORE INTO hidden_routes VALUES (?)', (route_id,))
    invalidate_inventory()
    app.logger.info('event=route_trashed')
    return jsonify(ok=True)


@app.post('/api/routes/<route_id>/restore')
def restore_route(route_id):
    if route_id not in all_route_files(include_hidden=True):
        abort(404)
    with db() as conn:
        conn.execute('DELETE FROM hidden_routes WHERE id=?', (route_id,))
    invalidate_inventory()
    app.logger.info('event=route_restored')
    return jsonify(ok=True)


@app.delete('/api/routes/<route_id>/permanent')
@photo_write
def purge_route(route_id):
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        if conn.execute('SELECT 1 FROM activity_sources WHERE canonical=? OR member=?',(route_id,route_id)).fetchone():
            return jsonify(error='Separa las fuentes de la actividad antes de eliminarla definitivamente'),409
        if not conn.execute('SELECT 1 FROM hidden_routes WHERE id=?', (route_id,)).fetchone():
            return jsonify(error='Solo se pueden eliminar definitivamente rutas de la papelera'), 409
        photos = [r[0] for r in conn.execute('SELECT photo FROM poi WHERE route=? AND photo IS NOT NULL', (route_id,))]
        conn.execute('INSERT OR IGNORE INTO purged_routes VALUES (?)', (route_id,))
        conn.execute('DELETE FROM hidden_routes WHERE id=?', (route_id,))
        conn.execute('DELETE FROM planned_activity_links WHERE activity_id=?', (route_id,))
        conn.execute('DELETE FROM poi WHERE route=?', (route_id,))
        for table in ('route_names', 'route_notes', 'personalized_routes', 'route_bikes', 'route_added'):
            conn.execute(f'DELETE FROM {table} WHERE id=?', (route_id,))
        conn.execute('DELETE FROM cache WHERE id IN (?,?)', (route_id, 'elevation:'+route_id))
        conn.execute('DELETE FROM cache WHERE id IN (?,?)',('records:'+route_id,'performance:'+route_id))
        for table in ('route_summary','route_overview','route_weather','comparison_geometry'):
            conn.execute(f'DELETE FROM {table} WHERE id=?',(route_id,))
        conn.execute('DELETE FROM immich_scans WHERE route=?', (route_id,))
        conn.execute('DELETE FROM immich_imports WHERE route=?', (route_id,))
    for name in photos:
        remove_unused_photo(name)
    invalidate_inventory()
    app.logger.info('event=route_purged')
    return jsonify(ok=True)


@app.get('/api/poi')
def pois():
    with db() as conn:
        rows = conn.execute(
            'SELECT * FROM poi WHERE route NOT IN (SELECT id FROM hidden_routes)'
        )
        return jsonify([dict(row) for row in rows])


def validate_coords(lat, lon):
    lat = float(lat)
    lon = float(lon)
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError('Coordenadas inválidas')
    return lat, lon


@app.post('/api/poi')
@photo_write
def save_poi():
    data = request.form
    route_id = data.get('route')
    poi_id = data.get('id') or uuid.uuid4().hex
    if route_id not in all_route_files():
        abort(400, 'Ruta no encontrada')
    try:
        lat, lon = validate_coords(data['lat'], data['lon'])
    except (ValueError, KeyError):
        abort(400, 'Coordenadas inválidas')

    new_name = None
    try:
        with db() as conn:
            old = conn.execute('SELECT * FROM poi WHERE id=?', (poi_id,)).fetchone()
            if old and old['route'] != route_id:
                abort(400, 'No se puede cambiar la ruta de un POI')
            category = data.get('category', old['category'] if old else 'auto')
            if category != 'auto' and category not in POI_TYPES:
                abort(400, 'Tipo de POI inválido')
            photo_name = old['photo'] if old else None
            upload = request.files.get('photo')
            if upload and upload.filename:
                try:
                    new_name = f'{uuid.uuid4().hex}.jpg'
                    atomic_write(PHOTOS / new_name, jpeg(upload.stream, (1920,1920), 85))
                    photo_name = new_name
                except Exception:
                    abort(400, 'Imagen inválida')

            conn.execute(
                'INSERT OR REPLACE INTO poi (id,route,lat,lon,name,note,photo,category) VALUES (?,?,?,?,?,?,?,?)',
                (
                    poi_id,
                    route_id,
                    lat,
                    lon,
                    data.get('name', '')[:200],
                    data.get('note', '')[:5000],
                    photo_name,
                    category,
                ),
            )
            conn.execute('INSERT OR IGNORE INTO personalized_routes VALUES (?)', (route_id,))
    except Exception:
        if new_name:
            remove_unused_photo(new_name)
        raise
    if old and old['photo'] != photo_name:
        remove_unused_photo(old['photo'])
    invalidate_inventory()
    return jsonify(id=poi_id)


def remove_unused_photo(name):
    """Called under photo_lock, only after the database transaction ends."""
    if not name or Path(name).name != name:
        return
    try:
        with db() as conn:
            if conn.execute('SELECT 1 FROM poi WHERE photo=?', (name,)).fetchone():
                return
        (PHOTOS / name).unlink(missing_ok=True)
    except (OSError, sqlite3.Error) as exc:
        app.logger.warning('event=photo_cleanup_failed error=%s', type(exc).__name__)


@app.delete('/api/poi/<poi_id>')
@photo_write
def delete_poi(poi_id):
    with db() as conn:
        row = conn.execute('SELECT photo FROM poi WHERE id=?', (poi_id,)).fetchone()
        conn.execute('DELETE FROM poi WHERE id=?', (poi_id,))
    if row and row['photo']:
        remove_unused_photo(row['photo'])
    invalidate_inventory()
    return jsonify(ok=True)


@app.post('/api/geotag')
def geotag():
    try:
        raw = request.files['photo'].stream.read(MAX_UPLOAD_IMAGE_BYTES + 1)
        if len(raw) > MAX_UPLOAD_IMAGE_BYTES: raise ValueError()
        with Image.open(io.BytesIO(raw)) as image:
            if image.width * image.height > MAX_IMAGE_PIXELS: raise ValueError()
            gps = image.getexif().get_ifd(34853)

        def degrees(value):
            return float(value[0]) + float(value[1]) / 60 + float(value[2]) / 3600

        lat = degrees(gps[2]) * (-1 if gps[1] == 'S' else 1)
        lon = degrees(gps[4]) * (-1 if gps[3] == 'W' else 1)
        return jsonify(lat=lat, lon=lon)
    except Exception:
        return jsonify(error='La foto no contiene coordenadas GPS legibles'), 422


@app.get('/api/health')
def health():
    try:
        with db() as conn:
            conn.execute('SELECT 1').fetchone()
    except sqlite3.Error as exc:
        app.logger.warning('event=sqlite_health_failed error=%s', type(exc).__name__)
        return jsonify(status='unavailable', version=VERSION), 503
    return jsonify(status='ok', version=VERSION)


@app.get('/photos/<name>')
def photo(name):
    response = send_from_directory(PHOTOS, name, max_age=604800)
    response.cache_control.public = False
    response.cache_control.private = True
    return response


import export_service

def export_activity(route_id, metadata=True, fmt='gpx'):
    path=all_route_files().get(route_id)
    if not path: raise ValueError('Actividad no disponible')
    route=parse_fit(route_id,path)
    route['name']=resolved_route_name(route); route['note']=route_note(route_id)
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE'); bikes.annotate(conn,[route])
        bike=conn.execute('SELECT name FROM bikes WHERE id=?',(route['bike_id'],)).fetchone()
        route['bike_name']=bike[0] if bike else None
        pois=[dict(p) for p in conn.execute('SELECT * FROM poi WHERE route=?',(route_id,))]
        for p in pois:
            p['category']=poi_type(p); p['type']=POI_TYPES[p['category']]; p['symbol']=POI_SYMBOLS[p['category']]
    return route, None if fmt=='csv' else export_service.activity(route,activity_messages(route_id,path)[0],pois,metadata)

@app.get('/api/gpx/<route_id>')
def gpx(route_id):
    if route_id not in all_route_files(): abort(404)
    route,raw=export_activity(route_id)
    return send_file(io.BytesIO(raw),mimetype='application/gpx+xml',as_attachment=True,download_name=export_service.filename(route['name']))

# Immich: read-only integration, independent of the FIT downloader.
from immich_config import ImmichConfig
immich_config = None if DEMO_ROOT else ImmichConfig(DATA, os.environ.get('IMMICH_URL', ''), os.environ.get('IMMICH_API_KEY', ''))
with db() as conn:
    conn.execute('CREATE TABLE IF NOT EXISTS immich_imports (asset TEXT PRIMARY KEY, route TEXT NOT NULL, poi TEXT NOT NULL)')
    conn.execute("UPDATE poi SET note='' WHERE note IN ('Importada desde Immich','Importada de Immich') AND id IN (SELECT poi FROM immich_imports)")
    conn.execute('CREATE TABLE IF NOT EXISTS immich_scans (route TEXT PRIMARY KEY, stamp TEXT NOT NULL, scanned REAL NOT NULL)')
    conn.execute('CREATE TABLE IF NOT EXISTS personalized_routes (id TEXT PRIMARY KEY)')
    # Existing manual metadata is evidence of previous personalization; automatic photos are not.
    conn.execute('INSERT OR IGNORE INTO personalized_routes SELECT id FROM route_names')
    conn.execute("INSERT OR IGNORE INTO personalized_routes SELECT id FROM route_notes WHERE trim(note) != ''")
    conn.execute('INSERT OR IGNORE INTO personalized_routes SELECT route FROM poi WHERE NOT EXISTS (SELECT 1 FROM immich_imports WHERE immich_imports.poi=poi.id)')

_sync_lock = threading.Lock()
_sync_wake = threading.Event()
_sync_pending = None
_sync_state = {'running': False, 'imported': 0, 'error': '', 'last': None}

class ImmichDataError(ValueError):
    """Fixed, non-sensitive diagnostic code for invalid remote data."""


def immich_request(path, payload=None, image=False):
    if not immich_config or not immich_config.enabled:
        raise ImmichDataError('disabled')
    raw = immich_config.request(immich_config.value, path, payload, image)
    if len(raw)>60*1024*1024:
        raise ImmichDataError('response_too_large')
    if image: return raw
    try: return json.loads(raw)
    except (ValueError, UnicodeError) as exc: raise ImmichDataError('invalid_json') from exc

def immich_preview(aid):
    # Prefer the server-generated derivative; never request a huge original
    # unless the older server does not expose a preview endpoint.
    try:
        return immich_request('assets/'+aid+'/thumbnail?size=preview', image=True)
    except urllib.error.HTTPError as exc:
        if exc.code not in (400, 403, 404, 405, 410, 501):
            raise
    try:
        return immich_request('assets/'+aid+'/thumbnail?size=thumbnail', image=True)
    except urllib.error.HTTPError as exc:
        if exc.code not in (400, 403, 404, 405, 410, 501):
            raise
    return immich_request('assets/'+aid+'/original', image=True)

def utc_time(value):
    if not isinstance(value,str): return None
    try:
        d=datetime.datetime.fromisoformat(value.replace('Z','+00:00'))
        return d.astimezone(datetime.timezone.utc) if d.tzinfo else None
    except ValueError: return None

def near_track(lat, lon, points, radius=200):
    # Local metric projection around the photo; distance to segments, not just vertices.
    scale=111195*math.cos(math.radians(lat))
    prev=None
    for a,b in points:
        x=((b-lon+180)%360-180)*scale; y=(a-lat)*111195
        if x*x+y*y<=radius*radius: return True
        if prev is not None:
            px,py=prev; dx=x-px; dy=y-py; length=dx*dx+dy*dy
            t=max(0,min(1,-(px*dx+py*dy)/length)) if length else 0
            if (px+t*dx)**2+(py+t*dy)**2<=radius*radius: return True
        prev=(x,y)
    return False

def immich_assets(start,end):
    page=1
    for _ in range(100):
        result=immich_request('search/metadata', {'type':'IMAGE','withExif':True,'takenAfter':start.isoformat(),'takenBefore':end.isoformat(),'size':100,'page':page})
        assets=result.get('assets') if isinstance(result,dict) else None
        if not isinstance(assets,dict) or not isinstance(assets.get('items'),list):
            raise ImmichDataError('invalid_search_response')
        yield from assets['items']
        nxt=assets.get('nextPage')
        if nxt is None or nxt=='' or nxt is False or nxt==0 or nxt=='0': return
        try:
            if isinstance(nxt,bool) or not str(nxt).isdigit(): raise ValueError()
            next_page=int(nxt)
            if next_page<=page: raise ValueError()
        except (ValueError,TypeError) as exc:
            raise ImmichDataError('invalid_pagination') from exc
        page=next_page
    raise ImmichDataError('pagination_limit')


def immich_issue(issues, code, exc=None):
    issues.append(code)
    app.logger.warning('event=immich_issue stage=%s exception=%s',code,type(exc).__name__ if exc else 'none')


def immich_error_message(codes):
    messages={'invalid_asset_id':'Identificador de fotografía inválido',
              'image_decode':'Fotografía no compatible o dañada',
              'image_size':'Fotografía supera el límite de tamaño seguro',
              'response_too_large':'Respuesta o fotografía demasiado grande',
              'invalid_json':'Respuesta de Immich no válida',
              'invalid_search_response':'Formato de búsqueda de Immich inesperado',
              'invalid_pagination':'Paginación de Immich no válida',
              'pagination_limit':'Límite de páginas de Immich alcanzado',
              'route_data':'No se pudo analizar una actividad',
              'sync_failure':'No se pudo completar la búsqueda de fotos'}
    return '; '.join(dict.fromkeys(messages.get(code,code) for code in codes))

def immich_import_allowed(conn, aid, route_id, restore):
    row=conn.execute('SELECT route,poi FROM immich_imports WHERE asset=?',(aid,)).fetchone()
    return row is None or (restore and row['route']==route_id and not conn.execute('SELECT 1 FROM poi WHERE id=?',(row['poi'],)).fetchone())

def sync_route(route_id, route, restore=False, issues=None):
    if issues is None: issues=[]
    start=utc_time(route.get('start_time'))
    elapsed=route.get('total_elapsed_time')
    if start is None or not isinstance(elapsed,(int,float)) or not math.isfinite(elapsed) or elapsed<=0 or not route['points']: return 0
    end=start+datetime.timedelta(seconds=elapsed)
    count=0
    assets=iter(immich_assets(start,end))
    while True:
        try: asset=next(assets)
        except StopIteration: break
        except ImmichDataError as exc:
            immich_issue(issues,str(exc),exc); break
        except urllib.error.HTTPError as exc:
            immich_issue(issues,'Immich HTTP '+str(exc.code),exc); break
        except (urllib.error.URLError,TimeoutError) as exc:
            immich_issue(issues,'No se pudo conectar a Immich',exc); break
        try: aid=str(uuid.UUID(str(asset['id'])))
        except (KeyError,TypeError,ValueError,AttributeError) as exc:
            immich_issue(issues,'invalid_asset_id',exc); continue
        exif=asset.get('exifInfo') or {}
        if not isinstance(exif,dict): continue
        taken=utc_time(asset.get('fileCreatedAt'))
        if not taken or not start<=taken<=end or asset.get('isTrashed') or asset.get('type')!='IMAGE': continue
        try: lat,lon=validate_coords(exif['latitude'],exif['longitude'])
        except (KeyError,TypeError,ValueError): continue
        if not near_track(lat,lon,route['points']): continue
        with db() as conn:
            if not immich_import_allowed(conn, aid, route_id, restore): continue
            # Avoid importing on top of an existing manually attached photo at the same location.
            if conn.execute('SELECT 1 FROM poi WHERE route=? AND photo IS NOT NULL AND abs(lat-?)<0.00001 AND abs(lon-?)<0.00001',(route_id,lat,lon)).fetchone():
                continue
        try: raw=immich_preview(aid)
        except ImmichDataError as exc:
            immich_issue(issues,str(exc),exc); continue
        except urllib.error.HTTPError as exc:
            if exc.code not in (404,410):
                immich_issue(issues,'Immich HTTP '+str(exc.code),exc); break
            immich_issue(issues,'Fotografía no disponible',exc); continue
        except (urllib.error.URLError,TimeoutError) as exc:
            immich_issue(issues,'No se pudo conectar a Immich',exc); break
        try: encoded=jpeg(io.BytesIO(raw), (1920,1920), 85, max_bytes=60*1024*1024)
        except (ValueError,OSError,Image.DecompressionBombError) as exc:
            code='image_size' if isinstance(exc,Image.DecompressionBombError) or (isinstance(exc,ValueError) and str(exc)=='Imagen demasiado grande') else 'image_decode'
            immich_issue(issues,code,exc); continue
        name='immich-'+aid+'.jpg'; target=PHOTOS/name; tmp=PHOTOS/('.'+uuid.uuid4().hex+'.tmp')
        try:
            atomic_write(tmp, encoded)
            poi_id=uuid.uuid4().hex
            with photo_lock(), db() as conn:
                conn.execute('BEGIN IMMEDIATE')
                if not immich_import_allowed(conn, aid, route_id, restore): continue
                if conn.execute('SELECT 1 FROM hidden_routes WHERE id=? UNION SELECT 1 FROM purged_routes WHERE id=? UNION SELECT 1 FROM activity_sources WHERE member=?',(route_id,route_id,route_id)).fetchone(): continue
                tmp.replace(target)
                conn.execute('INSERT INTO poi (id,route,lat,lon,name,note,photo) VALUES (?,?,?,?,?,?,?)',(poi_id,route_id,lat,lon,'Foto · '+taken.astimezone(LOCAL_ZONE).strftime('%H:%M'),'',name))
                conn.execute('INSERT OR REPLACE INTO immich_imports VALUES (?,?,?)',(aid,route_id,poi_id))
            invalidate_inventory()
            count+=1
        except Exception:
            with photo_lock():
                remove_unused_photo(name)
            raise
        finally: tmp.unlink(missing_ok=True)
    return count

def sync_photos(history=False, route_id=None, restore=False):
    now=time.time(); count=0; errors=[]
    with db() as conn:
        scans = {r["route"]:r for r in conn.execute("SELECT * FROM immich_scans")}
    for rid,path in all_route_files().items():
        if route_id is not None and rid!=route_id: continue
        try:
            route=compact_summary(rid,path)
            if route.get('zero_distance'): continue
            start=utc_time(route.get('start_time'))
            if not start: continue
            stamp=activity_stamp(rid,path)
            previous=scans.get(rid)
            if not history and previous and previous['stamp']==stamp and (now-start.timestamp()>7*86400 or now-previous['scanned']<900): continue
            route_issues=[]
            count+=sync_route(rid,parse_fit(rid,path),restore,route_issues)
            errors.extend(route_issues)
            if any(code.startswith('Immich HTTP ') or code=='No se pudo conectar a Immich' or code in ('invalid_search_response','invalid_pagination','invalid_json','pagination_limit') for code in route_issues): break
            if route_issues: continue  # Keep a failed photo eligible for a later retry.
            with db() as conn:
                conn.execute('BEGIN IMMEDIATE')
                if not conn.execute('SELECT 1 FROM purged_routes WHERE id=?',(rid,)).fetchone():
                    conn.execute('INSERT OR REPLACE INTO immich_scans VALUES (?,?,?)',(rid,stamp,now))
        except urllib.error.HTTPError as exc:
            immich_issue(errors,'Immich HTTP '+str(exc.code),exc); break
        except (urllib.error.URLError,TimeoutError) as exc:
            immich_issue(errors,'No se pudo conectar a Immich',exc); break
        except ImmichDataError as exc:
            immich_issue(errors,str(exc),exc); break
        except Exception as exc:
            immich_issue(errors,'route_data',exc)
    return count, immich_error_message(errors)

def sync_loop():
    global _sync_pending
    while True:
        with _sync_lock:
            _sync_wake.clear()
            job=_sync_pending; _sync_pending=None
            enabled = bool(immich_config and immich_config.enabled)
            _sync_state.update(running=enabled,error='')
        if not enabled:
            _sync_wake.wait(900)
            continue
        try: count,error=sync_photos(*job) if job else sync_photos()
        except Exception as exc:
            app.logger.warning('event=immich_issue stage=sync_failure exception=%s',type(exc).__name__)
            count,error=0,immich_error_message(['sync_failure'])
        with _sync_lock: _sync_state.update(running=False,imported=count,error=error,last=datetime.datetime.now(datetime.timezone.utc).isoformat())
        if count: app.logger.info('event=immich_import count=%d', count)
        if error: app.logger.warning('event=immich_sync_failed error=%s',error)
        _sync_wake.wait(900)

@app.get('/api/immich/status')
def immich_status():
    with _sync_lock: return jsonify(enabled=bool(immich_config and immich_config.enabled), **_sync_state)

@app.post('/api/immich/sync')
def immich_sync():
    global _sync_pending
    body=request.get_json(silent=True) if request.is_json else {}
    if not isinstance(body,dict): return jsonify(error='Solicitud inválida'),400
    scope=body.get('scope','all'); rid=body.get('route'); restore=body.get('restore',False)
    if scope not in ('all','route') or not isinstance(restore,bool): return jsonify(error='Opciones inválidas'),400
    if scope=='route' and (not isinstance(rid,str) or rid not in all_route_files()): return jsonify(error='Ruta no disponible'),404
    with _sync_lock:
        if not immich_config or not immich_config.enabled: return jsonify(error='Immich no configurado o desactivado'),503
        if _sync_state['running'] or _sync_pending is not None: return jsonify(error='Ya hay una búsqueda en curso'),409
        _sync_pending=(True,rid if scope=='route' else None,restore)
        _sync_state.update(running=True,error='')
        _sync_wake.set()
    return jsonify(ok=True),202



@app.route('/api/settings/immich', methods=['GET','PUT'])
@app.post('/api/settings/immich/test')
def immich_settings():
    if not immich_config: return jsonify(error='Integración no disponible en demo'),403
    try:
        if request.method=='GET':
            with _sync_lock: return jsonify(immich_config.status())
        body=json_object()
        with _sync_lock:
            if request.method=='POST':
                candidate=immich_config.candidate(body)
            else:
                if _sync_state['running'] or _sync_pending is not None: return jsonify(error='Espera a que termine la búsqueda de fotografías'),409
                result=immich_config.save(body)
                _sync_state.update(imported=0,error='',last=None)
                _sync_wake.set()
                return jsonify(result)
        # Do not hold the background-worker lock during network I/O.
        return jsonify(immich_config.test_candidate(candidate))
    except ValueError:
        # Never include remote payloads, headers or URLs in responses.
        return jsonify(error='Comprueba la dirección, la clave API y la respuesta de Immich'),400
    except (OSError, urllib.error.URLError):
        return jsonify(error='No se pudo conectar o guardar la configuración de Immich'),502


@app.route('/api/settings/mobvoi', methods=['GET','PUT','DELETE'])
def mobvoi_settings():
    if DEMO_ROOT: return jsonify(error='Integración no disponible en demo'),403
    from mobvoi_config import MobvoiConfig, lock
    acquired=False
    try:
        if request.method!='GET':
            acquired=mobvoi.guard.acquire(False)
            if not acquired or mobvoi.snapshot()['pending']:
                return jsonify(error='Hay una operación de Mobvoi en curso.'),409
        with lock:
            config=MobvoiConfig(DATA)
            if request.method=='GET': result=config.status()
            elif request.method=='DELETE': result=config.unlink()
            else: result=config.save_credentials(json_object())
        if request.method!='GET':
            with mobvoi.state_lock: mobvoi.result=None; mobvoi.error=''
        response=jsonify({**result,**mobvoi.snapshot()})
        response.headers['Cache-Control']='no-store'
        return response
    except ValueError as exc:
        return jsonify(error=str(exc)),400
    except OSError:
        return jsonify(error='No se pudo guardar la configuración de Mobvoi.'),502
    finally:
        if acquired: mobvoi.guard.release()


@app.post('/api/settings/mobvoi/probe')
def mobvoi_metadata_probe():
    if DEMO_ROOT: return jsonify(error='Integración no disponible en demo'),403
    from mobvoi_probe import ProbeError
    from mobvoi_config import MobvoiConfig, lock
    if not mobvoi.guard.acquire(False): return jsonify(error='Hay una operación de Mobvoi en curso.'),409
    config=None; saved=False
    try:
        if mobvoi.snapshot()['pending']: return jsonify(error='Hay una sincronización pendiente.'),409
        body=json_object()
        with lock:
            config=MobvoiConfig(DATA)
            candidate=config.candidate(body)
            saved=all(candidate[k]==config.value[k] for k in ('account','token'))
        result=mobvoi.list({**body,**candidate})
        if saved:
            with lock: config.update_state(validated=True,connection_error='')
        response=jsonify({**result,'validated':saved}); response.headers['Cache-Control']='no-store'; return response
    except ProbeError as exc:
        if saved and exc.stage!='entrada':
            with lock: config.update_state(validated=False,connection_error=str(exc))
        app.logger.warning('event=mobvoi_probe_failed stage=%s code=%s', exc.stage, exc.code)
        return jsonify(error=str(exc)),400 if exc.stage=='entrada' else 502
    except (ValueError,TypeError,OSError) as exc:
        app.logger.warning('event=mobvoi_probe_failed exception=%s',type(exc).__name__)
        return jsonify(error='No se pudo consultar Mobvoi. Comprueba las credenciales y las fechas.'),400
    finally: mobvoi.guard.release()


@app.post('/api/settings/mobvoi/sync')
def mobvoi_sync_request():
    if DEMO_ROOT: return jsonify(error='Integración no disponible en demo'),403
    from mobvoi_config import MobvoiConfig, lock
    if not mobvoi.guard.acquire(False): return jsonify(error='Hay una operación de Mobvoi en curso.'),409
    try:
        body=json_object()
        try:
            start=datetime.date.fromisoformat(body['from']); end=datetime.date.fromisoformat(body['to'])
            if end<start or (end-start).days>3650: raise ValueError()
        except (ValueError,TypeError,KeyError): return jsonify(error='Intervalo de fechas no válido.'),400
        with lock:
            if not MobvoiConfig(DATA).status()['has_token']: return jsonify(error='Guarda primero las credenciales de Mobvoi.'),409
        mobvoi.enqueue(body)
        return jsonify(mobvoi.snapshot()),202
    except ValueError as exc: return jsonify(error=str(exc)),409
    finally: mobvoi.guard.release()


def warm_overviews():
    time.sleep(15)
    while True:
        try:
            with db() as conn:
                cached = dict(conn.execute('SELECT id,stamp FROM route_overview'))
            for rid,path in all_route_files().items():
                try:
                    if cached.get(rid) != OVERVIEW_VERSION + activity_stamp(rid,path):
                        overview(rid,path)
                        time.sleep(1)
                except Exception as exc:
                    app.logger.warning('Overview warmup: %s',type(exc).__name__)
        except Exception as exc:
            app.logger.warning('Overview warmup: %s',type(exc).__name__)
        time.sleep(300)



# Weather enrichment is independent of the route UI and the FIT originals.
WEATHER_ENABLED = not DEMO_ROOT and os.environ.get('CICLORUTAS_WEATHER','1') != '0'
_weather_wake = threading.Event()

def weather_seed(path, rid=None):
    temps, positions = [], []
    for message_name, d in (activity_messages(rid,path)[0] if rid is not None else read_fit_messages(path)):
        if message_name != 'record': continue
        t = d.get('temperature')
        if isinstance(t,(int,float)) and math.isfinite(t): temps.append(t)
        lat,lon,ts = d.get('position_lat'),d.get('position_long'),d.get('timestamp')
        if lat is None or lon is None or not isinstance(ts,datetime.datetime): continue
        lat,lon = lat*180/2**31,lon*180/2**31
        if abs(lat)<=90 and abs(lon)<=180:
            positions.append((ts.replace(tzinfo=ts.tzinfo or datetime.timezone.utc).timestamp(),lat,lon))
    result = {'temperature': {'avg':round(sum(temps)/len(temps),1),'min':min(temps),'max':max(temps)} if temps else None,'wind':None,'state':'pending'}
    if positions:
        mid=(positions[0][0]+positions[-1][0])/2
        ts,lat,lon=min(positions,key=lambda x:abs(x[0]-mid))
        result['reference']={'timestamp':ts,'lat':round(lat,2),'lon':round(lon,2)}
    else: result['state']='unavailable'
    return result

def fetch_wind(reference):
    dt=datetime.datetime.fromtimestamp(reference['timestamp'],datetime.timezone.utc)
    hour=dt.replace(minute=0,second=0,microsecond=0)+datetime.timedelta(hours=int(dt.minute>=30))
    recent=(datetime.datetime.now(datetime.timezone.utc)-hour).total_seconds()<7*86400
    host='https://api.open-meteo.com/v1/forecast' if recent else 'https://archive-api.open-meteo.com/v1/archive'
    query=urllib.parse.urlencode({'latitude':format(reference['lat'],'.2f'),'longitude':format(reference['lon'],'.2f'),'start_date':hour.date().isoformat(),'end_date':hour.date().isoformat(),'timezone':'GMT','wind_speed_unit':'kmh','hourly':'wind_speed_10m,wind_direction_10m,wind_gusts_10m,weather_code'})
    with urllib.request.urlopen(host+'?'+query,timeout=15) as response:
        data=json.load(response)['hourly']
    i=data['time'].index(hour.strftime('%Y-%m-%dT%H:%M'))
    speed,direction,gust=(data[k][i] for k in ('wind_speed_10m','wind_direction_10m','wind_gusts_10m'))
    if not all(isinstance(v,(int,float)) and math.isfinite(v) for v in (speed,direction)): raise ValueError('Viento no disponible')
    codes=data.get('weather_code') or []
    code=codes[i] if i<len(codes) else None
    code=int(code) if isinstance(code,(int,float)) and math.isfinite(code) and code==int(code) else None
    return {'weather_code':code,'speed':round(speed,1),'direction':direction%360,'gust':round(gust,1) if isinstance(gust,(int,float)) and math.isfinite(gust) else None,'hour':hour.isoformat()}

def save_weather(rid,stamp,payload,retry=0):
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        if not conn.execute('SELECT 1 FROM purged_routes WHERE id=?',(rid,)).fetchone():
            conn.execute('INSERT OR REPLACE INTO route_weather VALUES (?,?,?,?)',(rid,stamp,json.dumps(payload),retry))

def weather_loop():
    time.sleep(8)
    while True:
        try:
            _weather_wake.clear()
            files=all_route_files()
            with db() as conn: cached={r['id']:dict(r) for r in conn.execute('SELECT * FROM route_weather')}
            for rid,path in reversed(list(files.items())):
                try:
                    stamp=activity_stamp(rid,path); old=cached.get(rid)
                    if old and old['stamp']==stamp:
                        payload=json.loads(old['payload'])
                        if payload['state']=='unavailable' or old['retry']>time.time(): continue
                        if payload['state']=='ok' and 'weather_code' in (payload.get('wind') or {}): continue
                    else:
                        if compact_summary(rid,path).get('zero_distance'): continue
                        payload=weather_seed(path,rid); save_weather(rid,stamp,payload)
                    if payload['state']=='unavailable': continue
                    if not WEATHER_ENABLED: continue
                    try:
                        payload['wind']=fetch_wind(payload['reference']); payload['state']='ok'; save_weather(rid,stamp,payload)
                    except Exception as exc:
                        payload['state']='retry'; save_weather(rid,stamp,payload,time.time()+3600)
                        app.logger.warning('Open-Meteo: %s',type(exc).__name__)
                    time.sleep(2)
                except Exception as exc: app.logger.warning('Weather route: %s',type(exc).__name__)
        except Exception as exc: app.logger.warning('Weather loop: %s',type(exc).__name__)
        _weather_wake.wait(300)

@app.get('/api/routes/<route_id>/weather')
def route_weather(route_id):
    path=all_route_files().get(route_id)
    if not path: abort(404)
    with db() as conn:
        row=conn.execute('SELECT payload FROM route_weather WHERE id=? AND stamp=?',(route_id,activity_stamp(route_id,path))).fetchone()
    if not row: _weather_wake.set()
    result=json.loads(row[0]) if row else {'temperature':None,'wind':None,'state':'pending'}
    if not WEATHER_ENABLED: result['state']='disabled'
    elif result['state']=='ok' and 'weather_code' not in (result.get('wind') or {}):
        result['state']='pending'; _weather_wake.set()
    return jsonify(result)


_background_lock = threading.Lock()
_background_started = False

def start_background_workers():
    """Called once by the single Gunicorn worker, never on module import."""
    global _background_started
    with _background_lock:
        if not BACKGROUND_ENABLED or _background_started:
            return
        _background_started = True
        app.logger.info('event=startup version=%s', VERSION)
        jobs = [(weather_loop, 'route-weather'), (duplicate_loop,'route-duplicates'), (onelap.loop,'onelap-sync')]
        jobs.append((sync_loop, 'immich-sync'))
        jobs.append((mobvoi.loop, 'mobvoi-sync'))
        if os.environ.get('CICLORUTAS_WARMUP', '1') != '0':
            jobs.append((warm_overviews, 'overview-warmup'))
        for target, name in jobs:
            threading.Thread(target=target, name=name, daemon=True).start()


if not DEMO_ROOT:
    from onelap_service import OnelapService, Busy, NotLinked
    onelap = OnelapService(DATA,FIT,HISTORY,db,photo_lock,invalidate_inventory)
    from mobvoi_service import MobvoiService
    mobvoi = MobvoiService(DATA,(FIT,HISTORY,IMPORTS),IMPORTS,db,photo_lock,invalidate_inventory,read_fit_messages,onelap,bikes.assign,bikes.sensor_keys)

@app.route('/api/onelap',methods=['GET','PUT','DELETE'])
@app.post('/api/onelap/<action>')
def onelap_config(action=None):
    if DEMO_ROOT: return jsonify(error='Integración no disponible en demo'),403
    try:
        if action=='test': return jsonify(onelap.test(json_object()))
        if action in ('sync','full'): return jsonify(onelap.request_sync(action=='full')),202
        if action is not None: return jsonify(error='Operación desconocida'),404
        if request.method=='GET': return jsonify(onelap.status())
        if request.method=='PUT': return jsonify(onelap.save(json_object()))
        return jsonify(onelap.unlink())
    except Busy as exc: return jsonify(error=str(exc)),409
    except NotLinked as exc: return jsonify(error=str(exc)),409
    except (ValueError,TypeError): return jsonify(error='Comprueba los datos introducidos o la conexión a Onelap'),400
    except Exception: return jsonify(error='No se pudo completar la operación con Onelap. Comprueba la conexión y las credenciales.'),502

import planned_routes
import planner_exploration
planned_routes.register(app, db, None if DEMO_ROOT else onelap)

def export_planned(rid,metadata=True,fmt='gpx'):
    with db() as conn:
        row=conn.execute('SELECT * FROM planned_routes WHERE id=? AND deleted=0',(rid,)).fetchone()
        if row is None: raise ValueError('Ruta no disponible')
        route=planned_routes.row_dict(row)
        if fmt=='original': return route,conn.execute('SELECT raw FROM planned_route_originals WHERE route_id=?',(rid,)).fetchone()[0]
        segments=json.loads(conn.execute('SELECT geometry FROM planned_route_revisions WHERE route_id=? AND revision=?',(rid,route['revision'])).fetchone()[0])
        pois=[dict(p) for p in conn.execute('SELECT lat,lon,name,note,category FROM planned_pois WHERE route_id=?',(rid,))]
    return route,export_service.planned(route,segments,pois,metadata)

def export_allowed(kind):
    if kind=='activities': return set(all_route_files())
    with db() as conn: return {r[0] for r in conn.execute('SELECT id FROM planned_routes WHERE deleted=0')}

export_service.register(app,DATA,bool(DEMO_ROOT),export_activity,export_planned,export_allowed)

planner_exploration.register(app, db, all_route_files, comparison_geometry, activity_stamp, log_fit_error)
if DEMO_ROOT:
    with db() as conn: planned_routes.seed(conn)

if not DEMO_ROOT:
    from security import install
    install(app, DATA, VERSION, fresh=FRESH_INSTALL)
    from system_service import SystemService
    system_service=SystemService(DATA,db,photo_lock,VERSION,app.logger)

    @app.get('/api/settings/system')
    def system_diagnostics():
        return jsonify(system_service.diagnostics())

    @app.get('/api/settings/system/photos')
    def system_photo_status():
        return jsonify(system_service.status())

    @app.post('/api/settings/system/photos')
    def system_photo_action():
        action=json_object().get('action')
        if action not in ('analyze','optimize'): return jsonify(error='Operación inválida'),400
        if not system_service.start(action): return jsonify(error='Ya hay una operación en curso'),409
        return jsonify(system_service.status()),202
