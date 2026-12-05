"""Planner storage and geometry regressions, runnable without Flask or Docker."""
import contextlib
import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import planned_gpx as gpx
import planned_routes as planner
import backup_tools

GPX=b'''<?xml version="1.0" encoding="UTF-8"?>
<gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1"><trk><name>Test gravel</name><desc>Test original</desc><trkseg>
<trkpt lat="40" lon="0"><ele>20</ele><time>2026-01-01T10:00:00Z</time></trkpt><trkpt lat="40.001" lon="0"><ele>25</ele></trkpt>
</trkseg><trkseg><trkpt lat="41" lon="0"><ele>100</ele></trkpt><trkpt lat="41.001" lon="0"><ele>96</ele></trkpt></trkseg></trk></gpx>'''

class PlannedGPXTests(unittest.TestCase):
    def test_automatic_repair_preserves_geometry_and_metadata(self):
        data=planner.edit_geometry({'segments':[[[40,0,10],[40.0001,0,None],[40.0002,0,20],[40.01,0,None]]]})
        data.update(name='Original',description='Texto')
        with patch('planned_elevation.sample_dem',return_value=35):
            fixed=planner.repair_geometry(data)
        self.assertTrue(fixed['alt_complete'])
        self.assertEqual([p[2] for p in fixed['segments'][0]],[10,15,20,35])
        self.assertEqual([p[:2] for p in fixed['segments'][0]],[p[:2] for p in data['segments'][0]])
        self.assertEqual(fixed['distance'],data['distance'])
        self.assertEqual((fixed['name'],fixed['description']),('Original','Texto'))
        self.assertIsNone(data['segments'][0][1][2])

    def test_automatic_repair_all_missing_or_unavailable(self):
        data=planner.edit_geometry({'segments':[[[40,0,None],[40.01,0,None]]]})
        with patch('planned_elevation.sample_dem',return_value=None):
            self.assertIs(planner.repair_geometry(data),data)
        with patch('planned_elevation.sample_dem',return_value=45):
            fixed=planner.repair_geometry(data)
        self.assertTrue(fixed['alt_complete'])
        self.assertEqual([p[2] for p in fixed['segments'][0]],[45,45])

    def test_distance_and_elevation_respect_segments(self):
        r=gpx.parse(GPX,'test.gpx')
        self.assertAlmostEqual(r['distance'],222.39,places=1)
        self.assertEqual((r['ascent'],r['descent'],r['alt_min'],r['alt_max']),(5,4,20,100))
        self.assertEqual(r['segments'][0][-1][3],r['segments'][1][0][3])
        self.assertEqual(r['point_count'],4)
        self.assertEqual(r['name'],'Test gravel')
        self.assertFalse(r['circular'])
        self.assertTrue(r['alt_complete'])

    def test_route_points_and_missing_altitude(self):
        raw=b'<gpx version="1.0"><rte><rtept lat="40" lon="0"/><rtept lat="40.001" lon="0"/></rte></gpx>'
        r=gpx.parse(raw,'route.gpx'); self.assertEqual(r['name'],'route')
        self.assertIsNone(r['ascent']);self.assertIsNone(r['descent']);self.assertIsNone(r['alt_min']);self.assertFalse(r['alt_complete'])
        self.assertGreater(r['distance'],100)
        partial=gpx.parse(GPX.replace(b'<ele>25</ele>',b''),'partial.gpx')
        self.assertFalse(partial['alt_complete']);self.assertIsNone(partial['ascent']);self.assertEqual(partial['alt_max'],100)

    def test_roundtrip_geometry_and_description(self):
        r=gpx.parse(GPX,'test.gpx'); raw=gpx.export('Nuevo & <nombre>','descripción',r['segments']); back=gpx.parse(raw,'new.gpx')
        self.assertEqual(back['segments'],r['segments']); self.assertEqual(back['name'],'Nuevo & <nombre>');self.assertEqual(back['description'],'descripción')
        self.assertNotIn(b'<time>',raw)
        self.assertEqual(len(back['segments']),2)

    def test_invalid_inputs(self):
        for raw in (b'',b'<gpx',b'<tcx/>',b'<gpx version="2.0"/>',b'<!DOCTYPE gpx [<!ENTITY x "a">]><gpx/>',GPX.replace(b'lat="40"',b'lat="nan"'),GPX.replace(b'lon="0"',b'lon="181"'),b'<gpx><trk/><rte/></gpx>',b'<gpx><rte><rtept lat="40" lon="0"/></rte></gpx>'):
            with self.subTest(raw=raw[:60]),self.assertRaises(ValueError):gpx.parse(raw,'bad.gpx')
        with patch.object(gpx,'MAX_ACTIVITY_MESSAGES',3),self.assertRaises(ValueError):gpx.parse(GPX,'too-many.gpx')

    def test_circular_detection_and_overview(self):
        r=gpx.parse(b'<gpx><rte><rtept lat="40" lon="0"/><rtept lat="40.01" lon="0"/><rtept lat="40" lon="0"/></rte></gpx>','route.gpx')
        self.assertTrue(r['circular']);self.assertEqual(gpx.overview(r['segments'],2)[0][-1],[40,0]);self.assertEqual(gpx.overview(r['segments'],2)[0][0],[40,0])

