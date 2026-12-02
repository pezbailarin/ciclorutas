"""Personal bests, computed on original samples, never on a display profile."""
from bisect import bisect_left, bisect_right
from comparisons import finite, profile
from duplicates import meters

DISTANCES = (1000, 5000, 10000, 20000, 30000, 40000, 50000, 75000, 100000)
VERSION = 'records2:'


def windows(rows, clock):
    """Split at missing positions/times, implausible jumps and recording gaps.
    Pauses with valid stationary observations remain part of elapsed time.
    """
    chunks=[]; chunk=[]
    for r in rows:
        d,t,c=r['d'],r[clock],r['coord']
        if not (finite(d) and finite(t) and c and finite(r['t'])):
            if len(chunk)>1: chunks.append(chunk)
            chunk=[]; continue
        if chunk:
            p=chunk[-1]; dt=r['t']-p['t']; delta=meters((None,*p['coord']),(None,*c))
            known_pause=(finite(p['active']) and finite(r['active']) and 0<=r['active']-p['active']<=min(30,dt) and dt-(r['active']-p['active'])>=10 and delta<=5 and not r.get('segment_start'))
            if r.get('segment_start') or (r['map_gap'] and not known_pause) or dt<=0 or (dt>30 and not known_pause) or t<p[clock] or delta>35*dt or (clock=='active' and t==p[clock] and delta>5):
                if len(chunk)>1: chunks.append(chunk)
                chunk=[]
        chunk.append(r)
    if len(chunk)>1: chunks.append(chunk)
    return chunks


def at(xs,ts,x,departure):
    """Interpolate a boundary; at a stop use departure for starts, arrival for ends."""
    i=bisect_right(xs,x)-1 if departure else bisect_left(xs,x)
    if 0<=i<len(xs) and xs[i]==x: return ts[i],i,i,0.
    j=bisect_right(xs,x); i=j-1
    f=(x-xs[i])/(xs[j]-xs[i]); return ts[i]+f*(ts[j]-ts[i]),i,j,f


def best_intervals(rows, distances=DISTANCES):
    out={}
    for clock in ('t','active'):
        best={}
        for chunk in windows(rows,clock):
            xs=[r['d'] for r in chunk]; ts=[r[clock] for r in chunk]
            for length in distances:
                if xs[-1]-xs[0]<length: continue
                # A piecewise linear minimum occurs when one boundary is a sample.
                starts={x for x in xs if x<=xs[-1]-length}
                starts.update(x-length for x in xs if x-length>=xs[0])
                for x in starts:
                    end=x+length
                    if x<xs[0] or end>xs[-1]: continue
                    a,ai,aj,af=at(xs,ts,x,True); b,bi,bj,bf=at(xs,ts,end,False)
                    duration=b-a
                    if duration<=0 or length/duration>35: continue
                    def elapsed(i,j,f): return chunk[i]['t']+f*(chunk[j]['t']-chunk[i]['t'])
                    start_t,end_t=elapsed(ai,aj,af),elapsed(bi,bj,bf)
                    candidate=dict(seconds=duration,start_m=x,end_m=end,start_t=start_t,end_t=end_t)
                    old=best.get(str(length))
                    if old is None or (duration,start_t)<(old['seconds'],old['start_t']): best[str(length)]=candidate
        out['total' if clock=='t' else clock]=best
    return out


def calculate(messages, provenance, source_format=''):
    rows=profile(messages,'',provenance,thin=False)
    # Max speed must have corroboration by adjacent samples; ignore calculated/isolated spikes.
    speeds=[]; previous=None
    for r in rows:
        speed=r['values']['speed']; t=r['t']
        if r['origins'].get('speed')=='calculado': speed=None
        if previous and finite(speed) and finite(t) and not r['gap']:
            p,pt=previous
            if 0<t-pt<=10 and 0<=speed<=100 and 0<=p<=100 and abs(speed-p)<=max(8,.2*max(speed,p)):
                speeds.append(min(speed,p)/3.6)
        previous=(speed,t) if finite(speed) and finite(t) else None
    from duplicates import epoch
    origin=next((epoch(r.get("timestamp")) for k,r in messages if k=="record" and epoch(r.get("timestamp")) is not None),None)
    native=next((r for k,r in reversed(messages) if k=='session'),{})
    summary_origins={}
    for key in ('total_distance','total_timer_time','total_elapsed_time','avg_speed','enhanced_avg_speed','total_ascent','avg_heart_rate','avg_cadence','avg_power'):
        if native.get(key) is None: continue
        channel={'avg_heart_rate':'heart_rate','avg_cadence':'cadence','avg_power':'power','avg_speed':'speed','enhanced_avg_speed':'speed','total_ascent':'altitude'}.get(key)
        origin_text='registrado (sesión FIT)' if source_format=='.fit' else 'registrado (resumen TCX)' if key in native.get('recorded_fields',[]) else 'calculado (XML)'
        if channel in provenance and provenance[channel]!=provenance.get('primary'): origin_text='fuente fusionada / mixta'
        summary_origins[key]=origin_text
    return dict(intervals=best_intervals(rows),max_speed=max(speeds,default=None),epoch=origin,origins=summary_origins)
