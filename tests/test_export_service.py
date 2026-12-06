import datetime as dt
import tempfile
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET
import export_service as ex
import activity_xml
import planned_gpx

class ExportTests(unittest.TestCase):
    def test_roundtrip(self):
        t=dt.datetime(2026,1,1,tzinfo=dt.timezone.utc)
        records=(('record',dict(position_lat=480000000,position_long=1000000,timestamp=t,heart_rate=120,power=150,distance=0)),('record',dict(timestamp=t,heart_rate=123)),('record',dict(position_lat=480100000,position_long=1000000,timestamp=t+dt.timedelta(seconds=100),speed=4.2,distance=400)),('session',dict(start_time=t,total_distance=400,total_timer_time=90)))
        raw=ex.activity({'name':'Prueba','note':'Texto','bike_name':'Gravel'},records,[dict(lat=40,lon=0,name='Fuente',note='Agua',category='water')])
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.gpx';p.write_bytes(raw)
            self.assertEqual(activity_xml.read_xml(p),records)
        meta,pois=ex.import_metadata(raw)
        self.assertEqual(meta['bike_name'],'Gravel');self.assertEqual(pois[0]['category'],'water')
    def test_planned(self):
        segments=[[[40,0,20,0],[40.001,0,25,100]],[[41,0,None,100],[41.001,0,30,200]]]
        raw=ex.planned(dict(name='Ruta',description='Texto',favorite=True,tags=['Costa'],modality='Gravel',revision=2),segments,[dict(lat=40,lon=0,name='POI',note='',category='general')])
        parsed=planned_gpx.parse(raw,'test.gpx'); self.assertEqual([[p[:3] for p in s] for s in parsed['segments']],[[p[:3] for p in s] for s in segments]);self.assertEqual(ex.import_metadata(raw)[0]['tags'],['Costa'])
    def test_csv_and_names(self):
        self.assertEqual(ex.cell('=1+1'),"'=1+1");self.assertEqual(ex.cell(2.5),'2,5');self.assertEqual(ex.cell(None),'');self.assertNotIn('/',ex.filename('a/b','123'))
