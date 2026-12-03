import tempfile
import unittest
from pathlib import Path
from mobvoi_config import MobvoiConfig

class TestMobvoiConfig(unittest.TestCase):
    def test_persistence_and_unlink(self):
        with tempfile.TemporaryDirectory() as root:
            cfg=MobvoiConfig(root)
            token='test-token-1234567890'
            status=cfg.save({'account':'1234','token':token})
            self.assertNotIn(token,str(status))
            self.assertNotIn(token.encode(),(Path(root)/'.mobvoi-config').read_bytes())
            self.assertEqual((Path(root)/'.mobvoi-key').stat().st_mode & 0o777,0o600)
            self.assertEqual((Path(root)/'.mobvoi-config').stat().st_mode & 0o777,0o600)
            cfg=MobvoiConfig(root)
            self.assertEqual(cfg.candidate({'account':'1234','token':''})['token'],token)
            with self.assertRaises(ValueError): cfg.candidate({'account':'5678','token':''})
            cfg.unlink()
            self.assertFalse(MobvoiConfig(root).status()['has_token'])
    def test_invalid_key(self):
        with tempfile.TemporaryDirectory() as root:
            cfg=MobvoiConfig(root)
            cfg.save({'account':'123','token':'test-token-1234567890'})
            (Path(root)/'.mobvoi-key').unlink()
            self.assertFalse(MobvoiConfig(root).status()['has_token'])
