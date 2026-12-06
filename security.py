"""Authentication and isolated, disposable demo instances."""
import os, secrets, time, threading, tempfile, importlib.util, sys, sqlite3, json, datetime, math, hashlib, io
import ipaddress
from contextlib import closing
from pathlib import Path
from flask import request, session, redirect, render_template, jsonify, Response, abort
from werkzeug.security import generate_password_hash, check_password_hash


def private_file(path, generate):
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return path.read_text().strip()
    with os.fdopen(fd, 'w') as f:
        value = generate(); f.write(value+'\n')
    return value


def host_peer(address):
    """The host reaches the published port via loopback or the Docker gateway.

    This is a supplementary check, not a substitute for loopback publication.
    Never infer a local peer from proxy headers.
    """
    try:
        peer = ipaddress.ip_address(address or '')
        if peer.is_loopback:
            return True
        for line in Path('/proc/net/route').read_text().splitlines()[1:]:
            fields = line.split()
            if fields[1] == '00000000' and int(fields[3], 16) & 2:
                gateway = ipaddress.IPv4Address(bytes.fromhex(fields[2])[::-1])
                if peer == gateway:
                    return True
    except (OSError, ValueError, IndexError):
        pass
    return False


def install(app, data, version, fresh=None):
    if fresh is None:
        fresh = not any(data.iterdir())
    app.secret_key = private_file(data / '.session-key', lambda: secrets.token_hex(32))
    bootstrap = data / '.admin-password'
    password_hash = os.environ.get('CICLORUTAS_ADMIN_PASSWORD_HASH')
    app.config.update(SESSION_COOKIE_NAME="ciclorutas_session", SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_SECURE=os.environ.get('CICLORUTAS_SECURE_COOKIE','0')=='1', PERMANENT_SESSION_LIFETIME=3600*12)
    # Web setup is enabled only with the explicit loopback port binding.
    # Existing bootstrap files and configured hashes keep their precedence.
    local_binding = (os.environ.get('CICLORUTAS_BIND') == '127.0.0.1'
                     and not app.config['SESSION_COOKIE_SECURE'])
    def settings_db():
        return sqlite3.connect(data / 'map.sqlite', timeout=15)
    with closing(settings_db()) as conn, conn:
        conn.execute('CREATE TABLE IF NOT EXISTS user_settings (key TEXT PRIMARY KEY, value BLOB NOT NULL)')
        if fresh:
            conn.execute("INSERT OR IGNORE INTO user_settings VALUES ('demo_enabled','1')")
            if not password_hash and not bootstrap.exists():
                conn.execute("INSERT OR IGNORE INTO user_settings VALUES ('setup_pending','1')")
    def get_setting(key, default=None):
        with closing(settings_db()) as conn:
            row=conn.execute('SELECT value FROM user_settings WHERE key=?',(key,)).fetchone()
            return row[0] if row else default
    def put_setting(key,value):
        with closing(settings_db()) as conn, conn:
            conn.execute('INSERT OR REPLACE INTO user_settings VALUES (?,?)',(key,value))
    def cleanup_bootstrap():
        try: bootstrap.unlink(missing_ok=True)
        except OSError: app.logger.warning('No se pudo eliminar la contraseña inicial; revisa permisos de data')
    if get_setting('password_hash') or password_hash:
        cleanup_bootstrap()
        with closing(settings_db()) as conn, conn:
            conn.execute("DELETE FROM user_settings WHERE key='setup_pending'")
    elif get_setting('setup_pending') == '1' and not bootstrap.exists():
        # Preserve the pending state across restarts without a plaintext password.
        pass
    else:
        password_hash = generate_password_hash(private_file(bootstrap, lambda: secrets.token_urlsafe(24)))
        with closing(settings_db()) as conn, conn:
            conn.execute("DELETE FROM user_settings WHERE key='setup_pending'")
    def current_hash(): return get_setting('password_hash',password_hash) or ''
    def setup_pending(): return get_setting('setup_pending') == '1' and not current_hash()
    def setup_local():
        if not local_binding or request.host.lower() not in ('localhost:8097','127.0.0.1:8097'):
            return False
        if any(name.lower() == 'forwarded' or name.lower().startswith('x-forwarded-') or name.lower() == 'x-real-ip' for name in request.headers.keys()):
            return False
        if request.headers.get('Origin') not in (None, 'http://' + request.host):
            return False
        return host_peer(request.remote_addr)
    def demo_enabled(): return get_setting('demo_enabled','0') == '1'
    def demo_revision(): return get_setting('demo_revision','')
    def password_revision(): return hashlib.sha256(current_hash().encode()).hexdigest()
    demos = {}; lock = threading.RLock(); attempts = {}

    def csrf():
        if 'csrf' not in session: session['csrf'] = secrets.token_urlsafe(32)
        return session['csrf']

    @app.context_processor
    def context():
        pending = setup_pending()
        return {'csrf_token': csrf(), 'demo_mode': session.get('role')=='demo',
                'demo_enabled': demo_enabled(), 'setup_pending': pending,
                'setup_mode': pending and setup_local()}

    def valid_csrf():
        token = request.headers.get('X-CSRF-Token') or request.form.get('csrf_token','')
        return bool(session.get('csrf')) and isinstance(token,str) and secrets.compare_digest(session['csrf'].encode(), token.encode())

    def discard(key):
        item = demos.pop(key, None)
        if item and item[0] is not None: item[0].cleanup()

    def expire_demos():
        now=time.monotonic()
        for k,item in list(demos.items()):
            if now-item[2]>1800: discard(k)

    @app.route('/api/settings/system/demo', methods=['GET','PUT'])
    def demo_settings():
        with lock:
            expire_demos()
            if request.method=='PUT':
                body=request.get_json(silent=True)
                if not isinstance(body,dict) or set(body)!={'enabled'} or type(body['enabled']) is not bool:
                    return jsonify(error='Estado de demo inválido'),400
                if body['enabled'] != demo_enabled():
                    with closing(settings_db()) as conn, conn:
                        conn.executemany('INSERT OR REPLACE INTO user_settings VALUES (?,?)', [('demo_enabled','1' if body['enabled'] else '0'),('demo_revision',secrets.token_hex(16))])
                    for key in list(demos): discard(key)
            return jsonify(enabled=demo_enabled(),active=len(demos),limit=2,idle_minutes=30)

    @app.post('/setup')
    def initial_setup():
        if not setup_pending():
            return render_template('login.html',error='La configuración inicial ya está completada.',version=version),409
        if not setup_local():
            return render_template('login.html',error='La configuración inicial requiere acceso local.',version=version),403
        if not valid_csrf():
            return render_template('login.html',error='El formulario ha caducado. Recarga la página.',version=version),403
        password=request.form.get('password',''); repeat=request.form.get('repeat','')
        if not 8 <= len(password) <= 1024 or password != repeat:
            return render_template('login.html',error='La contraseña debe tener entre 8 y 1024 caracteres y coincidir con la repetición.',version=version),400
        with lock:
            # SQLite also serializes the one-time claim across processes.
            with closing(settings_db()) as conn, conn:
                conn.execute('BEGIN IMMEDIATE')
                pending=conn.execute("SELECT value FROM user_settings WHERE key='setup_pending'").fetchone()
                saved=conn.execute("SELECT value FROM user_settings WHERE key='password_hash'").fetchone()
                if pending != ('1',) or saved or password_hash:
                    return render_template('login.html',error='La configuración inicial ya está completada.',version=version),409
                conn.execute("INSERT INTO user_settings VALUES ('password_hash',?)", (generate_password_hash(password),))
                conn.execute("DELETE FROM user_settings WHERE key='setup_pending'")
            cleanup_bootstrap()
            discard(session.get('demo_id')); session.clear(); session.permanent=True; session['role']='admin'
            session['password_revision']=password_revision(); csrf()
        return redirect('/',303)

    @app.route('/login', methods=['GET','POST'])
    def login():
        error = ''
        if request.method=='POST':
            if not valid_csrf():
                # A repeated POST may arrive after the successful login rotated CSRF.
                # Never authenticate or change role using an invalid token.
                if session.get('role') in ('admin','demo'): return redirect('/',303)
                return render_template('login.html',error='El formulario ha caducado. Introduce de nuevo tus credenciales.',version=version),403
            user=request.form.get('username',''); password=request.form.get('password','')
            with lock:
                now=time.monotonic(); ip=(request.remote_addr or 'unknown', 'demo' if user=='demo' else 'admin')
                for key, value in list(attempts.items()):
                    if now-value[0]>300: attempts.pop(key,None)
                start,count=attempts.get(ip,(now,0))
                if count>=10: return render_template('login.html',error='Demasiados intentos. Prueba en cinco minutos.',version=version),429
                if len(attempts)>=2048 and ip not in attempts: return 'Demasiados intentos',429
                attempts[ip]=(start,count+1)
                role = 'demo' if demo_enabled() and user=='demo' and password=='demo' else ('admin' if user=='admin' and len(password)<=1024 and current_hash() and check_password_hash(current_hash(),password) else None)
                if role:
                    expire_demos()
                    if role=='demo' and len(demos)>=2 and session.get('demo_id') not in demos:
                        return render_template('login.html',error='Demostración ocupada. Inténtalo más tarde.',version=version),503
                    if role=='admin':
                        attempts.pop(ip,None)
                        # Promote legacy bootstrap credentials only after successful
                        # authentication; retain the exact password and remove plaintext.
                        if bootstrap.is_file() and not get_setting('password_hash') and not os.environ.get('CICLORUTAS_ADMIN_PASSWORD_HASH'):
                            with closing(settings_db()) as conn, conn:
                                conn.execute('BEGIN IMMEDIATE')
                                conn.execute("INSERT OR IGNORE INTO user_settings VALUES ('password_hash',?)", (current_hash(),))
                            cleanup_bootstrap()
                    discard(session.get('demo_id')); session.clear(); session.permanent=True; session['role']=role; csrf()
                    if role=='demo':
                        session['demo_id']=secrets.token_urlsafe(24); session['demo_revision']=demo_revision()
                        demos[session['demo_id']]=(None,None,now)
                    else: session['password_revision']=password_revision()
                    return redirect('/')
            error='Usuario o contraseña incorrectos'
        return render_template('login.html',error=error,version=version)

    @app.post('/logout')
    def logout():
        if not valid_csrf(): abort(403)
        with lock: discard(session.get('demo_id'))
        session.clear(); return redirect('/login')

    def demo_app(key):
        now=time.monotonic()
        expire_demos()
        if key not in demos: abort(401,'La sesión de demostración ha caducado')
        tmp, instance,_=demos[key]
        if instance is not None:
            demos[key]=(tmp,instance,now); return instance
        tmp=tempfile.TemporaryDirectory(prefix='ciclorutas-demo-'); root=Path(tmp.name)
        for name in ('data','fits','history'): (root/name).mkdir()
        try:
            spec=importlib.util.spec_from_file_location('app_demo',Path(__file__).with_name('app.py'))
            module=importlib.util.module_from_spec(spec); module.DEMO_ROOT=root
            spec.loader.exec_module(module)
            instance=module.app; instance.secret_key=app.secret_key
            instance.config.update(SESSION_COOKIE_NAME=app.config['SESSION_COOKIE_NAME'], SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_SECURE=app.config['SESSION_COOKIE_SECURE'])
            instance.context_processor(context)
            seed(module,root)
            demos[key]=(tmp,instance,now); return instance
        except Exception:
            tmp.cleanup(); discard(key); raise

    @app.before_request
    def guard():
        if request.endpoint in ('static','health','login','logout','initial_setup','pwa_manifest','pwa_worker'): return
        if app.testing and app.config.get('TEST_AUTH_BYPASS'): return
        if session.get('role') not in ('admin','demo'):
            if request.path.startswith(('/api/','/photos/')): return jsonify(error='Inicia sesión'),401
            return redirect('/login')
        if session.get('role')=='admin' and (not current_hash() or (get_setting('password_hash') and session.get('password_revision')!=password_revision())):
            session.clear()
            if request.path.startswith('/api/'): return jsonify(error='Inicia sesión de nuevo'),401
            return redirect('/login')
        if request.method not in ('GET','HEAD','OPTIONS') and not valid_csrf(): return jsonify(error='Token CSRF inválido'),403
        if session['role']=='demo':
            with lock:
                expire_demos()
                key=session.get('demo_id')
                if not demo_enabled() or session.get('demo_revision')!=demo_revision() or key not in demos:
                    session.clear()
                    if request.path.startswith('/api/'): return jsonify(error='La demostración está desactivada o ha caducado'),401
                    return redirect('/login')
                tmp,instance,_=demos[key]; demos[key]=(tmp,instance,time.monotonic())
                if request.path == '/api/settings/goals': return None
                if request.path.startswith('/api/settings'):
                    if request.method not in ('GET','HEAD','OPTIONS') or request.path!='/api/settings': return jsonify(error='No disponible en la cuenta de demostración'),403
                    return jsonify(profile={'name':'Demo'},appearance={},avatar=False,demo=True)
                # Fully consume the response before releasing the temporary workspace lock.
                response=Response.from_app(demo_app(session['demo_id']),request.environ,buffered=True)
                response.headers.pop('Set-Cookie',None)
                return response

    @app.route('/api/settings/goals', methods=['GET', 'PUT'])
    def personal_goals():
        demo = session.get('role') == 'demo'
        if request.method == 'GET':
            return jsonify(session.get('goals', {}) if demo else json.loads(get_setting('goals', '{}')))
        body = request.get_json(silent=True)
        limits = {'distance': 1000000, 'time': 100000, 'count': 100000, 'ascent': 10000000}
        try:
            if not isinstance(body, dict) or set(body) - {'week', 'month', 'year'}: raise ValueError()
            clean = {}
            for period, metrics in body.items():
                if not isinstance(metrics, dict) or set(metrics) - limits.keys(): raise ValueError()
                values = {}
                for key, value in metrics.items():
                    if value is None: continue
                    if type(value) not in (int, float) or not 0 < value <= limits[key]: raise ValueError()
                    if key in ('count', 'ascent') and int(value) != value: raise ValueError()
                    if round(value, 2) != value: raise ValueError()
                    values[key] = value
                if values: clean[period] = values
        except (ValueError, OverflowError):
            return jsonify(error='Objetivos inválidos: introduce cantidades positivas dentro de los límites.'), 400
        if demo: session['goals'] = clean
        else: put_setting('goals', json.dumps(clean))
        return jsonify(clean)

    map_names={'OpenStreetMap','IGN Callejero gris','CARTO Voyager','CARTO Positron','CARTO Dark Matter','Immich Light','Immich Dark','CyclOSM','Topográfico','IGN Topográfico','Satélite','PNOA España','IGN Híbrido'}
    @app.route('/api/settings',methods=['GET','PUT'])
    def user_settings():
        if request.method=='GET':
            return jsonify(profile=json.loads(get_setting('profile','{}')),appearance=json.loads(get_setting('appearance','{}')),avatar=bool(get_setting('avatar')),demo=False)
        body=request.get_json(silent=True)
        try:
            if not isinstance(body,dict) or set(body)-{'profile','appearance'}: raise ValueError()
            changes={}
            if 'profile' in body:
                src=body['profile']; profile={}
                if not isinstance(src,dict) or set(src)-{'name','birth','height','weight','rest_hr','max_hr','ftp','hr_method'}: raise ValueError()
                for key,val in src.items():
                    if key=='name':
                        if not isinstance(val,str) or len(val)>100: raise ValueError()
                        profile[key]=val.strip()
                    elif key=='hr_method':
                        if val not in ('auto','max','reserve'): raise ValueError()
                        profile[key]=val
                    elif key=='birth':
                        if val and (not isinstance(val,str) or not datetime.date(1900,1,1)<=datetime.date.fromisoformat(val)<=datetime.date.today()): raise ValueError()
                        profile[key]=val or ''
                    else:
                        if val in ('',None): profile[key]=None; continue
                        low,high={'height':(50,250),'weight':(20,350),'rest_hr':(20,200),'max_hr':(40,250),'ftp':(10,2000)}[key]
                        if isinstance(val,bool) or not isinstance(val,(int,float)) or not math.isfinite(val) or not low<=val<=high: raise ValueError()
                        profile[key]=val
                if profile.get('rest_hr') and profile.get('max_hr') and profile['rest_hr']>=profile['max_hr']: raise ValueError()
                changes['profile']=json.dumps(profile)
            if 'appearance' in body:
                src=body['appearance']
                if not isinstance(src,dict) or set(src)-{'theme','map_light','map_dark','arrows','compass','telemetry','trophies'}: raise ValueError()
                for key,val in src.items():
                    if key=='theme': ok=val in ('auto','light','dark')
                    elif key.startswith('map_'): ok=isinstance(val,str) and val in map_names
                    else: ok=isinstance(val,bool)
                    if not ok: raise ValueError()
                changes['appearance']=json.dumps(src)
            with lock, closing(settings_db()) as conn, conn:
                for key,val in changes.items():
                    if key=='appearance':
                        old=json.loads(get_setting('appearance','{}'));old.update(json.loads(val));val=json.dumps(old)
                    conn.execute('INSERT OR REPLACE INTO user_settings VALUES (?,?)',(key,val))
            return jsonify(ok=True)
        except (ValueError,TypeError,OverflowError): return jsonify(error='Comprueba los datos introducidos'),400

    @app.route('/api/settings/avatar',methods=['GET','POST','DELETE'])
    def user_avatar():
        if request.method=='GET':
            value=get_setting('avatar')
            return Response(value,mimetype='image/jpeg') if value else ('',404)
        if request.method=='DELETE':
            with closing(settings_db()) as conn, conn: conn.execute("DELETE FROM user_settings WHERE key='avatar'")
            return jsonify(ok=True)
        from photo_service import jpeg
        try: value=jpeg(request.files['photo'].stream,(512,512),85)
        except (ValueError,OSError,KeyError): return jsonify(error='Imagen inválida o demasiado grande'),400
        put_setting('avatar',value);return jsonify(ok=True)

    @app.post('/api/settings/password')
    def change_password():
        body=request.get_json(silent=True)
        if not isinstance(body,dict): return jsonify(error='Datos inválidos'),400
        old,new,repeat=(body.get(k) for k in ('current','new','repeat'))
        if not all(isinstance(v,str) and len(v)<=1024 for v in (old,new,repeat)) or len(new)<8 or new!=repeat: return jsonify(error='La nueva contraseña debe tener al menos 8 caracteres y coincidir con la repetición'),400
        with lock:
            if not check_password_hash(current_hash(),old): return jsonify(error='Contraseña actual incorrecta'),403
            put_setting('password_hash',generate_password_hash(new));session['password_revision']=password_revision();cleanup_bootstrap()
        return jsonify(ok=True)

    @app.after_request
    def headers(response):
        response.headers['Content-Security-Policy-Report-Only']="default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' https: data: blob:; connect-src 'self' https:; font-src 'self' https: data:; worker-src 'self' blob:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['X-Frame-Options']='DENY'
        response.headers['Referrer-Policy']='strict-origin-when-cross-origin' if request.endpoint=='index' else 'no-referrer'
        response.headers['Permissions-Policy']='camera=(), microphone=(), geolocation=(self)'
        if request.endpoint!='static': response.headers['Cache-Control']='no-store, private'
        return response


