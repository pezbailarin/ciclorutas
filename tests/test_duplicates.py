"""Synthetic duplicate fixtures only. No private routes in the distribution."""
import datetime as dt
import itertools
from pathlib import Path
import sqlite3
import tempfile
import unittest
from activity_xml import read_xml
import bikes
import duplicates

START=dt.datetime(2025,8,1,15,tzinfo=dt.timezone.utc)

def track(first=0,last=3600,step=5,shift=0,offset=0,hr=False,timed=True,alt=True):
    messages=[]
    for i in range(first,last+1,step):
        messages.append(('record',dict(timestamp=START+dt.timedelta(seconds=i+shift) if timed else None,position_lat=round((40+i*.00002+offset)*2**31/180),position_long=round((-0.2+i*.00001)*2**31/180),altitude=20+i/500 if alt else None,speed=4.5 if alt else None,distance=(i-first)*4.5,heart_rate=130+i%17 if hr else None)))
    messages.append(('session',dict(start_time=messages[0][1]['timestamp'],total_timer_time=last-first,total_elapsed_time=last-first,total_distance=(last-first)*4.5)))
    return tuple(messages)

class DetectorTests(unittest.TestCase):
    def compare(self,a,b):
        return duplicates.compare(duplicates.reduce_track(duplicates.fingerprint(a)),duplicates.reduce_track(duplicates.fingerprint(b)))
    def test_equivalent_and_partial(self):
        a=track(last=7200)
        self.assertEqual(self.compare(a,track(last=7200,step=3))['level'],'alta')
        result=self.compare(a,track(first=2700,last=7000,step=7))
        self.assertEqual(result['level'],'parcial'); self.assertEqual(result['overlap_b'],100.)
        self.assertEqual(result['time_difference'],2700)
    def test_same_track_other_day_and_different_track(self):
        self.assertIsNone(self.compare(track(),track(shift=86400)))
        self.assertIsNone(self.compare(track(),track(offset=.02)))
    def test_no_date_is_never_high_confidence(self):
        self.assertEqual(self.compare(track(),track(timed=False))['level'],'sin fecha')
        self.assertIsNone(self.compare(track(),track(timed=False,offset=.02)))
    def test_reverse_direction_not_duplicate(self):
        a=track(); b=[]; gps=list(reversed([r for k,r in a if k=='record']))
        for (k,r),other in zip(a,gps): b.append((k,dict(r,position_lat=other['position_lat'],position_long=other['position_long'])))
        self.assertIsNone(self.compare(a,b))
    def test_all_24_orders_and_no_invented_outside_overlap(self):
        a=track(step=2); b=track(step=2); c=track(step=2); d=track(first=900,last=2800,step=4,hr=True,alt=False)
        sources=[('fit',Path('a.fit'),a),('gpx',Path('a.gpx'),b),('tcx',Path('a.tcx'),c),('hr',Path('b.tcx'),d)]
        expected=None
        for order in itertools.permutations(sources):
            result,prov=duplicates.combine(order)
            if expected is None: expected=(result,prov)
            self.assertEqual((result,prov),expected)
            self.assertEqual(prov['primary'],'fit'); self.assertEqual(prov['heart_rate'],'hr')
            records=[r for k,r in result if k=='record']; session=next(r for k,r in result if k=='session')
            self.assertEqual(session['total_distance'],16200)
            self.assertIsNone(records[0]['heart_rate']); self.assertIsNone(records[-1]['heart_rate'])
            self.assertIsNotNone(records[500]['heart_rate'])
            self.assertTrue(all(r['heart_rate'] is None for k,r in a if k=='record'))
    def test_sensor_samples_without_gps_and_tcx_native_summary(self):
        xml='''<TrainingCenterDatabase><Activities><Activity><Id>2025-08-01T15:00:00Z</Id><Lap><TotalTimeSeconds>5</TotalTimeSeconds><DistanceMeters>123</DistanceMeters><Calories>42</Calories><Track><Trackpoint><Time>2025-08-01T15:00:00Z</Time><Position><LatitudeDegrees>40</LatitudeDegrees><LongitudeDegrees>0</LongitudeDegrees></Position></Trackpoint><Trackpoint><Time>2025-08-01T15:00:05Z</Time><HeartRateBpm><Value>137</Value></HeartRateBpm></Trackpoint><Trackpoint><Time>2025-08-01T15:00:10Z</Time><Position><LatitudeDegrees>40.001</LatitudeDegrees><LongitudeDegrees>0</LongitudeDegrees></Position></Trackpoint></Track></Lap></Activity></Activities></TrainingCenterDatabase>'''
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.tcx'; p.write_text(xml); result=read_xml(p)
        self.assertEqual(result[1][1]['heart_rate'],137); self.assertIsNone(result[1][1]['position_lat'])
        self.assertEqual(result[-1][1]['total_distance'],123); self.assertEqual(result[-1][1]['total_timer_time'],5); self.assertEqual(result[-1][1]['total_calories'],42)

class MetadataTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.db.row_factory=sqlite3.Row;self.addCleanup(self.db.close)
        self.db.executescript('''
        CREATE TABLE route_names(id TEXT PRIMARY KEY,name TEXT);
        CREATE TABLE route_notes(id TEXT PRIMARY KEY,note TEXT);
        CREATE TABLE route_bikes(id TEXT PRIMARY KEY,bike_id TEXT,source TEXT);
        CREATE TABLE route_added(id TEXT PRIMARY KEY,added REAL);
        CREATE TABLE personalized_routes(id TEXT PRIMARY KEY);
        CREATE TABLE poi(id TEXT PRIMARY KEY,route TEXT,photo TEXT);
        CREATE TABLE immich_imports(asset TEXT PRIMARY KEY,route TEXT,poi TEXT);
        CREATE TABLE hidden_routes(id TEXT PRIMARY KEY);
        CREATE TABLE activity_sources(member TEXT PRIMARY KEY,canonical TEXT,snapshot TEXT,sequence INTEGER);
        CREATE TABLE duplicate_candidates(a TEXT,b TEXT,payload TEXT);
        INSERT INTO route_names VALUES ('a','Original'),('b','Nombre alternativo');
        INSERT INTO route_notes VALUES ('a','Primera nota'),('b','Segunda nota');
        INSERT INTO route_bikes VALUES ('a','one','manual'),('b','two','manual');
        INSERT INTO route_added VALUES ('a',2),('b',1);
        INSERT INTO personalized_routes VALUES ('a'),('b');
        INSERT INTO poi VALUES ('p1','a','photo1.jpg'),('p2','b','photo2.jpg');
        INSERT INTO immich_imports VALUES ('asset','b','p2');
        INSERT INTO duplicate_candidates VALUES ('a','b','{}');
        ''')
    def test_conflict_does_not_change_anything(self):
        before=list(self.db.iterdump())
        with self.assertRaises(duplicates.BikeConflict): duplicates.merge_metadata(self.db,'a','b')
        self.assertEqual(list(self.db.iterdump()),before)
    def test_merge_and_undo_preserve_metadata(self):
        before_a=duplicates.metadata(self.db,'a'); before_b=duplicates.metadata(self.db,'b')
        with self.db: duplicates.merge_metadata(self.db,'a','b','b')
        self.assertEqual(duplicates.metadata(self.db,'a')['route_notes'],['Primera nota\n\nSegunda nota'])
        self.assertEqual(duplicates.metadata(self.db,'a')['route_bikes'],['two','manual'])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM poi WHERE route='a'").fetchone()[0],2)
        self.assertEqual(self.db.execute("SELECT route FROM immich_imports").fetchone()[0],'a')
        row=self.db.execute('SELECT * FROM activity_sources').fetchone()
        with self.db: duplicates.undo_metadata(self.db,'a',row)
        self.assertEqual(duplicates.metadata(self.db,'a'),before_a);self.assertEqual(duplicates.metadata(self.db,'b'),before_b)
        self.assertEqual(self.db.execute("SELECT photo FROM poi WHERE route='b'").fetchone()[0],'photo2.jpg')
        self.assertEqual(self.db.execute("SELECT route FROM immich_imports").fetchone()[0],'b')
    def test_undo_preserves_new_edits(self):
        with self.db: duplicates.merge_metadata(self.db,'a','b','a')
        self.db.execute("UPDATE route_notes SET note='Edited after merge' WHERE id='a'")
        self.db.execute("INSERT INTO poi VALUES ('new','a','new.jpg')")
        row=self.db.execute('SELECT * FROM activity_sources').fetchone()
        with self.db: duplicates.undo_metadata(self.db,'a',row)
        self.assertEqual(duplicates.metadata(self.db,'a')['route_notes'],['Edited after merge'])
        self.assertEqual(self.db.execute("SELECT route FROM poi WHERE id='new'").fetchone()[0],'a')
        self.assertEqual(self.db.execute("SELECT route FROM poi WHERE id='p2'").fetchone()[0],'b')
    def test_sqlite_rollback(self):
        before=list(self.db.iterdump())
        with self.assertRaises(RuntimeError):
            with self.db:
                duplicates.merge_metadata(self.db,'a','b','a')
                raise RuntimeError('simulated failure')
        self.assertEqual(list(self.db.iterdump()),before)

