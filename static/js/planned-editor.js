/* Planner editor: immutable snapshots and independent two-point routing. */
(function(C){'use strict';
const MAX=100000, same=(a,b)=>a[0]===b[0]&&a[1]===b[1];
const count=s=>s.reduce((n,g)=>n+g.length,0);
function distance(a,b){const r=Math.PI/180,x=a[0]*r,y=b[0]*r,h=Math.sin((y-x)/2)**2+Math.cos(x)*Math.cos(y)*Math.sin((b[1]-a[1])*r/2)**2;return 12742000*Math.asin(Math.sqrt(Math.max(0,Math.min(1,h))));}
function change(s,action,p){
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
// Keep every pre-existing point, including its original elevation.
function joinRouted(s,action,points){
  if(!s.length||!Array.isArray(points)||points.length<2)throw Error('Tramo no válido');
  if(points.some(p=>!Array.isArray(p)||p.length!==3||!Number.isFinite(p[0])||Math.abs(p[0])>90||!Number.isFinite(p[1])||Math.abs(p[1])>180||(p[2]!==null&&!Number.isFinite(p[2]))))throw Error('Coordenadas no válidas');
  const first=s[0][0],last=s.at(-1).at(-1);
  let next;
  if(action==='append'||action==='close'){
    const added=points.slice(same(last,points[0])?1:0);
    if(action==='close'&&!same(added.at(-1)||last,first))added.push(first);
    next=[...s.slice(0,-1),[...s.at(-1),...added]];
  }else if(action==='prepend'){
    const added=points.slice(0,same(first,points.at(-1))?-1:points.length);
    next=[[...added,...s[0]],...s.slice(1)];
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
  const next=s.map((v,i)=>i===g?[...v.slice(0,lo+1),...added,...v.slice(hi)]:v);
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
  const tail=same(a,b)&&!middle.length?t[0].slice(1):t[0];
  const next=[...s.slice(0,-1),[...s.at(-1),...middle,...tail],...t.slice(1)];
  if(count(next)>MAX)throw Error('Límite de puntos alcanzado');return next;
}
function measure(s){let d=0,alt=null;const segments=s.map(g=>g.map((p,i)=>{if(i)d+=distance(g[i-1],p);if(Number.isFinite(p[2]))alt=alt===null?p[2]:Math.min(alt,p[2]);return [...p,d];}));return {segments,distance:d,alt_min:alt,alt_complete:s.length>0&&s.every(g=>g.every(p=>Number.isFinite(p[2])))};}
function isClosed(s){return s.length===1&&s[0].length>=3&&same(s[0][0],s[0].at(-1));}
function init({map,L,draw,showMap,finish,confirm}){
  let draft=null,history=[],future=[],route=null,mode='append',control,root,name,select,profile,info,undo,redo,save,saveCopy,busy=false,locked=[],dirty=false,anchors=[],vias=[],marks=[],departures=[],departureSelect,routeSelect,departureName,advanced,viaButton,endMarks=[];
  const el=(tag,text)=>{const n=document.createElement(tag);if(text)n.textContent=text;return n;};
  const btn=(text,fn)=>{const b=el('button',text);b.type='button';b.onclick=fn;return b;};
  function paintEnds(){endMarks.forEach(m=>m.remove());endMarks=[];if(count(draft)!==1)return;const a=draft[0][0];endMarks.push(L.circleMarker(a.slice(0,2),{radius:6,color:'#fff',weight:2,fillColor:'#24884e',fillOpacity:1,interactive:false}).addTo(map));}
  function update(){const m=measure(draft);draw({...m,name:route?.name||name.value||'Nuevo recorrido',id:route?.id||'draft'},[],false,false);paintEnds();info.textContent=(m.distance/1000).toLocaleString('es-ES',{maximumFractionDigits:2})+' km · '+count(draft)+' puntos';undo.disabled=busy||!history.length;redo.disabled=busy||!future.length;viaButton.disabled=busy||anchors.length!==2;save.disabled=busy||m.distance<=0||(!route&&!name.value.trim())||(!!route&&!dirty);if(saveCopy)saveCopy.disabled=busy||m.distance<=0;} 
  function commit(next){if(next===draft)return;history.push(draft);if(history.length>20)history.shift();draft=next;future=[];dirty=true;update();}
  function apply(action,p){if(busy)return;try{clearSelection();commit(change(draft,action,p));}catch(e){info.textContent=e.message;}}
  function setBusy(value){busy=value;root.querySelectorAll('button,input,select').forEach(n=>n.disabled=value);if(!value)update();}
  async function addPoint(action,p){
    if(busy)return;
    if(profile.value==='Manual'||!draft.length){apply(action,p);return;}
    const first=draft[0][0],last=draft.at(-1).at(-1);
    if(action==='close'&&same(first,last))return;
    const a=action==='prepend'?p:last,b=action==='close'?first:action==='prepend'?first:p;
    setBusy(true);info.textContent='Calculando con BRouter…';let error='';
    try{const r=await C.api('/api/planned-routes/routing',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({start:a.slice(0,2),end:b.slice(0,2),profile:profile.value})});let base=draft;if(!route&&count(draft)===1){const anchor=draft[0][0],match=action==='prepend'?r.points.at(-1):r.points[0];if(anchor[2]===null&&match&&same(anchor,match))base=[[match]];}commit(joinRouted(base,action,r.points));}
    catch(e){error=e.message;}
    finally{setBusy(false);if(error)info.textContent=error;else info.textContent+=' · BRouter';}
  }
  function snap(latlng){const q=map.latLngToContainerPoint(latlng);let best=32*32,found=null;draft.forEach((g,gi)=>g.forEach((p,i)=>{const xy=map.latLngToContainerPoint(p.slice(0,2)),d=(xy.x-q.x)**2+(xy.y-q.y)**2;if(d<best){best=d;found=[gi,i];}}));return found;}
  function clearSelection(){anchors=[];vias=[];if(viaButton)viaButton.disabled=true;marks.forEach(m=>m.remove());marks=[];}
  function mark(p,color){marks.push(L.circleMarker(p.slice(0,2),{radius:7,color,fillOpacity:.8,interactive:false}).addTo(map));}
  async function path(a,b,via=[]){
    const stops=[a,...via,b],out=[];
    for(let i=1;i<stops.length;i++){
      const x=stops[i-1],y=stops[i];if(same(x,y))continue;
      const points=profile.value==='Manual'?[x,y]:(await C.api('/api/planned-routes/routing',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({start:x.slice(0,2),end:y.slice(0,2),profile:profile.value})})).points;
      // Preserve exact anchors, including when BRouter snaps them to a nearby road.
      if(!out.length)out.push(x);for(const p of points)if(!same(out.at(-1),p)){out.push(p);if(out.length>MAX)throw Error('Límite de puntos alcanzado');}
      if(!same(out.at(-1),y))out.push(y);else if(y[2]!==null)out[out.length-1]=y;
    }return out.length?out:[a,b];
  }
  async function transaction(fn){if(busy)return;setBusy(true);info.textContent='Calculando…';let error='';try{const next=await fn();if(next)commit(next);clearSelection();}catch(e){error=e.message;}finally{setBusy(false);if(error)info.textContent=error;}}
  function pick(p){anchors.push(p);mark(draft[p[0]][p[1]],'#e39b27');}
  async function replaceSelected(){if(anchors.length!==2)return;const [a,b]=anchors.slice().sort((x,y)=>x[1]-y[1]);await transaction(async()=>replaceInterval(draft,a,b,await path(draft[a[0]][a[1]],draft[b[0]][b[1]],vias)));}
  function chooseMode(value){clearSelection();mode=value;select.value=value;viaButton.hidden=mode!=='replace';viaButton.disabled=anchors.length!==2;departureName.hidden=mode!=='departure';info.textContent=mode==='start'?(!draft.length?'Pulsa en el mapa para establecer la salida.':isClosed(draft)?'Pulsa sobre el circuito para cambiar la salida.':'Pulsa en el mapa para conectar la nueva salida.'):mode==='append'||mode==='prepend'?'Pulsa en el mapa para añadir un tramo.':mode==='departure'?'Escribe un nombre y pulsa en el mapa.':'Pulsa sobre un punto del trazado.';}
  async function establish(p){if(!draft||busy)return;if(!draft.length){apply('append',p);chooseMode('append');return;}if(isClosed(draft)){const anchor=snap({lat:p[0],lng:p[1]});if(!anchor){info.textContent='Selecciona un punto sobre el circuito.';return;}apply('rotate',anchor);return;}if(count(draft)===1){commit([[p]]);chooseMode('append');return;}if(same(p,draft[0][0]))return;await addPoint('prepend',p);}
  function click(e){if(!draft||busy)return;const xy=[e.latlng.lat,e.latlng.lng,null];if(mode==='start'){establish(xy);return;}
    if(mode==='departure'){const n=departureName.value.trim();if(!n){info.textContent='Escribe el nombre del punto de salida';return;}transaction(async()=>{const r=await C.api('/api/planned-routes/departures',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:n,point:xy.slice(0,2)})});departures.push(r);fillDepartures(r.id);departureName.value='';advanced.open=true;return null;});return;}
    if(mode==='replace'&&anchors.length===2){if(vias.length>=10){info.textContent='Máximo de 10 puntos de paso';return;}vias.push(xy);mark(xy,'#398bd0');info.textContent=vias.length+' puntos de paso · Pulsa Calcular tramo';return;}
    if(mode==='append'||mode==='prepend'){addPoint(mode,xy);return;}
    const p=snap(e.latlng);if(!p){info.textContent='Pulsa sobre el trazado; acerca el mapa si es necesario.';return;}
    if(mode==='replace'||mode==='trimBetween'){
      if(anchors.length&&((mode==='replace'&&p[0]!==anchors[0][0])||(p[0]===anchors[0][0]&&p[1]===anchors[0][1]))){info.textContent='Selecciona otro punto'+(mode==='replace'?' del mismo segmento':'');return;}
      pick(p);if(anchors.length===1){info.textContent='Selecciona el segundo extremo';return;}
      if(mode==='trimBetween'){try{commit(trimInterval(draft,...anchors));}catch(e){info.textContent=e.message;}clearSelection();}else {viaButton.disabled=false;info.textContent='Añade puntos de paso o pulsa Calcular tramo';}return;
    }apply(mode,p);
  }
  function fillDepartures(id){departureSelect.replaceChildren();const blank=el('option','Punto de salida…');blank.value='';departureSelect.append(blank);for(const d of departures){const o=el('option',d.name);o.value=d.id;departureSelect.append(o);}departureSelect.value=id||'';}
  async function loadChoices(){const owner=root;try{const [ds,rs]=await Promise.all([C.api('/api/planned-routes/departures'),C.api('/api/planned-routes')]);if(!draft||root!==owner)return;departures=ds;fillDepartures();routeSelect.replaceChildren();const blank=el('option','Ruta para unir…');blank.value='';routeSelect.append(blank);for(const r of rs.filter(x=>x.id!==route?.id)){const o=el('option',r.name);o.value=r.id;routeSelect.append(o);}}catch(e){if(draft&&root===owner)info.textContent=e.message;}}
  async function connectDeparture(){const d=departures.find(x=>x.id===departureSelect.value);if(!d||!draft.length){info.textContent='Selecciona un punto de salida y un recorrido';return;}await transaction(async()=>{const p=[d.lat,d.lon,null],a=draft[0][0],b=draft.at(-1).at(-1);let next=draft;if(!same(p,a))next=joinRouted(next,'prepend',await path(p,a));if(!same(b,p))next=joinRouted(next,'append',await path(b,p));return next;});}
  async function mergeSelected(){if(!routeSelect.value||!draft.length){info.textContent='Selecciona una ruta para unir';return;}await transaction(async()=>{const r=await C.api('/api/planned-routes/'+encodeURIComponent(routeSelect.value));if(r.deleted)throw Error('Ruta en papelera');const t=r.segments.map(g=>g.map(p=>p.slice(0,3)));return mergeTracks(draft,t,await path(draft.at(-1).at(-1),t[0][0]));});}
  function lock(){for(const n of document.querySelectorAll('#plannerCatalog,#planDetails,#activitiesMode,#plannerMode,.mobile-nav button:not([data-view="map"])')){locked.push([n,n.inert]);n.inert=true;}document.body.classList.add('planner-editing');}
  function stop(){endMarks.forEach(m=>m.remove());endMarks=[];clearSelection();map.off('click',click);control.remove();for(const [n,v] of locked)n.inert=v;locked=[];document.body.classList.remove('planner-editing');window.removeEventListener('beforeunload',warn);document.removeEventListener('keydown',escape,true);draft=null;route=null;dirty=false;}
  function escape(e){if(e.key==='Escape'&&!document.querySelector('dialog[open]')){e.preventDefault();e.stopImmediatePropagation();cancel();}}
  function warn(e){if(dirty){e.preventDefault();e.returnValue='';}}
  async function cancel(){if(busy)return;if(dirty&&!await confirm('¿Descartar los cambios del recorrido?',true,'Descartar'))return;stop();await finish(null);}
  async function persist(copy=false){
    if(busy||(copy?(!route||saveCopy.disabled):save.disabled))return;
    busy=true;root.querySelectorAll('button,input,select').forEach(n=>n.disabled=true);
    let error='';
    try{
      const copyName=copy?await C.askRouteCopyName(route.name):null;
      if(copy&&!copyName)return;
      const payload=copy?{segments:draft,revision:route.revision,name:copyName}:{segments:draft,revision:route?.revision,name:name.value.trim(),modality:'Sin clasificar'};
      const url='/api/planned-routes/'+(copy?route.id+'/duplicate':route?route.id+'/geometry':'create');
      const r=await C.api(url,{method:route&&!copy?'PUT':'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
      if(r.duplicate)throw Error(r.deleted?'Ya existe en la papelera':'Ya existe este recorrido');stop();await finish(r.id);
    }catch(e){error=e.message;}
    finally{busy=false;if(draft){setBusy(false);if(error)info.textContent=error;}}
  }
  function start(r){if(draft)return;departures=[];route=r;draft=r?r.segments.map(g=>g.map(p=>p.slice(0,3))):[];history=[];future=[];dirty=false;mode='append';showMap();lock();control=L.control({position:'bottomleft'});control.onAdd=()=>{root=el('div');root.className='planner-editor-control';const head=el('div');head.className='planner-editor-head';const exit=btn('×',cancel);exit.setAttribute('aria-label','Salir del editor');exit.title='Salir del editor';head.append(el('strong',r?'Editar recorrido':'Nuevo recorrido'),exit);root.append(head);name=el('input');name.placeholder='Nombre del recorrido';name.maxLength=200;name.value=r?.name||'';name.setAttribute('aria-label','Nombre del recorrido');name.hidden=!!r;name.oninput=update;root.append(name);select=el('select');select.setAttribute('aria-label','Operación de edición');for(const [v,t] of [['start','Establecer salida'],['append','Añadir al final'],['prepend','Añadir al inicio'],['trimStart','Recortar inicio hasta punto'],['trimEnd','Recortar final desde punto'],['rotate','Cambiar inicio del circuito'],['replace','Modificar tramo intermedio'],['trimBetween','Conservar entre dos puntos'],['departure','Guardar punto de salida']]){const o=el('option',t);o.value=v;select.append(o);}select.onchange=()=>chooseMode(select.value);root.append(select);profile=el('select');profile.setAttribute('aria-label','Perfil de cálculo');for(const v of ['Gravel','Carretera','MTB','Cicloturismo','Manual']){const o=el('option',v==='Manual'?'Manual · línea recta':v+' · BRouter');o.value=v;profile.append(o);}profile.value=['Gravel','Carretera','MTB','Cicloturismo'].includes(r?.modality)?r.modality:'Gravel';profile.onchange=()=>{info.textContent=profile.value==='Manual'?'Pulsa en el mapa para trazar líneas rectas.':'Pulsa en el mapa para calcular un tramo.';};root.append(profile);const notice=el('small','BRouter recibe los extremos de cada tramo, incluida la salida habitual si se usa.');notice.className='planner-routing-note';root.append(notice);const actions=el('div');actions.className='planner-editor-actions';undo=btn('↶',()=>{if(history.length){clearSelection();future.push(draft);draft=history.pop();dirty=true;update();}});undo.title='Deshacer';undo.setAttribute('aria-label','Deshacer');redo=btn('↷',()=>{if(future.length){clearSelection();history.push(draft);draft=future.pop();dirty=true;update();}});redo.title='Rehacer';redo.setAttribute('aria-label','Rehacer');actions.append(undo,redo,btn('Invertir',()=>apply('reverse')),btn('Cerrar circuito',async()=>{if(busy)return;if(draft.length!==1||draft[0].length<2){info.textContent='Se necesita un recorrido continuo';return;}if(await confirm(profile.value==='Manual'?'¿Cerrar con una línea recta?':'¿Calcular el tramo de cierre con BRouter?',false,'Cerrar circuito'))addPoint('close',draft[0][0]);}));root.append(actions);viaButton=btn('Calcular tramo',replaceSelected);viaButton.hidden=true;root.append(viaButton);departureName=el('input');departureName.placeholder='Nombre del punto de salida';departureName.maxLength=80;departureName.hidden=true;root.append(departureName);advanced=el('details');advanced.append(el('summary','Salidas y unión de rutas'));departureSelect=el('select');departureSelect.setAttribute('aria-label','Punto de salida');routeSelect=el('select');routeSelect.setAttribute('aria-label','Ruta para unir');const departActions=el('div');departActions.className='planner-editor-actions';departActions.append(btn('Ida y vuelta',connectDeparture),btn('Eliminar punto',async()=>{const id=departureSelect.value;if(!id||busy)return;if(!await confirm('¿Eliminar este punto de salida?',true,'Eliminar'))return;await transaction(async()=>{await C.api('/api/planned-routes/departures/'+encodeURIComponent(id),{method:'DELETE'});departures=departures.filter(d=>d.id!==id);fillDepartures();return null;});}));advanced.append(departureSelect,departActions,routeSelect,btn('Unir al final',mergeSelected));root.append(advanced);info=el('small');info.setAttribute('role','status');root.append(info);const footer=el('div');footer.className='planner-editor-actions';save=btn('Guardar',()=>persist(false));save.className='primary';footer.append(btn('Cancelar',cancel),save);saveCopy=null;if(r){saveCopy=btn('Guardar como nueva ruta',()=>persist(true));saveCopy.className='planner-save-copy';footer.append(saveCopy);}root.append(footer);L.DomEvent.disableClickPropagation(root);L.DomEvent.disableScrollPropagation(root);return root;};control.addTo(map);map.on('click',click);window.addEventListener('beforeunload',warn);document.addEventListener('keydown',escape,true);update();loadChoices();chooseMode(r?'append':'start');}
  return {start,active:()=>draft!==null};
}
C.PlannedEditor={init,change,measure,joinRouted,replaceInterval,trimInterval,mergeTracks,isClosed};
})(globalThis.Ciclorutas ||= {});
