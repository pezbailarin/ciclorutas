"""Read-only activity comparisons. Distances on plots are GPS-derived metres.
Similarity is a directional spatial coverage estimate, not duplicate detection.
"""
import math
from collections import defaultdict
from duplicates import meters, epoch, measurement

TOLERANCE = 40


def finite(v):
    return isinstance(v, (int, float)) and math.isfinite(v)


def geometry(messages):
    segments=[]; segment=[]; prev=None
    for kind,r in messages:
        if kind!='record': continue
        a,b=r.get('position_lat'),r.get('position_long')
        if not (finite(a) and finite(b) and abs(a)<=2**30 and abs(b)<=2**31):
            if segment: segments.append(segment); segment=[]
            prev=None; continue
        p=(epoch(r.get('timestamp')),a*180/2**31,b*180/2**31)
        if r.get('segment_start') or (prev and (meters(prev,p)>1000 or (p[0] is not None and prev[0] is not None and p[0]-prev[0]>120))):
            if segment: segments.append(segment)
            segment=[]
        segment.append(p); prev=p
    if segment: segments.append(segment)
    return segments


def samples(segments):
    length=sum(meters(a,b) for s in segments for a,b in zip(s,s[1:]))
    step=max(25,length/5000); result=[]
    for si,s in enumerate(segments):
        edges=[]; cumulative=[0.]
        for a,b in zip(s,s[1:]):
            d=meters(a,b)
            if d<.1: continue
            edges.append((a,b,d)); cumulative.append(cumulative[-1]+d)
        n=max(1,math.ceil(cumulative[-1]/step)); j=0
        for i in range(n):
            if not edges: break
            weight=cumulative[-1]/n; target=(i+.5)*weight
            while j+1<len(edges) and cumulative[j+1]<target: j+=1
            a,b,d=edges[j]; f=(target-cumulative[j])/d
            dx=((b[2]-a[2]+180)%360-180)*math.cos(math.radians((a[1]+b[1])/2)); dy=b[1]-a[1]
            norm=math.hypot(dx,dy)
            if not norm: continue
            lon=(a[2]+f*((b[2]-a[2]+180)%360-180)+180)%360-180
            result.append((None,a[1]+f*dy,lon,dx/norm,dy/norm,weight,si))
    return length,result


def index(points,scale):
    grid=defaultdict(list)
    for p in points: grid[cell(p,scale)].append(p)
    return grid


def cell(p,scale): return (math.floor(p[1]*111195/40),math.floor(p[2]*111195*scale/40))


def coverage(source,target,scale):
    grid=index(target,scale); total=0.; counts=[0.,0.]; streak=[0.,0.]; longest=[0.,0.]; previous_segment=None
    for p in source:
        x,y=cell(p,scale); same=opposite=False
        if p[6]!=previous_segment: streak=[0.,0.]
        previous_segment=p[6]; total+=p[5]
        for i in (-1,0,1):
            for j in (-1,0,1):
                for q in grid.get((x+i,y+j),()):
                    if meters(p,q)>TOLERANCE: continue
                    dot=p[3]*q[3]+p[4]*q[4]
                    same |= dot>=.5; opposite |= dot<=-.5
                    if same and opposite: break
        for i,ok in enumerate((same,opposite)):
            if ok: counts[i]+=p[5]
            streak[i]=streak[i]+p[5] if ok else 0.; longest[i]=max(longest[i],streak[i])
    return tuple(c/max(total,1) for c in counts),longest


def similarity(a,b):
    da,x=a; db,y=b
    if min(da,db)<100 or not x or not y: return None
    if max(p[1] for p in x)+.001<min(p[1] for p in y) or max(p[1] for p in y)+.001<min(p[1] for p in x): return None
    scale=max(.01,math.cos(math.radians((x[0][1]+y[0][1])/2)))
    ab,la=coverage(x,y,scale); ba,lb=coverage(y,x,scale)
    direction=0 if min(ab[0],ba[0])>=min(ab[1],ba[1]) else 1
    u,v=ab[direction],ba[direction]; common=min(u*da,v*db)
    if common<min(500,min(da,db)*.8) or min(la[direction],lb[direction])<min(500,min(da,db)*.7): return None
    if min(u,v)>=.95: level='same'
    elif min(u,v)>=.80: level='similar'
    elif max(u,v)>=.90: level='partial'
    else: level='shared'
    return dict(level=level, direction='reverse' if direction else 'forward', ambiguous_direction=min(ab[0],ba[0],ab[1],ba[1])>=.8, coverage_a=round(u*100,1),coverage_b=round(v*100,1),common_m=round(common),approximate=True)


