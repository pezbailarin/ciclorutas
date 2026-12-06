"""Configuration/auth regressions; run with Flask inside test.sh."""
import io, os, tempfile, unittest, sqlite3
from pathlib import Path
from unittest.mock import patch
from flask import Flask, render_template
from werkzeug.security import generate_password_hash, check_password_hash
from PIL import Image
from security import install

class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.data=Path(self.tmp.name)
        self.app=Flask(__name__,template_folder=str(Path(__file__).resolve().parent.parent/'templates'))
        # In Docker tests are mounted at /tests and templates live in /app.
        self.app.template_folder=str(Path(__import__('security').__file__).parent/'templates')
        self.app.testing=True
        self.app.add_url_rule('/', 'index',lambda:'ok')
        with patch.dict(os.environ,{'CICLORUTAS_ADMIN_PASSWORD_HASH':generate_password_hash('initial-password')}): install(self.app,self.data,'test',fresh=False)
        self.c=self.app.test_client()
    def token(self,c=None):
        with (c or self.c).session_transaction() as s:return s['csrf']
    def login(self,user,password,c=None):
        c=c or self.c;c.get('/login');t=self.token(c)
        return c.post('/login',data={'username':user,'password':password,'csrf_token':t})
    def headers(self):return {'X-CSRF-Token':self.token()}
    def enable_demo(self):
        admin=self.app.test_client();self.login('admin','initial-password',admin)
        self.assertEqual(admin.put('/api/settings/system/demo',json={'enabled':True},headers={'X-CSRF-Token':self.token(admin)}).status_code,200)
    def test_secure_cookie_has_distinct_name(self):
        self.app.config['SESSION_COOKIE_SECURE']=True
        response=self.app.test_client().get('/login',base_url='https://node.example.ts.net:10000')
        cookies=response.headers.getlist('Set-Cookie')
        self.assertTrue(any(c.startswith('ciclorutas_session=') and all(f in c for f in ('Secure','HttpOnly','SameSite=Lax')) for c in cookies))

    def test_demo_disabled_and_revoked(self):
        self.assertNotEqual(self.login('demo','demo').status_code,302)
        self.enable_demo();self.assertEqual(self.login('demo','demo').status_code,302)
        admin=self.app.test_client();self.login('admin','initial-password',admin)
        self.assertEqual(admin.put('/api/settings/system/demo',json={'enabled':False},headers={'X-CSRF-Token':self.token(admin)}).status_code,200)
        self.assertEqual(self.c.get('/api/settings').status_code,401)
    def test_forwarded_headers_do_not_bypass_limit(self):
        self.c.get('/login')
        for i in range(11):
            r=self.c.post('/login',data={'username':'admin','password':'wrong','csrf_token':self.token()},headers={'X-Forwarded-For':f'192.0.2.{i+1}'})
        self.assertEqual(r.status_code,429)
    def test_demo_limit(self):
        self.enable_demo()
        self.assertEqual(self.login('demo','demo').status_code,302)
        self.assertEqual(self.login('demo','demo',self.app.test_client()).status_code,302)
        self.assertEqual(self.login('demo','demo',self.app.test_client()).status_code,503)
    def test_repeated_demo_login_and_protected_settings(self):
        self.enable_demo()
        with sqlite3.connect(self.data/'map.sqlite') as conn:
            before=conn.execute('SELECT key, value FROM user_settings ORDER BY key').fetchall()
        self.assertIn(('demo_enabled','1'),before)
        self.c.get('/login');old=self.token()
        form={'username':'demo','password':'demo','csrf_token':old}
        self.assertEqual(self.c.post('/login',data=form).status_code,302)
        self.assertEqual(self.c.post('/login',data=form).status_code,303)
        self.assertEqual(self.c.get('/api/settings').get_json()['demo'],True)
        for path,method in [('', 'PUT'),('/password','POST'),('/avatar','POST'),('/avatar','DELETE'),('/immich','PUT'),('/immich/test','POST')]:
            self.assertEqual(self.c.open('/api/settings'+path,method=method,json={},headers=self.headers()).status_code,403)
        self.assertEqual(self.c.get('/api/settings/avatar').status_code,403)
        self.assertEqual(self.c.get('/api/settings/immich').status_code,403)
        with sqlite3.connect(self.data/'map.sqlite') as conn:
            self.assertEqual(conn.execute('SELECT key, value FROM user_settings ORDER BY key').fetchall(),before)
    def test_stale_anonymous_form_does_not_authenticate(self):
        self.c.get('/login');r=self.c.post('/login',data={'username':'demo','password':'demo','csrf_token':'bad'})
        self.assertEqual(r.status_code,403);self.assertIn('caducado',r.get_data(as_text=True));self.assertEqual(self.c.get('/api/settings').status_code,401)
    def test_profile_avatar_appearance(self):
        self.assertEqual(self.login('admin','initial-password').status_code,302)
        self.assertEqual(self.c.put('/api/settings',json={'profile':{'name':'Test'}}).status_code,403)
        self.assertEqual(self.c.put('/api/settings',json={'profile':{'name':'Test','birth':'1980-01-01','height':174,'weight':78,'rest_hr':60,'max_hr':180},'appearance':{'theme':'dark','arrows':False}},headers=self.headers()).status_code,200)
        self.assertEqual(self.c.put('/api/settings',json={'appearance':{'theme':'auto'}},headers=self.headers()).status_code,200)
        self.assertEqual(self.c.put('/api/settings',json={'profile':{'weight':-1}},headers=self.headers()).status_code,400)
        data=self.c.get('/api/settings').get_json();self.assertEqual(data['profile']['weight'],78);self.assertEqual(data['appearance'],{'theme':'auto','arrows':False})
        img=io.BytesIO();Image.new('RGB',(16,16)).save(img,'PNG');img.seek(0)
        self.assertEqual(self.c.post('/api/settings/avatar',data={'photo':(img,'a.png')},headers=self.headers()).status_code,200)
        self.assertEqual(self.c.get('/api/settings/avatar').mimetype,'image/jpeg')
        self.assertEqual(self.c.delete('/api/settings/avatar',headers=self.headers()).status_code,200)
        self.assertEqual(self.c.get('/api/settings/avatar').status_code,404)
    def test_sport_profile(self):
        self.login('admin','initial-password')
        for method in ('auto','max','reserve'):
            self.assertEqual(self.c.put('/api/settings',json={'profile':{'hr_method':method,'ftp':200,'max_hr':180,'rest_hr':60}},headers=self.headers()).status_code,200)
            self.assertEqual(self.c.get('/api/settings').get_json()['profile']['hr_method'],method)
        for profile in ({'hr_method':'invalid'},{'ftp':-1},{'ftp':True}):
            self.assertEqual(self.c.put('/api/settings',json={'profile':profile},headers=self.headers()).status_code,400)
        self.assertEqual(self.c.get('/api/settings').get_json()['profile']['ftp'],200)
    def test_personal_goals(self):
        path='/api/settings/goals'
        self.assertEqual(self.c.get(path).status_code,401)
        self.login('admin','initial-password')
        self.assertEqual(self.c.get(path).get_json(),{})
        goals={'week':{'distance':100.5,'count':3},'month':{'time':12.5},'year':{'ascent':20000}}
        self.assertEqual(self.c.put(path,json=goals).status_code,403)
        self.assertEqual(self.c.put(path,json=goals,headers=self.headers()).get_json(),goals)
        for bad in ({'day':{}},{'week':{'count':1.5}},{'month':{'distance':True}},{'year':{'time':-1}},{'year':{'distance':0}},{'week':{'time':1.123}}):
            self.assertEqual(self.c.put(path,json=bad,headers=self.headers()).status_code,400)
        self.assertEqual(self.c.get(path).get_json(),goals)
        self.enable_demo();demo=self.app.test_client();self.login('demo','demo',demo)
        self.assertEqual(demo.get(path).get_json(),{})
        self.assertEqual(demo.put(path,json={'week':{'count':1}},headers={'X-CSRF-Token':self.token(demo)}).status_code,200)
        self.assertEqual(demo.get(path).get_json(),{'week':{'count':1}})
        self.assertEqual(self.c.get(path).get_json(),goals)
        self.assertEqual(self.c.put(path,json={},headers=self.headers()).get_json(),{})

    def test_password_change_invalidates_other_sessions(self):
        (self.data/'.admin-password').write_text('obsolete')
        other=self.app.test_client();self.login('admin','initial-password',other);self.login('admin','initial-password')
        self.assertEqual(self.c.post('/api/settings/password',json={'current':'wrong','new':'new-password-123','repeat':'new-password-123'},headers=self.headers()).status_code,403)
        self.assertEqual(self.c.post('/api/settings/password',json={'current':'initial-password','new':'new-password-123','repeat':'new-password-123'},headers=self.headers()).status_code,200)
        self.assertFalse((self.data/'.admin-password').exists())
        self.assertEqual(other.get('/api/settings').status_code,401)
        self.assertEqual(self.c.get('/api/settings').status_code,200)
        with sqlite3.connect(self.data/'map.sqlite') as conn:h=conn.execute("SELECT value FROM user_settings WHERE key='password_hash'").fetchone()[0]
        self.assertTrue(check_password_hash(h,'new-password-123'));self.assertNotIn('new-password-123',h)
        fresh=self.app.test_client();self.assertNotEqual(self.login('admin','initial-password',fresh).status_code,302);self.assertEqual(self.login('admin','new-password-123',fresh).status_code,302)
