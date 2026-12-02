"""Dependency-free XML regressions and bounded photo processing tests."""
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from activity_xml import read_xml


class XmlTests(unittest.TestCase):
    def read(self, text):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'activity.gpx'
            path.write_text(text)
            return read_xml(path)

    def test_gpx_segments_do_not_add_gap(self):
        result = self.read('''<gpx><trk><trkseg>
        <trkpt lat="40" lon="0"><ele>20</ele></trkpt>
        <trkpt lat="40.001" lon="0"><ele>25</ele></trkpt>
        </trkseg><trkseg><trkpt lat="41" lon="0"><ele>200</ele></trkpt>
        <trkpt lat="41.001" lon="0"><ele>205</ele></trkpt>
        </trkseg></trk></gpx>''')
        summary = result[-1][1]
        self.assertAlmostEqual(summary['total_distance'], 222.39, places=1)
        self.assertEqual(summary['total_ascent'], 10)
        self.assertNotIn('avg_speed', summary)
        self.assertTrue(result[2][1]['segment_start'])

    def test_speed_weighted_by_elapsed_intervals(self):
        result = self.read('''<gpx><trk><trkseg>
        <trkpt lat="40" lon="0"><time>2026-01-01T10:00:00Z</time></trkpt>
        <trkpt lat="40.001" lon="0"><time>2026-01-01T10:00:10Z</time></trkpt>
        <trkpt lat="40.002" lon="0"><time>2026-01-01T10:01:40Z</time></trkpt>
        </trkseg></trk></gpx>''')
        self.assertAlmostEqual(result[-1][1]['avg_speed'], 2.2239, places=3)

    def test_tcx_tracks_do_not_add_gap(self):
        point = lambda lat: f'<Trackpoint><Position><LatitudeDegrees>{lat}</LatitudeDegrees><LongitudeDegrees>0</LongitudeDegrees></Position></Trackpoint>'
        result = self.read('<TrainingCenterDatabase><Activities><Activity><Lap><Track>'+point(40)+point(40.001)+'</Track><Track>'+point(41)+point(41.001)+'</Track></Lap></Activity></Activities></TrainingCenterDatabase>')
        self.assertAlmostEqual(result[-1][1]['total_distance'], 222.39, places=1)

    def test_record_limit(self):
        with patch('activity_xml.MAX_ACTIVITY_MESSAGES', 2):
            with self.assertRaises(ValueError):
                self.read('<gpx><trk><trkseg>'+ '<trkpt lat="40" lon="0"/>'*3+'</trkseg></trk></gpx>')

    def test_byte_limit(self):
        with patch('activity_xml.MAX_ACTIVITY_BYTES', 10):
            with self.assertRaises(ValueError):
                self.read('<gpx></gpx>')


class PhotoTests(unittest.TestCase):
    def test_jpeg_and_metadata(self):
        from PIL import Image
        from photo_service import jpeg
        raw = io.BytesIO()
        im = Image.new('RGB', (40,20)); exif = im.getexif(); exif[270] = 'private'
        im.save(raw, format='JPEG', exif=exif); raw.seek(0)
        with Image.open(io.BytesIO(jpeg(raw, (10,10), 85))) as result:
            self.assertEqual(result.size, (10,5))
            self.assertFalse(result.getexif())

    def test_optimized_photo_size(self):
        from PIL import Image
        from photo_service import jpeg
        import random
        raw = io.BytesIO()
        Image.frombytes('RGB', (2100, 2000), random.Random(42).randbytes(2100*2000*3)).save(raw, 'PNG')
        raw.seek(0)
        result = jpeg(raw, (1920,1920), 85, max_bytes=20*1024*1024)
        self.assertLessEqual(len(result), 1024*1024)
        with Image.open(io.BytesIO(result)) as image:
            self.assertLessEqual(max(image.size),1920)
            self.assertEqual(image.format,'JPEG')

    def test_photo_limits(self):
        from PIL import Image
        from photo_service import jpeg
        raw = io.BytesIO(); Image.new('RGB', (10,10)).save(raw, 'PNG'); raw.seek(0)
        with patch('photo_service.MAX_IMAGE_PIXELS', 99):
            with self.assertRaises(ValueError): jpeg(raw, (10,10), 85)
        raw.seek(0)
        with self.assertRaises(ValueError): jpeg(raw, (10,10), 85, max_bytes=5)

    def test_atomic_write(self):
        from photo_service import atomic_write
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'photo.jpg'; path.write_bytes(b'old')
            with patch('photo_service.os.replace', side_effect=OSError):
                with self.assertRaises(OSError): atomic_write(path, b'new')
            self.assertEqual(path.read_bytes(), b'old')
            self.assertEqual(list(path.parent.iterdir()), [path])
