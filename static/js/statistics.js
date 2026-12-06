(function(C){'use strict';
const valid=n=>Number.isFinite(n)&&n>=0;
const day=d=>new Date(d.getFullYear(),d.getMonth(),d.getDate());
const key=d=>`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
function shift(d,n){const x=new Date(d);x.setDate(x.getDate()+n);return x;}
function month(d,n){const x=new Date(d.getFullYear(),d.getMonth()+n,1);x.setDate(Math.min(d.getDate(),new Date(x.getFullYear(),x.getMonth()+1,0).getDate()));return x;}
function start(d,g){const x=day(d);if(g==='week')return shift(x,-(x.getDay()+6)%7);if(g==='year')return new Date(x.getFullYear(),0,1);if(g==='quarter')return new Date(x.getFullYear(),Math.floor(x.getMonth()/3)*3,1);return new Date(x.getFullYear(),x.getMonth(),1);}
function next(d,g){return g==='week'?shift(d,7):month(d,g==='year'?12:g==='quarter'?3:1);}
function range(p,from='',to='',now=new Date()){
 const today=day(now),end=shift(today,1);let a,b,prev;
 if(!p)return {a:null,b:null,prev:null};
 if(p==='custom'){a=from?new Date(from+'T00:00:00'):null;b=to?shift(new Date(to+'T00:00:00'),1):null;return {a,b,prev:null,invalid:!!(a&&b&&a>=b)};}
 if(/^\d{4}$/.test(p)){a=new Date(Number(p),0,1);b=new Date(Number(p)+1,0,1);prev=new Date(Number(p)-1,0,1);if(now>=a&&now<b)b=end;}
 else if(p==='30d'||p==='12m'){a=p==='30d'?shift(end,-30):month(end,-12);b=end;prev=p==='30d'?shift(a,-30):month(a,-12);}
 else {a=start(today,p);b=end;prev=p==='week'?shift(a,-7):month(a,p==='year'?-12:p==='quarter'?-3:-1);}
 const days=Math.round((Date.UTC(b.getFullYear(),b.getMonth(),b.getDate())-Date.UTC(a.getFullYear(),a.getMonth(),a.getDate()))/86400000);
 return {a,b,prev:{a:prev,b:new Date(Math.min(+shift(prev,days),+a))}};
}
function validRows(rows){const seen=new Set();return rows.filter(x=>{if(x.error||!x.start_time||!Number.isFinite(Date.parse(x.start_time))||(x.id!=null&&seen.has(x.id)))return false;if(x.id!=null)seen.add(x.id);return true;});}
function filter(rows,r){return r.invalid?[]:rows.filter(x=>{const d=new Date(x.start_time);return Number.isFinite(+d)&&(!r.a||d>=r.a)&&(!r.b||d<r.b);});}
function selection(rows){const r=range(C.$('historyPeriod').value,C.$('historyFrom').value,C.$('historyTo').value),min=Number(C.$('historyMin').value)*1000,max=C.$('historyAscent').value;const base=validRows(rows).filter(x=>C.Bikes.match(x,C.$('statsBike').value)&&(!min||valid(x.total_distance)&&x.total_distance>=min)&&(!max||valid(x.total_ascent)&&x.total_ascent<=Number(max)));return {r,base,rows:filter(base,r)};}
function bins(rows,g,r={}){const sorted=rows.map(x=>new Date(x.start_time)).filter(d=>Number.isFinite(+d)).sort((a,b)=>a-b);const a=r.a||sorted[0],b=r.b||(sorted.length?shift(day(sorted.at(-1)),1):null);if(!a||!b||r.invalid)return [];const out=new Map();for(let d=start(a,g);d<b&&out.size<5200;d=next(d,g)){const k=key(d);out.set(k,{k,rows:[]});}for(const x of rows)out.get(key(start(new Date(x.start_time),g)))?.rows.push(x);return [...out.values()];}
function sum(rows,k){const v=rows.map(x=>x[k]).filter(valid);return {v:v.length?v.reduce((a,b)=>a+b,0):rows.length?null:0,n:v.length};}
function summary(rows){const dist=sum(rows,'total_distance'),time=sum(rows,'total_timer_time'),paired=rows.filter(x=>valid(x.total_distance)&&valid(x.total_timer_time)&&x.total_timer_time>0);return {dist,time,ascent:sum(rows,'total_ascent'),calories:sum(rows,'total_calories'),count:rows.length,days:new Set(rows.map(x=>key(new Date(x.start_time)))).size,avgDistance:dist.n?dist.v/dist.n:null,avgTime:time.n?time.v/time.n:null,speed:paired.length?sum(paired,'total_distance').v/sum(paired,'total_timer_time').v:null,paired:paired.length};}
function periodLabel(k,g){if(g==='year')return k.slice(0,4);const d=new Date((k.length===7?k+'-01':k)+'T12:00:00');if(g==='month'){const m=d.toLocaleDateString('es-ES',{month:'long'});return m[0].toUpperCase()+m.slice(1)+' '+d.getFullYear();}if(g==='quarter')return (Math.floor(d.getMonth()/3)+1)+'.º trimestre '+d.getFullYear();if(g==='week')return C.formatDateES(d)+' al '+C.formatDateES(shift(d,6));return C.formatDateES(d);}
function shortPeriod(k,g){const d=new Date(k+'T12:00:00');if(g==='year')return k.slice(0,4);if(g==='quarter')return `T${Math.floor(d.getMonth()/3)+1} ${d.getFullYear()}`;if(g==='week')return `${k.slice(8,10)}-${k.slice(5,7)}-${k.slice(0,4)}`;return d.toLocaleDateString('es-ES',{month:'short',year:'2-digit'});}
function info(text){const d=C.el('details','','stat-info');d.append(C.el('summary','Información de cálculo'),C.el('p',text,'muted'));return d;}
function partialBin(k,g,r,now=new Date()){const a=new Date(k+'T00:00:00'),b=next(a,g),end=shift(day(now),1);return !!((r.a&&a<r.a)||(r.b&&b>r.b)||(a<end&&b>end));}
function time(seconds){const value=C.compactTime(seconds);return value.startsWith('00:')&&value.length===8?value.slice(3):value;}
function countLabel(n,singular='actividad',plural='actividades'){return n+' '+(n===1?singular:plural);}
function plotFrame(plot,max,fmt){const frame=C.el('div','','stat-plot-frame'),axis=C.el('div','','stat-plot-axis');for(let i=4;i>=0;i--)axis.append(C.el('small',fmt(max*i/4)));frame.append(axis,plot);return frame;}
C.Statistics={time,countLabel,plotFrame,partialBin,shortPeriod,info,validRows,periodLabel,key,start,next,range,filter,selection,bins,sum,summary};})(globalThis.Ciclorutas ||= {});
