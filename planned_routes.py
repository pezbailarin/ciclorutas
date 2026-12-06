"""Independent catalogue stored transactionally in the current user's SQLite.
No planned route is added to the activity inventory or its caches.
"""
import datetime as dt
import hashlib
import io
import json
import math
import uuid
from pathlib import Path
from limits import MAX_ACTIVITY_BYTES
import planned_gpx
import export_service
import brouter_client
import geocoder
import planner_exploration
import planned_elevation

MODALITIES=('Sin clasificar','Gravel','Carretera','MTB','Cicloturismo')
FIELDS='id,name,description,modality,favorite,tags,created,modified,deleted,revision,distance,ascent,descent,alt_min,alt_max,alt_complete,circular,point_count'


def init(conn):
    planner_exploration.init(conn)
    conn.execute('CREATE TABLE IF NOT EXISTS planned_pois (id TEXT PRIMARY KEY, route_id TEXT NOT NULL, lat REAL NOT NULL, lon REAL NOT NULL, name TEXT, note TEXT, category TEXT)')
    conn.execute('''CREATE TABLE IF NOT EXISTS planned_departures (id TEXT PRIMARY KEY, name TEXT NOT NULL, lat REAL NOT NULL, lon REAL NOT NULL)''')
    conn.execute('''CREATE TABLE IF NOT EXISTS planned_routes (
        id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL, modality TEXT NOT NULL,
        favorite INTEGER NOT NULL DEFAULT 0, tags TEXT NOT NULL DEFAULT '[]',
        created TEXT NOT NULL, modified TEXT NOT NULL, deleted INTEGER NOT NULL DEFAULT 0,
        revision INTEGER NOT NULL DEFAULT 1, distance REAL NOT NULL, ascent REAL, descent REAL,
        alt_min REAL, alt_max REAL, alt_complete INTEGER NOT NULL, circular INTEGER NOT NULL, point_count INTEGER NOT NULL)''')
    conn.execute('''CREATE TABLE IF NOT EXISTS planned_route_originals (
        route_id TEXT PRIMARY KEY, filename TEXT NOT NULL, digest TEXT NOT NULL, raw BLOB NOT NULL)''')
    # Existing catalogues had a UNIQUE digest, which prevented intentional copies.
    # SAVEPOINT also makes the migration atomic when called outside a transaction.
    conn.execute('SAVEPOINT planner_originals_migration')
    try:
        unique_digest = any(i[2] and [c[2] for c in conn.execute('PRAGMA index_info("'+i[1].replace('"','""')+'")')]==['digest'] for i in conn.execute('PRAGMA index_list(planned_route_originals)'))
        if unique_digest:
            conn.execute('ALTER TABLE planned_route_originals RENAME TO planned_route_originals_old')
            conn.execute('CREATE TABLE planned_route_originals (route_id TEXT PRIMARY KEY, filename TEXT NOT NULL, digest TEXT NOT NULL, raw BLOB NOT NULL)')
            conn.execute('INSERT INTO planned_route_originals SELECT route_id,filename,digest,raw FROM planned_route_originals_old')
            conn.execute('DROP TABLE planned_route_originals_old')
        conn.execute('CREATE INDEX IF NOT EXISTS planned_original_digest_idx ON planned_route_originals(digest)')
    except Exception:
        conn.execute('ROLLBACK TO planner_originals_migration')
        raise
    finally:
        conn.execute('RELEASE planner_originals_migration')
    conn.execute('''CREATE TABLE IF NOT EXISTS planned_route_revisions (
        route_id TEXT NOT NULL, revision INTEGER NOT NULL, geometry TEXT NOT NULL, overview TEXT NOT NULL,
        PRIMARY KEY(route_id, revision))''')


def now(): return dt.datetime.now(dt.timezone.utc).isoformat()


def row_dict(row):
    result=dict(row)
    result['tags']=json.loads(result['tags'])
    for key in ('favorite','deleted','alt_complete','circular'): result[key]=bool(result[key])
    return result


