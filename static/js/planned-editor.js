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
function measure(s){let d=0,alt=null;const segments=s.map(g=>g.map((p,i)=>{if(i)d+=distance(g[i-1],p);if(Number.isFinite(p[2]))alt=alt===null?p[2]:Math.min(alt,p[2]);return [...p,d];}));return {segments,distance:d,alt_min:alt,alt_complete:s.length>0&&s.every(g=>g.every(p=>Number.isFinite(p[2])))};}
function init({map,L,draw,showMap,finish,confirm}){
  let draft=null,history=[],future=[],route=null,mode='append',control,root,name,select,profile,info,undo,redo,save,busy=false,locked=[],dirty=false;
  const el=(tag,text)=>{const n=document.createElement(tag);if(text)n.textContent=text;return n;};
  const btn=(text,fn)=>{const b=el('button',text);b.type='button';b.onclick=fn;return b;};
  function update(){const m=measure(draft);draw({...m,name:route?.name||name.value||'Nuevo recorrido',id:route?.id||'draft'},[],false,false);info.textContent=(m.distance/1000).toLocaleString('es-ES',{maximumFractionDigits:2})+' km · '+count(draft)+' puntos';undo.disabled=busy||!history.length;redo.disabled=busy||!future.length;save.disabled=busy||m.distance<=0||(!route&&!name.value.trim())||(!!route&&!dirty);}
  function commit(next){if(next===draft)return;history.push(draft);if(history.length>20)history.shift();draft=next;future=[];dirty=true;update();}
  function apply(action,p){if(busy)return;try{commit(change(draft,action,p));}catch(e){info.textContent=e.message;}}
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
  function click(e){if(!draft||busy)return;if(mode==='append'||mode==='prepend')addPoint(mode,[e.latlng.lat,e.latlng.lng,null]);else{const p=snap(e.latlng);if(p)apply(mode,p);else info.textContent='Pulsa sobre el trazado; acerca el mapa si es necesario.';}}
  function lock(){for(const n of document.querySelectorAll('#plannerCatalog,#planDetails,#activitiesMode,#plannerMode,.mobile-nav button:not([data-view="map"])')){locked.push([n,n.inert]);n.inert=true;}document.body.classList.add('planner-editing');}
  function stop(){map.off('click',click);control.remove();for(const [n,v] of locked)n.inert=v;locked=[];document.body.classList.remove('planner-editing');window.removeEventListener('beforeunload',warn);document.removeEventListener('keydown',escape,true);draft=null;route=null;dirty=false;}
  function escape(e){if(e.key==='Escape'&&!document.querySelector('dialog[open]')){e.preventDefault();e.stopImmediatePropagation();cancel();}}
  function warn(e){if(dirty){e.preventDefault();e.returnValue='';}}
  async function cancel(){if(busy)return;if(dirty&&!await confirm('¿Descartar los cambios del recorrido?',true,'Descartar'))return;stop();await finish(null);}
  async function persist(){if(busy||save.disabled)return;busy=true;root.querySelectorAll('button,input,select').forEach(n=>n.disabled=true);try{const payload={segments:draft,revision:route?.revision,name:name.value.trim(),modality:'Sin clasificar'};const url='/api/planned-routes/'+(route?route.id+'/geometry':'create');const r=await C.api(url,{method:route?'PUT':'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});if(r.duplicate)throw Error(r.deleted?'Ya existe en la papelera':'Ya existe este recorrido');stop();await finish(r.id);}catch(e){if(draft){info.textContent=e.message;}}finally{busy=false;if(draft){root.querySelectorAll('button,input,select').forEach(n=>n.disabled=false);undo.disabled=!history.length;redo.disabled=!future.length;save.disabled=measure(draft).distance<=0||(!route&&!name.value.trim())||(!!route&&!dirty);}}}
  function start(r){if(draft)return;route=r;draft=r?r.segments.map(g=>g.map(p=>p.slice(0,3))):[];history=[];future=[];dirty=false;mode='append';showMap();lock();control=L.control({position:'bottomleft'});control.onAdd=()=>{root=el('div');root.className='planner-editor-control';const head=el('div');head.className='planner-editor-head';const exit=btn('×',cancel);exit.setAttribute('aria-label','Salir del editor');exit.title='Salir del editor';head.append(el('strong',r?'Editar recorrido':'Nuevo recorrido'),exit);root.append(head);name=el('input');name.placeholder='Nombre del recorrido';name.maxLength=200;name.value=r?.name||'';name.setAttribute('aria-label','Nombre del recorrido');name.hidden=!!r;name.oninput=update;root.append(name);select=el('select');select.setAttribute('aria-label','Operación de edición');for(const [v,t] of [['append','Añadir al final'],['prepend','Añadir al inicio'],['trimStart','Recortar inicio hasta punto'],['trimEnd','Recortar final desde punto'],['rotate','Cambiar inicio del circuito']]){const o=el('option',t);o.value=v;select.append(o);}select.onchange=()=>{mode=select.value;info.textContent=mode==='append'||mode==='prepend'?'Pulsa en el mapa para añadir un tramo.':'Pulsa sobre un punto del trazado.';};root.append(select);profile=el('select');profile.setAttribute('aria-label','Perfil de cálculo');for(const v of ['Gravel','Carretera','MTB','Cicloturismo','Manual']){const o=el('option',v==='Manual'?'Manual · línea recta':v+' · BRouter');o.value=v;profile.append(o);}profile.value=['Gravel','Carretera','MTB','Cicloturismo'].includes(r?.modality)?r.modality:'Gravel';profile.onchange=()=>{info.textContent=profile.value==='Manual'?'Pulsa en el mapa para trazar líneas rectas.':'Pulsa en el mapa para calcular un tramo.';};root.append(profile);const notice=el('small','BRouter recibe los dos extremos del tramo.');notice.className='planner-routing-note';root.append(notice);const actions=el('div');actions.className='planner-editor-actions';undo=btn('↶',()=>{if(history.length){future.push(draft);draft=history.pop();dirty=true;update();}});undo.title='Deshacer';undo.setAttribute('aria-label','Deshacer');redo=btn('↷',()=>{if(future.length){history.push(draft);draft=future.pop();dirty=true;update();}});redo.title='Rehacer';redo.setAttribute('aria-label','Rehacer');actions.append(undo,redo,btn('Invertir',()=>apply('reverse')),btn('Cerrar circuito',async()=>{if(busy)return;if(draft.length!==1||draft[0].length<2){info.textContent='Se necesita un recorrido continuo';return;}if(await confirm(profile.value==='Manual'?'¿Cerrar con una línea recta?':'¿Calcular el tramo de cierre con BRouter?',false,'Cerrar circuito'))addPoint('close',draft[0][0]);}));root.append(actions);info=el('small');info.setAttribute('role','status');root.append(info);const footer=el('div');footer.className='planner-editor-actions';save=btn('Guardar',persist);save.className='primary';footer.append(btn('Cancelar',cancel),save);root.append(footer);L.DomEvent.disableClickPropagation(root);L.DomEvent.disableScrollPropagation(root);return root;};control.addTo(map);map.on('click',click);window.addEventListener('beforeunload',warn);document.addEventListener('keydown',escape,true);update();info.textContent='Pulsa en el mapa para añadir un tramo.';}
  return {start,active:()=>draft!==null};
}
C.PlannedEditor={init,change,measure,joinRouted};
})(globalThis.Ciclorutas ||= {});
