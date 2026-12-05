import io
import time
import unittest
from PIL import Image
import planned_elevation as elevation
import planned_gpx

class PlannedElevationTests(unittest.TestCase):
    def test_exact_duplicate_and_short_gap_and_dem(self):
        data=[[[40,0,10,0],[40.0001,0,None,1],[40.0002,0,20,2],[40.02,0,None,3]],[[40,0,None,3],[40.03,0,30,4]]]
        calls=[]
        result,filled,remaining=elevation.complete(data,lambda p: calls.append(p[:2]) or 77)
        self.assertEqual((filled,remaining),(3,0))
        self.assertAlmostEqual(result[0][1][2],15,places=1)
        self.assertEqual(result[0][-1][2],77)
        self.assertEqual(result[1][0][2],10)
        self.assertEqual(calls,[[40.02,0]])
        self.assertIsNone(data[0][1][2]);self.assertEqual(result[0][2][2],20)
        self.assertEqual([[p[:2] for p in g] for g in result],[[p[:2] for p in g] for g in data])
    def test_no_interpolation_across_large_gap_or_segments(self):
        data=[[[40,0,10],[40.01,0,None],[40.02,0,20]],[[40.03,0,None],[40.04,0,30]]]
        result,filled,remaining=elevation.complete(data,lambda p:None)
        self.assertEqual((filled,remaining),(0,2));self.assertIsNone(result[0][1][2]);self.assertIsNone(result[1][0][2])
    def test_activity_copy_six_missing_points_local_only(self):
        data=[[[40+i*0.00005,0,10+i if i not in range(100,106) else None] for i in range(5693)]]
        result,_,missing=elevation.complete_local(data)
        self.assertEqual(missing,6)
        self.assertEqual(len(result[0]),5693)
        self.assertEqual([p[:2] for p in result[0]],[p[:2] for p in data[0]])
        self.assertEqual([p[2] for p in result[0][100:106]],list(range(110,116)))
        self.assertTrue(all(a[2]==b[2] for a,b in zip(data[0],result[0]) if a[2] is not None))
        self.assertIsNone(data[0][100][2])

    def test_activity_copy_leaves_unsupported_gaps(self):
        data=[[[40,0,None],[40.01,0,10],[40.02,0,None],[40.03,0,20]],[[41,0,None]]]
        result,_,missing=elevation.complete_local(data)
        self.assertEqual(missing,3)
        self.assertEqual(result,data)

    def test_tiles_and_cache(self):
        calls=[]
        def opener(request,timeout):
            calls.append(request.full_url)
            if 'idee.es' in request.full_url: raise OSError('unavailable')
            img=Image.new('RGB',(512,512),(128,123,128)); buf=io.BytesIO();img.save(buf,format='PNG');buf.seek(0);return buf
        cache={};budget=[0,time.monotonic()+10]
        for _ in range(2): self.assertEqual(elevation.sample_dem([40,0],cache,budget,opener),123.5)
        self.assertEqual(len(calls),2);self.assertEqual(budget[0],2)
        self.assertTrue(calls[0].startswith('https://xyz-mdt.idee.es/'));self.assertTrue(calls[1].endswith('.webp'))
    def test_ign_rgb(self):
        # (10000 + 100) * 10 = 101000 = RGB (1,138,136)
        def opener(request,timeout):
            buf=io.BytesIO();Image.new('RGB',(256,256),(1,138,136)).save(buf,format='PNG');buf.seek(0);return buf
        self.assertEqual(elevation.sample_dem([40,0],{},[0,time.monotonic()+10],opener),100)
    def test_no_network_for_complete(self):
        self.assertEqual(elevation.complete([[[40,0,10],[40.01,0,20]]],lambda p:self.fail('Unexpected sampling'))[1:],(0,0))
