import io
import unittest
from urllib.parse import urlparse, parse_qs
from urllib.error import URLError
import brouter_client as br

GPX=b'<gpx version="1.1"><trk><trkseg><trkpt lat="40" lon="0"><ele>10</ele></trkpt><trkpt lat="40.001" lon="0"><ele>15</ele></trkpt></trkseg></trk></gpx>'
class RoutingTests(unittest.TestCase):
    body={'start':[40,0],'end':[40.001,0],'profile':'Gravel'}
    def test_request(self):
        def opener(req,timeout):
            u=urlparse(req.full_url); q=parse_qs(u.query)
            self.assertEqual(u.netloc,'brouter.de'); self.assertEqual(q['profile'],['gravel']); self.assertEqual(q['format'],['gpx']); self.assertEqual(q['lonlats'],['0.0000000,40.0000000|0.0000000,40.0010000']); self.assertEqual(timeout,20)
            return io.BytesIO(GPX)
        self.assertEqual(br.calculate(self.body,opener)['points'],[[40,0,10],[40.001,0,15]])
    def test_invalid(self):
        for extra in ({'profile':'https://example.com'},{'start':[91,0]},{'end':[40,0]},{'end':[42,0]}):
            with self.assertRaises(ValueError): br.calculate({**self.body,**extra})
    def test_failed_response(self):
        for raw in (b'error',GPX.replace(b'40.001',b'41'),b'<!DOCTYPE gpx><gpx/>'):
            with self.assertRaises(br.RoutingError): br.calculate(self.body,lambda *a,**k:io.BytesIO(raw))
        def unavailable(*a,**k): raise URLError('offline')
        with self.assertRaises(br.RoutingError): br.calculate(self.body,unavailable)
        self.assertEqual(len(br.calculate(self.body,lambda *a,**k:io.BytesIO(GPX))['points']),2)
    def test_busy(self):
        br._lock.acquire()
        try:
            with self.assertRaises(br.RoutingError): br.calculate(self.body)
        finally: br._lock.release()
