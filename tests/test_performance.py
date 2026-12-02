import datetime as dt
import unittest
import performance

BASE=dt.datetime(2025,1,1,tzinfo=dt.timezone.utc)
def rec(t,**kw):
    return ('record',dict(timestamp=BASE+dt.timedelta(seconds=t),**kw))
def event(t,kind):
    return ('event',dict(timestamp=BASE+dt.timedelta(seconds=t),event='timer',event_type=kind))
class PerformanceTests(unittest.TestCase):
    def test_weighted_missing_and_zero(self):
        rows=[rec(0,speed=5,cadence=0,heart_rate=120),rec(2,speed=5,cadence=0,heart_rate=120),rec(7,speed=5,cadence=80),rec(8,speed=5,cadence=80),rec(50,speed=5,cadence=80)]
        out=performance.calculate(rows,'.fit',{})
        self.assertEqual(out['observed'],8)
        self.assertEqual(out['channels']['speed']['bins']['18'][0],8)
        self.assertEqual(out['channels']['cadence']['bins']['0'][0],7)
        self.assertEqual(out['channels']['heart_rate']['bins']['120'][0],2)
        self.assertFalse(out['channels']['power']['bins'])
    def test_pause(self):
        rows=[event(0,'start'),rec(0,speed=5),rec(2,speed=5),event(3,'stop'),rec(4,speed=5),event(8,'start'),rec(9,speed=5),rec(10,speed=5)]
        out=performance.calculate(rows,'.fit',{})
        self.assertEqual(out['observed'],3)
        self.assertTrue(out['timer_verified'])
    def test_grade(self):
        rows=[rec(i*2,position_lat=round((40+i*10/111195)*2**31/180),position_long=0,altitude=100+i*.5,speed=5) for i in range(13)]
        out=performance.calculate(rows,'.fit',{})
        self.assertTrue(out['channels']['grade']['bins'])
        self.assertEqual(out['channels']['grade']['origins'],['calculado'])
    def test_fusion_origin(self):
        out=performance.calculate([rec(0,heart_rate=130),rec(2,heart_rate=130)],'.fit',{'primary':'a','heart_rate':'b'})
        self.assertEqual(out['channels']['heart_rate']['origins'],['fuente fusionada / mixta'])
