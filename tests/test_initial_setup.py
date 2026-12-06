"""One-time local administrator setup and upgrade compatibility."""
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from flask import Flask
from werkzeug.security import generate_password_hash, check_password_hash
import security


class InitialSetupTests(unittest.TestCase):
    base = 'http://localhost:8097'

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)

    def app(self, fresh=True, bind='127.0.0.1', secure='0', password_hash=''):
        app = Flask(__name__, template_folder=str(Path(security.__file__).parent/'templates'))
        app.testing = True
        app.add_url_rule('/', 'index', lambda: 'ok')
        with patch.dict(os.environ, {'CICLORUTAS_BIND': bind,
                'CICLORUTAS_SECURE_COOKIE': secure,
                'CICLORUTAS_ADMIN_PASSWORD_HASH': password_hash}):
            security.install(app, self.data, 'test', fresh=fresh)
        return app

    def settings(self):
        with sqlite3.connect(self.data/'map.sqlite') as conn:
            return dict(conn.execute('SELECT key,value FROM user_settings'))

    def token(self, client):
        client.get('/login', base_url=self.base)
        with client.session_transaction() as session:
            return session['csrf']

    def post(self, client, token, password='abcd1234', repeat='abcd1234', **kwargs):
        kwargs.setdefault('base_url', self.base)
        return client.post('/setup', data={'password':password,'repeat':repeat,
            'csrf_token':token}, **kwargs)

    def test_setup_one_time_and_persistence(self):
        app = self.app()
        c, other = app.test_client(), app.test_client()
        self.assertIn(b'action="/setup"', c.get('/login', base_url=self.base).data)
        self.assertEqual(self.settings()['demo_enabled'], '1')
        self.assertFalse((self.data/'.admin-password').exists())
        token, other_token = self.token(c), self.token(other)
        self.assertEqual(self.post(c, 'bad').status_code, 403)
        self.assertEqual(self.post(c, token, '1234567', '1234567').status_code, 400)
        self.assertEqual(self.post(c, token, repeat='different').status_code, 400)
        self.assertEqual(self.post(c, token).status_code, 303)
        self.assertEqual(c.get('/', base_url=self.base).status_code, 200)
        self.assertEqual(self.post(other, other_token).status_code, 409)
        settings = self.settings()
        self.assertNotIn('setup_pending', settings)
        self.assertTrue(check_password_hash(settings['password_hash'], 'abcd1234'))
        self.assertNotEqual(settings['password_hash'], 'abcd1234')
        self.assertFalse((self.data/'.admin-password').exists())
        self.assertNotIn(b'action="/setup"', c.get('/login', base_url=self.base).data)
        restarted = self.app(fresh=False).test_client()
        self.assertEqual(restarted.post('/login', base_url=self.base, data={
            'username':'admin','password':'abcd1234','csrf_token':self.token(restarted)
        }).status_code, 302)

    def test_pending_restart_and_remote_rejection(self):
        self.app()
        c = self.app(fresh=False).test_client()
        token = self.token(c)
        self.assertEqual(self.post(c, token, environ_overrides={'REMOTE_ADDR':'192.0.2.20'}).status_code,403)
        self.assertEqual(self.post(c, token, headers={'X-Forwarded-For':'127.0.0.1'}).status_code,403)
        self.assertEqual(self.post(c, token, headers={'Forwarded':'for=127.0.0.1'}).status_code,403)
        self.assertEqual(self.post(c, token, headers={'Origin':'https://external.example'}).status_code,403)
        self.assertEqual(self.post(c, token, base_url='http://external.example:8097').status_code,403)
        self.assertNotIn('password_hash', self.settings())
        self.assertEqual(self.post(c, token).status_code,303)

    def test_new_demo_login(self):
        c = self.app().test_client()
        self.assertIn(b'demo / demo', c.get('/login', base_url=self.base).data)
        token = self.token(c)
        self.assertEqual(c.post('/login',base_url=self.base,data={
            'username':'demo','password':'demo','csrf_token':token}).status_code,302)
        self.assertEqual(c.get('/api/settings',base_url=self.base).get_json()['demo'], True)
        self.assertNotIn('password_hash', self.settings())

    def test_upgrade_preserves_credentials_and_demo(self):
        h = generate_password_hash('existing-secret')
        with sqlite3.connect(self.data/'map.sqlite') as conn:
            conn.execute('CREATE TABLE user_settings (key TEXT PRIMARY KEY, value BLOB NOT NULL)')
            conn.executemany('INSERT INTO user_settings VALUES (?,?)',
                             [('password_hash',h),('demo_enabled','0')])
        c = self.app(fresh=False).test_client()
        page=c.get('/login',base_url=self.base).data
        self.assertNotIn(b'action="/setup"',page)
        self.assertNotIn(b'demo / demo',page)
        self.assertEqual(self.post(c,self.token(c)).status_code,409)
        self.assertEqual(self.settings()['password_hash'],h)
        self.assertEqual(c.post('/login',base_url=self.base,data={
            'username':'admin','password':'existing-secret','csrf_token':self.token(c)}).status_code,302)
        self.assertEqual(self.settings()['demo_enabled'],'0')

    def test_new_nonlocal_waits_for_local_setup(self):
        c = self.app(bind='0.0.0.0').test_client()
        self.assertFalse((self.data/'.admin-password').exists())
        self.assertNotIn(b'action="/setup"', c.get('/login', base_url=self.base).data)
        self.assertEqual(self.post(c,self.token(c)).status_code,403)
        c=self.app(fresh=False).test_client()
        self.assertEqual(self.post(c,self.token(c)).status_code,303)

    def test_existing_bootstrap_login_migrates_without_changing_password(self):
        path=self.data/'.admin-password'
        path.write_text('existing-secret')
        c=self.app(fresh=False, bind='0.0.0.0').test_client()
        page=c.get('/login',base_url=self.base).data
        self.assertNotIn(b'.admin-password',page)
        self.assertNotIn(b'action="/setup"',page)
        self.assertEqual(self.post(c,self.token(c)).status_code,409)
        self.assertEqual(c.post('/login',base_url=self.base,data={
            'username':'admin','password':'existing-secret','csrf_token':self.token(c)}).status_code,302)
        self.assertFalse(path.exists())
        self.assertTrue(check_password_hash(self.settings()['password_hash'],'existing-secret'))
        self.assertEqual(c.post('/logout',base_url=self.base,data={'csrf_token':self.token(c)}).status_code,302)
        page=c.get('/login',base_url=self.base).data
        self.assertNotIn(b'.admin-password',page)
        self.assertNotIn(b'action="/setup"',page)
        c=self.app(fresh=False).test_client()
        self.assertEqual(c.post('/login',base_url=self.base,data={
            'username':'admin','password':'existing-secret','csrf_token':self.token(c)}).status_code,302)

    def test_explicit_environment_hash_takes_precedence(self):
        h=generate_password_hash('configured-password')
        c=self.app(password_hash=h).test_client()
        self.assertFalse((self.data/'.admin-password').exists())
        self.assertEqual(self.post(c,self.token(c)).status_code,409)
        self.assertEqual(c.post('/login',base_url=self.base,data={
            'username':'admin','password':'configured-password','csrf_token':self.token(c)}).status_code,302)