class TyreTests(unittest.TestCase):
    def test_commercial_size_normalized(self):
        conn=sqlite3.connect(':memory:');conn.row_factory=sqlite3.Row;self.addCleanup(conn.close);bikes.init(conn)
        for value in ('700C x 45','700×45C','700x45','45-622'):
            bid=bikes.save(conn,{'name':value,'front_etrto':value,'rear_etrto':value})
            row=conn.execute('SELECT * FROM bikes WHERE id=?',(bid,)).fetchone()
            self.assertEqual((row['front_etrto'],row['rear_etrto']),('45-622','45-622'))

class PausesAndGroupsTests(unittest.TestCase):
    setUp=MetadataTests.setUp
    def test_group_join_and_undo_restores_both_groups(self):
        self.db.executescript("""
        INSERT INTO route_names VALUES ('c','Third'),('d','Fourth');
        INSERT INTO route_notes VALUES ('c','Third note'),('d','Fourth note');
        INSERT INTO poi VALUES ('p3','c','photo3.jpg'),('p4','d','photo4.jpg');
        INSERT INTO immich_imports VALUES ('asset2','d','p4');
        """)
        original={i:duplicates.metadata(self.db,i) for i in 'abcd'}
        with self.db:
            duplicates.merge_metadata(self.db,'a','b','a')
            duplicates.merge_metadata(self.db,'c','d')
        groups_before=list(self.db.execute('SELECT member,canonical,snapshot,sequence FROM activity_sources ORDER BY sequence'))
        with self.db: duplicates.merge_metadata(self.db,'a','c')
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM activity_sources WHERE canonical='a'").fetchone()[0],3)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM poi WHERE route='a'").fetchone()[0],4)
        with self.db: duplicates.undo_metadata(self.db,'a',self.db.execute("SELECT * FROM activity_sources WHERE canonical='a' ORDER BY sequence DESC LIMIT 1").fetchone())
        self.assertEqual(list(self.db.execute('SELECT member,canonical,snapshot,sequence FROM activity_sources ORDER BY sequence')),groups_before)
        self.assertEqual(self.db.execute("SELECT route FROM immich_imports WHERE asset='asset2'").fetchone()[0],'c')
        for i in 'ac':
            with self.db: duplicates.undo_metadata(self.db,i,self.db.execute('SELECT * FROM activity_sources WHERE canonical=? ORDER BY sequence DESC LIMIT 1',(i,)).fetchone())
        self.assertEqual({i:duplicates.metadata(self.db,i) for i in 'abcd'},original)
        self.assertEqual(dict(self.db.execute('SELECT id,route FROM poi')),{'p1':'a','p2':'b','p3':'c','p4':'d'})
    def test_components_not_transitive_merges(self):
        self.assertEqual(duplicates.candidate_clusters([('a','b'),('b','c')]),[{'ids':['a','b','c'],'complete':False}])
        self.assertEqual(duplicates.candidate_clusters([('a','b'),('b','c'),('a','c')]),[{'ids':['a','b','c'],'complete':True}])

class ClockTests(unittest.TestCase):
    def test_paused_clock_fallback_and_sensor_alignment(self):
        # Same route; primary preserves two long pauses, second compresses them.
        original=track(step=3,alt=True)
        primary=[]; secondary=[]
        for k,r in original:
            if k!='record': continue
            t=(r['timestamp']-START).total_seconds()
            primary.append((k,dict(r,timestamp=r['timestamp']+dt.timedelta(seconds=(240 if t>=600 else 0)+(360 if t>=1800 else 0)))))
            secondary.append((k,dict(r,heart_rate=100+int(t)//60,altitude=None,speed=None)))
        a,b=duplicates.reduce_track(duplicates.fingerprint(primary)),duplicates.reduce_track(duplicates.fingerprint(secondary))
        m=duplicates.compare(a,b)
        self.assertEqual(m['method'],'spatial'); self.assertEqual(m['level'],'posible')
        clock=duplicates.sensor_clock(primary,secondary); self.assertIsNotNone(clock)
        self.assertAlmostEqual(clock(START.timestamp()+2400),START.timestamp()+3000,delta=6)
        result,prov=duplicates.combine([('fit',Path('a.fit'),primary),('tcx',Path('b.tcx'),secondary)])
        r=next(r for k,r in result if k=='record' and r['timestamp']==START+dt.timedelta(seconds=3000))
        self.assertEqual(r['heart_rate'],140)
        self.assertFalse(any(START.timestamp()+600 < clock(START.timestamp()+i) < START.timestamp()+840 for i in range(590,610) if clock(START.timestamp()+i) is not None))
        shifted=[(k,dict(r,timestamp=r['timestamp']+dt.timedelta(days=1))) for k,r in secondary]
        self.assertIsNone(duplicates.compare(a,duplicates.reduce_track(duplicates.fingerprint(shifted))))
