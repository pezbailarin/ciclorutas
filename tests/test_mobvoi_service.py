import contextlib
import datetime as dt
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock, patch

from activity_xml import read_xml
from mobvoi_service import MobvoiService, eligibility, interval, remote_key
from mobvoi_probe import probe
from mobvoi_config import MobvoiConfig

BEGIN='2026-11-17T12:34:15+01:00'; END='2026-11-17T13:34:15+01:00'
ROW={'start':BEGIN,'end':END,'sport_code':'3','confirmed_cycling':True,'distance_raw':15000}
KEY=remote_key('1234','private-id')
A=dt.datetime.fromisoformat(BEGIN).timestamp(); B=dt.datetime.fromisoformat(END).timestamp()


def tcx(distance=15000, start='2026-11-17T11:34:15Z', end='2026-11-17T12:34:15Z'):
    return f'''<?xml version="1.0"?><TrainingCenterDatabase xmlns="http://www.garmin.com/xmlschemas/TrainingCenterDatabase/v2"><Activities><Activity Sport="Biking"><Id>{start}</Id><Lap StartTime="{start}"><TotalTimeSeconds>3600</TotalTimeSeconds><DistanceMeters>{distance}</DistanceMeters><Track><Trackpoint><Time>{start}</Time><Position><LatitudeDegrees>40</LatitudeDegrees><LongitudeDegrees>0</LongitudeDegrees></Position><DistanceMeters>0</DistanceMeters></Trackpoint><Trackpoint><Time>{end}</Time><Position><LatitudeDegrees>40.1</LatitudeDegrees><LongitudeDegrees>0.1</LongitudeDegrees></Position><DistanceMeters>{distance}</DistanceMeters></Trackpoint></Track></Lap></Activity></Activities></TrainingCenterDatabase>'''.encode()


