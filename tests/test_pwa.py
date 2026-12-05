"""PWA public routes and session/cache protection in the real Flask app."""
import importlib
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image


class PwaTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        for name in ('data', 'fits', 'history'):
            (root / name).mkdir()
        env = patch.dict(os.environ, {'CICLORUTAS_DATA_DIR': str(root/'data'),
            'CICLORUTAS_FIT_DIR': str(root/'fits'), 'CICLORUTAS_HISTORY_DIR': str(root/'history'),
            'CICLORUTAS_BACKGROUND': '0', 'CICLORUTAS_WEATHER': '0'})
        env.start(); self.addCleanup(env.stop)
        sys.modules.pop('app', None); self.addCleanup(sys.modules.pop, 'app', None)
        self.module = importlib.import_module('app')
        self.client = self.module.app.test_client()

    def test_manifest_and_icons_public(self):
        r = self.client.get('/manifest.webmanifest')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.mimetype, 'application/manifest+json')
        self.assertNotIn('Set-Cookie', r.headers)
        m = r.get_json(force=True)
        self.assertEqual((m['start_url'], m['scope'], m['display']), ('/', '/', 'standalone'))
        for icon in m['icons']:
            response = self.client.get(icon['src'])
            self.assertEqual(response.status_code, 200)
            with Image.open(Path(self.module.app.static_folder)/icon['src'].removeprefix('/static/')) as img:
                self.assertEqual(img.size, tuple(map(int, icon['sizes'].split('x'))))

    def test_worker_public_without_session_and_no_private_caching(self):
        r = self.client.get('/sw.js')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.mimetype, 'application/javascript')
        self.assertEqual(r.headers['Service-Worker-Allowed'], '/')
        self.assertIn('no-store', r.headers['Cache-Control'])
        self.assertNotIn('Set-Cookie', r.headers)
        self.assertIn(self.module.VERSION, r.get_data(as_text=True))
        self.assertNotIn('/*__PWA_CONFIG__*/', r.get_data(as_text=True))
        self.assertEqual(self.client.get('/static/js/app.js').headers['X-Ciclorutas-Release'], self.module.VERSION)
        self.assertEqual(self.client.get('/').status_code, 302)
        self.assertEqual(self.client.get('/api/routes').status_code, 401)
        r = self.client.get('/login')
        self.assertIn('no-store', r.headers['Cache-Control'])
        self.assertIn('/manifest.webmanifest', r.get_data(as_text=True))
