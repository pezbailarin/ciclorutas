"""Local duplicate detection and non-destructive composition of activities.
All coordinates are normalized to degrees; all comparable times are UTC seconds.
A match is a suggestion, never permission to merge.
"""
import bisect
import datetime
import math
import json


def epoch(value):
    if not isinstance(value, datetime.datetime): return None
    return (value if value.tzinfo else value.replace(tzinfo=datetime.timezone.utc)).timestamp()


def fingerprint(messages):
    points=[]
    for kind,r in messages:
        if kind!='record': continue
        t=epoch(r.get('timestamp')); a=r.get('position_lat'); b=r.get('position_long')
        if isinstance(a,(int,float)) and isinstance(b,(int,float)) and abs(a)<=2**30 and abs(b)<=2**31:
            points.append((t,a*180/2**31,b*180/2**31))
    timed=[p for p in points if p[0] is not None]
    if len(timed)>=2 and len(timed)>=len(points)*.5:
        return sorted(timed)
    return [(None,p[1],p[2]) for p in points]


def meters(a,b):
    lat=math.radians((a[1]+b[1])/2)
    dl=(a[2]-b[2]+180)%360-180
    return math.hypot((a[1]-b[1])*111195,dl*111195*math.cos(lat))


def timed(points):
    return len(points)>=2 and points[0][0] is not None and points[-1][0]>points[0][0]


def by_distance(points,n=100):
    cumulative=[0.]
    for a,b in zip(points,points[1:]): cumulative.append(cumulative[-1]+meters(a,b))
    distance=cumulative[-1]
    if distance<=0: return distance,[]
    result=[]
    for k in range(n+1):
        target=distance*k/n; i=min(len(points)-1,max(1,bisect.bisect_left(cumulative,target)))
        a,b=points[i-1],points[i]; delta=cumulative[i]-cumulative[i-1]
        f=(target-cumulative[i-1])/delta if delta else 0
        result.append((None,a[1]+(b[1]-a[1])*f,a[2]+((b[2]-a[2]+180)%360-180)*f))
    return distance,result


def reduce_track(points):
    """For timed tracks preserve a sample every 2s and the end. Untimed tracks
    are resampled by distance to avoid retaining huge lists for manual scans."""
    if not timed(points): return by_distance(points,200)[1] if len(points)>1 else points
    reduced=[]
    for point in points:
        if not reduced or point[0]-reduced[-1][0]>=2: reduced.append(point)
    if reduced[-1]!=points[-1]: reduced.append(points[-1])
    return reduced


def ordered_alignment(source, target):
    """Monotonic spatial matches, with a bounded progress window. No external dependencies."""
    if len(source)<2 or len(target)<2: return []
    def progress(points):
        d=[0.]
        for a,b in zip(points,points[1:]): d.append(d[-1]+meters(a,b))
        return [v/d[-1] for v in d] if d[-1]>0 else []
    sp,tp=progress(source),progress(target)
    if not sp or not tp: return []
    grid={}; lat0=math.radians((source[0][1]+target[0][1])/2); scale=max(.01,math.cos(lat0))
    def cell(p): return (math.floor(p[1]*111195/40),math.floor(p[2]*111195*scale/40))
    for j,q in enumerate(target): grid.setdefault(cell(q),[]).append(j)
    last=0; matches=[]
    for i,p in enumerate(source):
        x,y=cell(p); low=max(last,bisect.bisect_left(tp,sp[i]-.15)); high=bisect.bisect_right(tp,sp[i]+.15)
        best=None
        for dx in (-1,0,1):
            for dy in (-1,0,1):
                js=grid.get((x+dx,y+dy),[])
                for j in js[bisect.bisect_left(js,low):bisect.bisect_left(js,high)]:
                    distance=meters(p,target[j])
                    score=distance+abs(sp[i]-tp[j])*100
                    if distance<=40 and (best is None or score<best[0]): best=(score,j,distance)
        if best is not None:
            last=best[1]; matches.append((i,last,best[2]))
    return matches


def spatial_match(a,b,overlap,da,db):
    # Deliberately conservative: full tracks with substantial shared clock time.
    if min(overlap/da,overlap/db)<.65: return None
    if meters(a[0],b[0])>250 or meters(a[-1],b[-1])>250: return None
    xa=by_distance(a,250); xb=by_distance(b,250)
    if min(xa[0],xb[0])<=0 or min(xa[0],xb[0])/max(xa[0],xb[0])<.85: return None
    x,y=xa[1],xb[1]
    ab=ordered_alignment(x,y); ba=ordered_alignment(y,x)
    geo=min(len(ab)/len(x),len(ba)/len(y))
    if geo<.9: return None
    # Review required: geographic agreement cannot establish clock equivalence.
    return dict(level='posible',method='spatial',geographic=round(geo*100,1),overlap_a=round(overlap/da*100,1),overlap_b=round(overlap/db*100,1),samples=min(len(ab),len(ba)),time_difference=round(abs(a[0][0]-b[0][0])))