def metadata(body, defaults):
    if not isinstance(body,dict): raise ValueError('Datos inválidos')
    out={}
    for key,limit in (('name',200),('description',4000)):
        v=body.get(key,defaults.get(key,''))
        if not isinstance(v,str) or len(v)>limit or any((ord(c)<32 and c not in '\n\r\t') or 0xD800<=ord(c)<=0xDFFF or ord(c) in (0xFFFE,0xFFFF) for c in v): raise ValueError('Texto inválido')
        out[key]=v.strip()
    if not out['name']: raise ValueError('Introduce un nombre')
    out['modality']=body.get('modality',defaults.get('modality','Sin clasificar'))
    if out['modality'] not in MODALITIES: raise ValueError('Modalidad inválida')
    out['favorite']=body.get('favorite',defaults.get('favorite',False))
    if not isinstance(out['favorite'],bool): raise ValueError('Favorito inválido')
    tags=body.get('tags',defaults.get('tags',[]))
    if not isinstance(tags,list) or len(tags)>30 or any(not isinstance(x,str) or len(x)>60 or any(ord(c)<32 or 0xD800<=ord(c)<=0xDFFF or ord(c) in (0xFFFE,0xFFFF) for c in x) for x in tags): raise ValueError('Etiquetas inválidas')
    out['tags']=list(dict.fromkeys(t.strip() for t in tags if t.strip()))
    return out


def insert(conn, raw, filename, parsed, modality='Sin clasificar', allow_copy=False):
    digest=hashlib.sha256(raw).hexdigest()
    existing=conn.execute('SELECT r.id,r.deleted FROM planned_route_originals o JOIN planned_routes r ON r.id=o.route_id WHERE o.digest=? ORDER BY r.deleted, r.created, r.id LIMIT 1',(digest,)).fetchone()
    if existing and not allow_copy: return dict(id=existing['id'],duplicate=True,deleted=bool(existing['deleted']))
    meta=metadata({'modality':modality},parsed)
    rid=uuid.uuid4().hex; stamp=now()
    conn.execute('INSERT INTO planned_routes ('+FIELDS+') VALUES ('+','.join('?'*18)+')', (rid,meta['name'],meta['description'],meta['modality'],int(meta['favorite']),json.dumps(meta['tags']),stamp,stamp,0,1,*[parsed[k] for k in ('distance','ascent','descent','alt_min','alt_max','alt_complete','circular','point_count')]))
    conn.execute('INSERT INTO planned_route_originals VALUES (?,?,?,?)',(rid,filename,digest,raw))
    seg=parsed['segments']
    conn.execute('INSERT INTO planned_route_revisions VALUES (?,?,?,?)',(rid,1,json.dumps(seg,separators=(',',':'),allow_nan=False),json.dumps(planned_gpx.overview(seg),separators=(',',':'))))
    return dict(id=rid,duplicate=False,deleted=False)


METRICS=('distance','ascent','descent','alt_min','alt_max','alt_complete','circular','point_count')


def edit_geometry(body):
    """Never trust client distance or elevation statistics; validate and recompute."""
    from limits import MAX_ACTIVITY_MESSAGES
    if not isinstance(body,dict): raise ValueError('Datos inválidos')
    segments=body.get('segments')
    if not isinstance(segments,list) or not 1<=len(segments)<=1000: raise ValueError('Segmentos inválidos')
    clean=[]; count=0
    for seg in segments:
        if not isinstance(seg,list) or not seg: raise ValueError('Segmento vacío o inválido')
        out=[]
        for p in seg:
            count+=1
            if count>MAX_ACTIVITY_MESSAGES: raise ValueError('Demasiados puntos')
            if not isinstance(p,list) or len(p)!=3: raise ValueError('Punto inválido')
            lat,lon,alt=p
            def valid(x,limit): return type(x) in (int,float) and -limit<=x<=limit and math.isfinite(x)
            if not valid(lat,90) or not valid(lon,180) or (alt is not None and not valid(alt,100000)):
                raise ValueError('Coordenadas o altitud inválidas')
            out.append([lat,lon,alt,0])
        clean.append(out)
    raw=planned_gpx.export('Recorrido','',clean)
    return planned_gpx.parse(raw,'recorrido.gpx')


