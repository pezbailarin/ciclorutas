import contextlib
import io
import logging
import sqlite3
import tempfile
import unittest
import zipfile
import json
from pathlib import Path
from PIL import Image
from system_service import SystemService, optimized, digest


def picture(size=(2100,1000),fmt='JPEG'):
    out=io.BytesIO(); Image.new('RGB',size,'#458870').save(out,fmt,quality=95); return out.getvalue()


class SystemTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        (self.root/'photos').mkdir();(self.root/'backups').mkdir()
        @contextlib.contextmanager
        def db():
            c=sqlite3.connect(self.root/'map.sqlite')
            try:
                with c:yield c
            finally:c.close()
        self.db=db
        with db() as c:
            for name in ('route_summary','route_overview','cache'):c.execute('CREATE TABLE '+name+'(id TEXT)')
            c.execute('CREATE TABLE poi(id TEXT,photo TEXT)');c.execute('CREATE TABLE bikes(id TEXT,photo BLOB)');c.execute('CREATE TABLE user_settings(key TEXT,value BLOB)')
        self.s=SystemService(self.root,db,contextlib.nullcontext,'3.8.1',logging.getLogger('test'),self.root/'backups')
    def run_job(self,action):
        self.s.state={'running':True,'action':action,'phase':'analyzing'};self.s.run(action);return self.s.status()
    def add(self):
        self.raw=picture();(self.root/'photos/a.jpg').write_bytes(self.raw)
        with self.db() as c:
            c.executemany('INSERT INTO poi VALUES (?,?)',[('a','a.jpg'),('b','a.jpg')]);c.execute('INSERT INTO bikes VALUES (?,?)',('bike',self.raw));c.execute('INSERT INTO user_settings VALUES (?,?)',('avatar',self.raw))
    def test_analysis_is_read_only_and_shared_poi_counted_once(self):
        self.add();state=self.run_job('analyze');self.assertEqual(state['phase'],'done');self.assertEqual(state['candidates'],3);self.assertGreater(state['estimated'],0);self.assertEqual((self.root/'photos/a.jpg').read_bytes(),self.raw);self.assertFalse((self.root/'photo-optimization-backups').exists())
    def test_optimize_and_verified_originals(self):
        self.add();state=self.run_job('optimize');self.assertEqual(state['phase'],'done');self.assertEqual(state['optimized'],3);self.assertGreater(state['saved'],0)
        with zipfile.ZipFile(self.root/'photo-optimization-backups'/state['backup']) as z:
            self.assertIsNone(z.testzip());items=json.loads(z.read('manifest.json'));self.assertEqual(len(items),3)
            for item in items:
                self.assertEqual(z.read(item['member']),self.raw);self.assertEqual(item['new_sha256'],digest(self.s.read(item['kind'],item['key'])))
        with self.db() as c:self.assertEqual(c.execute('SELECT photo FROM poi ORDER BY id').fetchall(),[('a.jpg',),('a.jpg',)])
        self.assertEqual(self.run_job('analyze')['candidates'],0)
    def test_backup_failure_prevents_writes(self):
        from unittest.mock import patch
        self.add()
        with patch('system_service.zipfile.ZipFile',side_effect=OSError('disk error')):state=self.run_job('optimize')
        self.assertEqual(state['phase'],'failed');self.assertEqual((self.root/'photos/a.jpg').read_bytes(),self.raw)
        with self.db() as c:self.assertEqual(c.execute('SELECT photo FROM bikes').fetchone()[0],self.raw)
    def test_invalid_images_do_not_block_other_images(self):
        self.add();(self.root/'photos/bad.jpg').write_bytes(b'invalid')
        with self.db() as c:c.execute('INSERT INTO poi VALUES (?,?)',('bad','bad.jpg'))
        state=self.run_job('optimize');self.assertEqual(state['optimized'],3);self.assertEqual(state['errors'],1);self.assertEqual((self.root/'photos/bad.jpg').read_bytes(),b'invalid')
    def test_skip_small_and_preserve_concurrent_blob_edit(self):
        self.assertIsNone(optimized(picture((300,200)),'poi'));self.add();new=picture((100,100))
        with self.db() as c:c.execute('UPDATE bikes SET photo=? WHERE id=?',(new,'bike'))
        self.assertFalse(self.s.replace('bike','bike',self.raw,new));self.assertEqual(self.s.read('bike','bike'),new)
    def test_backup_age(self):
        import time
        name='ciclorutas-backup-20260101.tar.gz'
        (self.root/'backups'/name).write_bytes(b'test')
        marker=self.root/'backups/.last-success.json'
        marker.write_text(json.dumps({'name':name,'completed':time.time()-37*3600}))
        self.assertTrue(self.s.diagnostics()['last_success']['stale'])
        marker.write_text(json.dumps({'name':name,'completed':time.time()-60}))
        self.assertFalse(self.s.diagnostics()['last_success']['stale'])
    def test_diagnostics_no_secret_values(self):
        self.add()
        with self.db() as c:c.execute('INSERT INTO user_settings VALUES (?,?)',('password_hash','secret'))
        (self.root/'backups/ciclorutas-backup-20260101.tar.gz').write_bytes(b'test')
        result=self.s.diagnostics();self.assertEqual(result['backup_count'],1);self.assertNotIn('secret',json.dumps(result));self.assertEqual(result['counts']['photo_bytes'],len(self.raw)*3)

    def test_selective_rollback_dry_run_and_edit_protection(self):
        from restore_photo_backup import rollback
        self.add();state=self.run_job('optimize');archive=self.root/'photo-optimization-backups'/state['backup']
        self.assertEqual(rollback(self.root,archive)['restorable'],3)
        self.assertNotEqual((self.root/'photos/a.jpg').read_bytes(),self.raw)
        edited=picture((100,100));(self.root/'photos/a.jpg').write_bytes(edited)
        result=rollback(self.root,archive,True);self.assertEqual(result['restored'],2);self.assertEqual(result['skipped'],1)
        self.assertEqual((self.root/'photos/a.jpg').read_bytes(),edited);self.assertEqual(self.s.read('bike','bike'),self.raw)