def sensor_clock(primary, secondary):
    """Return a timestamp mapping, or None if safe alignment is unavailable."""
    a,b=reduce_track(fingerprint(primary)),reduce_track(fingerprint(secondary))
    match=compare(a,b)
    if not match or match['level']=='sin fecha': return None
    if match.get('method')!='spatial' and match['geographic']>=90:
        ats,bts=[p[0] for p in a],[p[0] for p in b]
        def direct(t):
            i,j=nearest(ats,t,8),nearest(bts,t,8)
            return t if i is not None and j is not None and meters(a[i],b[j])<=40 else None
        return direct
    if match.get('method')!='spatial': return None
    # Align in source order. Reject ambiguous stationary/loop matches by requiring
    # reciprocal nearest ordered matches and short interpolation intervals.
    forward=ordered_alignment(b,a); reverse={i:j for i,j,d in ordered_alignment(a,b) if d<=15}
    anchors=[]
    for i,j,d in forward:
        if d>15 or j not in reverse or abs(b[reverse[j]][0]-b[i][0])>6: continue
        x,y=b[i][0],a[j][0]
        if anchors and (x<=anchors[-1][0] or y<=anchors[-1][1]): continue
        anchors.append((x,y))
    if len(anchors)<max(3,len(b)*.5): return None
    xs=[x for x,y in anchors]
    def mapped(t):
        i=bisect.bisect_left(xs,t)
        if i<len(xs) and xs[i]==t: return anchors[i][1]
        if i==0 or i==len(xs): return None
        x,y=anchors[i-1]; xx,yy=anchors[i]
        if xx-x>12 or yy-y>12 or abs((yy-y)-(xx-x))>5: return None
        return y+(t-x)/(xx-x)*(yy-y)
    return mapped