def repair_geometry(parsed):
    """Best effort before acquiring the write transaction; never alter valid heights."""
    if parsed['alt_complete']: return parsed
    try:
        segments,filled,_=planned_elevation.complete(parsed['segments'])
    except planned_elevation.ElevationError:
        segments,_,_=planned_elevation.complete_local(parsed['segments'])
        filled=sum(a[2] is None and b[2] is not None for g,h in zip(parsed['segments'],segments) for a,b in zip(g,h))
    if not filled: return parsed
    return edit_geometry({'segments':segments}) | {'name':parsed['name'],'description':parsed['description']}


def create_manual(conn,body,parsed):
    m=metadata(body,{'name':'','description':'','modality':'Sin clasificar','favorite':False,'tags':[]})
    raw=planned_gpx.export(m['name'],m['description'],parsed['segments'])
    activity_copy=body.get('activity_copy') is True
    # Replace only exact matching discarded copies, never active routes.
    discarded=[]
    if activity_copy:
        discarded=[r[0] for r in conn.execute('SELECT r.id FROM planned_route_originals o JOIN planned_routes r ON r.id=o.route_id WHERE o.digest=? AND r.deleted=1',(hashlib.sha256(raw).hexdigest(),))]
    result=insert(conn,raw,'recorrido-creado.gpx',planned_gpx.parse(raw,'recorrido-creado.gpx'),m['modality'],allow_copy=activity_copy)
    if not result['duplicate']:
        conn.execute('UPDATE planned_routes SET favorite=?,tags=? WHERE id=?',(int(m['favorite']),json.dumps(m['tags']),result['id']))
        pois=body.get('pois',[])
        if not isinstance(pois,list) or len(pois)>10000: raise ValueError('POI inválidos')
        for p in pois:
            if not isinstance(p,dict): raise ValueError('POI inválido')
            lat,lon=p.get('lat'),p.get('lon')
            if not all(type(v) in (int,float) and math.isfinite(v) and abs(v)<=lim for v,lim in [(lat,90),(lon,180)]): raise ValueError('POI inválido')
            category=p.get('category','auto')
            if category not in ('auto','general','water','monument','viewpoint','danger','crossing','food','interest'): raise ValueError('Icono inválido')
            conn.execute('INSERT INTO planned_pois VALUES (?,?,?,?,?,?,?)',(uuid.uuid4().hex,result['id'],lat,lon,str(p.get('name') or '')[:200],str(p.get('note') or '')[:5000],category))
    for rid in discarded:
        for table in ('planned_route_originals','planned_route_revisions','planned_activity_links','planned_pois'):
            conn.execute('DELETE FROM '+table+' WHERE route_id=?',(rid,))
        conn.execute('DELETE FROM planned_routes WHERE id=? AND deleted=1',(rid,))
    return result


def revise(conn,rid,expected,parsed):
    row=conn.execute('SELECT revision,deleted FROM planned_routes WHERE id=?',(rid,)).fetchone()
    if row is None: return dict(error='Ruta no encontrada'),404
    if row['deleted']: return dict(error='Recupera primero la ruta'),409
    if type(expected) is not int or expected!=row['revision']: return dict(error='El recorrido ha cambiado. Cancela y vuelve a abrir el editor.'),409
    revision=expected+1
    segments=parsed['segments']
    conn.execute('INSERT INTO planned_route_revisions VALUES (?,?,?,?)',(rid,revision,json.dumps(segments,separators=(',',':'),allow_nan=False),json.dumps(planned_gpx.overview(segments),separators=(',',':'))))
    conn.execute('UPDATE planned_routes SET revision=?,modified=?,'+','.join(k+'=?' for k in METRICS)+' WHERE id=?',(revision,now(),*[parsed[k] for k in METRICS],rid))
    return dict(id=rid,revision=revision),200