FIELDS={'speed':('enhanced_speed','speed'), 'altitude':('enhanced_altitude','altitude'), 'heart_rate':('heart_rate',), 'cadence':('cadence',), 'power':('power',), 'temperature':('temperature',)}


def profile(messages,source_format,provenance,thin=True):
    rows=[]; previous=None; distance=0.; start=None; active=0.; running=None; event_seen=False; last_t=None; broken=True
    events=[(epoch(r.get('timestamp')),r.get('event_type')) for k,r in messages if k=='event' and r.get('event')=='timer' and epoch(r.get('timestamp')) is not None]
    events.sort(key=lambda e:e[0]); ei=0
    if not events or events[0][1]!='start': events=[]
    for kind,r in messages:
        if kind!='record': continue
        t=epoch(r.get('timestamp')); a,b=r.get('position_lat'),r.get('position_long')
        if t is not None and start is None: start=t
        paused_interval=False
        if t is not None and events and (last_t is None or t>=last_t):
            cursor=last_t if last_t is not None else t
            while ei<len(events) and events[ei][0]<=t:
                et,etype=events[ei]; ei+=1
                if running and et>cursor: active+=et-cursor
                if running is False or str(etype).startswith('stop'): paused_interval=True
                cursor=max(cursor,et)
                if etype=='start': running=True; event_seen=True
                elif str(etype).startswith('stop'): running=False; event_seen=True
            if running and t>cursor: active+=t-cursor
        gap=not rows or r.get('segment_start') or (t is not None and last_t is not None and (t-last_t>30 or t<last_t)) or paused_interval or running is False
        map_gap=broken or r.get('segment_start') or (t is not None and last_t is not None and t-last_t>120)
        coord=[a*180/2**31,b*180/2**31] if finite(a) and finite(b) and abs(a)<=2**30 and abs(b)<=2**31 else None
        if coord and previous and not r.get('segment_start'):
            d=meters((None,*previous),(None,*coord))
            if d<=1000 and not (t is not None and last_t is not None and t-last_t>120): distance+=d
            else: gap=True; map_gap=True
        previous=coord; broken=coord is None; last_t=t
        values={}; origins={}
        for key,keys in FIELDS.items():
            v=measurement(r,key)
            values[key]=v*3.6 if key=='speed' and v is not None else v
            if v is not None:
                origin='calculado' if key=='speed' and r.get('speed_calculated') else 'registrado'
                if key in provenance and provenance[key]!=provenance.get('primary'): origin='fuente fusionada / mixta'
                origins[key]=origin
        rows.append(dict(d=round(distance,2) if coord else None,t=round(t-start,2) if t is not None and start is not None else None,active=round(active,2) if event_seen and t is not None else None,coord=coord,gap=bool(gap),map_gap=bool(map_gap),paused=running is False,values=values,origins=origins))
        if not thin: rows[-1]['segment_start']=bool(r.get('segment_start'))
    # Bound client payload; never bridge missing channels, gaps or pauses when thinning.
    if thin and len(rows)>6000:
        step=math.ceil(len(rows)/6000); reduced=[]
        for i in range(0,len(rows),step):
            block=rows[i:i+step]; row=block[0].copy(); row['values']=row['values'].copy(); row['origins']=row['origins'].copy()
            row['gap']=any(r['gap'] for r in block)
            row['map_gap']=any(r['map_gap'] or r['coord'] is None for r in block)
            for key in FIELDS:
                if any(r['values'][key] is None for r in block): row['values'][key]=None
            reduced.append(row)
        if reduced[-1]['d']!=rows[-1]['d'] or reduced[-1]['t']!=rows[-1]['t']: reduced.append(rows[-1])
        rows=reduced
    return rows
