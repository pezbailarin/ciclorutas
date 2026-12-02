"""Synthetic personal bests; no production files, database or external services."""
import datetime as dt
import unittest
import records
import comparisons

START=dt.datetime(2025,1,1,tzinfo=dt.timezone.utc)

def row(d,t,active=None,**kw):
    return dict(d=d,t=t,active=active,coord=[40+d/111195,0],map_gap=False,**kw)

def sample(t,d,speed=5,**kw):
    return ('record',dict(timestamp=START+dt.timedelta(seconds=t),position_lat=round((40+d/111195)*2**31/180),position_long=0,speed=speed,**kw))

def event(t,kind):
    return ('event',dict(timestamp=START+dt.timedelta(seconds=t),event='timer',event_type=kind))

class RecordTests(unittest.TestCase):
    def test_sliding_interval_not_start_of_activity(self):
        rows=[row(0,0),row(100,20),row(200,40),row(300,45),row(400,50),row(500,70)]
        result=records.best_intervals(rows,[250])['total']['250']
        self.assertAlmostEqual(result['seconds'],20)
        self.assertTrue(150<=result['start_m']<=200)
        self.assertAlmostEqual(result['end_m']-result['start_m'],250)
    def test_exact_interpolated_end(self):
        rows=[row(0,0),row(100,10),row(200,20),row(300,30)]
        result=records.best_intervals(rows,[150])['total']['150']
        self.assertAlmostEqual(result['seconds'],15)
        self.assertAlmostEqual(result['start_t'],0)
        self.assertAlmostEqual(result['end_t'],15)
    def test_timer_pause(self):
        rows=[row(0,0,0),row(500,20,20),row(500,140,20),row(1000,160,40)]
        rows[2]['map_gap']=True
        out=records.best_intervals(rows,[1000]);self.assertEqual(out['total']['1000']['seconds'],160);self.assertEqual(out['active']['1000']['seconds'],40)
    def test_paused_start_and_finish(self):
        rows=[row(0,0),row(0,10),row(100,20),row(200,30),row(200,40)]
        r=records.best_intervals(rows,[200])['total']['200'];self.assertEqual(r['seconds'],20);self.assertEqual(r['start_t'],10);self.assertEqual(r['end_t'],30)
    def test_unverified_gap_no_bridge(self):
        rows=[row(0,0),row(400,20),row(400,80),row(800,100)]
        self.assertEqual(records.best_intervals(rows,[800]),{'total':{},'active':{}})
    def test_explicit_segment_boundary_no_bridge_even_during_pause(self):
        rows=[row(0,0,0),row(400,20,20),row(400,80,20,segment_start=True),row(800,100,40)]
        self.assertEqual(records.best_intervals(rows,[800]),{'total':{},'active':{}})
    def test_position_missing_no_bridge(self):
        rows=[row(0,0),row(100,10),row(200,20),row(300,30),row(400,40)];rows[2]['coord']=None
        self.assertFalse(records.best_intervals(rows,[300])['total'])
    def test_jump_and_backwards_time_rejected(self):
        self.assertFalse(records.best_intervals([row(0,0),row(1000,1),row(1100,10)],[1000])['total'])
        self.assertFalse(records.best_intervals([row(0,10),row(100,0),row(200,10)],[200])['total'])
    def test_recorded_timer_and_origin(self):
        messages=[sample(i,i*5) for i in range(241)]+[event(0,'start'),('session',{'total_distance':1200})]
        res=records.calculate(messages,{'primary':'a'},'.fit');self.assertAlmostEqual(res['intervals']['active']['1000']['seconds'],200,delta=.1);self.assertEqual(res['origins']['total_distance'],'registrado (sesión FIT)');self.assertEqual(res['epoch'],START.timestamp())
    def test_no_active_time_invented(self):
        messages=[sample(i,i*5) for i in range(241)]
        res=records.calculate(messages,{},'.gpx');self.assertFalse(res['intervals']['active']);self.assertAlmostEqual(res['intervals']['total']['1000']['seconds'],200,delta=.1)
    def test_maximum_rejects_spike_and_calculated_speed(self):
        messages=[sample(0,0,5),sample(1,5,5),sample(2,10,25),sample(3,15,5),sample(4,20,12,speed_calculated=True),sample(5,25,12,speed_calculated=True)]
        self.assertEqual(records.calculate(messages,{})['max_speed'],5)
    def test_raw_profile_not_thinned(self):
        messages=[sample(i,i*5) for i in range(6101)]
        self.assertEqual(len(comparisons.profile(messages,'.fit',{},thin=False)),6101)
        self.assertLessEqual(len(comparisons.profile(messages,'.fit',{})),6000)
    def test_missing_time(self):
        messages=[sample(0,0),sample(1,5)];messages[0][1]['timestamp']=None;messages[1][1]['timestamp']=None
        self.assertFalse(records.calculate(messages,{})['intervals']['total'])

if __name__=='__main__': unittest.main()
