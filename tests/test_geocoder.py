import unittest, json, io
from unittest.mock import patch
import geocoder

class GeocoderTests(unittest.TestCase):
    def setUp(self):
        geocoder._cache.clear(); geocoder._last=-1e20
    def test_validation(self):
        for args in [('x',0,0),('place',91,0),('place',float('nan'),0)]:
            with self.assertRaises(ValueError): geocoder.search(*args)
    def test_search_cache_and_limit(self):
        response={'features':[{'geometry':{'type':'Point','coordinates':[-.1,40]},'properties':{'name':'Lugar','country':'España'}}]}
        with patch('geocoder.urlopen',return_value=io.BytesIO(json.dumps(response).encode())) as req:
            a=geocoder.search('Lugar',40,-.1)
            self.assertEqual(a,[{'name':'Lugar','context':'España','lat':40,'lon':-.1}])
            self.assertEqual(geocoder.search('Lugar',40,-.1),a)
            self.assertEqual(req.call_count,1)
            self.assertIn("lang=default",req.call_args.args[0].full_url)
            with self.assertRaises(geocoder.SearchError): geocoder.search('Otra',40,-.1)
    def test_provider_failure(self):
        with patch('geocoder.urlopen',side_effect=OSError):
            with self.assertRaises(geocoder.SearchError): geocoder.search('Lugar',0,0)