class EligibilityTests(unittest.TestCase):
    def test_exact_threshold(self):
        self.assertIsNone(eligibility(ROW,KEY,set(),[],0))
        for d in (14999,0,None,15000.0,True):
            self.assertIsNotNone(eligibility(dict(ROW,distance_raw=d),KEY,set(),[],0))
    def test_unknown_sport_and_id(self):
        for code in ('1','119','unknown'):
            self.assertIsNotNone(eligibility(dict(ROW,sport_code=code),KEY,set(),[],0))
        self.assertIsNotNone(eligibility(dict(ROW,confirmed_cycling=False),KEY,set(),[],0))
        self.assertIsNone(remote_key('1234',None))
        self.assertIsNotNone(eligibility(ROW,None,set(),[],0))
    def test_temporal_overlap(self):
        for x,y in ((A-10,A+1),(B-1,B+10),(A-1,B+1),(A+1,B-1),(A,B)):
            self.assertEqual(eligibility(ROW,KEY,set(),[(x,y)],0),'Solapamiento temporal')
        self.assertIsNone(eligibility(ROW,KEY,set(),[(A-10,A),(B,B+10)],0))
        self.assertIsNotNone(eligibility(ROW,KEY,set(),[],1))
        self.assertIsNotNone(eligibility(dict(ROW,end=None),KEY,set(),[],0))
    def test_previously_imported(self):
        self.assertEqual(eligibility(ROW,KEY,{KEY},[],0),'Importada anteriormente')
        self.assertNotEqual(remote_key('1234','x'),remote_key('5678','x'))
    def test_elapsed_interval_not_moving_time(self):
        a,b=interval([('session',{'start_time':dt.datetime.fromisoformat(BEGIN),'total_elapsed_time':3600,'total_timer_time':200})])
        self.assertEqual((a,b),(A,B))


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.data=Path(self.temp.name)
        self.folders=[self.data/x for x in ('fits','history','imports')]
        for folder in self.folders: folder.mkdir()
        @contextlib.contextmanager
        def db():
            c=sqlite3.connect(self.data/'map.sqlite')
            try:
                with c: yield c
            finally:c.close()
        self.db=db
        with db() as c:c.execute('CREATE TABLE route_added(id TEXT PRIMARY KEY,added REAL)')
        self.invalidate=Mock(); self.onelap=Mock(); self.onelap.state_lock=contextlib.nullcontext();self.onelap.exclusive.return_value=contextlib.nullcontext();self.onelap.status.return_value={'linked':False}
        self.service=MobvoiService(self.data,self.folders,self.folders[2],db,contextlib.nullcontext,self.invalidate,read_xml,self.onelap,Mock(),lambda _:[])
    def test_probe_never_downloads(self):
        download=Mock(side_effect=AssertionError('unexpected network request'))
        row=dict(ROW)
        result=self.service.consume('1234',[('private-id',row)],download,False)
        self.assertEqual(result['downloads'],0);self.assertTrue(row['eligible']);download.assert_not_called()
    def test_strict_filter_and_import_once(self):
        download=Mock(return_value=tcx())
        rows=[('short',dict(ROW,distance_raw=14999)),('other',dict(ROW,sport_code='1')),('unknown',dict(ROW,end=None)),('private-id',dict(ROW)),('overlap',dict(ROW))]
        result=self.service.consume('1234',rows,download,True)
        self.assertEqual(result['downloads'],1);self.assertEqual(result['imported'],1);download.assert_called_once_with('private-id')
        original=next(self.folders[2].iterdir());self.assertEqual(original.read_bytes(),tcx())
        self.assertFalse(rows[-1][1]['eligible']);self.assertEqual(rows[-1][1]['reason'],'Solapamiento temporal')
        original.unlink() # ledger is still authoritative after deletion
        result=self.service.consume('1234',[('private-id',dict(ROW))],download,True)
        self.assertEqual(result['downloads'],0);self.assertEqual(download.call_count,1)
    def test_hidden_and_invalid_originals_fail_closed(self):
        download=Mock(return_value=tcx()); (self.folders[1]/'original.tcx').write_bytes(tcx())
        row=dict(ROW);self.service.consume('1234',[('new',row)],download,True)
        download.assert_not_called();self.assertEqual(row['reason'],'Solapamiento temporal')
        (self.folders[1]/'original.tcx').write_bytes(b'invalid')
        row=dict(ROW);self.service.consume('1234',[('new',row)],download,True)
        download.assert_not_called();self.assertEqual(row['reason'],'No se puede descartar solapamiento')
    def test_bad_tcx_not_published(self):
        download=Mock(return_value=tcx(distance=14000));row=dict(ROW)
        result=self.service.consume('1234',[('private-id',row)],download,True)
        self.assertEqual(result['downloads'],1);self.assertEqual(result['failed'],1);self.assertEqual(list(self.folders[2].iterdir()),[])
        self.assertTrue(row['failed'])
    def test_recheck_before_download(self):
        download=Mock();row=dict(ROW)
        with patch.object(self.service,'intervals',side_effect=[(set(),[],0),(set(),[(A,B)],0)]):
            self.service.consume('1234',[('private-id',row)],download,True)
        download.assert_not_called();self.assertFalse(row['eligible'])
    def test_cache_avoids_redecode(self):
        (self.folders[0]/'old.tcx').write_bytes(tcx())
        self.service.intervals()
        with patch.object(self.service,'read_messages',side_effect=AssertionError('must use interval cache')) as reader:
            _, intervals,missing=self.service.intervals();reader.assert_not_called()
        self.assertEqual(intervals,[(A,B)]);self.assertEqual(missing,0)
    def test_validated_state_survives_reload(self):
        cfg=MobvoiConfig(self.data); cfg.save_credentials({'account':'1234','token':'token-long-enough-1234','auto':True,'validated':True})
        self.assertFalse(cfg.status()['validated']);self.assertTrue(cfg.status()['auto'])
        cfg.update_state(validated=True)
        cfg=MobvoiConfig(self.data);self.assertTrue(cfg.status()['validated'])
        cfg.save_credentials({'account':'1234','token':'','auto':False});self.assertTrue(cfg.status()['validated'])
        cfg.save_credentials({'account':'1234','token':'new-token-long-enough','auto':False});self.assertFalse(cfg.status()['validated'])
    def test_onelap_runs_first_and_failure_prevents_download(self):
        events=[]
        self.onelap.status.return_value={'linked':True,'error':None}
        self.onelap.pending=None
        self.onelap._sync.side_effect=lambda full:events.append('onelap') or {'failed':0}
        with patch.object(self.service,'list',side_effect=lambda body, importing:events.append('mobvoi') or {'imported':0}):
            self.service.sync({'from':'2026-11-17','to':'2026-11-17'})
        self.assertEqual(events,['onelap','mobvoi'])
        self.onelap._sync.side_effect=None;self.onelap._sync.return_value={'failed':1}
        with patch.object(self.service,'list') as listing:
            with self.assertRaises(ValueError):self.service.sync({'from':'2026-11-17','to':'2026-11-17'})
            listing.assert_not_called()
    def test_listing_uses_real_download_endpoint_only_for_eligible(self):
        calls=[]
        class Fake:
            def open(self,req,timeout):
                calls.append(req.full_url)
                if 'download' in req.full_url:return io.BytesIO(tcx())
                if 'info/token' in req.full_url:return io.BytesIO(b'{"data":{"sessionId":"session"}}')
                rows=[dict(id='short',start_at=int(A*1000),end_at=int(B*1000),motion_code=3,total_distance=14999),dict(id='private-id',start_at=int(A*1000),end_at=int(B*1000),motion_code=3,total_distance=15000)]
                return io.BytesIO(json.dumps({'data':{'list':rows}}).encode())
        result=probe({'account':'1234','token':'x'*32,'from':'2026-11-17','to':'2026-11-17'},Fake(),lambda a,c,d:self.service.consume(a,c,d,True))
        self.assertEqual(result['downloads'],1);self.assertEqual(result['imported'],1)
        self.assertEqual(sum('download' in c for c in calls),1)
        self.assertIn('/records/motion/tcx/download?',calls[-1]);self.assertIn('motionId=private-id',calls[-1])
        self.assertNotIn('private-id',json.dumps(result))

if __name__=='__main__':unittest.main()
