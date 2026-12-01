"""Authentication and isolated, disposable demo instances."""
import os, secrets, time, threading, tempfile, importlib.util, sys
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


def install(app, data, version):
    app.secret_key = private_file(data / '.session-key', lambda: secrets.token_hex(32))
    password_hash = os.environ.get('CICLORUTAS_ADMIN_PASSWORD_HASH') or generate_password_hash(private_file(data / '.admin-password', lambda: secrets.token_urlsafe(24)))
    app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_SECURE=os.environ.get('CICLORUTAS_SECURE_COOKIE','0')=='1', PERMANENT_SESSION_LIFETIME=3600*12)
    demos = {}; lock = threading.RLock(); attempts = {}

    def csrf():
        if 'csrf' not in session: session['csrf'] = secrets.token_urlsafe(32)
        return session['csrf']

    @app.context_processor
    def context(): return {'csrf_token': csrf(), 'demo_mode': session.get('role')=='demo'}

    def valid_csrf():
        token = request.headers.get('X-CSRF-Token') or request.form.get('csrf_token','')
        return bool(session.get('csrf')) and secrets.compare_digest(session['csrf'], token)

    def discard(key):
        item = demos.pop(key, None)
        if item: item[0].cleanup()

    @app.route('/login', methods=['GET','POST'])
    def login():
        error = ''
        if request.method=='POST':
            if not valid_csrf(): abort(403)
            user=request.form.get('username',''); password=request.form.get('password','')
            with lock:
                now=time.monotonic(); ip=request.remote_addr or 'unknown'
                for key, value in list(attempts.items()):
                    if now-value[0]>300: attempts.pop(key,None)
                start,count=attempts.get(ip,(now,0))
                if count>=10: return render_template('login.html',error='Demasiados intentos. Prueba en cinco minutos.',version=version),429
                if len(attempts)>=2048 and ip not in attempts: return 'Demasiados intentos',429
                attempts[ip]=(start,count+1)
                role = 'demo' if user=='demo' and password=='demo' else ('admin' if user=='admin' and len(password)<=1024 and check_password_hash(password_hash,password) else None)
                if role:
                    attempts.pop(ip,None); discard(session.get('demo_id')); session.clear(); session.permanent=True; session['role']=role; csrf()
                    if role=='demo': session['demo_id']=secrets.token_urlsafe(24)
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
        for k,item in list(demos.items()):
            if now-item[2]>3600: discard(k)
        if key in demos:
            tmp, instance,_=demos[key]; demos[key]=(tmp,instance,now); return instance
        if len(demos)>=8: abort(503,'Demasiadas sesiones de demostración')
        tmp=tempfile.TemporaryDirectory(prefix='ciclorutas-demo-'); root=Path(tmp.name)
        for name in ('data','fits','history'): (root/name).mkdir()
        try:
            spec=importlib.util.spec_from_file_location('app_demo',Path(__file__).with_name('app.py'))
            module=importlib.util.module_from_spec(spec); module.DEMO_ROOT=root
            spec.loader.exec_module(module)
            instance=module.app; instance.secret_key=app.secret_key
            instance.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_SECURE=app.config['SESSION_COOKIE_SECURE'])
            instance.context_processor(context)
            seed(module,root)
            demos[key]=(tmp,instance,now); return instance
        except Exception:
            tmp.cleanup(); raise

    @app.before_request
    def guard():
        if request.endpoint in ('static','health','login','logout'): return
        if app.testing and app.config.get('TEST_AUTH_BYPASS'): return
        if session.get('role') not in ('admin','demo'):
            if request.path.startswith(('/api/','/photos/')): return jsonify(error='Inicia sesión'),401
            return redirect('/login')
        if request.method not in ('GET','HEAD','OPTIONS') and not valid_csrf(): return jsonify(error='Token CSRF inválido'),403
        if session['role']=='demo':
            with lock:
                # Fully consume the response before releasing the temporary workspace lock.
                response=Response.from_app(demo_app(session['demo_id']),request.environ,buffered=True)
                response.headers.pop('Set-Cookie',None)
                return response

    @app.after_request
    def headers(response):
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['X-Frame-Options']='DENY'
        response.headers['Referrer-Policy']='strict-origin-when-cross-origin' if request.endpoint=='index' else 'no-referrer'
        response.headers['Permissions-Policy']='camera=(), microphone=(), geolocation=(self)'
        if request.endpoint!='static': response.headers['Cache-Control']='no-store, private'
        return response


def seed(module, root):
    import hashlib, shutil
    assets=Path(__file__).with_name('demo_assets')
    with module.db() as conn:
        bid=module.bikes.save(conn,{'name':'Trek Checkpoint ALR 5 · demo','kind':'Gravel','color':'#32846b','is_default':True,'acquired':'2024-05-10','price':1899,'seller':'Tienda demo','serial':'DEMO-GRAVEL-001','initial_date':'2024-05-10','initial_km':0,'front_circumference':2205,'rear_circumference':2205,'weight':9.75,'chainrings':'46/30','cassette':'11-13-15-17-19-21-23-25-27-30-34','front_brand':'Bontrager','rear_brand':'Bontrager','front_model':'GR1 Team Issue','rear_model':'GR1 Team Issue','front_etrto':'40-622','rear_etrto':'40-622','front_mount':'Tubeless','rear_mount':'Tubeless','pressure_front':2.5,'pressure_rear':2.8})
        road=module.bikes.save(conn,{'name':'Specialized Allez · demo','kind':'Carretera','color':'#bf4141','acquired':'2023-04-15','price':1299,'seller':'Tienda demo','serial':'DEMO-ROAD-002','initial_date':'2023-04-15','initial_km':0,'weight':9.2,'front_brand':'Specialized','rear_brand':'Specialized','front_model':'RoadSport','rear_model':'RoadSport','front_mount':'Cámara','rear_mount':'Cámara','pressure_front':5.0,'pressure_rear':5.5,'front_circumference':2130,'rear_circumference':2130,'chainrings':'50/34','cassette':'11-13-15-17-19-21-24-28-32','front_etrto':'28-622','rear_etrto':'28-622'})
        for filename,name,bike_id,photo in (
            ('gravel-espana.fit','Gravel en España · demo',bid,'trek.jpg'),
            ('carretera-usa.fit','Ciclismo en Estados Unidos · demo',road,'allez.jpg'),
            ('garmin-edge1050.fit','Salida Garmin Edge 1050 · demo',road,'allez.jpg'),
        ):
            shutil.copyfile(assets/filename,root/'fits'/filename)
            rid=hashlib.sha256(filename.encode()).hexdigest()[:24]
            conn.execute('INSERT INTO route_names VALUES (?,?)',(rid,name))
            module.bikes.assign(conn,rid,bike_id)
            # Demo-only, fictitious points placed on the existing demo tracks.
            from fit_data import read_fit_messages
            points=[(v['position_lat']*180/2**31,v['position_long']*180/2**31) for k,v in read_fit_messages(root/'fits'/filename) if k=='record' and v.get('position_lat') is not None and v.get('position_long') is not None and abs(v['position_lat'])<=2**30 and abs(v['position_long'])<=2**31]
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
