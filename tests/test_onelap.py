import contextlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from activity_storage import migrate, activity_name
from onelap_service import OnelapService, Busy, NotLinked
import onelap_client as client

ASSETS=Path(client.__file__).parent/'demo_assets'

class StorageTests(unittest.TestCase):
    def test_migration_idempotent_names_and_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); a=root/'old'; b=root/'historical'; a.mkdir(); b.mkdir()
            (a/'Same.fit').write_bytes(b'current');(b/'Same.fit').write_bytes(b'historical');(b/'Ruta 1.gpx').write_bytes(b'gpx')
            sources=[(a,'fits'),(b,'history')]
            self.assertEqual(migrate(sources,root/'data'),(3,3))
            self.assertEqual(migrate(sources,root/'data'),(3,0))
            self.assertEqual((root/'data/fits/Same.fit').read_bytes(),b'current')
            self.assertEqual((root/'data/history/Same.fit').read_bytes(),b'historical')
            self.assertEqual((a/'Same.fit').read_bytes(),b'current')
            self.assertEqual((root/'data/history/Ruta 1.gpx').read_bytes(),b'gpx')
            (a/'Same.fit').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'Conflicto'):migrate(sources,root/'data')
            self.assertEqual((root/'data/fits/Same.fit').read_bytes(),b'current')
    def test_reject_unsafe_names(self):
        for name in ('../bad.fit','/bad.fit','a\\b.fit','.hidden.fit','x\ny.fit','readme.txt'):
            self.assertFalse(activity_name(name))
        self.assertTrue(activity_name('Ruta del río.FIT'))
    def test_fit_validation(self):
        for path in ASSETS.glob('*.fit'):
            raw=path.read_bytes();client.validate_fit(raw)
            with self.assertRaises(ValueError):client.validate_fit(raw[:-1])
            bad=bytearray(raw);bad[-4]^=1
            with self.assertRaisesRegex(ValueError,'CRC'):client.validate_fit(bad)

class ServiceTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        self.fits=self.root/'fits';self.history=self.root/'history';self.fits.mkdir();self.history.mkdir()
        self.raw=(ASSETS/'gravel-espana.fit').read_bytes();self.invalidations=[]
        self.s=OnelapService(self.root,self.fits,self.history,self.db,contextlib.nullcontext,lambda:self.invalidations.append(1))
        self.login=patch.object(client,'login',return_value=('token','uid','2')).start();self.addCleanup(patch.stopall)
    @contextlib.contextmanager
    def db(self):
        with contextlib.closing(sqlite3.connect(self.root/'map.sqlite')) as c,c:yield c
    def link(self,auto=False):
        return self.s.save({'account':'user@example.com','password':'secret-value','auto':auto,'startup':True,'interval':15})
    def test_encrypted_and_unlink(self):
        self.assertFalse(self.s.status()['linked']);state=self.link();self.assertTrue(state['linked']);self.assertNotIn('secret-value',json.dumps(state));self.assertNotIn('user@example.com',json.dumps(state))
        with self.db() as c: secret=c.execute('SELECT credentials FROM onelap_config').fetchone()[0]
        self.assertNotIn(b'secret-value',secret);self.assertNotIn(b'user@example.com',secret)
        self.assertEqual((self.root/'.onelap-key').stat().st_mode&0o777,0o600)
        (self.fits/'old.fit').write_bytes(self.raw);self.s.unlink();self.assertTrue((self.fits/'old.fit').exists());self.assertFalse(self.s.status()['linked'])
    def test_missing_key_requires_relink(self):
        self.link();(self.root/'.onelap-key').unlink();self.assertFalse(self.s.status()['linked']);self.assertTrue(self.s.status()['needs_relink'])
        with self.assertRaises(NotLinked):self.s.request_sync()
    def test_manual_full_and_incremental(self):
        self.link();(self.history/'old.fit').write_bytes(self.raw)
        with patch.object(client,'list_activities',return_value=[('old.fit','url'),('new','url'),('new','url'),('../bad','url')]) as ls,patch.object(client,'download_fit',return_value=self.raw) as dl:
            self.s.request_sync(True)
            with self.assertRaises(Busy):self.s.request_sync()
            self.s.tick();self.assertEqual(ls.call_args.args[2],0);self.assertEqual(dl.call_count,1)
            self.assertEqual(self.s.status()['result']['failed'],1);self.assertEqual(self.s.status()['result']['downloaded'],1)
            self.assertEqual((self.fits/'new.fit').read_bytes(),self.raw);self.assertEqual(len(self.invalidations),1);self.assertFalse((self.root/'bad.fit').exists())
        with patch.object(client,'list_activities',return_value=[('old.fit','url'),('new','url')]) as ls,patch.object(client,'download_fit') as dl:
            self.s.request_sync(True);self.s.tick();dl.assert_not_called();self.assertGreater(self.s.status()['last_full'],0)
            self.s.request_sync();self.s.tick();self.assertGreater(ls.call_args.args[2],0);dl.assert_not_called()
    def test_download_failure_does_not_create_file(self):
        self.link()
        with patch.object(client,'list_activities',return_value=[('bad.fit','url')]),patch.object(client,'download_fit',return_value=b'bad'):
            self.s.request_sync();self.s.tick()
        self.assertFalse((self.fits/'bad.fit').exists());self.assertEqual(self.s.status()['result']['failed'],1);self.assertEqual(self.s.status()['last_success'],0)
    def test_automatic_link_and_preferences(self):
        self.link(auto=True);self.assertTrue(self.s.status()['pending'])
        with patch.object(client,'list_activities',return_value=[]):self.s.tick()
        self.assertFalse(self.s.status()['pending']);self.assertGreater(self.s.status()['last_success'],0)
        self.s.save({'auto':False,'startup':False,'interval':60});self.assertIsNone(self.s.status()['next_at'])
    def test_cannot_overwrite_existing(self):
        (self.fits/'same.fit').write_bytes(b'different')
        with self.assertRaises(ValueError):self.s._store('same.fit',self.raw)
        self.assertEqual((self.fits/'same.fit').read_bytes(),b'different')

if __name__=='__main__':unittest.main()