def seed(module, root):
    import hashlib, shutil
    assets=Path(__file__).with_name('demo_assets')
    # Decode once before opening the seed transaction. Cache the full route and
    # compact summary for the first listing and selected activity.
    prepared={}
    for filename in ('gravel-espana.fit','carretera-usa.fit','garmin-edge1050.fit'):
        path=root/'fits'/filename
        shutil.copyfile(assets/filename,path)
        rid=hashlib.sha256(filename.encode()).hexdigest()[:24]
        prepared[filename]=module.parse_fit(rid,path)
        with module.db() as conn:
            summary={k:v for k,v in prepared[filename].items() if k!='points'}
            conn.execute('INSERT OR REPLACE INTO route_summary VALUES (?,?,?)',(rid,module.activity_stamp(rid,path),json.dumps(summary)))
    with module.db() as conn:
        bid=module.bikes.save(conn,{'name':'Trek Checkpoint ALR 5 · demo','kind':'Gravel','color':'#32846b','is_default':True,'acquired':'2024-05-10','price':1899,'seller':'Tienda demo','serial':'DEMO-GRAVEL-001','initial_date':'2024-05-10','initial_km':0,'front_circumference':2205,'rear_circumference':2205,'weight':9.75,'chainrings':'46/30','cassette':'11-13-15-17-19-21-23-25-27-30-34','front_brand':'Bontrager','rear_brand':'Bontrager','front_model':'GR1 Team Issue','rear_model':'GR1 Team Issue','front_etrto':'40-622','rear_etrto':'40-622','front_mount':'Tubeless','rear_mount':'Tubeless','pressure_front':2.5,'pressure_rear':2.8})
        road=module.bikes.save(conn,{'name':'Specialized Allez · demo','kind':'Carretera','color':'#bf4141','acquired':'2023-04-15','price':1299,'seller':'Tienda demo','serial':'DEMO-ROAD-002','initial_date':'2023-04-15','initial_km':0,'weight':9.2,'front_brand':'Specialized','rear_brand':'Specialized','front_model':'RoadSport','rear_model':'RoadSport','front_mount':'Cámara','rear_mount':'Cámara','pressure_front':5.0,'pressure_rear':5.5,'front_circumference':2130,'rear_circumference':2130,'chainrings':'50/34','cassette':'11-13-15-17-19-21-24-28-32','front_etrto':'28-622','rear_etrto':'28-622'})
        for filename,name,bike_id,photo in (
            ('gravel-espana.fit','Gravel en España · demo',bid,'trek.jpg'),
            ('carretera-usa.fit','Ciclismo en Estados Unidos · demo',road,'allez.jpg'),
            ('garmin-edge1050.fit','Salida Garmin Edge 1050 · demo',road,'allez.jpg'),
        ):
            rid=hashlib.sha256(filename.encode()).hexdigest()[:24]
            conn.execute('INSERT INTO route_names VALUES (?,?)',(rid,name))
            module.bikes.assign(conn,rid,bike_id)
            # Demo-only, fictitious points placed on the existing demo tracks.
            points=prepared[filename]['points']
            examples=[(.22,'Fuente de agua (demo)','Ejemplo ficticio de punto de abastecimiento.','water'),(.58,'Mirador (demo)','Parada para disfrutar del paisaje. Punto ficticio.','viewpoint'),(.82,'Cruce con precaución (demo)','Ejemplo ficticio de anotación sobre el recorrido.','danger')] if bike_id==bid else [(.35,'Descanso (demo)','Lugar de descanso ficticio.','interest'),(.72,'Avituallamiento (demo)','Ejemplo ficticio de parada para comer.','food')]
            for i,(fraction,title,note,category) in enumerate(examples):
                if points:
                    lat,lon=points[round((len(points)-1)*fraction)]
                    conn.execute('INSERT INTO poi(id,route,lat,lon,name,note,category) VALUES (?,?,?,?,?,?,?)',(f'demo-poi-{rid}-{i}',rid,lat,lon,title,note,category))
            if (assets/photo).is_file():
                conn.execute('UPDATE bikes SET photo=? WHERE id=?',((assets/photo).read_bytes(),bike_id))
        conn.execute('INSERT INTO bike_history(id,bike_id,date,item,price,type) VALUES (?,?,?,?,?,?)',('demo-history',bid,'2025-06-01','Sellante tubeless (demo)',12.5,'Consumibles'))

        for i,(bike,day,item,price,kind) in enumerate([(bid,'2025-07-01','Pastillas de freno',24,'Consumibles'),(bid,'2025-08-01','Ajuste de cambio',20,'Reparación'),(road,'2025-05-01','Cámaras de repuesto',12,'Consumibles'),(road,'2025-07-01','Portabidón',16,'Accesorios'),(road,'2025-08-01','Revisión general',45,'Reparación')]):
            conn.execute('INSERT INTO bike_history(id,bike_id,date,item,price,type) VALUES (?,?,?,?,?,?)',(f'demo-extra-{i}',bike,day,item,price,kind))
