"""Read-only approximate matching of planned GPX against recorded cycling.

Uses the existing persistent activity comparison cache. Each planned interval
keeps its geometry, distance and segment boundary. No activity metrics change.
"""
import json
import math
from collections import defaultdict

import planned_gpx
import comparisons

TOLERANCE = 40.0
SAMPLE_STEP = 25.0
MAX_INTERVALS = 5000
EARTH_RADIUS = 6371000.0


def init(conn):
    conn.execute('''CREATE TABLE IF NOT EXISTS planned_activity_links (
        route_id TEXT NOT NULL, activity_id TEXT NOT NULL,
        PRIMARY KEY (route_id, activity_id))''')
    conn.execute('CREATE INDEX IF NOT EXISTS planned_activity_links_activity ON planned_activity_links(activity_id)')


def interpolate(a, b, fraction):
    lon = (a[1] + fraction*((b[1]-a[1]+180)%360-180)+180)%360-180
    return [a[0]+fraction*(b[0]-a[0]), lon]


def heading(a, b):
    x = ((b[1]-a[1]+180)%360-180)*math.cos(math.radians((a[0]+b[0])/2))
    y = b[0]-a[0]
    norm = math.hypot(x, y)
    return (x/norm, y/norm) if norm else (0., 0.)


def intervals(segments):
    """Uniform intervals per GPX segment, preserving every internal vertex.

    Return (weight metres, geometry, sample). A sample contains lat, lon and
    local heading at the midpoint. The display geometry is never snapped.
    """
    lengths = [sum(planned_gpx.distance(a,b) for a,b in zip(s,s[1:])) for s in segments]
    step = max(SAMPLE_STEP, sum(lengths)/MAX_INTERVALS)
    result = []
    for seg, length in zip(segments, lengths):
        if length <= 0:
            continue
        edges = []
        cumulative = [0.]
        for a,b in zip(seg,seg[1:]):
            d = planned_gpx.distance(a,b)
            if d <= 0:
                continue
            edges.append((a,b,d))
            cumulative.append(cumulative[-1]+d)
        n = max(1, math.ceil(length/step))
        weight = cumulative[-1]/n
        j = k = 0
        for i in range(n):
            start, mid, end = weight*i, weight*(i+.5), weight*(i+1)
            while j+1<len(edges) and cumulative[j+1] <= start:
                j+=1
            a,b,d=edges[j]
            coords=[interpolate(a,b,max(0.,min(1.,(start-cumulative[j])/d)))]
            while k+1<len(edges) and cumulative[k+1] <= mid:
                k+=1
            a,b,d=edges[k]
            sample=(*interpolate(a,b,max(0.,min(1.,(mid-cumulative[k])/d))),*heading(a,b))
            while j+1<len(edges) and cumulative[j+1] < end:
                coords.append(list(edges[j][1][:2]));j+=1
            a,b,d=edges[j]
            coords.append(interpolate(a,b,max(0.,min(1.,(end-cumulative[j])/d))))
            result.append((weight,coords,sample))
    return result


def xyz(lat, lon):
    a,b=math.radians(lat),math.radians(lon)
    return (EARTH_RADIUS*math.cos(a)*math.cos(b), EARTH_RADIUS*math.cos(a)*math.sin(b), EARTH_RADIUS*math.sin(a))


def cell(p):
    return tuple(math.floor(v/TOLERANCE) for v in p)


class PlanIndex:
    """Index just the planned route, not the entire user's history."""
    def __init__(self, pieces):
        self.pieces=pieces
        self.points=[]
        self.grid=defaultdict(list)
        for i,(_,_,p) in enumerate(pieces):
            q=xyz(*p[:2]);self.points.append(q);self.grid[cell(q)].append(i)
        self.total=sum(p[0] for p in pieces)

    def compare(self, activity):
        """Weighted coverage in either direction, rejecting crossing headings.

        Samples are estimates, not road network identities. No direction/order
        claim is made. Reverse passages count as known.
        """
        length, samples=activity
        known=set(); matched_activity=0.
        for p in samples:
            q=xyz(p[1],p[2]);x,y,z=cell(q);found=False
            for a in range(x-1,x+2):
                for b in range(y-1,y+2):
                    for c in range(z-1,z+2):
                        for i in self.grid.get((a,b,c),()):
                            s=self.pieces[i][2]
                            if abs(p[3]*s[2]+p[4]*s[3]) < .5:
                                continue
                            if sum((u-v)**2 for u,v in zip(q,self.points[i])) <= TOLERANCE**2:
                                known.add(i);found=True
            if found: matched_activity+=p[5]
        covered=sum(self.pieces[i][0] for i in known)
        return known,dict(planned_m=self.total,activity_m=length,planned_covered_m=covered,
                          activity_covered_m=min(length,matched_activity),planned_pct=min(100.,100*covered/max(self.total,1e-12)),
                          activity_pct=min(100.,100*matched_activity/max(length,1e-12)))


