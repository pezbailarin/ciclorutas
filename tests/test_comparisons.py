"""Synthetic comparisons, independent of production data or FIT decoder."""
import datetime as dt
import unittest
from pathlib import Path
import tempfile
import comparisons as c
from activity_xml import read_xml

START=dt.datetime(2025,1,1,tzinfo=dt.timezone.utc)

def record(i,lat,lon=0,**kw):
    return ('record',dict(timestamp=START+dt.timedelta(seconds=i),position_lat=round(lat*2**31/180),position_long=round(lon*2**31/180),**kw))

def track(start=0,end=1000,reverse=False,shift=0,offset=0):
    xs=list(range(start,end+1,10)); xs=xs[::-1] if reverse else xs
    return [record(i*2+shift,40+x/111195,offset,speed=5,heart_rate=135) for i,x in enumerate(xs)]

def geo(rows): return c.samples(c.geometry(rows))

class ComparisonTests(unittest.TestCase):
    def test_same_other_date(self):
        r=c.similarity(geo(track()),geo(track(shift=86400)))
        self.assertEqual(r['level'],'same'); self.assertEqual(r['direction'],'forward');self.assertEqual(r['coverage_a'],100)
    def test_reverse(self):
        r=c.similarity(geo(track()),geo(track(reverse=True)))
        self.assertEqual(r['direction'],'reverse')
    def test_partial(self):
        r=c.similarity(geo(track()),geo(track(end=2000)))
        self.assertEqual(r['level'],'partial');self.assertGreater(r['coverage_a'],95);self.assertLess(r['coverage_b'],60)
    def test_unrelated(self): self.assertIsNone(c.similarity(geo(track()),geo(track(offset=.01))))
    def test_without_time(self):
        rows=track()
        for _,r in rows:r['timestamp']=None
        self.assertEqual(c.similarity(geo(rows),geo(track()))['level'],'same')
    def test_gap_no_bridge(self):
        rows=[record(0,40),record(1,40.001),record(2,41,segment_start=True),record(3,41.001)]
        self.assertAlmostEqual(geo(rows)[0],222.39,places=1)
        p=c.profile(rows,'.gpx',{})
        self.assertTrue(p[2]['gap']);self.assertTrue(p[2]['map_gap']);self.assertAlmostEqual(p[-1]['d'],222.39,places=1)
    def test_absence_and_provenance(self):
        p=c.profile([record(0,40,speed=0,cadence=0,heart_rate=0),record(1,40.00001,speed=5,speed_calculated=True)],'.gpx',{})
        self.assertEqual(p[0]['values']['speed'],0);self.assertEqual(p[0]['values']['cadence'],0);self.assertIsNone(p[0]['values']['heart_rate']);self.assertEqual(p[1]['origins']['speed'],'calculado');self.assertIsNone(p[1]['active'])
    def test_timer(self):
        rows=[record(0,40),record(10,40.0001),record(20,40.0001),record(30,40.0001),record(40,40.0002)]
        for t,kind in [(0,'start'),(10,'stop_all'),(30,'start')]: rows.append(('event',dict(timestamp=START+dt.timedelta(seconds=t),event='timer',event_type=kind)))
        p=c.profile(rows,'.fit',{})
        self.assertEqual([r['active'] for r in p],[0,10,10,10,20]);self.assertTrue(p[2]['paused']);self.assertTrue(p[3]['gap']);self.assertEqual(p[-1]['t'],40)
    def test_xml_calculated_speed(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.gpx';p.write_text('<gpx><trk><trkseg><trkpt lat="40" lon="0"><time>2025-01-01T00:00:00Z</time></trkpt><trkpt lat="40.001" lon="0"><time>2025-01-01T00:00:20Z</time></trkpt></trkseg></trk></gpx>')
            rows=c.profile(read_xml(p),'.gpx',{})
            self.assertEqual(rows[1]['origins']['speed'],'calculado')
    def test_long_gap_break(self):
        p=c.profile([record(0,40,speed=4),record(90,40.001,speed=4)],'.fit',{})
        self.assertTrue(p[1]['gap']);self.assertIsNone(p[1]['active'])

if __name__=='__main__':unittest.main()
