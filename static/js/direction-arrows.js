/* Screen-space direction markers, independent of the underlying map renderer. */
(function(C){
  'use strict';
  function directionMarkers(points, spacing=150, window=24){
    const p=[], d=[];
    for(const point of points){
      if(!Number.isFinite(point.x)||!Number.isFinite(point.y))continue;
      const prev=p[p.length-1], length=prev?Math.hypot(point.x-prev.x,point.y-prev.y):0;
      if(prev&&!length)continue;
      p.push(point);d.push(prev?d[d.length-1]+length:0);
    }
    if(p.length<2)return [];
    const total=d[d.length-1];
    function at(distance){
      distance=Math.max(0,Math.min(total,distance));
      let lo=0,hi=d.length-1;
      while(hi-lo>1){const mid=(lo+hi)>>1;if(d[mid]<=distance)lo=mid;else hi=mid;}
      const t=(distance-d[lo])/(d[hi]-d[lo]);
      return {x:p[lo].x+(p[hi].x-p[lo].x)*t,y:p[lo].y+(p[hi].y-p[lo].y)*t};
    }
    const out=[];
    for(let target=spacing;target<total;target+=spacing){
      let best=null;
      for(const offset of [0,-12,12,-24,24,-36,36]){
        const s=target+offset;
        if(s<window||s>total-window)continue;
        const a=at(s-window),b=at(s+window),c=at(s);
        const dx=b.x-a.x,dy=b.y-a.y, len=Math.hypot(dx,dy);
        const straightness=len/(2*window);
        if(straightness<0.72)continue; // a tight bend or real reversal: omit if no suitable nearby segment
        const score=straightness-Math.abs(offset)*0.004;
        if(!best||score>best.score)best={x:c.x,y:c.y,angle:Math.atan2(dy,dx)*180/Math.PI,score};
      }
      if(best)out.push(best);
    }
    return out;
  }
  C.directionMarkers=directionMarkers;
})(globalThis.Ciclorutas=globalThis.Ciclorutas||{});