def duplicate_route(conn, rid, body, parsed=None):
    """Create an independent variant, retaining the exact source GPX."""
    if not isinstance(body,dict) or 'name' not in body: raise ValueError('Introduce un nombre')
    row=conn.execute('SELECT '+FIELDS+' FROM planned_routes WHERE id=?',(rid,)).fetchone()
    if row is None: return dict(error='Ruta no encontrada'),404
    source=row_dict(row)
    if source['deleted']: return dict(error='Recupera primero la ruta'),409
    if type(body.get('revision')) is not int or body['revision']!=source['revision']:
        return dict(error='El recorrido ha cambiado. Vuelve a abrir la ruta.'),409
    m=metadata({'name':body['name']},source)
    new_id=uuid.uuid4().hex; stamp=now()
    # Revision 1 always represents the original GPX, even if the source is edited.
    original=conn.execute('SELECT filename,digest,raw FROM planned_route_originals WHERE route_id=?',(rid,)).fetchone()
    first=conn.execute('SELECT geometry,overview FROM planned_route_revisions WHERE route_id=? AND revision=1',(rid,)).fetchone()
    current=conn.execute('SELECT geometry,overview FROM planned_route_revisions WHERE route_id=? AND revision=?',(rid,source['revision'])).fetchone()
    if parsed is None or parsed['segments']==json.loads(current[0]):
        geometry,overview=current
        metrics=source
    else:
        geometry=json.dumps(parsed['segments'],separators=(',',':'),allow_nan=False)
        overview=json.dumps(planned_gpx.overview(parsed['segments']),separators=(',',':'))
        metrics=parsed
    revision=1 if json.loads(geometry)==json.loads(first[0]) else 2
    conn.execute('INSERT INTO planned_routes ('+FIELDS+') VALUES ('+','.join('?'*18)+')',(new_id,m['name'],m['description'],m['modality'],int(m['favorite']),json.dumps(m['tags']),stamp,stamp,0,revision,*[metrics[k] for k in METRICS]))
    conn.execute('INSERT INTO planned_route_originals VALUES (?,?,?,?)',(new_id,*original))
    conn.execute('INSERT INTO planned_route_revisions VALUES (?,?,?,?)',(new_id,1,*first))
    if revision==2:
        conn.execute('INSERT INTO planned_route_revisions VALUES (?,?,?,?)',(new_id,2,geometry,overview))
    return dict(id=new_id,revision=revision),201


def seed(conn):
    # Demo only; remove timestamps and personal metadata from the supplied example.
    raw=Path(__file__).with_name('demo_assets').joinpath('etxalar.gpx').read_bytes()
    insert(conn,raw,'etxalar.gpx',planned_gpx.parse(raw,'etxalar.gpx'),'Sin clasificar')
    for i,(name,mode,lat,lon) in enumerate((('Colinas · demo','Carretera',43.2,-1.7),('Paseo · demo','Cicloturismo',42.8,-1.65))):
        points=[[lat+j*.012*(i+1),lon+(.015 if j%2 else 0),15+i*40+j*(i+1)*4,0] for j in range(5)]
        raw=planned_gpx.export(name,'Recorrido ficticio de demostración.',[points]); filename=f'demo-plan-{i}.gpx'
        insert(conn,raw,filename,planned_gpx.parse(raw,filename),mode)


