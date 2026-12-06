(function(C){'use strict';
let generation=0,signature=null,controller=null,mode='time',gradeMode='distance',excludeZero=false;
const cache=new Map();
const revision=r=>JSON.stringify([r.id,r.statistics_revision??null]);
function retain(rows){const keys=new Set(rows.map(revision));for(const key of cache.keys())if(!keys.has(key))cache.delete(key);}
function cadenceMeans(results){let sum=0,all=0,moving=0;for(const r of results)for(const [v,pair] of Object.entries(r.channels.cadence.bins)){const n=Number(v),dt=pair[0];sum+=n*dt;all+=dt;if(n>0)moving+=dt;}return {all:all?sum/all:null,nonzero:moving?sum/moving:null,zeroSeconds:all-moving};}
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
function rowValues(el,pct,value){return [el('strong',pct.toLocaleString('es-ES',{minimumFractionDigits:1,maximumFractionDigits:1})+' %','performance-pct'),el('strong',value,'performance-value')];}
function drawHeart(panel,results,profile,loaded,totalActive,rows,C){
 const {el}=C,section=el('section');
 if(!loaded)return;
 const z=zoneConfig(profile),h=heartDistribution(results,z);
 if(!h.seconds)return;section.append(el('h3','Zonas de frecuencia cardíaca'));panel.append(section);
 section.append(el('p',`${h.activities}/${rows.length} actividades · ${C.Statistics.time(h.seconds)} con FC válida · media ${Math.round(h.mean)} ppm · ${h.origins.join(', ')}`,'muted tiny'));
 if(totalActive>0)section.append(el('p',`Cobertura respecto al tiempo activo seleccionado: ${(100*h.seconds/totalActive).toLocaleString('es-ES',{maximumFractionDigits:1})} % (tiempos aproximados si no hay temporizador).`,'muted tiny'));
 if(!z){section.append(el('p','Configura la FC máxima o la fecha de nacimiento en Configuración → Perfil. Karvonen requiere también una FC en reposo válida.','muted'));return;}
 section.append(el('p',`${z.method==='reserve'?'Karvonen (FC de reserva)':'% FC máxima'} · FC máxima ${z.max} ppm (${z.estimated?'estimada por Tanaka':'introducida'}) · perfil actual aplicado a todo el histórico.`,'muted tiny'));
 const labels=['Por debajo de Z1','Recuperación','Aeróbica suave','Aeróbica moderada','Umbral','Alta intensidad','Por encima de FC máx.'];
 const shortLabels=['< Z1','Z1','Z2','Z3','Z4','Z5','> Z5'];
 const colors=['#9ca3af','#78909c','#3b82c4','#39976b','#e3a23d','#dc5252','#a21caf'];
 for(let i=0;i<7;i++){const low=i===0?null:i===6?Math.floor(z.max)+1:z.edges[i-1],high=i===0?z.edges[0]-1:i===5?Math.floor(z.max):i===6?null:z.edges[i]-1;const range=low===null?`< ${high+1}`:high===null?`≥ ${low}`:`${low}–${high}`;const tooltip=`${shortLabels[i]} · ${labels[i]} · ${range} ppm`;const row=el('div','','stats-row'),label=el('button',shortLabels[i],'stats-zone-label'),track=el('div','','stats-bar'),fill=el('div','','stats-fill'),pct=100*h.bins[i]/h.seconds;label.type='button';label.dataset.tooltip=tooltip;label.setAttribute('aria-label',tooltip);label.title=tooltip;fill.style.width=pct+'%';fill.style.background=colors[i];track.append(fill);row.append(label,track,...rowValues(el,pct,C.Statistics.time(h.bins[i])));section.append(row);}
}
function drawPowerZones(panel,results,profile,C){
 const ftp=Number(profile.ftp),weight=Number(profile.weight);if(!(ftp>0||weight>0))return;
 const {el}=C,edges=[.56,.76,.91,1.06,1.21,1.51].map(v=>Math.ceil(ftp*v-1e-9)),bins=Array(7).fill(0);let seconds=0,sum=0;
 for(const r of results)for(const [v,pair] of Object.entries(r.channels.power.bins)){const n=Number(v),dt=pair[0];seconds+=dt;sum+=n*dt;bins[edges.filter(e=>n>=e).length]+=dt;}
 if(!seconds)return;const section=el('section');panel.append(section);section.append(el('h3','Potencia relativa y zonas FTP'));
 if(weight>0)section.append(el('p',`Potencia media relativa: ${(sum/seconds/weight).toLocaleString('es-ES',{maximumFractionDigits:2})} W/kg · peso actual ${weight.toLocaleString('es-ES')} kg`));
 if(!(ftp>0))return;section.append(el('p',`FTP actual: ${ftp} W · aplicado a todo el histórico. Ceros registrados incluidos.`,'muted tiny'));
 for(let i=0;i<7;i++){const row=el('div','','stats-row'),track=el('div','','stats-bar'),fill=el('div','','stats-fill'),pct=100*bins[i]/seconds;fill.style.width=pct+'%';track.append(fill);row.append(el('span',`Z${i+1} · ${i===0?0:edges[i-1]}${i===6?'+':'–'+(edges[i]-1)} W`),track,...rowValues(el,pct,C.Statistics.time(bins[i])));section.append(row);}
}
function cancel(){generation++;signature=null;controller?.abort();}
function render(root,rows){const {$,el}=C, sig=JSON.stringify(rows.map(revision));if(signature===sig&&root.querySelector('.performance-panel'))return;cancel();signature=sig;const token=generation;controller=new AbortController();const signal=controller.signal;root.replaceChildren();const panel=el('section','','performance-panel');root.append(panel);const results=[];let errors=0,done=0,profile={},profileLoaded=false,profileError=false;
function draw(){panel.replaceChildren();$('historyStatus').textContent=errors?`${errors} actividades sin analizar`:'';const tools=el('div','','history-tools'),l=el('label','Distribución de velocidad'),s=el('select');s.add(new Option('Por tiempo','time'));s.add(new Option('Por distancia','distance'));s.value=mode;s.onchange=()=>{mode=s.value;draw();};l.append(s);const gl=el('label','Distribución de pendiente'),gs=el('select');gs.add(new Option('Por distancia','distance'));gs.add(new Option('Por tiempo','time'));gs.value=gradeMode;gs.onchange=()=>{gradeMode=gs.value;draw();};gl.append(gs);const z=el('label','Excluir cadencia cero'),ck=el('input');ck.type='checkbox';ck.checked=excludeZero;ck.onchange=()=>{excludeZero=ck.checked;draw();};z.className='stats-check';z.prepend(ck);tools.append(l,gl,z);panel.append(tools);if(errors){const retry=el('button','Reintentar análisis');retry.onclick=()=>{cancel();render(root,rows);};panel.append(retry);}if(!rows.length){panel.append(el('p','Sin actividades en este periodo.','muted'));return;}if(profileError){const retry=el('button','Reintentar lectura del perfil');retry.onclick=()=>{cancel();render(root,rows);};panel.append(el('p','No se pudo leer el perfil deportivo.','muted'),retry);}if(!results.length){panel.append(el('p','Sin resultados disponibles.','muted'));return;}const totalActive=rows.reduce((a,r)=>a+(Number.isFinite(r.total_timer_time)?r.total_timer_time:0),0);const observed=results.reduce((a,r)=>a+r.observed,0),verified=results.filter(r=>r.timer_verified).length;panel.append(C.Statistics.info(`Tiempo de muestras continuas: ${C.Statistics.time(observed)} · tiempo activo de resúmenes: ${C.Statistics.time(totalActive)} · ${verified}/${results.length} con temporizador verificable. Sin temporizador, tiempo aproximado; se excluyen huecos y pausas detectadas. Las distancias proceden del GPS válido; la pendiente utiliza tramos de al menos 50 m. Los tramos sin datos no se imputan.`));
drawHeart(panel,results,profile,profileLoaded,totalActive,rows,C);const cadence=cadenceMeans(results),summaryCadence=C.History.mean(rows,'avg_cadence');
for(const [k,[name,unit,edges]] of Object.entries(specs)){const section=el('section');section.append(el('h3',name));const dimension=(k==='speed'&&mode==='distance'||k==='grade'&&gradeMode==='distance')?1:0;const bins=edges.map(()=>0),origins=new Set();let seconds=0,covered=0,activities=0;for(const r of results){const ch=r.channels[k];let has=false;for(const [v,pair] of Object.entries(ch.bins)){const n=Number(v);seconds+=pair[0];has=true;if(k==='cadence'&&excludeZero&&n===0)continue;let i=edges.length-1;while(i>0&&n<edges[i])i--;if(i<0)i=0;bins[i]+=pair[dimension];covered+=pair[dimension];}if(has){activities++;ch.origins.forEach(o=>origins.add(o));}}if(!covered)continue;section.append(el('p',`${activities}/${rows.length} con dato · ${C.Statistics.time(seconds)} de muestras válidas`,'muted tiny'));if(k==='cadence'){const current=excludeZero?cadence.nonzero:cadence.all;section.append(el('strong',current===null?'—':Math.round(current)+' rpm de media'));section.append(C.Statistics.info(`Muestras: ${Math.round(cadence.all)} rpm con ceros; ${cadence.nonzero===null?'—':Math.round(cadence.nonzero)} rpm sin ceros. Tiempo a cero: ${C.Statistics.time(cadence.zeroSeconds)}. Resumen: ${summaryCadence?Math.round(summaryCadence.v)+' rpm ('+summaryCadence.n+'/'+rows.length+' con dato)':'sin datos'}; utiliza medias de actividad, no estas muestras.`));}section.append(C.Statistics.info('Procedencia: '+[...origins].join(', ')+'.'));for(let i=0;i<edges.length;i++){const low=edges[i],high=edges[i+1],pct=100*bins[i]/covered;const label=k==='grade'&&i===0?'< −6':high===undefined?'≥ '+low:high===low+1?String(low):`${low} a < ${high}`;const row=el('div','','stats-row'),track=el('div','','stats-bar'),fill=el('div','','stats-fill');fill.style.width=pct+'%';track.append(fill);row.append(el('span',label+' '+unit),track,...rowValues(el,pct,dimension?C.formatDistanceKm(bins[i],2):C.Statistics.time(bins[i])));section.append(row);}panel.append(section);if(k==='power')drawPowerZones(panel,results,profile,C);}}
if(!rows.length){draw();return;}const progress=el('progress');progress.max=Math.max(1,rows.length);progress.value=0;const status=el('p',`Analizando 0 de ${rows.length} actividades…`);panel.append(status,progress);$('historyStatus').textContent='';const profileTask=C.api('/api/settings',{signal}).then(p=>{profile=p.profile||{};}).catch(()=>{profileError=true;}).finally(()=>{profileLoaded=true;});(async()=>{for(const r of rows){if(token!==generation||!$('statsDialog').open)return;try{const key=revision(r);let result=cache.get(key);if(!result){result=await C.api('/api/performance/'+encodeURIComponent(r.id),{signal});if(token!==generation)return;if(r.statistics_revision)cache.set(key,result);}results.push(result);}catch(e){if(token!==generation)return;errors++;}done++;progress.value=done;status.textContent=`Analizando ${done} de ${rows.length} actividades…`;}await profileTask;if(token===generation)draw();})();}
C.Performance={render,cancel,retain,revision,cadenceMeans,zoneConfig,heartDistribution};})(globalThis.Ciclorutas);
