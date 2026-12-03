/* Manual planner editor. Immutable draft snapshots; no routing requests. */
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
function measure(s){let d=0,alt=null;const segments=s.map(g=>g.map((p,i)=>{if(i)d+=distance(g[i-1],p);if(Number.isFinite(p[2]))alt=alt===null?p[2]:Math.min(alt,p[2]);return [...p,d];}));return {segments,distance:d,alt_min:alt,alt_complete:s.length>0&&s.every(g=>g.every(p=>Number.isFinite(p[2])))};}
function init({map,L,draw,showMap,finish,confirm}){
  let draft=null,history=[],future=[],route=null,mode='append',control,root,name,select,info,undo,redo,save,busy=false,locked=[],dirty=false;
  const el=(tag,text)=>{const n=document.createElement(tag);if(text)n.textContent=text;return n;};
  const btn=(text,fn)=>{const b=el('button',text);b.type='button';b.onclick=fn;return b;};
  function update(){const m=measure(draft);draw({...m,name:route?.name||name.value||'Nuevo recorrido',id:route?.id||'draft'},[],false,false);info.textContent=(m.distance/1000).toLocaleString('es-ES',{maximumFractionDigits:2})+' km · '+count(draft)+' puntos';undo.disabled=busy||!history.length;redo.disabled=busy||!future.length;save.disabled=busy||m.distance<=0||(!route&&!name.value.trim())||(!!route&&!dirty);}
  function apply(action,p){if(busy)return;try{const next=change(draft,action,p);if(next===draft)return;history.push(draft);if(history.length>20)history.shift();draft=next;future=[];dirty=true;update();}catch(e){info.textContent=e.message;}}
  function snap(latlng){const q=map.latLngToContainerPoint(latlng);let best=32*32,found=null;draft.forEach((g,gi)=>g.forEach((p,i)=>{const xy=map.latLngToContainerPoint(p.slice(0,2)),d=(xy.x-q.x)**2+(xy.y-q.y)**2;if(d<best){best=d;found=[gi,i];}}));return found;}
  function click(e){if(!draft||busy)return;if(mode==='append'||mode==='prepend')apply(mode,[e.latlng.lat,e.latlng.lng,null]);else{const p=snap(e.latlng);if(p)apply(mode,p);else info.textContent='Pulsa sobre el trazado; acerca el mapa si es necesario.';}}
  function lock(){for(const n of document.querySelectorAll('#plannerCatalog,#planDetails,#activitiesMode,#plannerMode,.mobile-nav button:not([data-view="map"])')){locked.push([n,n.inert]);n.inert=true;}document.body.classList.add('planner-editing');}
  function stop(){map.off('click',click);control.remove();for(const [n,v] of locked)n.inert=v;locked=[];document.body.classList.remove('planner-editing');window.removeEventListener('beforeunload',warn);draft=null;route=null;dirty=false;}
  function warn(e){if(dirty){e.preventDefault();e.returnValue='';}}
  async function cancel(){if(busy)return;if(dirty&&!await confirm('¿Descartar los cambios del recorrido?',true,'Descartar'))return;stop();await finish(null);}
  async function persist(){if(busy||save.disabled)return;busy=true;root.querySelectorAll('button,input,select').forEach(n=>n.disabled=true);try{const payload={segments:draft,revision:route?.revision,name:name.value.trim(),modality:'Sin clasificar'};const url='/api/planned-routes/'+(route?route.id+'/geometry':'create');const r=await C.api(url,{method:route?'PUT':'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});if(r.duplicate)throw Error(r.deleted?'Ya existe en la papelera':'Ya existe este recorrido');stop();await finish(r.id);}catch(e){if(draft){info.textContent=e.message;}}finally{busy=false;if(draft){root.querySelectorAll('button,input,select').forEach(n=>n.disabled=false);undo.disabled=!history.length;redo.disabled=!future.length;save.disabled=measure(draft).distance<=0||(!route&&!name.value.trim())||(!!route&&!dirty);}}}
  function start(r){if(draft)return;route=r;draft=r?r.segments.map(g=>g.map(p=>p.slice(0,3))):[];history=[];future=[];dirty=false;mode='append';showMap();lock();control=L.control({position:'bottomleft'});control.onAdd=()=>{root=el('div');root.className='planner-editor-control';root.append(el('strong',r?'Editar recorrido':'Nuevo recorrido'));name=el('input');name.placeholder='Nombre del recorrido';name.maxLength=200;name.value=r?.name||'';name.setAttribute('aria-label','Nombre del recorrido');name.hidden=!!r;name.oninput=update;root.append(name);select=el('select');select.setAttribute('aria-label','Operación de edición');for(const [v,t] of [['append','Añadir al final'],['prepend','Añadir al inicio'],['trimStart','Recortar inicio hasta punto'],['trimEnd','Recortar final desde punto'],['rotate','Cambiar inicio del circuito']]){const o=el('option',t);o.value=v;select.append(o);}select.onchange=()=>{mode=select.value;info.textContent=mode==='append'||mode==='prepend'?'Pulsa en el mapa para añadir puntos (líneas rectas).':'Pulsa sobre un punto del trazado.';};root.append(select);const actions=el('div');actions.className='planner-editor-actions';undo=btn('↶',()=>{if(history.length){future.push(draft);draft=history.pop();dirty=true;update();}});undo.title='Deshacer';undo.setAttribute('aria-label','Deshacer');redo=btn('↷',()=>{if(future.length){history.push(draft);draft=future.pop();dirty=true;update();}});redo.title='Rehacer';redo.setAttribute('aria-label','Rehacer');actions.append(undo,redo,btn('Invertir',()=>apply('reverse')),btn('Cerrar circuito',async()=>{if(await confirm('¿Unir el final y el inicio con una línea recta?',false,'Cerrar circuito'))apply('close');}));root.append(actions);info=el('small');info.setAttribute('role','status');root.append(info);const footer=el('div');footer.className='planner-editor-actions';save=btn('Guardar',persist);save.className='primary';footer.append(btn('Cancelar',cancel),save);root.append(footer);L.DomEvent.disableClickPropagation(root);L.DomEvent.disableScrollPropagation(root);return root;};control.addTo(map);map.on('click',click);window.addEventListener('beforeunload',warn);update();info.textContent='Pulsa en el mapa para añadir puntos (líneas rectas).';}
  return {start,active:()=>draft!==null};
}
C.PlannedEditor={init,change,measure};
})(globalThis.Ciclorutas ||= {});
