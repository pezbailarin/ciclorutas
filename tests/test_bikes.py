import sqlite3
import unittest
import bikes

class BicycleTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.db.row_factory=sqlite3.Row
        self.addCleanup(self.db.close);bikes.init(self.db)
        self.a=bikes.save(self.db,{'name':'Gravel','is_default':True})
        self.b=bikes.save(self.db,{'name':'MTB','color':'#123456'})
    def test_sensor_matching_and_conflict(self):
        keys=bikes.sensor_keys([('device_info',{'source_type':1,'device_type':123,'ant_device_number':100,'ant_transmission_type':1}),('device_info',{'source_type':1,'device_type':120,'ant_device_number':9,'ant_transmission_type':1})])
        self.assertEqual(keys,['ant:123:100:1'])
        self.assertEqual(bikes.automatic(keys,{keys[0]:self.b},self.a),(self.b,'sensor'))
        self.assertEqual(bikes.automatic(['x','y'],{'x':self.a,'y':self.b},self.a),(None,'conflict'))
    def test_default_and_manual_persistence(self):
        r={'id':'r','sensors':[]};bikes.annotate(self.db,[r]);self.assertEqual(r['bike_id'],self.a)
        bikes.assign(self.db,'r',self.b);bikes.annotate(self.db,[r]);self.assertEqual(r['bike_id'],self.b)
        bikes.assign(self.db,'r',None);bikes.annotate(self.db,[r]);self.assertIsNone(r['bike_id'])
    def test_migration_and_validation(self):
        bikes.init(self.db);self.assertEqual(len(bikes.get_bikes(self.db)),2)
        with self.assertRaises(ValueError):bikes.save(self.db,{'name':'','color':'invalid'})
    def test_archive_excludes_sensor_rule(self):
        self.db.execute('INSERT INTO bike_sensors VALUES (?,?)',('ant:123:100:1',self.b))
        self.assertEqual(bikes.rules(self.db)['ant:123:100:1'],self.b)
        bikes.save(self.db,{'name':'MTB','archived':True},self.b)
        self.assertEqual(bikes.rules(self.db),{})

    def test_conflict_requires_manual_and_sensor_change_preserves_history(self):
        a='ant:122:100:1'; b='ant:123:200:1'
        self.db.executemany('INSERT INTO bike_sensors VALUES (?,?)',[(a,self.a),(b,self.b)])
        old={'id':'old','sensors':[a]}; conflict={'id':'conflict','sensors':[a,b]}
        bikes.annotate(self.db,[old,conflict]); self.assertEqual(conflict['bike_source'],'conflict')
        self.db.execute('UPDATE bike_sensors SET bike_id=? WHERE sensor=?',(self.b,a))
        bikes.annotate(self.db,[old,conflict]); self.assertEqual(old['bike_id'],self.a); self.assertIsNone(conflict['bike_id'])
        bikes.assign(self.db,'conflict',self.b); bikes.annotate(self.db,[conflict]); self.assertEqual(conflict['bike_id'],self.b)

    def test_new_fields_and_history_migration(self):
        bikes.save(self.db,{'name':'Gravel','weight':9.75,'chainrings':'46/30','cassette':'11-13-34','rear_etrto':'40-622','rear_mount':'Tubeless'},self.a)
        row=next(x for x in bikes.get_bikes(self.db) if x['id']==self.a)
        self.assertEqual((row['weight'],row['rear_etrto']),(9.75,'40-622'))
        self.db.execute("INSERT INTO bike_history(id,bike_id,date,item,price) VALUES ('h',?,'2026-01-01','Cadena',20)",(self.a,))
        self.assertEqual(self.db.execute("SELECT type FROM bike_history WHERE id='h'").fetchone()[0],'Otros')
        with self.assertRaises(ValueError): bikes.save(self.db,{'name':'Gravel','rear_etrto':'bad'},self.a)

    def test_self_sealing_mount_and_legacy_fields(self):
        bikes.save(self.db,{'name':'Gravel','initial_km':100,'initial_date':'2025-01-01','front_mount':'Cámara','rear_circumference':2200},self.a)
        bikes.save(self.db,{'name':'Gravel','front_mount':'Cámara con autosellante','rear_mount':'Tubeless','front_brand':'Continental Terra Trail','front_model':''},self.a)
        row=next(x for x in bikes.get_bikes(self.db) if x['id']==self.a)
        self.assertEqual(row['front_mount'],'Cámara con autosellante')
        self.assertEqual((row['initial_km'],row['initial_date'],row['rear_circumference']),(100,'2025-01-01',2200))
