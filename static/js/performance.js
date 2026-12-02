(function(C){'use strict';
let generation=0,signature=null,controller=null,mode='time',gradeMode='distance',excludeZero=false;
const specs={speed:['Velocidad','km/h', [0,5,10,15,20,25,30,40,50]],cadence:['Cadencia','rpm',[0,1,40,50,60,70,80,90,100,120]],power:['Potencia','W',[0,1,50,100,150,200,250,300,400]],grade:['Pendiente','%',[ -50,-6,-3,-1,1,3,6,10]]};
// Integer bins are classified with inclusive lower, exclusive upper bounds.
function zoneConfig(p={},today=new Date()){
 let max=Number(p.max_hr),estimated=false;
 if(!(max>=40&&max<=250)){
  if(!/^\d{4}-\d{2}-\d{2}$/.test(p.birth||''))return null;
  const [y,m,d]=p.birth.split('-').map(Number),birth=new Date(y,m-1,d);
  if(birth.getFullYear()!==y||birth.getMonth()!==m-1||birth.getDate()!==d||birth>today)return null;
  const age=today.getFullYear()-y-(today.getMonth()+1<m||(today.getMonth()+1===m&&today.getDate()<d)?1:0);
  max=Math.round(208-.7*age);estimated=true;
 }
 const rest=Number(p.rest_hr),validRest=rest>=20&&rest<max;
 const method=p.hr_method==='max'?'max':p.hr_method==='reserve'?'reserve':validRest?'reserve':'max';
 if(method==='reserve'&&!validRest)return null;
 const base=method==='reserve'?rest:0;
 return {max,estimated,method,edges:[.5,.6,.7,.8,.9].map(v=>Math.ceil(base+(max-base)*v-1e-9))};
}
function heartDistribution(results,z){
 const bins=Array(7).fill(0),origins=new Set();let seconds=0,sum=0,activities=0;
 for(const r of results){const ch=r.channels.heart_rate;let has=false;for(const [v,pair] of Object.entries(ch.bins)){const n=Number(v),dt=pair[0];if(!(dt>0&&n>0))continue;has=true;seconds+=dt;sum+=n*dt;if(z){let i=n>z.max?6:z.edges.filter(e=>n>=e).length;bins[i]+=dt;}}if(has){activities++;ch.origins.forEach(o=>origins.add(o));}}
 return {bins,seconds,mean:seconds?sum/seconds:null,activities,origins:[...origins]};
}
function drawHeart(panel,results,profile,loaded,totalActive,rows,C){
 const {el}=C,section=el('section');section.append(el('h3','Zonas de frecuencia cardíaca'));panel.append(section);
 if(!loaded){section.append(el('p','Consultando perfil deportivo…','muted'));return;}
 const z=zoneConfig(profile),h=heartDistribution(results,z);
 if(!h.seconds){section.append(el('p','Sin muestras cardíacas válidas.','muted'));return;}
 section.append(el('p',`${h.activities}/${rows.length} actividades · ${C.compactTime(h.seconds)} con FC válida · media ${Math.round(h.mean)} ppm · ${h.origins.join(', ')}`,'muted tiny'));
 if(totalActive>0)section.append(el('p',`Cobertura respecto al tiempo activo seleccionado: ${(100*h.seconds/totalActive).toLocaleString('es-ES',{maximumFractionDigits:1})} % (tiempos aproximados si no hay temporizador).`,'muted tiny'));
 if(!z){section.append(el('p','Configura la FC máxima o la fecha de nacimiento en Configuración → Perfil. Karvonen requiere también una FC en reposo válida.','muted'));return;}
 section.append(el('p',`${z.method==='reserve'?'Karvonen (FC de reserva)':'% FC máxima'} · FC máxima ${z.max} ppm (${z.estimated?'estimada por Tanaka':'introducida'}) · perfil actual aplicado a todo el histórico.`,'muted tiny'));
 const labels=['Por debajo de Z1','Z1 · Recuperación','Z2 · Aeróbica suave','Z3 · Aeróbica moderada','Z4 · Umbral','Z5 · Alta intensidad','Por encima de FC máx.'];
 const colors=['#9ca3af','#78909c','#3b82c4','#39976b','#e3a23d','#dc5252','#a21caf'];
 for(let i=0;i<7;i++){const low=i===0?null:i===6?Math.floor(z.max)+1:z.edges[i-1],high=i===0?z.edges[0]-1:i===5?Math.floor(z.max):i===6?null:z.edges[i]-1;const range=low===null?`< ${high+1}`:high===null?`≥ ${low}`:`${low}–${high}`;const row=el('div','','stats-row'),track=el('div','','stats-bar'),fill=el('div','','stats-fill'),pct=100*h.bins[i]/h.seconds;fill.style.width=pct+'%';fill.style.background=colors[i];track.append(fill);row.append(el('span',`${labels[i]} (${range} ppm)`),track,el('strong',`${pct.toLocaleString('es-ES',{minimumFractionDigits:1,maximumFractionDigits:1})} % · ${C.compactTime(h.bins[i])}`));section.append(row);}
}
function drawPowerZones(panel,results,profile,C){
 const ftp=Number(profile.ftp),weight=Number(profile.weight);if(!(ftp>0||weight>0))return;
 const {el}=C,edges=[.56,.76,.91,1.06,1.21,1.51].map(v=>Math.ceil(ftp*v-1e-9)),bins=Array(7).fill(0);let seconds=0,sum=0;
 for(const r of results)for(const [v,pair] of Object.entries(r.channels.power.bins)){const n=Number(v),dt=pair[0];seconds+=dt;sum+=n*dt;bins[edges.filter(e=>n>=e).length]+=dt;}
 if(!seconds)return;const section=el('section');panel.append(section);section.append(el('h3','Potencia relativa y zonas FTP'));
 if(weight>0)section.append(el('p',`Potencia media relativa: ${(sum/seconds/weight).toLocaleString('es-ES',{maximumFractionDigits:2})} W/kg · peso actual ${weight.toLocaleString('es-ES')} kg`));
 if(!(ftp>0))return;section.append(el('p',`FTP actual: ${ftp} W · aplicado a todo el histórico. Ceros registrados incluidos.`,'muted tiny'));
 for(let i=0;i<7;i++){const row=el('div','','stats-row'),track=el('div','','stats-bar'),fill=el('div','','stats-fill'),pct=100*bins[i]/seconds;fill.style.width=pct+'%';track.append(fill);row.append(el('span',`Z${i+1} · ${i===0?0:edges[i-1]}${i===6?'+':'–'+(edges[i]-1)} W`),track,el('strong',`${pct.toLocaleString('es-ES',{maximumFractionDigits:1})} % · ${C.compactTime(bins[i])}`));section.append(row);}
}
function cancel(){generation++;signature=null;controller?.abort();}
function render(root,rows){const {$,el}=C, sig=JSON.stringify(rows.map(r=>r.id));if(signature===sig&&root.querySelector('.performance-panel'))return;cancel();signature=sig;const token=generation;controller=new AbortController();const signal=controller.signal;root.replaceChildren();const panel=el('section','','performance-panel');root.append(panel);const results=[];let errors=0,done=0,profile={},profileLoaded=false;
function draw(){panel.replaceChildren();$('historyStatus').textContent=`${rows.length} actividades · ${done}/${rows.length} analizadas${errors?' · '+errors+' errores':''}`;const tools=el('div','','history-tools'),l=el('label','Distribución de velocidad'),s=el('select');s.add(new Option('Por tiempo','time'));s.add(new Option('Por distancia','distance'));s.value=mode;s.onchange=()=>{mode=s.value;draw();};l.append(s);const gl=el('label','Distribución de pendiente'),gs=el('select');gs.add(new Option('Por distancia','distance'));gs.add(new Option('Por tiempo','time'));gs.value=gradeMode;gs.onchange=()=>{gradeMode=gs.value;draw();};gl.append(gs);const z=el('label','Excluir cadencia cero'),ck=el('input');ck.type='checkbox';ck.checked=excludeZero;ck.onchange=()=>{excludeZero=ck.checked;draw();};z.append(ck);tools.append(l,gl,z);panel.append(tools);if(done<rows.length)panel.append(el('p','Resultados parciales. Analizando una actividad cada vez…','muted'));if(errors){const retry=el('button','Reintentar análisis');retry.onclick=()=>{cancel();render(root,rows);};panel.append(retry);}if(!rows.length)panel.append(el('p','Sin actividades en este periodo.','muted'));const totalActive=rows.reduce((a,r)=>a+(Number.isFinite(r.total_timer_time)?r.total_timer_time:0),0);const observed=results.reduce((a,r)=>a+r.observed,0),verified=results.filter(r=>r.timer_verified).length;panel.append(el('p',`Tiempo de muestras continuas: ${C.compactTime(observed)} · tiempo activo de resúmenes: ${C.compactTime(totalActive)} · ${verified}/${results.length} con temporizador verificable. Sin temporizador, tiempo aproximado; se excluyen huecos y pausas detectadas.`,'muted tiny'));panel.append(el('p','Las distancias de las distribuciones proceden del GPS válido; la pendiente utiliza tramos de al menos 50 m. Los tramos sin datos no se imputan.','muted tiny'));
drawHeart(panel,results,profile,profileLoaded,totalActive,rows,C);
for(const [k,[name,unit,edges]] of Object.entries(specs)){const section=el('section');section.append(el('h3',name));const dimension=(k==='speed'&&mode==='distance'||k==='grade'&&gradeMode==='distance')?1:0;const bins=edges.map(()=>0),origins=new Set();let seconds=0,covered=0,activities=0;for(const r of results){const ch=r.channels[k];let has=false;for(const [v,pair] of Object.entries(ch.bins)){const n=Number(v);seconds+=pair[0];has=true;if(k==='cadence'&&excludeZero&&n===0)continue;let i=edges.length-1;while(i>0&&n<edges[i])i--;if(i<0)i=0;bins[i]+=pair[dimension];covered+=pair[dimension];}if(has){activities++;ch.origins.forEach(o=>origins.add(o));}}if(!covered){section.append(el('p','Sin datos suficientes para esta distribución.','muted'));panel.append(section);continue;}section.append(el('p',`${activities}/${rows.length} actividades con dato · ${C.compactTime(seconds)} de muestras válidas · ${[...origins].join(', ')}`,'muted tiny'));for(let i=0;i<edges.length;i++){const low=edges[i],high=edges[i+1],pct=100*bins[i]/covered;const label=k==='grade'&&i===0?'< −6':high===undefined?'≥ '+low:high===low+1?String(low):`${low} a < ${high}`;const row=el('div','','stats-row'),track=el('div','','stats-bar'),fill=el('div','','stats-fill');fill.style.width=pct+'%';track.append(fill);row.append(el('span',label+' '+unit),track,el('strong',pct.toLocaleString('es-ES',{minimumFractionDigits:1,maximumFractionDigits:1})+' % · '+(dimension?C.formatDistanceKm(bins[i],2):C.compactTime(bins[i]))));section.append(row);}panel.append(section);if(k==='power')drawPowerZones(panel,results,profile,C);}}
draw();C.api('/api/settings',{signal}).then(p=>{if(token!==generation)return;profile=p.profile||{};profileLoaded=true;draw();}).catch(()=>{if(token!==generation)return;profileLoaded=true;draw();});(async()=>{for(const r of rows){if(token!==generation||!$('statsDialog').open)return;try{const result=await C.api('/api/performance/'+encodeURIComponent(r.id),{signal});if(token!==generation)return;results.push(result);}catch(e){if(token!==generation)return;errors++;}done++;if(token!==generation)return;draw();}})();}
C.Performance={render,cancel,zoneConfig,heartDistribution};})(globalThis.Ciclorutas);