def register(app, db, files, geometry, stamp, log_error):
    from flask import Blueprint, jsonify, request
    bp=Blueprint('planner_exploration',__name__,url_prefix='/api/planner-exploration')

    def get_plan(rid):
        with db() as conn:
            row=conn.execute('''SELECT r.revision,v.geometry FROM planned_routes r JOIN planned_route_revisions v
                ON v.route_id=r.id AND v.revision=r.revision WHERE r.id=? AND r.deleted=0''',(rid,)).fetchone()
        return row

    @bp.get('/<rid>')
    def analyse(rid):
        row=get_plan(rid)
        if row is None: return jsonify(error='Ruta no disponible'),404
        if request.args.get('revision',type=int)!=row['revision']:
            return jsonify(error='El recorrido ha cambiado. Vuelve a abrir la ruta.'),409
        pieces=intervals(json.loads(row['geometry']));index=PlanIndex(pieces)
        inventory=files();after=request.args.get('after','');chosen=request.args.get('activity','')
        if chosen and chosen not in inventory: return jsonify(error='Actividad no disponible'),404
        ids=[chosen] if chosen else sorted(i for i in inventory if i>after)
        known=set();matches=[];skipped=processed=0;last=None;usable=0;activity_paths=[]
        for aid in ids[:10]:
            path=inventory[aid];cold=False
            try:
                # Stop after a cold read to avoid long requests on the Pi.
                expected='comparison2:'+stamp(aid,path)
                with db() as conn:
                    cached=conn.execute('SELECT 1 FROM comparison_geometry WHERE id=? AND stamp=?',(aid,expected)).fetchone()
                cold=cached is None
                g=geometry(aid,path)
                if 'comparison2:'+stamp(aid,path)!=expected: raise ValueError('Actividad modificada durante el cálculo')
                if not g[1] or g[0]<=0: raise ValueError('Sin geometría GPS suficiente')
                flags,stats=index.compare(g);known.update(flags);usable+=1
                if chosen or min(stats['planned_pct'],stats['activity_pct'])>=80:
                    matches.append(dict(id=aid,**stats))
                if chosen:
                    paths=defaultdict(list)
                    for p in g[1]: paths[p[6]].append(p[1:3])
                    activity_paths=list(paths.values())
            except Exception as exc:
                skipped+=1;log_error(aid,exc)
            processed+=1;last=aid
            if cold: break
        if chosen and skipped: return jsonify(error='No se pudo analizar la actividad'),422
        result=dict(revision=row['revision'],known=sorted(known),processed=processed,skipped=skipped,usable=usable,
                    matches=matches,next_after=last if not chosen and processed<len(ids) else None)
        if chosen: result['activity_paths']=activity_paths
        current=get_plan(rid)
        if current is None or current['revision']!=row['revision']:
            return jsonify(error='El recorrido ha cambiado durante el análisis'),409
        if not after or chosen:
            result['pieces']=[[p[0],p[1]] for p in pieces]
        return jsonify(result)

    @bp.route('/<rid>/links',methods=['GET','POST'])
    def links(rid):
        inventory=files()
        if get_plan(rid) is None: return jsonify(error='Ruta no disponible'),404
        with db() as conn:
            if request.method=='POST':
                body=request.get_json(silent=True)
                aid=body.get('activity_id') if isinstance(body,dict) else None
                if not isinstance(aid,str) or aid not in inventory:
                    return jsonify(error='Actividad no disponible'),400
                conn.execute('BEGIN IMMEDIATE')
                if not conn.execute('SELECT 1 FROM planned_routes WHERE id=? AND deleted=0',(rid,)).fetchone():
                    return jsonify(error='Ruta no disponible'),404
                if conn.execute('SELECT 1 FROM hidden_routes WHERE id=? UNION SELECT 1 FROM purged_routes WHERE id=? UNION SELECT 1 FROM activity_sources WHERE member=?',(aid,aid,aid)).fetchone():
                    return jsonify(error='Actividad no disponible'),409
                conn.execute('INSERT OR IGNORE INTO planned_activity_links VALUES (?,?)',(rid,aid))
            rows=conn.execute('SELECT activity_id FROM planned_activity_links WHERE route_id=? ORDER BY activity_id',(rid,))
            return jsonify([dict(id=r[0],available=r[0] in inventory) for r in rows])

    @bp.delete('/<rid>/links/<aid>')
    def unlink(rid,aid):
        with db() as conn:
            conn.execute('DELETE FROM planned_activity_links WHERE route_id=? AND activity_id=?',(rid,aid))
        return jsonify(ok=True)

    app.register_blueprint(bp)
