(function(root){
  'use strict';
  const C=root.Ciclorutas||(root.Ciclorutas={});
  const BASE=25;
  // Projected metres; nested grids ensure one vote per activity at every scale.
  function resolution(zoom){return BASE*2**Math.max(0,Math.min(14,16-Math.floor(Number.isFinite(zoom)?zoom:11)));}
  function aggregate(routes,size){
    const factor=size/BASE,counts=new Map();let max=0,activities=0;
    for(const route of routes){
      const seen=new Set();
      for(const cell of route||[]){if(!Array.isArray(cell)||!Number.isInteger(cell[0])||!Number.isInteger(cell[1]))continue;seen.add(Math.floor(cell[0]/factor)+','+Math.floor(cell[1]/factor));}
      if(seen.size)activities++;
      for(const key of seen){const n=(counts.get(key)||0)+1;counts.set(key,n);max=Math.max(max,n);}
    }
    return {counts,max,activities,size};
  }
  function bounded(routes,size,limit=12000){let result=aggregate(routes,size);while(result.counts.size>limit&&size<BASE*2**24){size*=2;result=aggregate(routes,size);}return result;}
  function color(n,max){const t=max<=1?0:(n-1)/(max-1);return `hsl(${Math.round(220*(1-t))},90%,48%)`;}
  function opacity(value){const n=Number(value);return Number.isFinite(n)&&value!==null&&value!==''?Math.max(10,Math.min(100,n)):65;}
  C.Heatmap={BASE,resolution,aggregate,bounded,color,opacity};
})(globalThis);

(function(root){
  'use strict';
  const H=root.Ciclorutas.Heatmap,R=6378137,D=Math.PI/180;
  const project=p=>[R*p[1]*D,R*Math.log(Math.tan(Math.PI/4+Math.max(-85.05112878,Math.min(85.05112878,p[0]))*D/2))];
  const unproject=p=>[(2*Math.atan(Math.exp(p[1]/R))-Math.PI/2)/D,p[0]/R/D];
  function lineResolution(zoom){return zoom>=16?12:zoom>=13?24:48;}
  function lineWeight(zoom){return zoom>=17?5:zoom>=14?4:3;}
  // Spatial index only: never draw the cells. Subdivide long simplified segments
  // so sparse GPS points cannot leave holes in the frequency calculation.
  function lines(routes,requested,budget=180000){
    let length=0,edges=0;
    for(const route of routes){let prev=null;
      for(const p of route||[]){
        if(!Array.isArray(p)||!Number.isFinite(p[0])||!Number.isFinite(p[1])||Math.abs(p[0])>90||Math.abs(p[1])>180){prev=null;continue;}
        const xy=project(p);if(prev){const d=Math.hypot(xy[0]-prev[0],xy[1]-prev[1]);if(!d)continue;length+=d;edges++;}prev=xy;
      }
    }
    // Rebuild per route, preserving identity even when a route has gaps.
    const size=Math.max(requested,2*length/Math.max(1,budget-edges));
    const index=new Map(),pieces=[];let activities=0;
    const key=(x,y)=>x+','+y;
    for(let id=0;id<routes.length;id++){
      let prev=null,run=[],has=false;
      function finish(){if(run.length)pieces.push(run);run=[];}
      for(const p of routes[id]||[]){
        if(!Array.isArray(p)||!Number.isFinite(p[0])||!Number.isFinite(p[1])||Math.abs(p[0])>90||Math.abs(p[1])>180){finish();prev=null;continue;}
        const xy=project(p);if(prev){const dx=xy[0]-prev[0],dy=xy[1]-prev[1],d=Math.hypot(dx,dy);if(!d)continue;
          const steps=Math.max(1,Math.ceil(d/(size/2)));let a=prev;
          for(let j=1;j<=steps;j++){const b=j===steps?xy:[prev[0]+dx*j/steps,prev[1]+dy*j/steps];const x=Math.floor((a[0]+b[0])/2/size),y=Math.floor((a[1]+b[1])/2/size),k=key(x,y);let ids=index.get(k);if(!ids)index.set(k,ids=new Set());ids.add(id);run.push({a,b,x,y,k});a=b;has=true;}
        }prev=xy;
      }finish();if(has)activities++;
    }
    const counts=new Map();let max=0;
    // A neighbouring bin compensates for small GPS offsets and grid boundaries.
    // This is a proximity estimate, not exact map matching to a road network.
    for(const run of pieces)for(const p of run){if(counts.has(p.k))continue;const ids=new Set();for(let x=p.x-1;x<=p.x+1;x++)for(let y=p.y-1;y<=p.y+1;y++){const cell=index.get(key(x,y));if(cell)for(const id of cell)ids.add(id);}counts.set(p.k,ids.size);max=Math.max(max,ids.size);}
    const groups=new Map();
    for(const run of pieces){let last=-1,coords=null;for(const p of run){const n=counts.get(p.k),bucket=max<=1?0:Math.round(11*(n-1)/(max-1));if(bucket!==last){if(!groups.has(bucket))groups.set(bucket,[]);coords=[unproject(p.a)];groups.get(bucket).push(coords);last=bucket;}coords.push(unproject(p.b));}}
    return {groups,max,activities,size,segments:pieces.reduce((n,r)=>n+r.length,0)};
  }
  function hasLine(points){let prev=null;for(const p of points||[]){if(!Array.isArray(p)||!Number.isFinite(p[0])||!Number.isFinite(p[1])||Math.abs(p[0])>90||Math.abs(p[1])>180){prev=null;continue;}if(prev&&(prev[0]!==p[0]||prev[1]!==p[1]))return true;prev=p;}return false;}
  Object.assign(H,{lineResolution,lineWeight,lines,hasLine});
})(globalThis);