def compare(a,b):
    if len(a)<2 or len(b)<2: return None
    if not timed(a) or not timed(b):
        if meters(a[0],b[0])>250 or meters(a[-1],b[-1])>250: return None
        da,xa=by_distance(a); db,xb=by_distance(b)
        if min(da,db)<=0 or min(da,db)/max(da,db)<.85: return None
        geo=sum(meters(p,q)<=40 for p,q in zip(xa,xb))/len(xa)
        if geo<.85: return None
        return dict(level='sin fecha',geographic=round(geo*100,1),overlap_a=None,overlap_b=None,samples=len(xa))
    lo=max(a[0][0],b[0][0]); hi=min(a[-1][0],b[-1][0]); overlap=hi-lo
    da=a[-1][0]-a[0][0]; db=b[-1][0]-b[0][0]
    if overlap<min(60,min(da,db)*.5): return None
    x,y=(a,b) if da<=db else (b,a)
    ts=[p[0] for p in y]; common=[p for p in x if lo<=p[0]<=hi]
    sample=common[::max(1,len(common)//1000)]
    distances=[]
    for p in sample:
        i=bisect.bisect_left(ts,p[0]); choices=y[max(0,i-1):i+1]
        if choices:
            q=min(choices,key=lambda q:abs(q[0]-p[0]))
            if abs(q[0]-p[0])<=5: distances.append(meters(p,q))
    count=len(sample)
    if len(distances)<3 or len(distances)<count*.3: return spatial_match(a,b,overlap,da,db)
    geo=sum(d<=40 for d in distances)/len(distances)
    if geo<.9:
        spatial=spatial_match(a,b,overlap,da,db)
        if spatial: return spatial
        if geo<.65: return None
    coverage=min(overlap/da,overlap/db); contained=max(overlap/da,overlap/db)
    level='alta' if geo>=.9 and coverage>=.85 and len(distances)>=count*.75 else 'parcial' if geo>=.9 and contained>=.85 else 'posible'
    return dict(level=level, method='time', geographic=round(geo*100,1), overlap_a=round(overlap/da*100,1),overlap_b=round(overlap/db*100,1),samples=len(distances),time_difference=round(abs(a[0][0]-b[0][0])))


def quality(path,messages):
    rows=[r for k,r in messages if k=='record']
    gps=fingerprint(messages)
    duration=gps[-1][0]-gps[0][0] if timed(gps) else 0
    session=next((v for k,v in reversed(messages) if k=='session'),{})
    # Prefer a complete time interval; small differences are a tie, resolved by
    # native session statistics, FIT, and GPS coverage, not the import order.
    return (round(duration/300),bool(session.get('total_timer_time')),path.suffix.lower()=='.fit',len(gps),len(rows),str(path))


def measurement(r,key):
    aliases=('enhanced_'+key,key) if key in ('altitude','speed') else (key,)
    for alias in aliases:
        v=r.get(alias)
        if not isinstance(v,(int,float)) or not math.isfinite(v): continue
        if key=='heart_rate' and not 0<v<=255: continue
        if key in ('speed','cadence','power') and v<0: continue
        return v
    return None


def nearest(times,t,limit=2.5):
    if not times or t<times[0] or t>times[-1]: return None
    i=bisect.bisect_left(times,t)
    candidates=range(max(0,i-1),min(len(times),i+1))
    j=min(candidates,key=lambda j:abs(times[j]-t))
    return j if abs(times[j]-t)<=limit else None


def combine(sources):
    """One coherent primary track and complementary channels aligned by time.
    Source files stay immutable. Do not mix distances or add overlapping track
    lengths. No temporal alignment is attempted for undated sources.
    Keep the primary's valid native samples; use the best available matching
    source for gaps. Mean/max of a supplementary channel use distinct source
    observations, not the repeated points created by aligning the two grids.
    """
    if not sources: raise ValueError('Sin fuentes')
    ordered=sorted(sources,key=lambda item:quality(item[1],item[2]),reverse=True)
    primary,_,messages=ordered[0]
    result=[(k,dict(r)) for k,r in messages]
    records=[r for k,r in result if k=='record']
    sessions=[r for k,r in result if k=='session']
    provenance={'primary':primary}
    clocks={rid:sensor_clock(messages,msgs) for rid,path,msgs in ordered[1:]}
    for key in ('heart_rate','cadence','power','temperature','altitude','speed'):
        valid=[r for r in records if measurement(r,key) is not None]
        if valid: provenance[key]=primary
        # Never splice derived altitude or speed across a partially populated
        # primary: that would silently change elevation/distance coherence.
        if valid and key in ('altitude','speed'): continue
        missing=[r for r in records if measurement(r,key) is None and epoch(r.get('timestamp')) is not None]
        if not missing: continue
        best=None
        for rid,path,msgs in ordered[1:]:
            clock=clocks[rid]
            if clock is None: continue
            values=sorted((mapped,v) for k,r in msgs if k=='record' and (t:=epoch(r.get('timestamp'))) is not None and (v:=measurement(r,key)) is not None and (mapped:=clock(t)) is not None)
            if not values: continue
            times=[t for t,v in values]
            matches=[(r,j) for r in missing if (j:=nearest(times,epoch(r['timestamp']))) is not None]
            if matches and (best is None or len(matches)>len(best[2])): best=(rid,values,matches)
        if not best: continue
        rid,values,matches=best; used=set()
        for r,j in matches:
            r[key]=values[j][1]; used.add(j)
        provenance[key]=[primary,rid] if valid else rid
        if key in ('heart_rate','cadence','power','speed'):
            vals=[measurement(r,key) for r in valid]+[values[j][1] for j in used]
            for session in sessions:
                session['avg_'+key]=sum(vals)/len(vals); session['max_'+key]=max(vals)
        if key=='altitude' and not valid:
            anchor=None; ascent=descent=0.; count=0
            for r in records:
                v=measurement(r,key)
                if v is None or r.get('segment_start'): anchor=None
                if v is None: continue
                count+=1
                if anchor is None: anchor=v
                elif abs(v-anchor)>=3:
                    ascent+=max(0,v-anchor); descent+=max(0,anchor-v); anchor=v
            if count>1:
                for session in sessions: session.update(total_ascent=ascent,total_descent=descent)
    # Device identifiers may come from any of the original sources.
    for rid,path,msgs in ordered[1:]:
        result.extend((k,dict(r)) for k,r in msgs if k=='device_info')
    return tuple(result),provenance


class BikeConflict(ValueError):
    pass


def metadata(conn,rid):
    result={}
    for table in ('route_names','route_notes','route_bikes','route_added','personalized_routes'):
        row=conn.execute(f'SELECT * FROM {table} WHERE id=?',(rid,)).fetchone()
        result[table]=list(row)[1:] if row else None
    return result


def put_metadata(conn,rid,table,values):
    if values is None: conn.execute(f'DELETE FROM {table} WHERE id=?',(rid,))
    else: conn.execute(f'INSERT OR REPLACE INTO {table} VALUES ('+','.join('?' for _ in range(len(values)+1))+')',(rid,*values))


def merge_metadata(conn,keep,drop,bike_choice=None):
    """Caller holds an immediate SQLite transaction and the photo/backup lock."""
    old=metadata(conn,keep); other=metadata(conn,drop); new=dict(old)
    if not old['route_names']: new['route_names']=other['route_names']
    first=old['route_notes']; second=other['route_notes']
    if second and second!=first:
        combined=(first[0]+'\n\n' if first else '')+second[0]
        new['route_notes']=[combined]
    if other['personalized_routes'] is not None: new['personalized_routes']=[]
    if other['route_added'] and (not old['route_added'] or other['route_added'][0]<old['route_added'][0]): new['route_added']=other['route_added']
    current=old['route_bikes']; alt=other['route_bikes']
    if current and alt and current[1]==alt[1]=='manual' and current[0]!=alt[0]:
        decision=bike_choice
        if decision not in (keep,drop): raise BikeConflict('Las bicicletas asignadas manualmente son distintas')
        new['route_bikes']=current if decision==keep else alt
    elif alt and (not current or (alt[1]=='manual' and current[1]!='manual') or (current[1]!='manual' and not current[0] and alt[0])): new['route_bikes']=alt
    pois=[r[0] for r in conn.execute('SELECT id FROM poi WHERE route=?',(drop,))]
    assets=[r[0] for r in conn.execute('SELECT asset FROM immich_imports WHERE route=?',(drop,))]
    children=[r[0] for r in conn.execute('SELECT member FROM activity_sources WHERE canonical=? ORDER BY sequence',(drop,))]
    snapshot=dict(before=old,after=new,pois=pois,assets=assets,original=other,children=children)
    for table,values in new.items(): put_metadata(conn,keep,table,values)
    conn.execute('UPDATE poi SET route=? WHERE route=?',(keep,drop))
    conn.execute('UPDATE immich_imports SET route=? WHERE route=?',(keep,drop))
    sequence=conn.execute('SELECT COALESCE(MAX(sequence),0)+1 FROM activity_sources').fetchone()[0]
    conn.execute('INSERT INTO activity_sources VALUES (?,?,?,?)',(drop,keep,json.dumps(snapshot),sequence))
    conn.execute('UPDATE activity_sources SET canonical=? WHERE canonical=?',(keep,drop))
    conn.execute('DELETE FROM duplicate_candidates WHERE a IN (?,?) OR b IN (?,?)',(keep,drop,keep,drop))


def undo_metadata(conn,rid,row):
    """Restore original associations without overwriting subsequent user edits."""
    snap=json.loads(row['snapshot']); member=row['member']
    current=metadata(conn,rid)
    # Never overwrite edits made after the merge; originals remain in the separated activity.
    for table,before in snap['before'].items():
        if current[table]==snap['after'][table]: put_metadata(conn,rid,table,before)
    conn.executemany('UPDATE poi SET route=? WHERE id=? AND route=?',[(member,p,rid) for p in snap['pois']])
    conn.executemany('UPDATE immich_imports SET route=? WHERE asset=? AND route=?',[(member,a,rid) for a in snap['assets']])
    conn.execute('DELETE FROM activity_sources WHERE member=?',(member,))
    conn.executemany('UPDATE activity_sources SET canonical=? WHERE member=? AND canonical=?',[(member,c,rid) for c in snap.get('children',[])])
    if conn.execute('SELECT 1 FROM hidden_routes WHERE id=?',(rid,)).fetchone(): conn.execute('INSERT OR IGNORE INTO hidden_routes VALUES (?)',(member,))



def candidate_clusters(pairs):
    """Connected components for display, complete flag for safe bulk action."""
    graph={}; edges=set()
    for a,b in pairs:
        graph.setdefault(a,set()).add(b); graph.setdefault(b,set()).add(a); edges.add(tuple(sorted((a,b))))
    out=[]; seen=set()
    for node in sorted(graph):
        if node in seen: continue
        todo=[node]; members=set()
        while todo:
            n=todo.pop()
            if n in members: continue
            members.add(n); todo.extend(graph[n]-members)
        seen.update(members); ids=sorted(members)
        out.append(dict(ids=ids,complete=all(tuple(sorted((a,b))) in edges for i,a in enumerate(ids) for b in ids[i+1:])))
    return out
