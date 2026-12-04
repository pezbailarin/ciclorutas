import unittest
import sqlite3
import contextlib
import comparisons
import planned_gpx
import planner_exploration as E


def geom(*segments):
    return comparisons.samples([[(None,*p[:2]) for p in s] for s in segments])


class ExplorationTests(unittest.TestCase):
    def setUp(self):
        self.a=[40.,-.1];self.b=[40.,-.09];self.c=[40.01,-.09];self.d=[40.01,-.08]

    def test_exact_reverse_and_partial(self):
        pieces=E.intervals([[self.a,self.b,self.c]])
        idx=E.PlanIndex(pieces)
        known,m=idx.compare(geom([self.c,self.b,self.a]))
        self.assertAlmostEqual(m['planned_pct'],100,delta=4)
        self.assertAlmostEqual(m['activity_pct'],100,delta=4)
        partial,m=idx.compare(geom([self.a,self.b]))
        self.assertTrue(30<m['planned_pct']<60)
        self.assertGreater(m['activity_pct'],95)
        second,_=idx.compare(geom([self.b,self.c]));self.assertGreaterEqual(len(partial|second),len(known)-2)

    def test_parallel_near_and_crossing(self):
        idx=E.PlanIndex(E.intervals([[self.a,self.b]]))
        _,m=idx.compare(geom([[40.0001,-.1],[40.0001,-.09]]));self.assertGreater(m['planned_pct'],95)
        _,m=idx.compare(geom([[40.001,-.1],[40.001,-.09]]));self.assertEqual(m['planned_pct'],0)
        _,m=idx.compare(geom([[39.99,-.095],[40.01,-.095]]));self.assertEqual(m['planned_pct'],0)

    def test_gaps_and_length(self):
        pieces=E.intervals([[self.a,self.b],[self.c,self.d]])
        expected=planned_gpx.distance(self.a,self.b)+planned_gpx.distance(self.c,self.d)
        self.assertAlmostEqual(sum(p[0] for p in pieces),expected,places=7)
        self.assertAlmostEqual(sum(planned_gpx.distance(a,b) for _,points,_ in pieces for a,b in zip(points,points[1:])),expected,places=3)
        self.assertTrue(all(max(p[0] for p in points)-min(p[0] for p in points)<.00001 for _,points,_ in pieces))
        idx=E.PlanIndex(pieces);_,m=idx.compare(geom([self.b,self.c]));self.assertEqual(m['planned_pct'],0)

    def test_preserves_vertices_and_limits(self):
        a=[40.,0];b=[40.00005,0];c=[40.00005,.00005]
        pieces=E.intervals([[a,b,c]])
        self.assertEqual(len(pieces),1)
        self.assertEqual(pieces[0][1][1],b)
        self.assertAlmostEqual(sum(p[0] for p in pieces),planned_gpx.distance(a,b)+planned_gpx.distance(b,c),places=7)
        self.assertLessEqual(len(E.intervals([[[0,0],[0,20]]])),E.MAX_INTERVALS+1)

    def test_empty_and_antimeridian(self):
        self.assertEqual(E.intervals([[self.a]]),[])
        self.assertEqual(E.PlanIndex([]).compare((0,[]))[0],set())
        idx=E.PlanIndex(E.intervals([[[0,179.999],[0,-179.999]]]))
        _,m=idx.compare(geom([[0,-179.999],[0,179.999]]));self.assertGreater(m['planned_pct'],90)

    def test_links_idempotent(self):
        with contextlib.closing(sqlite3.connect(':memory:')) as conn, conn:
            E.init(conn);E.init(conn)
            conn.execute('INSERT OR IGNORE INTO planned_activity_links VALUES (?,?)',('a','b'))
            conn.execute('INSERT OR IGNORE INTO planned_activity_links VALUES (?,?)',('a','b'))
            conn.execute('INSERT OR IGNORE INTO planned_activity_links VALUES (?,?)',('a','c'))
            self.assertEqual(conn.execute('SELECT count(*) FROM planned_activity_links').fetchone()[0],2)
