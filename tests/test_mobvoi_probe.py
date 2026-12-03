import io
import json
import unittest
from mobvoi_probe import probe, ProbeError
from urllib.error import HTTPError, URLError


class FakeOpener:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.urls = []

    def open(self, req, timeout):
        self.urls.append(req.full_url)
        return io.BytesIO(json.dumps(next(self.responses)).encode())


class TestMobvoiProbe(unittest.TestCase):
    body = {'token':'x'*32, 'account':'12345678','from':'2009-02-01','to':'2009-02-28'}

    def test_only_metadata_and_no_values(self):
        fake = FakeOpener([{'data':{'sessionId':'session-secret'}}, {'data':{'list':[{'motionId':'private-id','distance':15000,'startTime':1234567890123,'ww_token':'secret','motionTypeName':'Cycling'}]}}])
        result = probe(self.body, fake)
        self.assertEqual(len(fake.urls), 2)
        self.assertIn('/records/page/motion?', fake.urls[1])
        self.assertTrue(all('download' not in url for url in fake.urls))
        self.assertEqual(result['downloads'],0)
        self.assertEqual(result['fields']['distance'],['int'])
        self.assertNotIn('ww_token',result['fields'])
        for private in ('private-id','session-secret','15000','1234567890123'):
            self.assertNotIn(private,json.dumps(result))

    def test_bad_credentials_no_requests(self):
        fake = FakeOpener([])
        with self.assertRaises(ValueError):
            probe({'token':'bad\r\n','account':'../'},fake)
        self.assertEqual(fake.urls,[])

    def test_missing_list_rejected(self):
        fake = FakeOpener([{}, {'data':{'error':'expired'}}])
        with self.assertRaises(ValueError): probe(self.body,fake)

    def test_empty_list(self):
        fake = FakeOpener([{}, {'data':{'list':[]}}])
        result=probe(self.body,fake)
        self.assertEqual(result['records'],0)
        self.assertEqual(result['fields'],{})
        self.assertEqual(result['downloads'],0)
        self.assertTrue(result['complete'])

    def test_http_error_is_sanitized(self):
        class Reject:
            def open(self, req, timeout):
                raise HTTPError(req.full_url, 403, 'secret-response', {}, io.BytesIO(b''))
        with self.assertRaises(ProbeError) as ctx:
            probe(self.body, Reject())
        self.assertEqual(ctx.exception.stage, 'sesión')
        self.assertEqual(ctx.exception.code, 'http_403')
        self.assertNotIn(self.body['token'], str(ctx.exception))
        self.assertNotIn('secret-response', str(ctx.exception))

    def test_network_error_is_sanitized(self):
        class Reject:
            def open(self, req, timeout):
                raise URLError('secret-url')
        with self.assertRaises(ProbeError) as ctx:
            probe(self.body, Reject())
        self.assertEqual(ctx.exception.stage, 'sesión')
        self.assertNotIn('secret-url', str(ctx.exception))

    def test_dates_and_sport_filter(self):
        rows = [
            {'startTime':'2009-02-13T23:30:00Z','motionTypeName':'Cycling','distance':15000},
            {'startTime':'2009-02-14T12:00:00Z','motionTypeName':'Running','runningOnly':1},
            {'startTime':'2009-03-01T12:00:00Z','motionTypeName':'Cycling','outsideOnly':1},
            {'startTime':'2009-02-14T12:00:00Z','motionType':42,'unknownOnly':1},
            {'motionTypeName':'Cycling'},
        ]
        result=probe(self.body,FakeOpener([{}, {'data':{'list':rows}}]))
        self.assertEqual([result[k] for k in ('cycling','other_sports','outside_dates','unknown_sport','unknown_date')],[1,1,1,1,1])
        self.assertNotIn('runningOnly',result['fields'])
        self.assertNotIn('outsideOnly',result['fields'])
        self.assertIn('unknownOnly',result['unclassified_fields'])
        self.assertEqual(result['sport_codes'],{'42':1})

    def test_adaptive_pages(self):
        from mobvoi_probe import MAX_RESPONSE
        class Large(FakeOpener):
            def open(self,req,timeout):
                if 'pageSize=10' in req.full_url:
                    self.urls.append(req.full_url)
                    return io.BytesIO(b'x'*(MAX_RESPONSE+1))
                return super().open(req,timeout)
        fake=Large([{}, {'data':{'list':[]}}])
        result=probe(self.body,fake)
        self.assertEqual(result['page_size'],5)
        self.assertTrue(result['complete'])
        self.assertEqual(len(fake.urls),3)

    def test_multiple_pages(self):
        rows=[{'motionId':str(i),'startTime':'2009-02-14T12:00:00Z','motionTypeName':'Cycling'} for i in range(10)]
        fake=FakeOpener([{}, {'data':{'list':rows,'total':11}}, {'data':{'list':[dict(rows[0],motionId='11')],'total':11}}])
        result=probe(self.body,fake)
        self.assertEqual(result['cycling'],11)
        self.assertEqual(result['pages'],2)
        self.assertTrue(result['complete'])
        self.assertIn('pageNo=2',fake.urls[-1])

    def test_invalid_date_range(self):
        fake=FakeOpener([])
        with self.assertRaises(ProbeError): probe(dict(self.body,**{'from':'2026-12-03','to':'2026-12-01'}),fake)
        self.assertEqual(fake.urls,[])

    def test_partial_not_reported_as_complete(self):
        from unittest.mock import patch
        rows=[{'motionId':str(i),'startTime':'2009-02-14T12:00:00Z','motionTypeName':'Cycling'} for i in range(10)]
        fake=FakeOpener([{}, {'data':{'list':rows,'total':100}}])
        with patch('mobvoi_probe.MAX_PAGES',1):
            result=probe(self.body,fake)
        self.assertFalse(result['complete'])
        self.assertEqual(result['cycling'],10)
        self.assertEqual(result['downloads'],0)

    def test_real_schema_seconds_and_milliseconds(self):
        rows = [dict(id='private-id',start_at=1234567890,end_at=1234571490,total_motion_time=3600,total_distance=18000,motion_code=8,type='cycling',newTypeObj='private value'),dict(id='second',start_at=1234567890000,end_at=1234571490000,total_motion_time=3600000,total_distance=12000,motion_code=9,type='running'),dict(id='third',start_at=1234567890,end_at=1234567800,motion_code=99,type='unknown')]
        result=probe(self.body,FakeOpener([{}, {'data':{'list':rows}}]))
        self.assertEqual(result['unknown_date'],0)
        self.assertEqual(result['cycling'],1)
        self.assertEqual(result['other_sports'],1)
        self.assertEqual(result['unknown_sport'],1)
        self.assertEqual(result['sport_codes'],{'8':1,'9':1,'99':1})
        self.assertEqual(result['unit_checks']['valid_intervals'],2)
        self.assertEqual(result['unit_checks']['missing_intervals'],1)
        self.assertEqual(result['unit_checks']['motion_time_matches_seconds'],1)
        self.assertEqual(result['unit_checks']['motion_time_matches_milliseconds'],1)
        self.assertEqual(result['unit_checks']['distance_at_raw_threshold'],1)
        self.assertNotIn('private value',json.dumps(result))
        self.assertEqual(result['activity_rows'][0]['distance_raw'],18000)
        self.assertNotIn('private-id',json.dumps(result))
        self.assertEqual(result['downloads'],0)

    def test_conflicting_sports_are_unknown(self):
        from mobvoi_probe import sport_kind
        self.assertEqual(sport_kind({'type':'cycling','newTypeObj':'running'}),'unknown')
        self.assertEqual(sport_kind({'motion_code':8}),'unknown')
