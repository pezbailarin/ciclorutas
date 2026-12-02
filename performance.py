"""Compact time-weighted distributions from unthinned activity profiles."""
import math
from collections import defaultdict
import comparisons

VERSION = 'performance1:'
LIMITS = {'speed': 150, 'cadence': 300, 'power': 5000, 'heart_rate': 255}

def calculate(messages, source_format, provenance):
    rows = comparisons.profile(messages, source_format, provenance, thin=False)
    hist = {k: defaultdict(lambda: [0., 0.]) for k in (*LIMITS, 'grade')}
    origins = {k: set() for k in hist}
    observed = 0.
    window = None
    def add(k, value, dt, distance, origin):
        bucket = hist[k][math.floor(value)]
        bucket[0] += dt
        bucket[1] += distance
        origins[k].add(origin)
    for a,b in zip(rows, rows[1:]):
        if a['t'] is None or b['t'] is None or b['gap'] or a['paused'] or b['paused']:
            window = None
            continue
        dt = b['t'] - a['t']
        if not 0 < dt <= 30:
            window = None
            continue
        if a['active'] is not None and b['active'] is not None and abs(b['active']-a['active']-dt) > .05:
            window = None
            continue
        d = b['d']-a['d'] if a['d'] is not None and b['d'] is not None and not b['map_gap'] else 0
        if d < 0 or d > dt*150/3.6:
            window = None
            continue
        observed += dt
        for k, limit in LIMITS.items():
            v,w = a['values'].get(k), b['values'].get(k)
            if comparisons.finite(v) and comparisons.finite(w) and (0 < v <= limit if k=='heart_rate' else 0 <= v <= limit) and (0 < w <= limit if k=='heart_rate' else 0 <= w <= limit):
                add(k,v,dt,d,a['origins'].get(k,'registrado'))
        h,j = a['values'].get('altitude'),b['values'].get('altitude')
        if not (a['coord'] and b['coord'] and not b['map_gap'] and comparisons.finite(h) and comparisons.finite(j)):
            window = None
            continue
        if window is None: window = [h,0.,0.]
        window[1] += d; window[2] += dt
        if window[1] >= 50:
            grade = 100*(j-window[0])/window[1]
            if abs(grade)<=50: add('grade',grade,window[2],window[1],'calculado')
            window = None
    return {'observed':round(observed,3),'timer_verified':any(r['active'] is not None for r in rows),'channels':{k:{'bins':{str(v):[round(x,3) for x in pair] for v,pair in h.items()},'origins':sorted(origins[k])} for k,h in hist.items()}}
