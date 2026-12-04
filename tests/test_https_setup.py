import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
import https_setup as h

class HttpsSetupTests(unittest.TestCase):
    def test_existing_services_preserved(self):
        c={'TCP':{'443':{'HTTPS':True},'8443':{'HTTPS':True}},'Web':{'node.example.ts.net:443':{'Handlers':{'/':{'Proxy':'http://127.0.0.1:8083'}}}},'AllowFunnel':{'node.example.ts.net:443':True}}
        h.assert_free([c], 'LISTEN 0 128 127.0.0.1:8097 0.0.0.0:*')
        for occupied in ({'TCP':{'10000':{'HTTPS':True}}},{'Web':{'node.example.ts.net:10000':{}}},{'AllowFunnel':{'node.example.ts.net:10000':True}}):
            with self.assertRaises(RuntimeError): h.assert_free([c,occupied],'')
        with self.assertRaises(RuntimeError): h.assert_free([c],'LISTEN 0 128 [::]:10000 [::]:*')
    def test_owned_only_private_exact_target(self):
        host='node.example.ts.net'; key=host+':10000'
        c={'TCP':{'10000':{'HTTPS':True}},'Web':{key:{'Handlers':{'/':{'Proxy':h.TARGET}}}},'AllowFunnel':{'node.example.ts.net:443':True}}
        self.assertTrue(h.private_ours(c,host))
        c['AllowFunnel'][key]=True; self.assertFalse(h.private_ours(c,host))
        c['AllowFunnel'][key]=False; c['Web'][key]['Handlers']['/other']={'Proxy':h.TARGET}; self.assertFalse(h.private_ours(c,host))
    def test_env_preserves_unrelated_values_and_restores(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'.env'; initial='# comment\nSECRET=\'some $value\'\nCICLORUTAS_SECURE_COOKIE=0\n'
            p.write_text(initial)
            with patch.object(h,'ENV',p):
                _,previous=h.split_env(initial)
                h.apply_env({k:[f'{k}={v}\n'] for k,v in h.KEYS.items()})
                self.assertIn('CICLORUTAS_BIND=127.0.0.1',p.read_text());self.assertIn("SECRET='some $value'",p.read_text())
                self.assertEqual(p.stat().st_mode & 0o777,0o600)
                h.apply_env(previous);self.assertEqual(p.read_text(),initial)
    def test_reject_complex_setting(self):
        with self.assertRaises(RuntimeError): h.split_env('CICLORUTAS_BIND=${OTHER}\n')
