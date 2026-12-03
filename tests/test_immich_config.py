import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from immich_config import ImmichConfig

class ImmichConfigTests(unittest.TestCase):
    def test_migration_disable_restart(self):
        with tempfile.TemporaryDirectory() as root:
            c=ImmichConfig(root,'http://host.docker.internal:2283','secret-key')
            self.assertTrue(c.enabled)
            self.assertNotIn(b'secret-key',(Path(root)/'.immich-config').read_bytes())
            self.assertNotIn('secret-key',str(c.status()))
            self.assertEqual((Path(root)/'.immich-key').stat().st_mode & 0o777,0o600)
            c.save({'url':c.value['url'],'key':'','enabled':False})
            d=ImmichConfig(root,'http://other','other-key')
            self.assertFalse(d.enabled)
            self.assertTrue(d.status()['has_key'])
            self.assertEqual(d.value['url'],c.value['url'])
    def test_url_change_does_not_reuse_secret(self):
        with tempfile.TemporaryDirectory() as root:
            c=ImmichConfig(root,'https://example.com','secret-key')
            with self.assertRaises(ValueError):c.save({'url':'https://other.example','key':'','enabled':True})
            for url in ('file:///etc/passwd','http://name:password@host','http://host?key=value'):
                with self.assertRaises(ValueError):c.save({'url':url,'key':'new','enabled':True})
            self.assertTrue(c.enabled)
    def test_test_does_not_save(self):
        with tempfile.TemporaryDirectory() as root:
            c=ImmichConfig(root)
            with patch.object(c,'request',return_value=b'{"assets":{"items":[]}}') as req:
                self.assertEqual(c.test({'url':'https://host','key':'secret','enabled':True}),{'ok':True})
                self.assertEqual(req.call_args.args[1],'search/metadata')
            self.assertFalse(c.enabled)
            self.assertFalse(c.path.exists())
    def test_bad_key_no_fallback(self):
        with tempfile.TemporaryDirectory() as root:
            c=ImmichConfig(root,'http://host','secret')
            c.key_path.unlink()
            d=ImmichConfig(root,'http://other','other-secret')
            self.assertFalse(d.enabled)
            self.assertTrue(d.error)
