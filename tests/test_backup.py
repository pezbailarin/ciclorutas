"""Backup and restore regression tests, using only disposable directories."""
import contextlib
import io
import json
from pathlib import Path
import sqlite3
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import backup_tools as b


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.data = self.root / 'data'
        self.backups = self.root / 'backups'
        (self.data / 'photos').mkdir(parents=True)
        self.backups.mkdir()
        self.addCleanup(patch.stopall)
        patch.multiple(b, ROOT=self.root, DATA=self.data, BACKUPS=self.backups).start()
        patch.dict('os.environ', {'BACKUP_EXTERNAL_MOUNT':'', 'BACKUP_EXTERNAL_DIR':''}).start()
        with contextlib.closing(sqlite3.connect(self.data/'map.sqlite')) as db, db:
            db.execute('CREATE TABLE poi (photo TEXT)')
            db.execute("INSERT INTO poi VALUES ('test.jpg')")
            db.execute('CREATE TABLE route_notes (note TEXT)')
            db.execute("INSERT INTO route_notes VALUES ('original')")
            for table in ('cache','route_overview','route_summary','fit_hash','route_weather','immich_imports'):
                db.execute(f'CREATE TABLE {table} (payload TEXT)')
                db.execute(f"INSERT INTO {table} VALUES ('keep or regenerate')")
        (self.data/'photos/test.jpg').write_bytes(b'fictional photo')

    def archive(self):
        b.backup()
        return sorted(self.backups.glob(b.PATTERN))[-1]

    def extract(self, archive):
        dest = Path(tempfile.mkdtemp(dir=self.root))
        count = b.verify_extract(archive, dest)
        return dest, count

    def notes(self, data):
        with contextlib.closing(sqlite3.connect(data/'map.sqlite')) as db:
            return db.execute('SELECT note FROM route_notes').fetchone()[0]

    def change_note(self):
        with contextlib.closing(sqlite3.connect(self.data/'map.sqlite')) as db, db:
            db.execute("UPDATE route_notes SET note='newer'")

    def test_bootstrap_excluded_and_success_marker(self):
        (self.data/'.admin-password').write_text('plaintext-fixture')
        (self.data/'.session-key').write_text('secret-fixture')
        archive=self.archive()
        with tarfile.open(archive) as tar:
            self.assertNotIn('data/.admin-password',tar.getnames())
            self.assertNotIn('data/.session-key',tar.getnames())
        marker=json.loads((self.backups/'.last-success.json').read_text())
        self.assertEqual(marker['name'],archive.name)
    def test_integration_credentials_excluded(self):
        for name in ('.immich-config','.immich-key','.mobvoi-config','.mobvoi-key'):
            (self.data/name).write_bytes(b'private fixture')
        with tarfile.open(self.archive()) as tar:
            for name in ('.immich-config','.immich-key','.mobvoi-config','.mobvoi-key'):
                self.assertNotIn('data/'+name,tar.getnames())

    def test_backup_keeps_data_and_discards_only_caches(self):
        dest,count = self.extract(self.archive())
        self.assertEqual(count,1)
        self.assertEqual((dest/'data/photos/test.jpg').read_bytes(),b'fictional photo')
        self.assertEqual(self.notes(dest/'data'),'original')
        for table in ('cache','route_overview','route_summary','fit_hash','route_weather','immich_imports'):
            with contextlib.closing(sqlite3.connect(dest/'data/map.sqlite')) as db:
                self.assertEqual(db.execute(f'SELECT count(*) FROM {table}').fetchone()[0], int(table in ('route_weather','immich_imports')))
            with contextlib.closing(sqlite3.connect(self.data/'map.sqlite')) as db:
                self.assertEqual(db.execute(f'SELECT count(*) FROM {table}').fetchone()[0],1)

    def test_backup_waits_for_activity_publication(self):
        import threading
        from concurrent.futures import ThreadPoolExecutor
        folder=self.data/'imports'; folder.mkdir()
        name='a'*64+'--route.gpx'
        entered=threading.Event()
        original=b.exclusive
        @contextlib.contextmanager
        def observed(path):
            entered.set()
            with original(path): yield
        with ThreadPoolExecutor(max_workers=1) as pool:
            with original(self.data/'.photo-backup.lock'):
                with patch.object(b,'exclusive',observed):
                    future=pool.submit(self.archive)
                    self.assertTrue(entered.wait(5))
                    self.assertFalse(future.done())
                    (folder/name).write_bytes(b'complete original')
                    self.change_note()
            archive=future.result(timeout=15)
        dest,_=self.extract(archive)
        self.assertEqual((dest/'data/imports'/name).read_bytes(),b'complete original')
        self.assertEqual(self.notes(dest/'data'),'newer')

    def test_backup_rejects_changed_imported_original(self):
        import shutil
        folder=self.data/'imports'; folder.mkdir()
        path=folder/('b'*64+'--route.gpx'); path.write_bytes(b'original')
        copy=shutil.copy2
        def changed(src,dst,*args,**kwargs):
            result=copy(src,dst,*args,**kwargs)
            if src==path: path.write_bytes(b'changed')
            return result
        with patch.object(b.shutil,'copy2',changed):
            with self.assertRaisesRegex(ValueError,'Original cambiado'): b.backup()
        self.assertFalse(list(self.backups.glob(b.PATTERN)))

    def test_imported_original_in_backup(self):
        folder=self.data/'imports'; folder.mkdir()
        name='a'*64+'--route.gpx'; (folder/name).write_bytes(b'original activity')
        (folder/'.temporary.gpx').write_bytes(b'incomplete')
        dest,_=self.extract(self.archive())
        self.assertEqual((dest/'data/imports'/name).read_bytes(),b'original activity')
        self.assertFalse((dest/'data/imports/.temporary.gpx').exists())

    def test_internal_originals_and_no_credentials(self):
        for kind in ('fits','history'):
            folder=self.data/kind;folder.mkdir();(folder/'Original FIT.fit').write_bytes(kind.encode());(folder/'.pending.fit').write_bytes(b'partial')
        (self.data/'.onelap-key').write_bytes(b'not for backup')
        with sqlite3.connect(self.data/'map.sqlite') as db:
            db.execute('CREATE TABLE onelap_config (id INTEGER,settings TEXT,credentials BLOB)')
            db.execute('INSERT INTO onelap_config VALUES (1,?,?)', ('{}',b'encrypted-secret'))
        dest,_=self.extract(self.archive())
        for kind in ('fits','history'):
            self.assertEqual((dest/'data'/kind/'Original FIT.fit').read_bytes(),kind.encode())
            self.assertFalse((dest/'data'/kind/'.pending.fit').exists())
        self.assertFalse((dest/'data/.onelap-key').exists())
        with sqlite3.connect(dest/'data/map.sqlite') as db:
            self.assertIsNone(db.execute('SELECT credentials FROM onelap_config').fetchone()[0])
        with sqlite3.connect(self.data/'map.sqlite') as db:
            self.assertEqual(db.execute('SELECT credentials FROM onelap_config').fetchone()[0],b'encrypted-secret')

    def test_profile_avatar_and_password_hash_in_portable_backup(self):
        rows=[('profile','{"name":"Test"}'),('appearance','{"theme":"dark"}'),('avatar',b'jpeg-test'),('password_hash','scrypt:fixture')]
        with sqlite3.connect(self.data/'map.sqlite') as db:
            db.execute('CREATE TABLE user_settings (key TEXT PRIMARY KEY,value BLOB NOT NULL)')
            db.executemany('INSERT INTO user_settings VALUES (?,?)',rows)
        dest,_=self.extract(self.archive())
        with sqlite3.connect(dest/'data/map.sqlite') as db:
            self.assertEqual(dict(db.execute('SELECT key,value FROM user_settings')),dict(rows))

    def test_missing_photo_is_recorded(self):
        (self.data/'photos/test.jpg').unlink()
        dest,count = self.extract(self.archive())
        self.assertEqual(count,0)
        self.assertEqual(json.loads((dest/'manifest.json').read_text())['missing_photos'],['test.jpg'])

    def test_rejects_tampered_archive(self):
        source=self.archive(); bad=self.root/'bad.tar.gz'
        with tarfile.open(source,'r:gz') as src, tarfile.open(bad,'w:gz') as dst:
            for member in src:
                raw=src.extractfile(member).read()
                if member.name=='data/photos/test.jpg': raw=b'changed'
                member.size=len(raw); dst.addfile(member,io.BytesIO(raw))
        with self.assertRaisesRegex(ValueError,'Hash incorrecto'): self.extract(bad)

    def test_rejects_path_traversal_and_symlink(self):
        for name,kind in [('../escape',tarfile.REGTYPE),('data/photos/link',tarfile.SYMTYPE)]:
            with self.subTest(name=name):
                bad=self.root/'bad.tar.gz'
                with tarfile.open(bad,'w:gz') as tar:
                    item=tarfile.TarInfo(name); item.type=kind; item.linkname='/etc/passwd'
                    tar.addfile(item,io.BytesIO(b''))
                with self.assertRaisesRegex(ValueError,'Entrada no permitida'): self.extract(bad)
        self.assertFalse((self.root/'escape').exists())

    def test_restore_cancel_does_not_stop_service(self):
        self.archive(); self.change_note()
        with patch('builtins.input',side_effect=['1','NO']), patch.object(b,'compose') as docker:
            b.restore(); docker.assert_not_called()
        self.assertEqual(self.notes(self.data),'newer')

    def test_restore_preserves_previous_data(self):
        self.archive(); self.change_note()
        with patch('builtins.input',side_effect=['1','RESTAURAR']), patch.object(b,'compose') as docker:
            b.restore(); self.assertEqual(docker.call_count,2)
        self.assertEqual(self.notes(self.data),'original')
        previous=list(self.backups.glob('data-before-restore-*'))
        self.assertEqual(len(previous),1)
        self.assertEqual(self.notes(previous[0]),'newer')

    def test_restore_rolls_back_on_failed_start(self):
        self.archive(); self.change_note()
        with patch('builtins.input',side_effect=['1','RESTAURAR']), patch.object(b,'compose',side_effect=[None,RuntimeError('start failed'),None,None]):
            with self.assertRaisesRegex(RuntimeError,'start failed'): b.restore()
        self.assertEqual(self.notes(self.data),'newer')
        self.assertEqual(len(list(self.backups.glob('data-failed-restore-*'))),1)

    def test_retention(self):
        with patch.object(b,'KEEP',2):
            for _ in range(3): self.archive()
        self.assertEqual(len(list(self.backups.glob(b.PATTERN))),2)

    def test_external_unmounted_keeps_local_copy(self):
        with patch.dict('os.environ',{'BACKUP_EXTERNAL_MOUNT':str(self.root),'BACKUP_EXTERNAL_DIR':str(self.root/'external')}):
            with self.assertRaisesRegex(ValueError,'no montado'): b.backup()
        self.assertEqual(len(list(self.backups.glob(b.PATTERN))),1)
        self.assertFalse((self.root/'external').exists())

if __name__=='__main__': unittest.main()
