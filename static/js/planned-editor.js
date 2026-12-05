/* Planner editor: immutable snapshots and independent two-point routing. */
(function(C){'use strict';
const MAX=100000, same=(a,b)=>a[0]===b[0]&&a[1]===b[1];
const count=s=>s.reduce((n,g)=>n+g.length,0);
function distance(a,b){const r=Math.PI/180,x=a[0]*r,y=b[0]*r,h=Math.sin((y-x)/2)**2+Math.cos(x)*Math.cos(y)*Math.sin((b[1]-a[1])*r/2)**2;return 12742000*Math.asin(Math.sqrt(Math.max(0,Math.min(1,h))));}
function change(s,action,p){
  if(action==='roundtrip'){
    if(s.length!==1||s[0].length<2)throw Error('Se necesita un recorrido continuo');
    if(count(s)*2-1>MAX)throw Error('Límite de puntos alcanzado');
    return [[...s[0],...s[0].slice(0,-1).reverse()]];
  }
  if(action==='reverse')return s.slice().reverse().map(g=>g.slice().reverse());
  if(action==='append'||action==='prepend'){
    if(count(s)>=MAX)throw Error('Límite de puntos alcanzado');
    if(!s.length)return [[p]];
    if(action==='append')return [...s.slice(0,-1),[...s.at(-1),p]];
    return [[p,...s[0]],...s.slice(1)];
  }
  if(action==='close'){
    if(s.length!==1||s[0].length<2)throw Error('Se necesita un recorrido continuo');
    if(same(s[0][0],s[0].at(-1)))return s;
    if(count(s)>=MAX)throw Error('Límite de puntos alcanzado');
    return [[...s[0],s[0][0]]];
  }
  const [g,i]=p;
  if(!s[g]||!s[g][i])throw Error('Punto no válido');
  if(action==='trimStart')return [s[g].slice(i),...s.slice(g+1)].filter(x=>x.length);
  if(action==='trimEnd')return [...s.slice(0,g),s[g].slice(0,i+1)].filter(x=>x.length);
  if(action==='rotate'){
    if(s.length!==1||s[0].length<3||!same(s[0][0],s[0].at(-1)))throw Error('Cierra primero el circuito (sin saltos)');
    const ring=s[0].slice(0,-1),j=i%ring.length;
    if(!j)return s;
    return [[...ring.slice(j),...ring.slice(0,j),ring[j]]];
  }
  throw Error('Operación no disponible');
}
// Preserve existing elevations; recover missing ones at identical coordinates (including rounding by BRouter).
function withAltitude(p,q){return p[2]===null&&q&&distance(p,q)<=.02&&Number.isFinite(q[2])?[p[0],p[1],q[2]]:p;}

function joinRouted(s,action,points){
  if(!s.length||!Array.isArray(points)||points.length<2)throw Error('Tramo no válido');
  if(points.some(p=>!Array.isArray(p)||p.length!==3||!Number.isFinite(p[0])||Math.abs(p[0])>90||!Number.isFinite(p[1])||Math.abs(p[1])>180||(p[2]!==null&&!Number.isFinite(p[2]))))throw Error('Coordenadas no válidas');
  const first=s[0][0],last=s.at(-1).at(-1);
  let next;
  if(action==='append'||action==='close'){
    const added=points.slice(same(last,points[0])?1:0);
    const end=withAltitude(last,points[0]);
    if(action==='close'){if(!same(added.at(-1)||last,first))added.push(first);else if(added.length&&Number.isFinite(first[2]))added[added.length-1]=first;}
    next=[...s.slice(0,-1),[...s.at(-1).slice(0,-1),end,...added]];
  }else if(action==='prepend'){
    const added=points.slice(0,same(first,points.at(-1))?-1:points.length);
    next=[[...added,withAltitude(first,points.at(-1)),...s[0].slice(1)],...s.slice(1)];
  }else throw Error('Operación no disponible');
  if(count(next)>MAX)throw Error('Límite de puntos alcanzado');
  return next;
}
// Replace only the interval between two existing vertices in the same segment.
function replaceInterval(s,a,b,points){
  if(!a||!b||a[0]!==b[0]||a[1]===b[1])throw Error('Selecciona dos puntos distintos del mismo segmento');
  const g=a[0],lo=Math.min(a[1],b[1]),hi=Math.max(a[1],b[1]),seg=s[g];
  if(!seg||!seg[lo]||!seg[hi])throw Error('Punto no válido');
  const added=points.slice(same(seg[lo],points[0])?1:0,same(seg[hi],points.at(-1))?-1:points.length);
  const next=s.map((v,i)=>i===g?[...v.slice(0,lo),withAltitude(v[lo],points[0]),...added,withAltitude(v[hi],points.at(-1)),...v.slice(hi+1)]:v);
  if(count(next)>MAX)throw Error('Límite de puntos alcanzado');return next;
}
function trimInterval(s,a,b){
  const [lo,hi]=[a,b].sort((x,y)=>x[0]-y[0]||x[1]-y[1]);
  if(lo[0]===hi[0]&&lo[1]===hi[1])throw Error('Selecciona dos puntos distintos');
  return change(change(s,'trimEnd',hi),'trimStart',lo);
}
function mergeTracks(s,t,bridge){
  if(!s.length||!t.length)throw Error('Recorrido vacío');
  const a=s.at(-1).at(-1),b=t[0][0];
  const middle=bridge.filter((p,i)=>!(i===0&&same(a,p))&&!(i===bridge.length-1&&same(b,p)));
  const tail=same(a,b)&&!middle.length?t[0].slice(1):[withAltitude(b,bridge.at(-1)),...t[0].slice(1)];
  const end=withAltitude(withAltitude(a,bridge[0]),b);
  const next=[...s.slice(0,-1),[...s.at(-1).slice(0,-1),end,...middle,...tail],...t.slice(1)];
  if(count(next)>MAX)throw Error('Límite de puntos alcanzado');return next;
}
function measure(s){let d=0,alt=null;const segments=s.map(g=>g.map((p,i)=>{if(i)d+=distance(g[i-1],p);if(Number.isFinite(p[2]))alt=alt===null?p[2]:Math.min(alt,p[2]);return [...p,d];}));return {segments,distance:d,alt_min:alt,alt_complete:s.length>0&&s.every(g=>g.every(p=>Number.isFinite(p[2])))};}
function isClosed(s){return s.length===1&&s[0].length>=3&&same(s[0][0],s[0].at(-1));}
function init({map,L,draw,showMap,finish,confirm}){
  let favoritePrevious='append',draft=null,history=[],future=[],route=null,mode='append',control,root,name,select,profile,info,undo,redo,save,saveCopy,busy=false,locked=[],dirty=false,anchors=[],vias=[],marks=[],departures=[],departureSelect,routeSelect,departureName,favoriteCancel,advanced,viaButton,endMarks=[],searchRoot=null,searchRefresh=()=>{},metric;
  const el=(tag,text)=>{const n=document.createElement(tag);if(text)n.textContent=text;return n;};
  const btn=(text,fn)=>{const b=el('button',text);b.type='button';b.onclick=fn;return b;};
  const profiles=['Gravel','Carretera','MTB','Cicloturismo','Manual'];
  function preferredProfile(r){try{const p=localStorage.getItem('ciclorutas.planner.profile');if(profiles.includes(p))return p;}catch(_){}return profiles.includes(r?.modality)?r.modality:'Gravel';}
  function instruction(){return mode==='start'?(!draft.length?'Marca el punto de salida.':isClosed(draft)?'Marca la nueva salida sobre el circuito.':'Marca la nueva salida para conectarla al recorrido.'):
    mode==='append'?'Marca puntos en el mapa para prolongar el recorrido.':mode==='prepend'?'Marca puntos en el mapa para ampliar el inicio.':mode==='departure'?'Escribe un nombre y marca la ubicación en el mapa.':
    mode==='trimStart'?'Marca el punto del recorrido donde quieres comenzar.':mode==='trimEnd'?'Marca el punto del recorrido donde quieres terminar.':mode==='rotate'?'Marca la nueva salida sobre el circuito.':
    mode==='replace'?(anchors.length===2?`${vias.length}/10 puntos de paso. ${vias.length<10?'Añade puntos de A a B o pulsa «Calcular tramo».':'Pulsa «Calcular tramo».'}`:anchors.length===1?'Marca el final del tramo.':'Marca 2 extremos, añade de 0 a 10 puntos de paso y pulsa «Calcular tramo».'):
    mode==='trimBetween'?(anchors.length?'Marca el segundo extremo.':'Marca los dos extremos del recorrido que quieres conservar.'):'Marca un punto del recorrido.';}
  function help(){if(!busy){info.classList.remove('error');info.setAttribute('role','status');info.textContent=instruction();}searchRefresh();}
  function controls(){return [...root.querySelectorAll('button,input,select'),...(searchRoot?.querySelectorAll('button,input,select')||[])];}
  function iconButton(key,label,fn){const b=btn('',fn);b.title=label;b.setAttribute('aria-label',label);b.append(C.uiIcon(key));return b;}
  async function saveFavorite(n,xy){if(!n||n.length>80){info.textContent='Introduce un nombre de hasta 80 caracteres.';return;}const saved=await transaction(async()=>{const r=await C.api('/api/planned-routes/departures',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:n,point:xy.slice(0,2)})});departures.push(r);fillDepartures(r.id);departureName.value='';advanced.open=true;return null;},true);if(saved)info.textContent='Ubicación favorita guardada.';return saved;}
  function addVia(xy){if(busy||mode!=='replace'||anchors.length!==2)return;if(vias.length>=10){info.textContent='Máximo de 10 puntos de paso';return;}vias.push(xy);mark(xy,'#398bd0',String(vias.length));help();}

  function paintEnds(){endMarks.forEach(m=>m.remove());endMarks=[];if(count(draft)!==1)return;const a=draft[0][0];endMarks.push(L.circleMarker(a.slice(0,2),{radius:6,color:'#fff',weight:2,fillColor:'#24884e',fillOpacity:1,interactive:false}).addTo(map));}
  function update(){const m=measure(draft);draw({...m,pois:route?.activityDraft?(root.querySelector('.copy-pois')?.checked?route.pois:[]):route?.pois,name:name.value||route?.name||'Nuevo recorrido',id:route?.id||'draft'},[],false,false);paintEnds();metric.textContent=(m.distance/1000).toLocaleString('es-ES',{maximumFractionDigits:2})+' km';help();undo.disabled=busy||!history.length;redo.disabled=busy||!future.length;viaButton.disabled=busy||anchors.length!==2;save.disabled=busy||m.distance<=0||((!route||route.activityDraft)&&!name.value.trim())||(!!route&&!route.activityDraft&&!dirty);if(saveCopy)saveCopy.disabled=busy||m.distance<=0;} 
  function commit(next){if(next===draft)return;history.push(draft);if(history.length>20)history.shift();draft=next;future=[];dirty=true;update();}
  function apply(action,p){if(busy)return;try{clearSelection();commit(change(draft,action,p));}catch(e){info.textContent=e.message;}}
  function setBusy(value){busy=value;controls().forEach(n=>n.disabled=value);if(!value)update();}
  async function addPoint(action,p){
    if(busy)return;
    if(profile.value==='Manual'||!draft.length){apply(action,p);return;}
    const first=draft[0][0],last=draft.at(-1).at(-1);
    if(action==='close'&&same(first,last))return;
    const a=action==='prepend'?p:last,b=action==='close'?first:action==='prepend'?first:p;
    setBusy(true);info.textContent='Calculando con BRouter…';let error='';
    try{const r=await C.api('/api/planned-routes/routing',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({start:a.slice(0,2),end:b.slice(0,2),profile:profile.value})});let base=draft;if(!route&&count(draft)===1){const anchor=draft[0][0],match=action==='prepend'?r.points.at(-1):r.points[0];if(anchor[2]===null&&match&&same(anchor,match))base=[[match]];}commit(joinRouted(base,action,r.points));}
    catch(e){error=e.message;}
    finally{setBusy(false);if(error){info.classList.add('error');info.textContent=error;}}
  }
  function snap(latlng){const q=map.latLngToContainerPoint(latlng);let best=32*32,found=null;draft.forEach((g,gi)=>g.forEach((p,i)=>{const xy=map.latLngToContainerPoint(p.slice(0,2)),d=(xy.x-q.x)**2+(xy.y-q.y)**2;if(d<best){best=d;found=[gi,i];}}));return found;}
  function clearSelection(){anchors=[];vias=[];if(viaButton)viaButton.disabled=true;marks.forEach(m=>m.remove());marks=[];}
  function mark(p,color,label){const m=L.circleMarker(p.slice(0,2),{radius:8,color,fillOpacity:.8,interactive:false}).addTo(map);if(label)m.bindTooltip(label,{permanent:true,direction:'center',className:'planner-point-label',interactive:false}).openTooltip();marks.push(m);}
  async function path(a,b,via=[]){
    const stops=[a,...via,b],out=[];
    for(let i=1;i<stops.length;i++){
      const x=stops[i-1],y=stops[i];if(same(x,y))continue;
      const points=profile.value==='Manual'?[x,y]:(await C.api('/api/planned-routes/routing',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({start:x.slice(0,2),end:y.slice(0,2),profile:profile.value})})).points;
      // Preserve exact anchors, including when BRouter snaps them to a nearby road.
      if(!out.length)out.push(withAltitude(x,points[0]));for(const p of points){if(!same(out.at(-1),p)){out.push(p);if(out.length>MAX)throw Error('Límite de puntos alcanzado');}else out[out.length-1]=withAltitude(out.at(-1),p);}
      if(!same(out.at(-1),y))out.push(y);else if(y[2]!==null)out[out.length-1]=y;
    }return out.length?out:[a,b];
  }
  async function transaction(fn,keepSelection=false){if(busy)return;setBusy(true);info.textContent='Calculando…';let error='';try{const next=await fn();if(next)commit(next);if(!keepSelection)clearSelection();}catch(e){error=e.message;}finally{setBusy(false);if(error){info.classList.add('error');info.textContent=error;}}return !error;}
  function pick(p){anchors.push(p);marks.forEach(m=>m.remove());marks=[];anchors.slice().sort((a,b)=>a[0]-b[0]||a[1]-b[1]).forEach((a,i)=>mark(draft[a[0]][a[1]],'#e39b27',i===0?'A':'B'));}
  async function replaceSelected(){if(anchors.length!==2)return;const [a,b]=anchors.slice().sort((x,y)=>x[1]-y[1]);await transaction(async()=>replaceInterval(draft,a,b,await path(draft[a[0]][a[1]],draft[b[0]][b[1]],vias)));}
  function chooseMode(value){clearSelection();mode=value;select.value=value==='departure'?favoritePrevious:value;viaButton.hidden=mode!=='replace';viaButton.disabled=anchors.length!==2;departureName.hidden=mode!=='departure';favoriteCancel.hidden=mode!=='departure';help();}
  async function establish(p){if(!draft||busy)return;if(!draft.length){apply('append',p);chooseMode('append');return;}if(isClosed(draft)){const anchor=snap({lat:p[0],lng:p[1]});if(!anchor){info.textContent='Selecciona un punto sobre el circuito.';return;}apply('rotate',anchor);return;}if(count(draft)===1){commit([[p]]);chooseMode('append');return;}if(same(p,draft[0][0]))return;await addPoint('prepend',p);}
  function click(e){if(!draft||busy)return;const xy=[e.latlng.lat,e.latlng.lng,null];if(mode==='start'){establish(xy);return;}
    if(mode==='departure'){saveFavorite(departureName.value.trim(),xy).then(ok=>{if(ok&&draft){chooseMode(favoritePrevious);info.textContent='Ubicación favorita guardada.';}});return;}
    if(mode==='replace'&&anchors.length===2){addVia(xy);return;}
    if(mode==='append'||mode==='prepend'){addPoint(mode,xy);return;}
    const p=snap(e.latlng);if(!p){info.textContent='Pulsa sobre el trazado; acerca el mapa si es necesario.';return;}
    if(mode==='replace'||mode==='trimBetween'){
      if(anchors.length&&((mode==='replace'&&p[0]!==anchors[0][0])||(p[0]===anchors[0][0]&&p[1]===anchors[0][1]))){info.textContent='Selecciona otro punto'+(mode==='replace'?' del mismo segmento':'');return;}
      pick(p);if(anchors.length===1){help();return;}
      if(mode==='trimBetween'){try{commit(trimInterval(draft,...anchors));}catch(e){info.textContent=e.message;}clearSelection();help();}else {viaButton.disabled=false;help();}return;
    }apply(mode,p);
  }
  function fillDepartures(id){departureSelect.replaceChildren();const blank=el('option','Ubicación favorita…');blank.value='';departureSelect.append(blank);for(const d of departures){const o=el('option',d.name);o.value=d.id;departureSelect.append(o);}departureSelect.value=id||'';}
  async function loadChoices(){const owner=root;try{const [ds,rs]=await Promise.all([C.api('/api/planned-routes/departures'),C.api('/api/planned-routes')]);if(!draft||root!==owner)return;departures=[...ds,...departures.filter(d=>!ds.some(x=>x.id===d.id))];fillDepartures(departureSelect.value);routeSelect.replaceChildren();const blank=el('option','Ruta para unir…');blank.value='';routeSelect.append(blank);for(const r of rs.filter(x=>x.id!==route?.id)){const o=el('option',r.name);o.value=r.id;routeSelect.append(o);}}catch(e){if(draft&&root===owner)info.textContent=e.message;}}
  async function connectDeparture(){const d=departures.find(x=>x.id===departureSelect.value);if(!d||!draft.length){info.textContent='Selecciona una ubicación favorita y un recorrido';return;}await transaction(async()=>{const p=[d.lat,d.lon,null],a=draft[0][0],b=draft.at(-1).at(-1);let next=draft;if(!same(p,a))next=joinRouted(next,'prepend',await path(p,a));if(!same(b,p))next=joinRouted(next,'append',await path(b,p));return next;});}
  async function mergeSelected(){if(!routeSelect.value||!draft.length){info.textContent='Selecciona una ruta para unir';return;}await transaction(async()=>{const r=await C.api('/api/planned-routes/'+encodeURIComponent(routeSelect.value));if(r.deleted)throw Error('Ruta en papelera');const t=r.segments.map(g=>g.map(p=>p.slice(0,3)));return mergeTracks(draft,t,await path(draft.at(-1).at(-1),t[0][0]));});}
  function lock(){for(const n of document.querySelectorAll('#plannerCatalog,#planDetails,#activitiesMode,#plannerMode,.mobile-nav button:not([data-view="map"])')){locked.push([n,n.inert]);n.inert=true;}document.body.classList.add('planner-editing');}
  function stop(){clearSearch();searchRoot?.remove();searchRoot=null;searchRefresh=()=>{};endMarks.forEach(m=>m.remove());endMarks=[];clearSelection();map.off('click',click);control.remove();for(const [n,v] of locked)n.inert=v;locked=[];document.body.classList.remove('planner-editing');window.removeEventListener('beforeunload',warn);document.removeEventListener('keydown',escape,true);draft=null;route=null;dirty=false;}
  function escape(e){if(e.key==='Escape'&&searchRoot?.contains(e.target)){e.preventDefault();e.stopImmediatePropagation();searchRoot.querySelector('.planner-search-clear')?.click();return;}if(e.key==='Escape'&&!document.querySelector('dialog[open]')){e.preventDefault();e.stopImmediatePropagation();cancel();}}
  function warn(e){if(dirty){e.preventDefault();e.returnValue='';}}
  async function cancel(){if(busy)return;if(dirty&&!await confirm('¿Descartar los cambios del recorrido?',true,'Descartar'))return;stop();await finish(null);}
  async function persist(copy=false){
    if(busy||(copy?(!route||saveCopy.disabled):save.disabled))return;
    busy=true;controls().forEach(n=>n.disabled=true);
    let error='';
    try{
      const copyName=copy?await C.askRouteCopyName(route.name):null;
      if(copy&&!copyName)return;
      const payload=route?.activityDraft?{activity_copy:true,segments:draft,name:name.value.trim(),modality:route.modality,description:root.querySelector(".copy-description").checked?route.description:"",pois:root.querySelector(".copy-pois").checked?route.pois:[]}:copy?{segments:draft,revision:route.revision,name:copyName}:{segments:draft,revision:route?.revision,name:name.value.trim(),modality:'Sin clasificar'};
      const url='/api/planned-routes/'+(route?.activityDraft?'create':copy?route.id+'/duplicate':route?route.id+'/geometry':'create');
      info.textContent='Guardando y completando elevaciones si faltan…';
      const r=await C.api(url,{method:route&&!route.activityDraft&&!copy?'PUT':'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
      if(r.duplicate)throw Error(r.deleted?'Ya existe en la papelera':'Ya existe este recorrido');stop();await finish(r.id);
    }catch(e){error=e.message;}
    finally{busy=false;if(draft){setBusy(false);if(error){info.classList.add('error');info.setAttribute('role','alert');info.textContent='No se ha podido guardar: '+error;}}}
  }
  let searchTicket=0,searchMarker=null,searchController=null;
  function clearSearch(){++searchTicket;searchController?.abort();searchController=null;searchMarker?.remove();searchMarker=null;}
  function searchPanel(){
    const panel=el('div');panel.className='planner-search';
    const form=el('form'),query=el('input');query.type='search';query.placeholder='Buscar lugar…';query.maxLength=160;query.minLength=3;query.required=true;query.setAttribute('aria-label','Buscar lugar o dirección');
    const submit=el('button');submit.type='submit';submit.title='Buscar';submit.setAttribute('aria-label','Buscar');submit.append(C.uiIcon('search'));
    const clear=iconButton('close','Limpiar búsqueda',()=>{clearSearch();viaAction=null;savedFavorite=null;query.value='';results.replaceChildren();actions.replaceChildren();dropdown.hidden=true;status.textContent='';});clear.className='planner-search-clear';
    const dropdown=el('div');dropdown.className='planner-search-dropdown';dropdown.hidden=true;
    const status=el('small');status.setAttribute('role','status');const results=el('div');results.className='planner-search-results';const actions=el('div');actions.className='planner-search-actions';
    let viaAction=null,savedFavorite=null;
    searchRefresh=()=>{if(savedFavorite)savedFavorite.disabled=true;if(viaAction){viaAction.hidden=mode!=='replace'||anchors.length!==2;viaAction.disabled=busy||vias.length>=10;}};
    form.append(query,submit,clear);panel.append(form,dropdown);dropdown.append(status,results,actions);const attribution=el('small','Photon · © OpenStreetMap contributors');attribution.className='planner-search-attribution';dropdown.append(attribution);
    function selectPlace(p){if(!draft||busy)return;savedFavorite=null;searchMarker?.remove();const xy=[p.lat,p.lon,null];searchMarker=L.circleMarker(xy.slice(0,2),{radius:8,color:'#fff',weight:2,fillColor:'#398bd0',fillOpacity:1,interactive:false}).addTo(map);map.stop();map.setView(xy.slice(0,2),Math.max(map.getZoom(),15),{animate:!matchMedia('(prefers-reduced-motion: reduce)').matches});status.textContent=p.name;status.classList.remove('error');results.replaceChildren();actions.replaceChildren();const add=(label,action)=>btn(label,()=>{if(!draft||busy)return;chooseMode(action);addPoint(action,xy);dropdown.hidden=true;});viaAction=btn('Añadir como punto de paso',()=>{if(busy||vias.length>=10||mode!=='replace'||anchors.length!==2)return;addVia(xy);dropdown.hidden=true;});const favName=el('input');favName.maxLength=80;favName.value=p.name.slice(0,80);favName.setAttribute('aria-label','Nombre de ubicación favorita');favName.hidden=true;const favorite=btn('Guardar ubicación favorita',async()=>{if(busy)return;if(favName.hidden){favName.hidden=false;favName.focus();favName.select();favorite.textContent='Guardar ubicación';return;}const n=favName.value.trim();if(!n){favName.reportValidity();return;}if(await saveFavorite(n,xy)){favName.hidden=true;favorite.textContent='Ubicación guardada';savedFavorite=favorite;favorite.disabled=true;status.textContent='Ubicación favorita guardada';}});favName.required=true;actions.append(add('Añadir al inicio','prepend'),add('Añadir al final','append'),viaAction,favName,favorite);searchRefresh();}
    form.onsubmit=async e=>{e.preventDefault();if(busy||!draft)return;clearSearch();viaAction=null;savedFavorite=null;const ticket=searchTicket;const controller=new AbortController();searchController=controller;results.replaceChildren();actions.replaceChildren();dropdown.hidden=false;status.classList.remove('error');status.textContent='Buscando…';const c=map.getCenter();try{const found=await C.api('/api/planned-routes/search?'+new URLSearchParams({q:query.value.trim(),lat:c.lat,lon:c.lng}),{signal:controller.signal});if(ticket!==searchTicket||!draft)return;status.textContent=found.length?'Selecciona un resultado':'No se encontraron lugares';for(const p of found){const b=btn('',()=>selectPlace(p));b.append(el('strong',p.name),el('small',p.context));b.disabled=busy;results.append(b);}}catch(e){if(ticket===searchTicket&&draft){status.classList.add('error');status.textContent=e.message;}}finally{if(ticket===searchTicket)searchController=null;}};
    L.DomEvent.disableClickPropagation(panel);L.DomEvent.disableScrollPropagation(panel);return panel;
  }
  function start(r){if(draft)return;departures=[];route=r;draft=r?r.segments.map(g=>g.map(p=>p.slice(0,3))):[];history=[];future=[];dirty=!!r?.activityDraft;mode='append';showMap();lock();control=L.control({position:'bottomleft'});control.onAdd=()=>{root=el('div');root.className='planner-editor-control';const head=el('div');head.className='planner-editor-head';const exit=btn('×',cancel);exit.setAttribute('aria-label','Salir del editor');exit.title='Salir del editor';head.append(el('strong',r?'Editar recorrido':'Nuevo recorrido'),exit);metric=el('small');head.insertBefore(metric,exit);root.append(head);name=el('input');name.placeholder='Nombre del recorrido';name.maxLength=200;name.value=r?.name||'';name.setAttribute('aria-label','Nombre del recorrido');name.hidden=!!r&&!r.activityDraft;name.oninput=update;if(r&&!r.activityDraft){const label=el('div',r.name);label.className='planner-editor-name';label.title=r.name;root.append(label);}root.append(name);if(r?.activityDraft){for(const [cls,label,checked] of [['copy-description','Conservar descripción',false],['copy-pois','Conservar puntos de interés',true]]){const line=el('label');line.className='planner-copy-option';const cb=el('input');cb.type='checkbox';cb.className=cls;cb.checked=checked;cb.onchange=update;line.append(cb,el('span',label));root.append(line);}}select=el('select');select.setAttribute('aria-label','Operación de edición');for(const [v,t] of [['start','Establecer salida'],['append','Añadir al final'],['prepend','Añadir al inicio'],['trimStart','Recortar inicio hasta punto'],['trimEnd','Recortar final desde punto'],['rotate','Cambiar inicio del circuito'],['replace','Modificar tramo / puntos de paso'],['trimBetween','Conservar entre dos puntos']]){const o=el('option',t);o.value=v;select.append(o);}select.onchange=()=>chooseMode(select.value);profile=el('select');profile.setAttribute('aria-label','Perfil de cálculo');for(const v of profiles){const o=el('option',v==='Manual'?'Manual · línea recta':v+' · BRouter');o.value=v;profile.append(o);}profile.value=preferredProfile(r);profile.onchange=()=>{try{localStorage.setItem('ciclorutas.planner.profile',profile.value);}catch(_){}help();};root.append(profile,select);info=el('small');info.className='planner-tool-help';info.setAttribute('role','status');root.append(info);const actions=el('div');actions.className='planner-editor-actions planner-icon-actions';undo=iconButton('undo','Deshacer',()=>{if(history.length){clearSelection();future.push(draft);draft=history.pop();dirty=true;update();}});redo=iconButton('redo','Rehacer',()=>{if(future.length){clearSelection();history.push(draft);draft=future.pop();dirty=true;update();}});actions.append(undo,redo,iconButton('reverse','Invertir sentido',()=>apply('reverse')),iconButton('circuit','Cerrar ruta',async()=>{if(busy)return;if(draft.length!==1||draft[0].length<2){info.textContent='Se necesita un recorrido continuo';return;}if(await confirm(profile.value==='Manual'?'¿Cerrar con una línea recta?':'¿Calcular el tramo de cierre con BRouter?',false,'Cerrar ruta'))addPoint('close',draft[0][0]);}),iconButton('roundtrip','Crear ida y vuelta',async()=>{if(busy)return;if(draft.length!==1||draft[0].length<2){info.textContent='Se necesita un recorrido continuo';return;}if(await confirm('¿Regresar exactamente por el mismo camino?',false,'Crear ida y vuelta'))apply('roundtrip');}));viaButton=btn('Calcular tramo',replaceSelected);viaButton.hidden=true;root.append(viaButton,actions);departureName=el('input');departureName.placeholder='Nombre de la ubicación favorita';departureName.maxLength=80;departureName.hidden=true;advanced=el('details');advanced.append(el('summary','Ubicaciones favoritas'));advanced.addEventListener('toggle',()=>{if(!advanced.open&&mode==='departure'&&!busy)chooseMode(favoritePrevious);});departureSelect=el('select');departureSelect.setAttribute('aria-label','Ubicación favorita');routeSelect=el('select');routeSelect.setAttribute('aria-label','Ruta para unir');const departActions=el('div');departActions.className='planner-editor-actions';departActions.append(btn('Añadir ubicación',()=>{if(mode!=='departure')favoritePrevious=mode;chooseMode('departure');departureName.focus();}),btn('Eliminar ubicación',async()=>{const id=departureSelect.value;if(!id||busy)return;if(!await confirm('¿Eliminar esta ubicación favorita?',true,'Eliminar'))return;await transaction(async()=>{await C.api('/api/planned-routes/departures/'+encodeURIComponent(id),{method:'DELETE'});departures=departures.filter(d=>d.id!==id);fillDepartures();return null;},true);}));favoriteCancel=btn('Cancelar selección de ubicación',()=>chooseMode(favoritePrevious));favoriteCancel.hidden=true;advanced.append(departureSelect,departActions,departureName,favoriteCancel,btn('Conectar ambos extremos',connectDeparture),el('small','Conecta ambos extremos con la ubicación seleccionada.'));const combine=el('details');combine.append(el('summary','Combinar recorridos'),routeSelect,btn('Unir al final',mergeSelected));root.append(advanced,combine);const footer=el('div');footer.className='planner-editor-actions';save=btn('Guardar',()=>persist(false));save.className='primary';footer.append(btn('Cancelar',cancel),save);saveCopy=null;if(r&&!r.activityDraft){saveCopy=btn('Guardar como nueva ruta',()=>persist(true));saveCopy.className='planner-save-copy';footer.append(saveCopy);}root.append(footer);L.DomEvent.disableClickPropagation(root);L.DomEvent.disableScrollPropagation(root);return root;};control.addTo(map);searchRoot=searchPanel();const tools=map.getContainer().querySelector('.track-tools');const fit=tools?.querySelector(':scope > button');if(fit)tools.insertBefore(searchRoot,fit);else map.getContainer().append(searchRoot);map.on('click',click);window.addEventListener('beforeunload',warn);document.addEventListener('keydown',escape,true);update();loadChoices();chooseMode(r?'append':'start');}
  return {start,active:()=>draft!==null};
}
C.PlannedEditor={init,change,measure,joinRouted,replaceInterval,trimInterval,mergeTracks,isClosed};
})(globalThis.Ciclorutas ||= {});
