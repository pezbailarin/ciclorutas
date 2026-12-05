import tempfile
import unittest
from pathlib import Path
from check_docker_context import check

class DockerContextTests(unittest.TestCase):
    def test_missing_allowlist_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'geocoder.py').touch()
            (root/'Dockerfile').write_text('COPY geocoder.py .\n')
            (root/'.dockerignore').write_text('*\n')
            self.assertEqual(check(root), ['COPY: falta !geocoder.py en .dockerignore'])
            (root/'.dockerignore').write_text('*\n!geocoder.py\n')
            self.assertEqual(check(root), [])
            (root/'geocoder.py').unlink()
            self.assertEqual(check(root), ['COPY: no existe geocoder.py'])