class PlannedStorageTests(unittest.TestCase):
    def setUp(self):
        self.conn=sqlite3.connect(':memory:');self.conn.row_factory=sqlite3.Row;self.addCleanup(self.conn.close);planner.init(self.conn)

    def test_saved_elevation_repair_preserves_original_and_revision(self):
        rid=planner.insert(self.conn,GPX,'original.gpx',gpx.parse(GPX,'original.gpx'))['id']
        parsed=planner.edit_geometry({'segments':[[[40,0,20],[40.002,0,None]]]})
        planner.revise(self.conn,rid,1,parsed)
        self.conn.commit()
        @contextlib.contextmanager
        def db():
            with self.conn: yield self.conn
        with patch('planned_elevation.sample_dem',return_value=30):
            result,status=planner.repair_saved_elevations(db,rid,2)
            self.assertEqual((status,result['filled'],result['remaining'],result['revision']),(200,1,0,3))
            self.assertEqual(planner.repair_saved_elevations(db,rid,2)[1],409)
            self.assertEqual(planner.repair_saved_elevations(db,rid,3)[0]['filled'],0)
        self.assertEqual(self.conn.execute('SELECT raw FROM planned_route_originals').fetchone()[0],GPX)
        self.assertEqual(self.conn.execute('SELECT count(*) FROM planned_route_revisions').fetchone()[0],3)
        geometry=json.loads(self.conn.execute('SELECT geometry FROM planned_route_revisions WHERE revision=3').fetchone()[0])
        self.assertEqual([p[:3] for p in geometry[0]],[[40,0,20],[40.002,0,30]])
        self.conn.execute('UPDATE planned_routes SET deleted=1 WHERE id=?',(rid,))
        self.assertEqual(planner.repair_saved_elevations(db,rid,3)[1],409)

    def test_activity_copy_pois_and_geometry(self):
        body={'name':'Copia','modality':'Gravel','description':'Nota','segments':[[[40,0,20],[40.001,0,25]]],'pois':[{'lat':40,'lon':0,'name':'Fuente','note':'Agua','category':'water'}]}
        result=planner.create_manual(self.conn,body,planner.edit_geometry(body))
        poi=self.conn.execute('SELECT * FROM planned_pois').fetchone()
        self.assertEqual((poi['route_id'],poi['name'],poi['note'],poi['category']),(result['id'],'Fuente','Agua','water'))
        self.assertEqual([p[:3] for p in json.loads(self.conn.execute('SELECT geometry FROM planned_route_revisions').fetchone()[0])[0]],body['segments'][0])

    def test_activity_reconversion_replaces_trash_but_keeps_active_copies(self):
        body={'activity_copy':True,'name':'Copia','segments':[[[40,0,20],[40.001,0,25]]], 'pois':[{'lat':40,'lon':0,'name':'Fuente','category':'water'}]}
        parsed=planner.edit_geometry(body)
        with self.conn:
            old=planner.create_manual(self.conn,body,parsed)['id']
            active=planner.create_manual(self.conn,body,parsed)['id']
            self.conn.execute('UPDATE planned_routes SET deleted=1 WHERE id=?',(old,))
        with self.assertRaises(ValueError):
            with self.conn:
                planner.create_manual(self.conn,{**body,'pois':[{'lat':999,'lon':0}]},parsed)
        self.assertEqual(self.conn.execute('SELECT deleted FROM planned_routes WHERE id=?',(old,)).fetchone()[0],1)
        with self.conn:
            result=planner.create_manual(self.conn,body,parsed)
        self.assertFalse(result['duplicate'])
        self.assertNotIn(result['id'],(old,active))
        self.assertEqual({r[0] for r in self.conn.execute('SELECT id FROM planned_routes')},{active,result['id']})
        for table in ('planned_route_originals','planned_route_revisions','planned_activity_links','planned_pois'):
            self.assertEqual(self.conn.execute('SELECT count(*) FROM '+table+' WHERE route_id=?',(old,)).fetchone()[0],0)
        self.assertEqual(self.conn.execute('SELECT count(*) FROM planned_pois WHERE route_id=?',(result['id'],)).fetchone()[0],1)
        with self.conn:
            self.assertTrue(planner.create_manual(self.conn,{**body,'activity_copy':False},parsed)['duplicate'])

    def test_import_duplicate_and_original_immutable(self):
        with self.conn:
            rid=planner.insert(self.conn,GPX,'original.gpx',gpx.parse(GPX,'original.gpx'),'Gravel')['id']
            duplicate=planner.insert(self.conn,GPX,'renamed.gpx',gpx.parse(GPX,'renamed.gpx'))
            self.assertEqual(duplicate,dict(id=rid,duplicate=True,deleted=False))
            r=planner.row_dict(self.conn.execute('SELECT '+planner.FIELDS+' FROM planned_routes').fetchone())
            self.assertEqual(r['revision'],1);self.assertEqual(r['modality'],'Gravel');self.assertFalse(r['favorite']);self.assertEqual(r['tags'],[])
            self.conn.execute('UPDATE planned_routes SET name=?,deleted=1 WHERE id=?',('Edited',rid))
            self.assertTrue(planner.insert(self.conn,GPX,'again.gpx',gpx.parse(GPX,'again.gpx'))['deleted'])
            raw,digest=self.conn.execute('SELECT raw,digest FROM planned_route_originals').fetchone()
            self.assertEqual(raw,GPX);self.assertEqual(digest,hashlib.sha256(GPX).hexdigest())
            self.assertEqual(json.loads(self.conn.execute('SELECT geometry FROM planned_route_revisions').fetchone()[0]),gpx.parse(GPX,'test.gpx')['segments'])

    def test_geometry_revisions_preserve_original(self):
        rid=planner.insert(self.conn,GPX,'original.gpx',gpx.parse(GPX,'original.gpx'))['id']
        changed=planner.edit_geometry({'segments':[[[40,0,20],[40.002,0,None]]]})
        result,status=planner.revise(self.conn,rid,1,changed)
        self.assertEqual(status,200);self.assertEqual(result['revision'],2)
        self.assertEqual(planner.revise(self.conn,rid,1,changed)[1],409)
        self.assertEqual(self.conn.execute('SELECT raw FROM planned_route_originals').fetchone()[0],GPX)
        self.assertEqual(self.conn.execute('SELECT count(*) FROM planned_route_revisions').fetchone()[0],2)
        self.assertIsNone(self.conn.execute('SELECT ascent FROM planned_routes').fetchone()[0])
        with self.assertRaises(ValueError):planner.edit_geometry({'segments':[[[91,0,None],[40,0,None]]]})

    def test_duplicate_original_and_edited_variant_independent(self):
        rid=planner.insert(self.conn,GPX,'original.gpx',gpx.parse(GPX,'original.gpx'),'Gravel')['id']
        self.conn.execute('UPDATE planned_routes SET favorite=1,tags=? WHERE id=?',(json.dumps(['Costa']),rid))
        snapshot=[tuple(r) for r in self.conn.execute('SELECT * FROM planned_routes WHERE id=?',(rid,))]
        draft=planner.edit_geometry({'segments':[[[40,0,20],[40.004,0,None]]]})
        copy,status=planner.duplicate_route(self.conn,rid,{'name':'Desde casa','revision':1},draft)
        self.assertEqual(status,201);self.assertEqual(copy['revision'],2);cid=copy['id'];self.assertNotEqual(cid,rid)
        self.assertEqual([tuple(r) for r in self.conn.execute('SELECT * FROM planned_routes WHERE id=?',(rid,))],snapshot)
        r=planner.row_dict(self.conn.execute('SELECT '+planner.FIELDS+' FROM planned_routes WHERE id=?',(cid,)).fetchone())
        self.assertEqual((r['name'],r['description'],r['modality'],r['tags'],r['favorite']),('Desde casa','Test original','Gravel',['Costa'],True))
        self.assertEqual(r['distance'],draft['distance']);self.assertEqual(self.conn.execute('SELECT raw FROM planned_route_originals WHERE route_id=?',(cid,)).fetchone()[0],GPX)
        self.assertEqual(json.loads(self.conn.execute('SELECT geometry FROM planned_route_revisions WHERE route_id=? AND revision=2',(cid,)).fetchone()[0]),draft['segments'])
        direct,status=planner.duplicate_route(self.conn,cid,{'name':'Otra variante','revision':2})
        self.assertEqual(status,201);self.assertEqual(direct['revision'],2)
        self.assertEqual(planner.duplicate_route(self.conn,cid,{'name':'Antigua','revision':1})[1],409)
        unedited,status=planner.duplicate_route(self.conn,rid,{'name':'Copia exacta','revision':1})
        self.assertEqual(status,201);self.assertEqual(unedited['revision'],1)
        self.conn.execute('UPDATE planned_routes SET deleted=1 WHERE id=?',(rid,))
        self.assertFalse(planner.insert(self.conn,GPX,'again.gpx',gpx.parse(GPX,'again.gpx'))['deleted'])
        for table in ('planned_route_originals','planned_route_revisions'): self.conn.execute('DELETE FROM '+table+' WHERE route_id=?',(rid,))
        self.conn.execute('DELETE FROM planned_routes WHERE id=?',(rid,))
        self.assertEqual(self.conn.execute('SELECT raw FROM planned_route_originals WHERE route_id=?',(cid,)).fetchone()[0],GPX)

    def test_legacy_unique_digest_migration(self):
        self.conn.execute('DROP TABLE planned_route_originals')
        self.conn.execute('CREATE TABLE planned_route_originals (route_id TEXT PRIMARY KEY,filename TEXT NOT NULL,digest TEXT NOT NULL UNIQUE,raw BLOB NOT NULL)')
        rid=planner.insert(self.conn,GPX,'legacy.gpx',gpx.parse(GPX,'legacy.gpx'))['id']
        before=tuple(self.conn.execute('SELECT * FROM planned_route_originals').fetchone())
        planner.init(self.conn);planner.init(self.conn)
        self.assertEqual(tuple(self.conn.execute('SELECT * FROM planned_route_originals').fetchone()),before)
        result,status=planner.duplicate_route(self.conn,rid,{'name':'Copia','revision':1})
        self.assertEqual(status,201);self.assertEqual(self.conn.execute('SELECT count(*) FROM planned_route_originals').fetchone()[0],2)

    def test_metadata_validation(self):
        defaults={'name':'Ruta','description':'','modality':'Gravel','favorite':False,'tags':[]}
        m=planner.metadata({'name':' Ruta editada ','favorite':True,'tags':['Costa',' Costa ','Vía verde']},defaults)
        self.assertEqual(m['name'],'Ruta editada');self.assertEqual(m['tags'],['Costa','Vía verde']);self.assertTrue(m['favorite'])
        for bad in ({'name':''},{'name':123},{'modality':'Auto'},{'favorite':1},{'tags':'a'},{'tags':[1]},{'tags':['a'*61]},{'description':'\x00'},{'name':'\ud800'}):
            with self.subTest(bad=bad),self.assertRaises(ValueError):planner.metadata(bad,defaults)

    def test_demo_examples_only_in_supplied_connection(self):
        planner.seed(self.conn)
        self.assertEqual(self.conn.execute('SELECT count(*) FROM planned_routes').fetchone()[0],3)
        for raw, in self.conn.execute('SELECT raw FROM planned_route_originals'):
            self.assertNotIn(b'<time>',raw)
            self.assertTrue(all(p[0]>42 for seg in gpx.parse(raw,'demo.gpx')['segments'] for p in seg))
        with contextlib.closing(sqlite3.connect(':memory:')) as other:
            planner.init(other);self.assertEqual(other.execute('SELECT count(*) FROM planned_routes').fetchone()[0],0)

    def test_backup_contains_catalogue_and_original_in_trash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);data=root/'data';backups=root/'backups';(data/'photos').mkdir(parents=True);backups.mkdir()
            with contextlib.closing(sqlite3.connect(data/'map.sqlite')) as db,db:
                db.row_factory=sqlite3.Row;db.execute('CREATE TABLE poi (photo TEXT)');planner.init(db)
                rid=planner.insert(db,GPX,'original.gpx',gpx.parse(GPX,'original.gpx'))['id'];db.execute('UPDATE planned_routes SET deleted=1 WHERE id=?',(rid,));db.execute('INSERT INTO planned_activity_links VALUES (?,?)',(rid,'activity-test'))
            with patch.multiple(backup_tools,ROOT=root,DATA=data,BACKUPS=backups),patch.dict('os.environ',{'BACKUP_EXTERNAL_MOUNT':'','BACKUP_EXTERNAL_DIR':''}):
                backup_tools.backup();archive=next(backups.glob(backup_tools.PATTERN));dest=root/'restored';dest.mkdir();backup_tools.verify_extract(archive,dest)
            with contextlib.closing(sqlite3.connect(dest/'data/map.sqlite')) as db:
                self.assertEqual(db.execute('SELECT id,deleted FROM planned_routes').fetchone(),(rid,1));self.assertEqual(db.execute('SELECT raw FROM planned_route_originals').fetchone()[0],GPX);self.assertEqual(db.execute('SELECT count(*) FROM planned_route_revisions').fetchone()[0],1);self.assertEqual(db.execute('SELECT activity_id FROM planned_activity_links').fetchone()[0],'activity-test')
            self.assertFalse((dest/'data/imports').exists())

if __name__=='__main__':unittest.main()
