import contextlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
import onelap_client as client
from onelap_service import OnelapService
import planned_routes as planner
import planned_gpx as gpx

RAW=b'<gpx><trk><name>Test</name><trkseg><trkpt lat="40" lon="0"/><trkpt lat="40.001" lon="0"/></trkseg></trk></gpx>'

class RoadbookTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        self.s=OnelapService(self.root,self.root,self.root,self.db,contextlib.nullcontext,lambda:None)
        self.login=patch.object(client,'login',return_value=('token','uid','2')).start();self.addCleanup(patch.stopall)
        with self.db() as c:
            planner.init(c);self.rid=planner.insert(c,RAW,'test.gpx',gpx.parse(RAW,'test.gpx'))['id']
        self.s.save(dict(account='test@example.com',password='secret',auto=False,startup=False,interval=15))
    @contextlib.contextmanager
    def db(self):
        with contextlib.closing(sqlite3.connect(self.root/'map.sqlite')) as c,c:
            c.row_factory=sqlite3.Row;yield c
    def test_preview_save_and_duplicate(self):
        self.assertEqual(self.s.roadbook_status(self.rid)['state'],'ready')
        with patch.object(client,'roadbook_gpx',side_effect=[{},'123']) as api:
            self.assertEqual(self.s.send_roadbook(self.rid,1,'Test')['nid'],'123')
            self.assertFalse(api.call_args_list[0].kwargs['save']);self.assertTrue(api.call_args_list[1].kwargs['save'])
            self.assertTrue(self.s.send_roadbook(self.rid,1,'Test')['duplicate']);self.assertEqual(api.call_count,2)
        with self.db() as c:
            self.assertEqual(c.execute('SELECT raw FROM planned_route_originals').fetchone()[0],RAW)
            c.execute("UPDATE planned_routes SET name='Renamed' WHERE id=?",(self.rid,))
        self.assertEqual(self.s.roadbook_status(self.rid)['state'],'sent')
        with self.db() as c:
            row=c.execute('SELECT geometry,overview FROM planned_route_revisions').fetchone();points=json.loads(row[0]);points[0][-1][0]=40.002
            c.execute('INSERT INTO planned_route_revisions VALUES (?,?,?,?)',(self.rid,2,json.dumps(points),row[1]));c.execute('UPDATE planned_routes SET revision=2 WHERE id=?',(self.rid,))
        self.assertEqual(self.s.roadbook_status(self.rid)['state'],'modified')
    def test_uncertain_save_blocks_retry(self):
        with patch.object(client,'roadbook_gpx',side_effect=[{},TimeoutError()]) as api:
            with self.assertRaises(TimeoutError):self.s.send_roadbook(self.rid,1,'Test')
            self.assertEqual(self.s.roadbook_status(self.rid)['state'],'uncertain')
            with self.assertRaises(ValueError):self.s.send_roadbook(self.rid,1,'Test')
            self.assertEqual(api.call_count,2)
    def test_preview_failure_safe_to_retry(self):
        with patch.object(client,'roadbook_gpx',side_effect=RuntimeError()) as api:
            with self.assertRaises(RuntimeError):self.s.send_roadbook(self.rid,1,'Test')
            api.assert_called_once()
        self.assertEqual(self.s.roadbook_status(self.rid)['state'],'ready')
    def test_stale_revision(self):
        with patch.object(client,'roadbook_gpx') as api:
            with self.assertRaises(ValueError):self.s.send_roadbook(self.rid,2,'Test')
            api.assert_not_called()
    def test_protocol_no_retry(self):
        with patch.object(client._opener,'open',side_effect=TimeoutError()) as op:
            with self.assertRaises(TimeoutError):client.roadbook_gpx('uid','token','2',RAW,save=True)
            op.assert_called_once();req=op.call_args.args[0];self.assertTrue(req.full_url.endswith('/gpx/save'));self.assertEqual(req.data,RAW)
