"""Integration tests against Flask and fitdecode, with synthetic FIT data."""
import datetime as dt
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.parse
import uuid
import xml.etree.ElementTree as ET


def crc(data):
    result=0
    for byte in data:
        result ^= byte
        for _ in range(8):
            result=(result>>1)^ (0xA001 if result&1 else 0)
    return result


def make_fit(path, distance=1000):
    """Minimal FIT protocol file with record and session messages, valid CRC."""
    def definition(local,global_id,fields):
        return bytes([0x40|local,0,0])+struct.pack('<HB',global_id,len(fields))+b''.join(bytes(f) for f in fields)
    start=1100000000
    fields=[(253,4,0x86),(0,4,0x85),(1,4,0x85),(5,4,0x86),(2,2,0x84),(6,2,0x84),(3,1,0x02),(4,1,0x02),(13,1,0x01)]
    data=definition(0,20,fields)
    for i in range(3):
        data+=b'\x00'+struct.pack('<IiiIHHBBb',start+i*100,round((40.12345+i*.004)*2**31/180),round(-.23456*2**31/180),int(distance*100*i/2),2500+i*10,5000,120+i,70+i,15+i)
    data+=definition(1,18,[(2,4,0x86),(7,4,0x86),(8,4,0x86),(9,4,0x86),(5,1,0x00)])
    data+=b'\x01'+struct.pack('<IIIIB',start,200000,200000,distance*100,2)
    header=struct.pack('<BBHI4s',14,0x10,2100,len(data),b'.FIT')
    header+=struct.pack('<H',crc(header))
    raw=header+data
    path.write_bytes(raw+struct.pack('<H',crc(raw)))


class AppTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name)
        for name in ('data','fits','history'): (root/name).mkdir()
        self.root=root
        self.addCleanup(patch.stopall)
        patch.dict(os.environ, {'CICLORUTAS_DATA_DIR':str(root/'data'),'CICLORUTAS_FIT_DIR':str(root/'fits'),'CICLORUTAS_HISTORY_DIR':str(root/'history'),'CICLORUTAS_BACKGROUND':'0','CICLORUTAS_WEATHER':'0','IMMICH_URL':'','IMMICH_API_KEY':'','TZ':'Europe/Madrid'}).start()
        # Legacy schema before POI categories were introduced.
        with sqlite3.connect(root/'data/map.sqlite') as conn:
            conn.execute('CREATE TABLE poi (id TEXT PRIMARY KEY, route TEXT NOT NULL, lat REAL, lon REAL, name TEXT, note TEXT, photo TEXT)')
            conn.execute("INSERT INTO poi VALUES ('legacy','old-route',40,0,'old','preserved',NULL)")
        sys.modules.pop('app',None)
        self.addCleanup(sys.modules.pop,'app',None)
        self.m=importlib.import_module('app')
        self.m.app.config.update(TESTING=True, TEST_AUTH_BYPASS=True)
        self.client=self.m.app.test_client()
        self.path=root/'fits/test.fit'; make_fit(self.path)
        self.rid=hashlib.sha256(self.path.name.encode()).hexdigest()[:24]
        self.url='/api/routes/'+self.rid

    def poi(self, **extra):
        data={'route':self.rid,'lat':'40.12345','lon':'-0.23456','name':'Fuente','note':'Agua','category':'water',**extra}
        return self.client.post('/api/poi',data=data)

    def listing(self,trash=False):
        return self.client.get('/api/routes'+('?trash=1' if trash else '')).get_json()

    def test_statistics_revision_tracks_source_not_metadata(self):
        first=self.listing()[0]['statistics_revision']
        self.assertEqual(self.listing()[0]['statistics_revision'],first)
        self.assertEqual(self.client.put(self.url+'/name',json={'name':'Cambio'}).status_code,200)
        self.assertEqual(self.listing()[0]['statistics_revision'],first)
        make_fit(self.path, distance=2000)
        os.utime(self.path, ns=(self.path.stat().st_atime_ns,self.path.stat().st_mtime_ns+1000000000))
        self.assertNotEqual(self.listing()[0]['statistics_revision'],first)
        self.assertEqual(self.client.get(self.url).status_code,200)

    def test_catalogue_conditional_requests(self):
        for url in ('/api/routes', '/api/poi', '/api/planned-routes'):
            with self.subTest(url=url):
                first=self.client.get(url)
                self.assertEqual(first.status_code,200)
                tag=first.headers['ETag']
                self.assertTrue(tag.startswith('W/'))
                same=self.client.get(url,headers={'If-None-Match':tag,'Accept-Encoding':'gzip'})
                self.assertEqual(same.status_code,304)
                self.assertEqual(same.data,b'')
                self.assertEqual(same.headers['ETag'],tag)
                self.assertIn('no-store',same.headers['Cache-Control'])
                self.assertEqual(self.client.get(url+'?refresh=1',headers={'If-None-Match':tag}).status_code,200)
        before=self.client.get('/api/routes')
        self.assertEqual(self.client.put(self.url+'/name',json={'name':'Cambio remoto'}).status_code,200)
        changed=self.client.get('/api/routes',headers={'If-None-Match':before.headers['ETag']})
        self.assertEqual(changed.status_code,200)
        self.assertNotEqual(changed.headers['ETag'],before.headers['ETag'])
        self.assertEqual(changed.get_json()[0]['name'],'Cambio remoto')
        self.assertEqual(self.client.get('/api/routes?trash=1',headers={'If-None-Match':changed.headers['ETag']}).status_code,200)
        before=self.client.get('/api/poi')
        self.assertEqual(self.poi().status_code,200)
        self.assertEqual(self.client.get('/api/poi',headers={'If-None-Match':before.headers['ETag']}).status_code,200)
        from test_planned_routes import GPX
        before=self.client.get('/api/planned-routes')
        self.assertEqual(self.client.post('/api/planned-routes/import',data={'file':(io.BytesIO(GPX),'conditional.gpx')}).status_code,201)
        self.assertEqual(self.client.get('/api/planned-routes',headers={'If-None-Match':before.headers['ETag']}).status_code,200)

    def test_planner_api_and_activity_isolation(self):
        from test_planned_routes import GPX
        base='/api/planned-routes'
        before=self.listing(); records=self.client.get('/api/records').get_json()['results']; bikes=self.client.get('/api/bikes').get_json()
        def upload(filename, preview=False):
            return self.client.post(base+'/import',data={'file':(io.BytesIO(GPX),filename),'preview':'1' if preview else '0','modality':'Gravel'})
        preview=upload('original.gpx',True);self.assertEqual(preview.status_code,200);self.assertFalse(preview.get_json()['duplicate']);self.assertEqual(self.client.get(base).get_json(),[])
        res=upload('original.gpx');self.assertEqual(res.status_code,201);rid=res.get_json()['id'];url=base+'/'+rid
        self.assertTrue(upload('renamed.gpx').get_json()['duplicate']);self.assertEqual(len(self.client.get(base).get_json()),1)
        preview=upload('renamed.gpx',True);self.assertEqual(preview.status_code,200);self.assertTrue(preview.get_json()['duplicate']);self.assertFalse(preview.get_json()['deleted']);self.assertEqual(preview.get_json()['digest'],hashlib.sha256(GPX).hexdigest());self.assertNotIn('segments',preview.get_json())
        self.assertEqual(self.client.get(url+'/original').data,GPX)
        self.assertEqual(self.client.put(url,json={'name':'Editada','favorite':True,'tags':['Costa']}).status_code,200)
        detail=self.client.get(url).get_json();self.assertEqual(detail['name'],'Editada');self.assertEqual(detail['modality'],'Gravel');self.assertEqual(detail['revision'],1)
        self.assertEqual(self.client.get(url+'/original').data,GPX);self.assertIn(b'Editada',self.client.get(url+'/gpx').data)
        changed=[[[40,0,20],[40.002,0,25]]]
        self.assertEqual(self.client.put(url+'/geometry',json={'revision':1,'segments':changed}).status_code,200)
        self.assertIn(b'Editada',self.client.get(url+'/gpx').data);self.assertEqual(self.client.get(url+'/original').data,GPX)
        self.assertEqual(self.client.put(url+'/geometry',json={'revision':1,'segments':changed}).status_code,409)
        self.assertEqual(self.client.get(base+'/overview?ids='+rid).get_json()[0]['id'],rid)
        self.assertEqual(self.client.delete(url+'?purge=1').status_code,409)
        self.assertEqual(self.client.delete(url).status_code,200);self.assertEqual(self.client.get(base).get_json(),[]);self.assertEqual(self.client.get(base+'?trash=1').get_json()[0]['id'],rid)
        self.assertTrue(upload('renamed.gpx').get_json()['deleted']);self.assertEqual(self.client.get(url+'/original').data,GPX)
        self.assertEqual(self.client.put(url,json={'restore':True}).status_code,200);self.assertEqual(self.client.get(base).get_json()[0]['id'],rid)
        self.assertEqual(self.listing(),before);self.assertEqual(self.client.get('/api/records').get_json()['results'],records);self.assertEqual(self.client.get('/api/bikes').get_json(),bikes)
        self.assertNotIn(rid,self.m.all_route_files());self.assertEqual(self.client.get('/api/routes/'+rid).status_code,404)
        self.assertEqual(self.client.delete(url).status_code,200);self.assertEqual(self.client.delete(url+'?purge=1').status_code,200);self.assertEqual(self.client.get(url+'/original').status_code,404)
        with self.m.db() as conn:
            for table in ('planned_routes','planned_route_originals','planned_route_revisions'):self.assertEqual(conn.execute('SELECT count(*) FROM '+table).fetchone()[0],0)

    def test_planner_complete_elevation_api(self):
        base='/api/planned-routes'
        points=[[[40,0,10],[40.0001,0,None],[40.0002,0,20],[40.01,0,None]]]
        with patch('planned_elevation.sample_dem',return_value=None):
            res=self.client.post(base+'/create',json={'name':'Alturas','segments':points})
        self.assertEqual(res.status_code,201)
        url=base+'/'+res.get_json()['id']; original=self.client.get(url+'/original').data
        before=self.client.get(url).get_json()
        with patch('planned_elevation.sample_dem',return_value=35):
            res=self.client.post(url+'/elevations',json={'revision':1})
        self.assertEqual(res.status_code,200);self.assertEqual(res.get_json()['filled'],1)
        after=self.client.get(url).get_json()
        self.assertEqual(after['revision'],2);self.assertTrue(after['alt_complete'])
        self.assertEqual(after['distance'],before['distance']);self.assertEqual(after['segments'][0][0][2],10)
        self.assertEqual(after['segments'][0][-1][2],35)
        self.assertEqual(self.client.get(url+'/original').data,original)
        self.assertEqual(self.client.post(url+'/elevations',json={'revision':1}).status_code,409)
        res=self.client.post(url+'/elevations',json={'revision':2})
        self.assertEqual(res.get_json()['filled'],0)
        self.assertEqual(self.client.get(url).get_json()['revision'],2)

    def test_planner_exploration_api_and_links(self):
        base='/api/planned-routes'
        points=[[[40.12345+i*.004,-.23456,20] for i in range(3)]]
        res=self.client.post(base+'/create',json={'name':'Prevista','modality':'Gravel','segments':points})
        self.assertEqual(res.status_code,201);rid=res.get_json()['id'];url='/api/planner-exploration/'+rid
        self.assertEqual(self.client.get(url+'?revision=2').status_code,409)
        before=self.listing()
        data=self.client.get(url+'?revision=1').get_json()
        self.assertEqual(data['usable'],1);self.assertEqual(data['skipped'],0)
        self.assertIsNone(data['next_after']);self.assertGreater(len(data['known']),0)
        self.assertEqual(data['matches'][0]['id'],self.rid)
        self.assertGreater(data['matches'][0]['planned_pct'],95)
        self.assertEqual(self.client.get(url+'/links').get_json(),[])
        self.assertEqual(self.client.post(url+'/links',json={'activity_id':'invalid'}).status_code,400)
        linked=self.client.post(url+'/links',json={'activity_id':self.rid})
        self.assertEqual(linked.status_code,200);self.assertEqual(linked.get_json(),[{'id':self.rid,'available':True}])
        self.assertEqual(len(self.client.post(url+'/links',json={'activity_id':self.rid}).get_json()),1)
        comparison=self.client.get(url+'?revision=1&activity='+self.rid).get_json()
        self.assertGreater(comparison['matches'][0]['activity_pct'],95)
        self.assertTrue(comparison['activity_paths'])
        self.assertEqual(before,self.listing())
        self.assertEqual(self.client.delete(url+'/links/'+self.rid).status_code,200)
        self.assertEqual(self.client.get(url+'/links').get_json(),[])
        self.client.post(url+'/links',json={'activity_id':self.rid})
        self.assertEqual(self.client.delete(base+'/'+rid).status_code,200)
        self.assertEqual(self.client.get(url+'?revision=1').status_code,404)
        self.assertEqual(self.client.delete(base+'/'+rid+'?purge=1').status_code,200)
        with self.m.db() as conn:
            self.assertEqual(conn.execute('SELECT count(*) FROM planned_activity_links').fetchone()[0],0)

    def test_planner_duplicate_api(self):
        from test_planned_routes import GPX
        base='/api/planned-routes';before=self.listing()
        original=self.client.post(base+'/import',data={'file':(io.BytesIO(GPX),'original.gpx'),'modality':'Gravel'}).get_json()['id']
        url=base+'/'+original
        snapshot=self.client.get(url).get_json()
        response=self.client.post(url+'/duplicate',json={'name':'Variante','revision':1,'segments':[[[40,0,20],[40.004,0,25]]]})
        self.assertEqual(response.status_code,201);copy=base+'/'+response.get_json()['id']
        self.assertEqual(self.client.get(url).get_json(),snapshot)
        self.assertEqual(self.client.get(copy+'/original').data,GPX)
        self.assertIn(b'Variante',self.client.get(copy+'/gpx').data)
        self.assertEqual(self.client.post(copy+'/duplicate',json={'name':'Copia','revision':1}).status_code,409)
        response=self.client.post(copy+'/duplicate',json={'name':'Copia','revision':2});self.assertEqual(response.status_code,201)
        self.assertEqual(self.client.delete(url).status_code,200);self.assertEqual(self.client.delete(url+'?purge=1').status_code,200)
        self.assertEqual(self.client.get(copy+'/original').data,GPX);self.assertEqual(self.listing(),before)

    def test_planner_departures(self):
        base='/api/planned-routes/departures'
        self.assertEqual(self.client.get(base).get_json(),[])
        self.assertEqual(self.client.post(base,json={'name':'Casa','point':[91,0]}).status_code,400)
        r=self.client.post(base,json={'name':'Casa','point':[40,0]})
        self.assertEqual(r.status_code,201)
        row=r.get_json()
        self.assertEqual(self.client.get(base).get_json(),[row])
        self.assertEqual(self.client.delete(base+'/'+row['id']).status_code,200)
        self.assertEqual(self.client.get(base).get_json(),[])

    def test_recent_fit_cache_is_bounded_and_reused(self):
        import fit_data
        paths=[self.root/'fits'/f'cache-{i}.fit' for i in range(4)]
        for path in paths: make_fit(path)
        with patch.object(fit_data,'FitReader',wraps=fit_data.FitReader) as reader:
            for path in paths[:3]: fit_data.read_fit_messages(path)
            fit_data.read_fit_messages(paths[0]);self.assertEqual(reader.call_count,3)
            fit_data.read_fit_messages(paths[3]);self.assertLessEqual(len(fit_data._cache),3)
            self.assertLessEqual(sum(map(len,fit_data._cache.values())),30000)
            fit_data.read_fit_messages(paths[1]);self.assertEqual(reader.call_count,5)

    def test_immich_admin_config(self):
        self.m.app.config['TEST_AUTH_BYPASS']=False
        self.assertEqual(self.client.get('/api/settings/immich').status_code,401)
        with self.client.session_transaction() as session:
            session['role']='admin'; session['csrf']='fixture-csrf'
        headers={'X-CSRF-Token':'fixture-csrf'}
        data={'url':'http://host.docker.internal:2283','key':'private-fixture','enabled':True}
        self.assertEqual(self.client.put('/api/settings/immich',json=data).status_code,403)
        with patch.object(self.m.immich_config,'request',return_value=b'{"assets":{"items":[]}}'):
            self.assertEqual(self.client.post('/api/settings/immich/test',json=data,headers=headers).status_code,200)
        self.assertFalse(self.client.get('/api/settings/immich').get_json()['has_key'])
        res=self.client.put('/api/settings/immich',json=data,headers=headers)
        self.assertEqual(res.status_code,200)
        self.assertTrue(res.get_json()['enabled'])
        self.assertNotIn('private-fixture',res.get_data(as_text=True))
        self.assertNotIn('private-fixture',self.client.get('/api/settings/immich').get_data(as_text=True))
        self.assertTrue(self.client.get('/api/immich/status').get_json()['enabled'])
        data.update(key='',enabled=False)
        self.assertEqual(self.client.put('/api/settings/immich',json=data,headers=headers).status_code,200)
        self.assertFalse(self.client.get('/api/immich/status').get_json()['enabled'])
        self.assertEqual(self.client.post('/api/immich/sync',json={},headers=headers).status_code,503)

    def test_system_api_and_cached_listing(self):
        self.assertEqual(self.client.get('/api/settings/system').status_code,200)
        self.assertEqual(self.client.get('/api/settings/system').get_json()['version'],self.m.VERSION)
        self.assertEqual(self.client.post('/api/settings/system/photos',json={'action':'invalid'}).status_code,400)
        first=self.listing()
        with patch.object(self.m,'parse_fit',side_effect=AssertionError('Cache should be reused')):
            self.assertEqual(self.listing(),first)

    def test_internal_storage_migration_preserves_activity(self):
        from activity_storage import migrate
        c=self.client
        before=self.listing()[0]
        with self.m.db() as conn:
            conn.execute('INSERT INTO route_names VALUES (?,?)',(self.rid,'Conservar título'))
            conn.execute('INSERT INTO route_notes VALUES (?,?)',(self.rid,'Conservar nota'))
        poi=self.poi();self.assertEqual(poi.status_code,200)
        self.assertEqual(migrate([(self.root/'fits','fits'),(self.root/'history','history')],self.root/'data'),(1,1))
        with patch.dict(os.environ,{'CICLORUTAS_FIT_DIR':str(self.root/'data/fits'),'CICLORUTAS_HISTORY_DIR':str(self.root/'data/history')}):
            importlib.reload(self.m)
            self.m.app.config.update(TESTING=True,TEST_AUTH_BYPASS=True)
            self.client=self.m.app.test_client()
            after=self.listing()[0]
            self.assertEqual(after['id'],before['id']);self.assertEqual(after['added_at'],before['added_at'])
            self.assertEqual(after['name'],'Conservar título');self.assertEqual(after['note'],'Conservar nota')
            self.assertTrue(after['poi_text_only']);self.assertEqual(self.m.all_route_files()[self.rid],self.root/'data/fits/test.fit')

    def test_mobvoi_api_validation_and_queue(self):
        c=self.client; path='/api/settings/mobvoi'
        self.assertFalse(c.get(path).get_json()['has_token'])
        token='private-test-token-123456789'
        r=c.put(path,json={'account':'1234','token':token,'auto':False})
        self.assertEqual(r.status_code,200);self.assertFalse(r.get_json()['validated'])
        self.assertNotIn(token,c.get(path).get_data(as_text=True))
        with patch.object(self.m.mobvoi,'list',return_value={'complete':False,'downloads':0,'activity_rows':[]}):
            r=c.post(path+'/probe',json={'account':'1234','token':'','from':'2026-11-01','to':'2026-12-01'})
            self.assertEqual(r.status_code,200)
        self.assertTrue(c.get(path).get_json()['validated'])
        self.assertEqual(c.post(path+'/sync',json={'from':'2026-12-02','to':'2026-11-01'}).status_code,400)
        self.assertEqual(c.post(path+'/sync',json={'from':'2026-11-01','to':'2026-12-01'}).status_code,202)
        self.assertEqual(c.post(path+'/sync',json={'from':'2026-11-01','to':'2026-12-01'}).status_code,409)
        self.assertEqual(c.delete(path).status_code,409)
        with patch.object(self.m.mobvoi,'sync',return_value={'complete':True,'failed':0,'downloads':0,'imported':0,'activity_rows':[]}):
            self.m.mobvoi.tick()
        self.assertFalse(c.get(path).get_json()['pending'])
        self.assertTrue(c.get(path).get_json()['last_success'])
        self.assertEqual(c.delete(path).status_code,200)
        self.assertFalse(c.get(path).get_json()['has_token'])
        self.m.app.config['TEST_AUTH_BYPASS']=False
        self.assertEqual(c.get(path).status_code,401)

    def test_roadbook_api_confirmation(self):
        from test_planned_routes import GPX
        c=self.client
        r=c.post('/api/planned-routes/import',data={'file':(io.BytesIO(GPX),'route.gpx')}).get_json()
        base='/api/planned-routes/'+r['id']; url=base+'/onelap'
        self.assertEqual(c.get(url).get_json()['state'],'unlinked')
        with patch('onelap_client.login',return_value=('token','uid','2')),patch('onelap_client.roadbook_gpx',side_effect=[{},'123']) as api:
            self.assertEqual(c.put('/api/onelap',json={'account':'user@example.com','password':'secret','auto':False,'startup':True,'interval':15}).status_code,200)
            self.assertEqual(c.post(url,json={'revision':1,'name':'Test gravel'}).status_code,400)
            api.assert_not_called()
            self.assertEqual(c.post(url,json={'confirm':True,'revision':1,'name':'Test gravel'}).get_json()['nid'],'123')
            self.assertEqual(c.get(url).get_json()['state'],'sent')
            self.assertTrue(c.post(url,json={'confirm':True,'revision':1,'name':'Test gravel'}).get_json()['duplicate'])
            self.assertEqual(api.call_count,2)
        self.m.app.config['TEST_AUTH_BYPASS']=False
        self.assertEqual(c.post(url,json={}).status_code,401)
        with c.session_transaction() as sess:sess['role']='admin';sess['csrf']='test-token'
        self.assertEqual(c.post(url,json={}).status_code,403)

    def test_onelap_api_and_auth(self):
        c=self.client
        self.assertFalse(c.get('/api/onelap').get_json()['linked'])
        with patch('onelap_client.login',return_value=('token','uid','2')):
            response=c.put('/api/onelap',json={'account':'user@example.com','password':'secret','auto':False,'startup':True,'interval':15})
            self.assertEqual(response.status_code,200);self.assertTrue(response.get_json()['linked'])
        self.assertNotIn('secret',c.get('/api/onelap').get_data(as_text=True))
        self.assertEqual(c.post('/api/onelap/sync',json={}).status_code,202)
        self.assertEqual(c.post('/api/onelap/sync',json={}).status_code,409)
        self.assertEqual(c.delete('/api/onelap').status_code,200)
        self.m.app.config['TEST_AUTH_BYPASS']=False
        self.assertEqual(c.get('/api/onelap').status_code,401)
        with c.session_transaction() as sess:sess['role']='admin';sess['csrf']='test-token'
        self.assertEqual(c.delete('/api/onelap').status_code,403)
        self.assertEqual(c.get('/api/onelap').status_code,200)

    def test_comparison_api_visibility_and_profiles(self):
        c=self.client
        profile=c.get('/api/comparisons/'+self.rid+'/profile')
        self.assertEqual(profile.status_code,200)
        data=profile.get_json()
        self.assertEqual(len(data['rows']),3)
        self.assertEqual(data['rows'][0]['values']['heart_rate'],120)
        self.assertEqual(data['summary']['total_distance'],1000)
        self.assertEqual(data['origins']['total_distance'],'registrado (sesión FIT)')
        self.assertEqual(c.get('/api/comparisons/'+self.rid+'/similar?limit=20').get_json()['matches'],[])
        self.assertEqual(c.get('/api/comparisons/'+self.rid+'/similar?limit=51').status_code,400)
        self.assertEqual(c.get('/api/comparisons/missing/profile').status_code,404)
        self.assertEqual(c.get('/api/comparisons/missing/similar').status_code,404)
        self.assertEqual(c.delete(self.url).status_code,200)
        self.assertEqual(c.get('/api/comparisons/'+self.rid+'/profile').status_code,404)

    def test_records_api_cache_and_visibility(self):
        c=self.client
        response=c.get('/api/records');self.assertEqual(response.status_code,200)
        payload=response.get_json();self.assertIn(self.rid,payload['results']);self.assertEqual(payload['errors'],[])
        self.assertEqual(payload['results'][self.rid]['origins']['total_distance'],'registrado (sesión FIT)')
        self.assertIsNone(payload['next_after'])
        with patch.object(self.m.records,'calculate',side_effect=AssertionError('No debe recalcular')):
            self.assertEqual(c.get('/api/records').get_json()['results'],payload['results'])
        self.assertEqual(c.delete(self.url).status_code,200)
        self.assertNotIn(self.rid,c.get('/api/records').get_json()['results'])
        self.assertEqual(c.post(self.url+'/restore').status_code,200)
        self.assertIn(self.rid,c.get('/api/records').get_json()['results'])

    def test_auth_csrf_and_demo_isolation(self):
        self.m.app.config['TEST_AUTH_BYPASS']=False
        c=self.client
        self.assertEqual(c.get('/api/routes').status_code,401)
        self.assertEqual(c.get('/api/records').status_code,401)
        self.assertEqual(c.get('/api/planned-routes').status_code,401)
        self.assertEqual(c.get('/api/gpx/'+self.rid).status_code,401)
        self.assertEqual(c.get('/api/comparisons/'+self.rid+'/profile').status_code,401)
        with sqlite3.connect(self.root/'data/map.sqlite') as conn: conn.execute("INSERT OR REPLACE INTO user_settings VALUES ('demo_enabled','1')")
        c.get('/login')
        with c.session_transaction() as session: token=session['csrf']
        self.assertEqual(c.post('/login',data={'username':'demo','password':'demo','csrf_token':token}).status_code,302)
        page=c.get('/');self.assertEqual(page.status_code,200);self.assertIn('No disponible en la cuenta de demostración',page.get_data(as_text=True))
        with c.session_transaction() as session: token=session['csrf']
        self.assertEqual(c.post('/api/bikes',json={'name':'test'}).status_code,403)
        plans=c.get('/api/planned-routes').get_json();self.assertEqual(len(plans),3)
        plan_url='/api/planned-routes/'+plans[0]['id']
        self.assertEqual(c.put(plan_url,json={'name':'Demo editada'}).status_code,403)
        self.assertEqual(c.put(plan_url,json={'name':'Demo editada'},headers={'X-CSRF-Token':token}).status_code,200)
        self.assertEqual(c.get(plan_url).get_json()['name'],'Demo editada')
        with self.m.db() as conn:self.assertEqual(conn.execute('SELECT count(*) FROM planned_routes').fetchone()[0],0)
        self.assertEqual(c.get('/api/onelap').status_code,403)
        self.assertEqual(c.get('/api/settings/system').status_code,403)
        self.assertEqual(c.post('/api/settings/system/photos',json={'action':'optimize'},headers={'X-CSRF-Token':token}).status_code,403)
        self.assertEqual(c.post('/api/onelap/sync',json={},headers={'X-CSRF-Token':token}).status_code,403)
        self.assertEqual(c.get('/api/bikes').get_json()[0]['name'],'Trek Checkpoint ALR 5 · demo')
        routes=c.get('/api/routes').get_json()
        self.assertEqual(len(routes),3)
        self.assertEqual(c.get('/api/comparisons/'+self.rid+'/profile').status_code,404)
        self.assertEqual(c.get('/api/comparisons/'+routes[0]['id']+'/profile').status_code,200)
        self.assertTrue(all(not r.get('error') for r in routes))
        self.assertTrue(any(r['filename']=='garmin-edge1050.fit' for r in routes))
        self.assertEqual(c.post('/api/bikes',json={'name':'test'},headers={'X-CSRF-Token':token}).status_code,200)
        with self.m.db() as conn: self.assertEqual(conn.execute('SELECT count(*) FROM bikes').fetchone()[0],0)
        c.post('/logout',data={'csrf_token':token})
        self.assertEqual(c.get('/api/routes').status_code,401)

    def test_import_duplicate_pauses_and_group_merge(self):
        start=dt.datetime(2025,8,1,15,tzinfo=dt.timezone.utc)
        ids=[]
        for variant in range(4):
            points=[]
            for i in range(0,3601,10):
                delay=(240 if i>=600 else 0)+(360 if i>=1800 else 0) if variant%2==0 else 0
                t=(start+dt.timedelta(seconds=i+delay)).isoformat()
                points.append(f'<trkpt lat="{40+i*.00002}" lon="{-0.2+i*.00001}"><time>{t}</time><ele>{20+variant}</ele></trkpt>')
            raw=('<gpx><trk><trkseg>'+''.join(points)+'</trkseg></trk></gpx>').encode()
            def upload(preview=False):
                data={'file':(io.BytesIO(raw),f'variant-{variant}.gpx')}
                if preview: data['preview']='1'
                return self.client.post('/api/import',data=data,content_type='multipart/form-data')
            result=upload(True).get_json()
            self.assertEqual(result['status'],'ready'); self.assertEqual(result['matches'],variant)
            result=upload().get_json(); self.assertEqual(result['status'],'imported'); self.assertEqual(result['matches'],variant); ids.append(result['id'])
        data=self.client.post('/api/duplicates').get_json()
        self.assertEqual(len(data['candidates']),6); self.assertEqual(len(data['clusters']),1); self.assertTrue(data['clusters'][0]['complete'])
        a,b,c,d=ids
        for x,y in [(a,b),(c,d),(a,c)]:
            response=self.client.post('/api/duplicates/merge',json={'a':x,'b':y,'keep':x})
            self.assertEqual(response.status_code,200,response.get_data(as_text=True))
        data=self.client.get('/api/duplicates').get_json(); self.assertEqual(len(data['groups']),1); self.assertEqual(len(data['groups'][0]['sources']),4)
        for x in [a,a,c]:
            self.assertEqual(self.client.post('/api/duplicates/undo',json={'id':x}).status_code,200)
        data=self.client.post('/api/duplicates').get_json(); self.assertEqual(len(data['candidates']),6)
        response=self.client.post('/api/duplicates/merge',json={'ids':ids,'keep':a})
        self.assertEqual(response.status_code,200,response.get_data(as_text=True))
        self.assertEqual(len(self.client.get('/api/duplicates').get_json()['groups'][0]['sources']),4)
        for _ in range(3): self.assertEqual(self.client.post('/api/duplicates/undo',json={'id':a}).status_code,200)
        self.assertEqual(len(self.client.post('/api/duplicates').get_json()['candidates']),6)

    def test_migration_preserves_legacy_poi(self):
        with self.m.db() as conn:
            row=conn.execute("SELECT * FROM poi WHERE id='legacy'").fetchone()
            self.assertEqual((row['note'],row['category']),('preserved','auto'))
            self.assertEqual(self.m.poi_type(row),'general')
        # Reimporting must be idempotent against the same database.
        importlib.reload(self.m)
        with self.m.db() as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM poi WHERE id='legacy'").fetchone()[0],1)

    def test_health_and_index(self):
        self.assertEqual(self.client.get('/api/health').get_json(),{'status':'ok','version':self.m.VERSION})
        response=self.client.get('/')
        self.assertEqual(response.headers['Referrer-Policy'],'strict-origin-when-cross-origin')
        self.assertEqual(self.client.get('/api/health').headers['Referrer-Policy'],'no-referrer')
        html=response.get_data(as_text=True)
        self.assertIn(self.m.VERSION,html)
        self.assertNotIn('cdn.jsdelivr.net',html)

    def test_added_date_survives_refresh_and_cache_reset(self):
        first = self.listing()[0]['added_at']
        self.assertIsInstance(first, float)
        os.utime(self.path, (100, 100))
        with self.m.db() as conn:
            conn.execute('DELETE FROM route_summary')
            conn.execute('DELETE FROM cache')
        self.m.invalidate_inventory()
        self.assertEqual(self.listing()[0]['added_at'], first)
        make_fit(self.root/'fits/older-activity.fit', 2000)
        self.m.invalidate_inventory()
        rows = self.listing()
        self.assertEqual(len(rows), 2)
        self.assertGreater(next(r['added_at'] for r in rows if r['id'] != self.rid), first)

    def test_logging_events_without_route_data(self):
        self.listing()
        make_fit(self.root/'fits/PRIVATE-TRACK.fit', 2000)
        self.m.invalidate_inventory()
        with self.assertLogs(self.m.app.logger, level='INFO') as logs:
            self.listing()
            self.assertEqual(self.client.delete(self.url).status_code, 200)
            self.assertEqual(self.client.post(self.url+'/restore').status_code, 200)
        messages=' '.join(logs.output)
        for event in ('routes_discovered', 'route_trashed', 'route_restored'):
            self.assertIn('event='+event, messages)
        self.assertNotIn('PRIVATE-TRACK', messages)
        self.assertNotIn(self.rid, messages)

    def test_non_object_json_rejected(self):
        for path, method in ((self.url+'/note', 'PUT'), (self.url+'/name', 'PUT'), ('/api/route-bikes', 'PUT'), ('/api/bike-sensors', 'PUT'), ('/api/tracks', 'POST'), ('/api/bikes', 'POST')):
            for payload in ([], [1], 42, False, 'invalid', None):
                with self.subTest(path=path, payload=payload):
                    result=self.client.open(path, method=method, data=json.dumps(payload), content_type='application/json')
                    self.assertEqual(result.status_code, 400)

    def test_import_limit_response(self):
        with patch.dict(self.m.app.config, {'MAX_CONTENT_LENGTH': 1024}):
            result=self.client.post('/api/import', data={'file':(io.BytesIO(b'x'*2048),'large.gpx')})
            self.assertEqual(result.status_code, 413)
            self.assertIn('error', result.get_json())

    def test_manual_gpx_import_and_duplicate(self):
        raw=b'<gpx><trk><trkseg><trkpt lat="40" lon="0"><ele>20</ele></trkpt><trkpt lat="40.001" lon="0"><ele>25</ele></trkpt></trkseg></trk></gpx>'
        def upload(preview=False):
            return self.client.post('/api/import',data={'file':(io.BytesIO(raw),'route.gpx'),'preview':'1' if preview else '0'})
        self.assertEqual(upload(True).get_json()['status'],'ready')
        self.assertEqual(list((self.root/'data/imports').iterdir()),[])
        result=upload().get_json()
        self.assertEqual(result['status'],'imported')
        self.assertEqual(upload().get_json()['status'],'duplicate')
        row=next(r for r in self.listing() if r['filename']=='route.gpx')
        self.assertEqual(result['id'],row['id'])
        self.assertFalse(row['personalized'])
        self.assertIsNone(row['start_time'])
        self.assertGreater(row['total_distance'],100)
        profile=self.client.get('/api/routes/'+row['id']+'/elevation').get_json()
        self.assertIsNone(profile['columns'][2])

    def test_import_rejects_unsafe_xml(self):
        raw=b'<!DOCTYPE gpx [<!ENTITY x "unsafe">]><gpx>&x;</gpx>'
        r=self.client.post('/api/import',data={'file':(io.BytesIO(raw),'bad.gpx')})
        self.assertEqual(r.status_code,400)
        self.assertEqual(list((self.root/'data/imports').iterdir()),[])

    def test_fit_summary_and_profile(self):
        data=self.client.get(self.url).get_json()
        self.assertEqual(data['total_distance'],1000)
        self.assertEqual(len(data['points']),3)
        self.assertAlmostEqual(data['points'][0][0],40.12345,places=5)
        profile=self.client.get(self.url+'/elevation').get_json()
        self.assertEqual(profile['length'],3)
        self.assertEqual(profile['columns'][8],[15,16,17])
        self.assertEqual(profile['columns'][4],[120,121,122])
        self.assertEqual(self.client.get(self.url+'/elevation').get_json(),profile)

    def test_fit_decode_reused_and_invalidated(self):
        import fit_data
        with patch.object(fit_data, 'FitReader', wraps=fit_data.FitReader) as reader:
            self.assertEqual(self.client.get(self.url).status_code, 200)
            self.assertEqual(self.client.get(self.url+'/elevation').status_code, 200)
            self.m.weather_seed(self.path)
            self.assertEqual(reader.call_count, 1)
            make_fit(self.path, 2000)
            self.assertEqual(self.client.get(self.url).get_json()['total_distance'], 2000)
            self.assertEqual(reader.call_count, 2)

    def test_background_start_explicit_and_idempotent(self):
        with patch.object(self.m.threading, 'Thread') as thread:
            self.m.start_background_workers()
            thread.assert_not_called()
            with patch.object(self.m, 'BACKGROUND_ENABLED', True):
                self.m.start_background_workers()
                count = thread.call_count
                self.assertGreaterEqual(count, 1)
                self.m.start_background_workers()
                self.assertEqual(thread.call_count, count)

    def test_zero_distance_filtered(self):
        make_fit(self.root/'fits/zero.fit',0)
        self.assertEqual([r['id'] for r in self.listing()],[self.rid])

    def test_duplicate_fit_preferred_live(self):
        (self.root/'history/copy.fit').write_bytes(self.path.read_bytes())
        self.assertEqual([r['id'] for r in self.listing()],[self.rid])

    def test_note_conflict_preserves_server_text(self):
        self.assertEqual(self.client.put(self.url+'/note',json={'note':'Primera','base_note':''}).status_code,200)
        self.assertEqual(self.client.put(self.url+'/note',json={'note':'Otra','base_note':''}).status_code,409)
        self.assertEqual(self.listing()[0]['note'],'Primera')

    def test_name_conflict_and_repeated_edits(self):
        first=self.client.get(self.url).get_json()
        self.assertIsNone(first['base_name'])
        result=self.client.put(self.url+'/name',json={'name':'Primera','base_name':None})
        self.assertEqual(result.status_code,200)
        self.assertEqual(result.get_json()['base_name'],'Primera')
        self.assertEqual(self.client.put(self.url+'/name',json={'name':'Obsoleta','base_name':None}).status_code,409)
        self.assertEqual(self.client.put(self.url+'/name',json={'name':'Segunda','base_name':'Primera'}).status_code,200)
        self.assertEqual(self.client.get(self.url).get_json()['name'],'Segunda')

    def test_planner_metadata_revision_returned(self):
        from test_planned_routes import GPX
        base='/api/planned-routes'
        result=self.client.post(base+'/import',data={'file':(io.BytesIO(GPX),'original.gpx')})
        self.assertEqual(result.status_code,201)
        url=base+'/'+result.get_json()['id']
        old=self.client.get(url).get_json()['modified']
        first=self.client.put(url,json={'name':'Primera','expected_modified':old})
        self.assertEqual(first.status_code,200)
        current=first.get_json()['modified']
        self.assertEqual(self.client.put(url,json={'favorite':True,'expected_modified':old}).status_code,409)
        self.assertEqual(self.client.put(url,json={'name':'Segunda','expected_modified':current}).status_code,200)
        self.assertEqual(self.client.get(url).get_json()['name'],'Segunda')

    def test_filename_collision_preserves_legacy_priority(self):
        other=self.root/'history'/self.path.name
        make_fit(other,2000)
        with self.assertLogs(self.m.app.logger,level='WARNING') as logs:
            self.assertEqual(self.m.raw_route_files()[self.rid],self.path)
        self.assertIn('event=activity_filename_collision count=1',logs.output[0])
        self.assertEqual(self.m.raw_route_files()[self.rid],self.path)

    def test_names_notes_and_validation(self):
        self.assertEqual(self.client.put(self.url+'/name',json={'name':' Mi ruta '}).status_code,200)
        self.assertEqual(self.client.put(self.url+'/note',json={'note':' Nota '}).status_code,200)
        row=self.listing()[0]
        self.assertEqual((row['name'],row['note']),('Mi ruta','Nota'))
        self.assertEqual(self.client.put(self.url+'/name',json={'name':' '}).status_code,400)
        self.assertEqual(self.client.put(self.url+'/note',json={'note':'x'*5001}).status_code,400)
        self.client.put(self.url+'/note',json={'note':''})
        self.assertEqual(self.listing()[0]['note'],'')

    def test_personalization_persists_after_manual_metadata_deleted(self):
        self.assertFalse(self.listing()[0]['personalized'])
        self.client.get(self.url)
        self.assertFalse(self.listing()[0]['personalized'])
        self.assertEqual(self.client.put(self.url+'/note',json={'note':'note'}).status_code,200)
        self.assertTrue(self.listing()[0]['personalized'])
        self.client.put(self.url+'/note',json={'note':''})
        self.assertTrue(self.listing()[0]['personalized'])

    def test_manual_poi_personalizes_route(self):
        self.assertFalse(self.listing()[0]['personalized'])
        pid=self.poi().get_json()['id']
        self.assertTrue(self.listing()[0]['personalized'])
        self.client.delete('/api/poi/'+pid)
        self.assertTrue(self.listing()[0]['personalized'])

    def test_poi_validation_and_edit(self):
        self.assertEqual(self.poi(lat='91').status_code,400)
        self.assertEqual(self.poi(category='invalid').status_code,400)
        pid=self.poi().get_json()['id']
        self.assertEqual(self.poi(id=pid,name='Otra fuente').status_code,200)
        row=next(p for p in self.client.get('/api/poi').get_json() if p['id']==pid)
        self.assertEqual((row['name'],row['category']),('Otra fuente','water'))
        self.assertTrue(self.listing()[0]['poi_text_only'])
        self.client.delete('/api/poi/'+pid)
        self.assertFalse(self.listing()[0]['poi_text_only'])

    def test_photo_lifecycle(self):
        from PIL import Image
        photo=io.BytesIO(); Image.new('RGB',(10,10),'green').save(photo,'PNG'); photo.seek(0)
        pid=self.poi(photo=(photo,'sample.png')).get_json()['id']
        row=next(p for p in self.client.get('/api/poi').get_json() if p['id']==pid)
        self.assertTrue(self.listing()[0]['poi_has_photo'])
        response=self.client.get('/photos/'+row['photo'])
        self.assertEqual(response.status_code,200)
        self.assertIn('private',response.headers['Cache-Control']); response.close()
        self.client.delete('/api/poi/'+pid)
        self.assertFalse((self.m.PHOTOS/row['photo']).exists())

    def test_trash_restore_and_permanent_delete(self):
        self.poi(); self.client.put(self.url+'/note',json={'note':'keep'})
        original=self.path.read_bytes()
        self.assertEqual(self.client.delete(self.url+'/permanent').status_code,409)
        self.assertEqual(self.client.delete(self.url).status_code,200)
        self.assertEqual(self.listing(),[])
        self.assertEqual(self.listing(True)[0]['note'],'keep')
        self.assertEqual(self.client.get(self.url).status_code,404)
        self.assertEqual(self.client.post(self.url+'/restore').status_code,200)
        self.assertEqual(self.listing()[0]['note'],'keep')
        self.client.delete(self.url)
        self.assertEqual(self.client.delete(self.url+'/permanent').status_code,200)
        self.assertEqual(self.listing(True),[])
        self.assertEqual(self.listing(),[])
        self.assertEqual(self.path.read_bytes(),original)
        self.assertEqual(self.client.post(self.url+'/restore').status_code,404)

    def test_gpx_export(self):
        self.poi(); self.client.put(self.url+'/name',json={'name':'Ruta de prueba'})
        response=self.client.get('/api/gpx/'+self.rid)
        self.assertEqual(response.status_code,200)
        root=ET.fromstring(response.data)
        ns={'g':'http://www.topografix.com/GPX/1/1','t':'http://www.garmin.com/xmlschemas/TrackPointExtension/v1'}
        self.assertEqual(root.findtext('g:trk/g:name',namespaces=ns),'Ruta de prueba')
        self.assertEqual(root.findtext('g:wpt/g:type',namespaces=ns),'Fuente')
        self.assertEqual(len(root.findall('.//g:trkpt',ns)),3)
        self.assertEqual(root.findtext('.//t:hr',namespaces=ns),'120')
        response.close()

    def test_tracks_heat_and_hidden(self):
        response=self.client.post('/api/tracks',json={'ids':[self.rid,self.rid],'heat':True}).get_json()
        self.assertEqual(len(response['tracks']),1)
        self.assertTrue(response['tracks'][0]['cells'])
        coarse=response['tracks'][0]
        fine=self.client.post('/api/tracks',json={'ids':[self.rid],'heat':True,'heat_resolution':25}).get_json()['tracks'][0]
        self.assertEqual(coarse['cell_size'],100)
        self.assertEqual(fine['cell_size'],25)
        self.assertEqual({tuple(c) for c in coarse['cells']},{(x//4,y//4) for x,y in fine['cells']})
        self.assertNotIn('cells',self.client.post('/api/tracks',json={'ids':[self.rid]}).get_json()['tracks'][0])
        self.client.delete(self.url)
        self.assertEqual(self.client.post('/api/tracks',json={'ids':[self.rid]}).get_json()['tracks'],[])

    def test_weather_rounding_and_temperature(self):
        seed=self.m.weather_seed(self.path)
        self.assertEqual(seed['temperature'],{'avg':16,'min':15,'max':17})
        self.assertEqual(seed['reference']['lat'],40.13)
        stamp=dt.datetime(2025,1,1,12,tzinfo=dt.timezone.utc).timestamp()
        hourly={'time':['2025-01-01T12:00'],'wind_speed_10m':[10],'wind_direction_10m':[90],'wind_gusts_10m':[15],'weather_code':[1]}
        with patch.object(self.m.urllib.request,'urlopen',return_value=io.BytesIO(json.dumps({'hourly':hourly}).encode())) as call:
            result=self.m.fetch_wind({'lat':40.12345,'lon':-.23456,'timestamp':stamp})
        query=urllib.parse.parse_qs(urllib.parse.urlsplit(call.call_args.args[0]).query)
        self.assertEqual((query['latitude'],query['longitude']),(['40.12'],['-0.23']))
        self.assertEqual(result['speed'],10)

    def test_immich_import_is_not_repeated_after_deletion(self):
        from PIL import Image
        route=self.m.parse_fit(self.rid,self.path)
        aid=str(uuid.uuid4()); lat,lon=route['points'][0]
        asset={'id':aid,'fileCreatedAt':route['start_time'],'type':'IMAGE','exifInfo':{'latitude':lat,'longitude':lon}}
        photo=io.BytesIO(); Image.new('RGB',(10,10),'blue').save(photo,'JPEG')
        with patch.object(self.m,'immich_assets',return_value=[asset]), patch.object(self.m,'immich_request',return_value=photo.getvalue()) as fetch:
            self.assertEqual(self.m.sync_route(self.rid,route),1)
            self.assertFalse(self.listing()[0]['personalized'])
            self.assertEqual(self.m.sync_route(self.rid,route),0)
            row=next(p for p in self.client.get('/api/poi').get_json() if p['route']==self.rid)
            self.client.delete('/api/poi/'+row['id'])
            self.assertEqual(self.m.sync_route(self.rid,route),0)
            self.assertEqual(fetch.call_count,1)
            self.assertEqual(self.m.sync_route('duplicate',route,True),0)
            self.assertEqual(self.m.sync_route(self.rid,route,True),1)
            self.assertEqual(self.m.sync_route(self.rid,route,True),0)
            self.assertEqual(fetch.call_count,2)

    def test_immich_prefers_preview(self):
        aid=str(uuid.uuid4())
        with patch.object(self.m,'immich_request',return_value=b'preview') as fetch:
            self.assertEqual(self.m.immich_preview(aid),b'preview')
            fetch.assert_called_once_with('assets/'+aid+'/thumbnail?size=preview',image=True)

    def test_immich_invalid_asset_does_not_block_valid_photo(self):
        from PIL import Image
        route=self.m.parse_fit(self.rid,self.path)
        lat,lon=route['points'][0]
        good={'id':str(uuid.uuid4()),'fileCreatedAt':route['start_time'],'type':'IMAGE','exifInfo':{'latitude':lat,'longitude':lon}}
        bad=dict(good,id='not-a-uuid')
        photo=io.BytesIO(); Image.new('RGB',(10,10),'blue').save(photo,'JPEG')
        issues=[]
        with patch.object(self.m,'immich_assets',return_value=[bad,good]), patch.object(self.m,'immich_request',return_value=photo.getvalue()):
            self.assertEqual(self.m.sync_route(self.rid,route,issues=issues),1)
        self.assertEqual(issues,['invalid_asset_id'])
        self.assertIn('Identificador',self.m.immich_error_message(issues))

    def test_immich_invalid_pagination_is_diagnostic(self):
        now=dt.datetime.now(dt.timezone.utc)
        with patch.object(self.m,'immich_request',return_value={'assets':{'items':[],'nextPage':'unexpected'}}):
            with self.assertRaisesRegex(self.m.ImmichDataError,'invalid_pagination'):
                list(self.m.immich_assets(now,now))

if __name__=='__main__': unittest.main()