def repair_saved_elevations(db,rid,expected):
    """Repair one saved route with an optimistic revision check."""
    with db() as conn:
        row=conn.execute('SELECT revision,deleted FROM planned_routes WHERE id=?',(rid,)).fetchone()
        if row is None: return dict(error='Ruta no encontrada'),404
        if row['deleted'] or row['revision']!=expected: return dict(error='El recorrido ha cambiado. Vuelve a abrirlo.'),409
        geometry=conn.execute('SELECT geometry FROM planned_route_revisions WHERE route_id=? AND revision=?',(rid,expected)).fetchone()[0]
    try: segments,filled,remaining=planned_elevation.complete(json.loads(geometry))
    except planned_elevation.ElevationError as e: return dict(error=str(e)),503
    if not filled: return dict(id=rid,filled=0,remaining=remaining),200
    parsed=edit_geometry({'segments':segments})
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        result,status=revise(conn,rid,expected,parsed)
    return dict(**result,filled=filled,remaining=remaining),status


def register(app, db, onelap=None):
    from flask import Blueprint, jsonify, request, send_file
    bp=Blueprint('planner',__name__,url_prefix='/api/planned-routes')
    with db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        init(conn)

    @bp.route('/<rid>/onelap', methods=['GET','POST'])
    def send_onelap(rid):
        if onelap is None:
            return jsonify(state='unavailable') if request.method=='GET' else (jsonify(error='No disponible en demo'),403)
        from onelap_service import Busy, NotLinked
        try:
            if request.method=='GET':
                return jsonify(onelap.roadbook_status(rid))
            body=request.get_json(silent=True)
            if not isinstance(body,dict) or body.get('confirm') is not True or type(body.get('revision')) is not int:
                raise ValueError('Confirma el envío de la revisión actual')
            return jsonify(onelap.send_roadbook(rid,body['revision'],body.get('name')))
        except (Busy,NotLinked) as e:
            return jsonify(error=str(e)),409
        except ValueError as e:
            return jsonify(error=str(e)),400
        except Exception:
            return jsonify(error='No se pudo completar el envío. Consulta su estado antes de repetirlo.'),502

    @bp.errorhandler(ValueError)
    def invalid(e): return jsonify(error=str(e)),400

    @bp.get('')
    def listing():
        with db() as conn:
            return jsonify([row_dict(r) for r in conn.execute('SELECT '+FIELDS+' FROM planned_routes WHERE deleted=? ORDER BY created DESC',(int(request.args.get('trash')=='1'),))])

    @bp.post('/import')
    def upload():
        file=request.files.get('file')
        if not file or not file.filename.lower().endswith('.gpx'): raise ValueError('Selecciona un archivo GPX')
        filename=Path(file.filename.replace('\\','/')).name
        filename=''.join(c if ord(c)>=32 and ord(c)!=127 and not 0xD800<=ord(c)<=0xDFFF else '_' for c in filename)[:240]
        if not filename.lower().endswith('.gpx'): filename=filename[:236]+'.gpx'
        raw=file.stream.read(MAX_ACTIVITY_BYTES+1)
        parsed=planned_gpx.parse(raw,filename); digest=hashlib.sha256(raw).hexdigest()
        with db() as conn:
            if request.form.get('preview')=='1':
                old=conn.execute('SELECT r.id,r.deleted FROM planned_route_originals o JOIN planned_routes r ON r.id=o.route_id WHERE o.digest=? ORDER BY r.deleted, r.created, r.id LIMIT 1',(digest,)).fetchone()
                return jsonify(**{k:v for k,v in parsed.items() if k!='segments'},duplicate=bool(old),deleted=bool(old and old['deleted']),digest=digest)
        repaired=repair_geometry(parsed)
        with db() as conn:
            # Keep original bytes and revision; repair in a separate revision.
            conn.execute('BEGIN IMMEDIATE')
            result=insert(conn,raw,filename,parsed,request.form.get('modality','Sin clasificar'))
            if not result['duplicate']:
                portable,pois=export_service.import_metadata(raw)
                if portable:
                    m=metadata({k:portable[k] for k in ('modality','favorite','tags') if k in portable},dict(parsed,modality=request.form.get('modality','Sin clasificar')))
                    conn.execute('UPDATE planned_routes SET modality=?,favorite=?,tags=? WHERE id=?',(m['modality'],int(m['favorite']),json.dumps(m['tags']),result['id']))
                for poi in pois:
                    conn.execute('INSERT INTO planned_pois VALUES (?,?,?,?,?,?,?)',(uuid.uuid4().hex,result['id'],poi['lat'],poi['lon'],poi['name'][:200],poi['note'][:5000],poi['category'][:40]))
            if not result['duplicate'] and repaired is not parsed:
                revise(conn,result['id'],1,repaired)
        return jsonify(result),200 if result['duplicate'] else 201

    @bp.route('/departures', methods=['GET','POST'])
    def departures():
        with db() as conn:
            if request.method=='GET':
                return jsonify([dict(r) for r in conn.execute('SELECT * FROM planned_departures ORDER BY name COLLATE NOCASE')])
            body=request.get_json(silent=True)
            if not isinstance(body,dict): raise ValueError('Datos inválidos')
            name=body.get('name')
            if not isinstance(name,str) or not name.strip() or len(name)>80 or any(ord(c)<32 or 0xD800<=ord(c)<=0xDFFF for c in name): raise ValueError('Nombre inválido')
            lat,lon=brouter_client.point(body.get('point'))
            conn.execute('BEGIN IMMEDIATE')
            if conn.execute('SELECT count(*) FROM planned_departures').fetchone()[0]>=50: raise ValueError('Máximo de 50 puntos de salida')
            rid=uuid.uuid4().hex
            conn.execute('INSERT INTO planned_departures VALUES (?,?,?,?)',(rid,name.strip(),lat,lon))
            return jsonify(id=rid,name=name.strip(),lat=lat,lon=lon),201

    @bp.delete('/departures/<rid>')
    def delete_departure(rid):
        with db() as conn:
            conn.execute('DELETE FROM planned_departures WHERE id=?',(rid,))
        return jsonify(ok=True)

    @bp.get('/search')
    def search_places():
        try:
            return jsonify(geocoder.search(request.args.get('q'), request.args.get('lat'), request.args.get('lon')))
        except geocoder.SearchError as e:
            return jsonify(error=str(e)),503

    @bp.post('/routing')
    def routing():
        try:
            return jsonify(brouter_client.calculate(request.get_json(silent=True)))
        except brouter_client.RoutingError as e:
            return jsonify(error=str(e)),503

    @bp.post('/create')
    def create():
        body=request.get_json(silent=True)
        parsed=repair_geometry(edit_geometry(body))
        with db() as conn:
            conn.execute('BEGIN IMMEDIATE')
            result=create_manual(conn,body,parsed)
        return jsonify(result),200 if result['duplicate'] else 201

    @bp.put('/<rid>/geometry')
    def change_geometry(rid):
        body=request.get_json(silent=True)
        parsed=repair_geometry(edit_geometry(body))
        with db() as conn:
            conn.execute('BEGIN IMMEDIATE')
            result,status=revise(conn,rid,body.get('revision'),parsed)
        return jsonify(result),status

    @bp.post('/<rid>/elevations')
    def complete_elevations(rid):
        body=request.get_json(silent=True)
        if not isinstance(body,dict) or type(body.get('revision')) is not int:
            raise ValueError('Revisión inválida')
        expected=body['revision']
        result,status=repair_saved_elevations(db,rid,expected)
        return jsonify(result),status

    @bp.post('/<rid>/duplicate')
    def duplicate(rid):
        body=request.get_json(silent=True)
        if not isinstance(body,dict): raise ValueError('Datos inválidos')
        parsed=repair_geometry(edit_geometry(body)) if 'segments' in body else None
        with db() as conn:
            conn.execute('BEGIN IMMEDIATE')
            result,status=duplicate_route(conn,rid,body,parsed)
        return jsonify(result),status

    @bp.get('/overview')
    def overviews():
        with db() as conn:
            # Request only visible IDs, in bounded chunks (client does not fetch whole geometry).
            ids=request.args.get('ids','').split(',')
            if len(ids)>50: raise ValueError('Demasiadas rutas por consulta')
            rows=conn.execute('SELECT r.id,v.overview FROM planned_routes r JOIN planned_route_revisions v ON v.route_id=r.id AND v.revision=r.revision WHERE r.deleted=0 AND r.id IN ('+','.join('?'*len(ids))+')',ids)
            return jsonify([dict(id=r['id'],segments=json.loads(r['overview'])) for r in rows])

    @bp.route('/<rid>',methods=['GET','PUT','DELETE'])
    def route(rid):
        with db() as conn:
            if request.method!='GET': conn.execute('BEGIN IMMEDIATE')
            row=conn.execute('SELECT '+FIELDS+' FROM planned_routes WHERE id=?',(rid,)).fetchone()
            if row is None: return jsonify(error='Ruta no encontrada'),404
            r=row_dict(row)
            if request.method=='GET':
                original=conn.execute('SELECT filename,digest FROM planned_route_originals WHERE route_id=?',(rid,)).fetchone()
                geometry=conn.execute('SELECT geometry,overview FROM planned_route_revisions WHERE route_id=? AND revision=?',(rid,r['revision'])).fetchone()
                return jsonify(**r,**dict(original),pois=[dict(p) for p in conn.execute('SELECT * FROM planned_pois WHERE route_id=?',(rid,))],segments=json.loads(geometry[0]),overview=json.loads(geometry[1]))
            if request.method=='DELETE':
                if request.args.get('purge')=='1':
                    if not r['deleted']: return jsonify(error='Envía primero la ruta a la papelera'),409
                    for table in ('planned_route_originals','planned_route_revisions','planned_activity_links','planned_pois'): conn.execute('DELETE FROM '+table+' WHERE route_id=?',(rid,))
                    conn.execute('DELETE FROM planned_routes WHERE id=?',(rid,))
                else: conn.execute('UPDATE planned_routes SET deleted=1,modified=? WHERE id=?',(now(),rid))
                return jsonify(ok=True)
            body=request.get_json(silent=True)
            if not isinstance(body,dict): raise ValueError('Datos inválidos')
            if body.get('restore') is True:
                conn.execute('UPDATE planned_routes SET deleted=0,modified=? WHERE id=?',(now(),rid)); return jsonify(ok=True)
            if r['deleted']: return jsonify(error='Recupera primero la ruta'),409
            if 'expected_modified' in body and body['expected_modified']!=r['modified']: return jsonify(error='La ficha ha cambiado en otro dispositivo.'),409
            m=metadata(body,r)
            modified=now()
            conn.execute('UPDATE planned_routes SET name=?,description=?,modality=?,favorite=?,tags=?,modified=? WHERE id=?',(m['name'],m['description'],m['modality'],int(m['favorite']),json.dumps(m['tags']),modified,rid))
            return jsonify(ok=True,modified=modified)

    @bp.get('/<rid>/<kind>')
    def download(rid,kind):
        if kind not in ('gpx','original'): return jsonify(error='Operación no disponible'),404
        with db() as conn:
            r=conn.execute('SELECT * FROM planned_routes WHERE id=?',(rid,)).fetchone()
            if r is None: return jsonify(error='Ruta no encontrada'),404
            if kind=='original':
                o=conn.execute('SELECT filename,raw FROM planned_route_originals WHERE route_id=?',(rid,)).fetchone(); filename,raw=o
            else:
                v=conn.execute('SELECT geometry FROM planned_route_revisions WHERE route_id=? AND revision=?',(rid,r['revision'])).fetchone()
                filename=''.join(c if c.isalnum() or c in ' _-' else '_' for c in r['name'])[:180]+'.gpx'
                raw=export_service.planned(row_dict(r),json.loads(v[0]),[dict(p) for p in conn.execute('SELECT lat,lon,name,note,category FROM planned_pois WHERE route_id=?',(rid,))])
        return send_file(io.BytesIO(raw),mimetype='application/gpx+xml',as_attachment=True,download_name=filename)

    app.register_blueprint(bp)
