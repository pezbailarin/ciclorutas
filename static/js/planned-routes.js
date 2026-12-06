/* Independent planner catalogue. The host supplies the existing map and profile. */
(function(C){'use strict';
const base='/api/planned-routes', $=id=>document.getElementById(id);
const num=(v,d=0)=>Number.isFinite(v)?v.toLocaleString('es-ES',{minimumFractionDigits:d,maximumFractionDigits:d}):'—';
const km=v=>Number.isFinite(v)?num(v/1000,1)+' km':'—';
const metres=v=>Number.isFinite(v)?num(v)+' m':'—';
const normalize=v=>String(v||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
const date=v=>v?new Date(v).toLocaleDateString('es-ES',{day:'2-digit',month:'2-digit',year:'numeric'}).replaceAll('/','-'):'—';
function filtered(rows,f){
  const q=normalize(f.search.trim());const [min,max]=f.distance?f.distance.split(':').map(x=>x===''?Infinity:Number(x)):[0,Infinity];
  const [field,order]=f.sort.split(':');
  return rows.filter(r=>(!q||normalize([r.name,r.description,...r.tags].join(' ')).includes(q))&&(!f.modality||r.modality===f.modality)&&(!f.favorite||r.favorite)&&r.distance>=min*1000&&r.distance<=max*1000&&(!f.ascent||(Number.isFinite(r.ascent)&&r.ascent<=Number(f.ascent)))).sort((a,b)=>{const x=a[field],y=b[field];if(x==null||y==null)return x==null?(y==null?0:1):-1;return (typeof x==='number'?x-y:String(x).localeCompare(String(y),'es',{sensitivity:'base'}))*(order==='desc'?-1:1)||a.id.localeCompare(b.id);});
}
function init(host){
  let rows=[],selected='',trash=false,all=false,active=false,ticket=0,loadToken=0,searchTimer,importBusy=false,imports=[],editId='',mutationEpoch=0,mutations=0;
  const make=(tag,text,cls)=>{const n=document.createElement(tag);if(text!=null)n.textContent=text;if(cls)n.className=cls;return n;};
  function button(text,fn,cls){const b=make('button',text,cls);b.type='button';b.onclick=fn;return b;}
  function link(text,url){const a=make('a',text);a.href=url;a.download='';return a;}
  function filters(){return {search:$('planSearch').value,modality:$('planModality').value,distance:$('planDistance').value,ascent:$('planAscent').value,favorite:$('planFavorites').checked,sort:$('planSort').value};}
  function error(e){$('planError').textContent=e?.message||String(e||'');$('planError').hidden=!e;host.status(e?.message||String(e||''),!!e);}
  const json=(method,body)=>({method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  function visible(){return filtered(rows,filters());}
  function list(){
    const shown=visible(),f=filters();$('planCount').textContent=(trash?'Papelera · ':'')+shown.length+(shown.length===1?' ruta':' rutas')+(shown.length!==rows.length?' de '+rows.length:'');
    $('planFilterToggle').classList.toggle('has-filter',!!(f.modality||f.distance||f.ascent||f.favorite||f.sort!=='created:desc'));
    $('planAll').disabled=trash||!shown.length;$('planAll').setAttribute('aria-pressed',String(all&&!trash));$('planTrash').setAttribute('aria-pressed',String(trash));$('planImport').disabled=trash;$('planNew').disabled=trash;
    const nodes=shown.map(r=>{
      const wrapper=make('div',null,'route-card');const b=button('',()=>choose(r.id), 'routeitem'+(r.id===selected?' active':''));b.setAttribute('aria-pressed',String(r.id===selected));
      const head=make('div',null,'plan-card-head');head.append(make('strong',r.name));if(r.favorite){const star=make('span','★','plan-star');star.setAttribute('aria-label','Favorita');head.append(star);}
      const meta=make('div',null,'plan-card-meta');meta.append(make('b',km(r.distance)),make('span',r.ascent==null?'↑ —':'↑ '+metres(r.ascent)),make('span',r.modality));b.append(head,meta);wrapper.append(b);
      if(trash){const actions=make('div',null,'trash-actions');actions.append(button('Recuperar',()=>restore(r.id)),button('Eliminar',()=>remove(r.id,true),'danger'));wrapper.append(actions);}
      return wrapper;
    });$('planList').replaceChildren(...nodes);if(!nodes.length)$('planList').append(make('p',trash?'Papelera vacía.':rows.length?'Sin rutas para estos filtros.':'Importa un GPX para empezar.','list-empty'));
  }
  function details(r){
    const root=$('planDetails');root.replaceChildren();if(!r){root.append(make('p',trash?'Selecciona una ruta de la papelera.':'Selecciona una ruta.','muted'));return;}
    root.append(make('small',trash?'Papelera':'Ruta planificada','muted'));
    const head=make('div',null,'plan-card-head');if(trash)head.append(make('h2',r.name));else head.append(C.routeHeader({name:r.name,date:null,maxNameLength:200,saveName:async input=>{const name=input.value.trim();const result=await C.api(base+'/'+r.id,json('PUT',{name,expected_modified:r.modified}));++mutationEpoch;input.value=name;r.name=name;r.modified=result.modified;const item=rows.find(x=>x.id===r.id);if(item){item.name=name;item.modified=result.modified;}list();host.status('Nombre guardado.');}}));if(!trash){const fav=button(r.favorite?'★':'☆',()=>update(r.id,{favorite:!r.favorite,expected_modified:r.modified}),'plan-star');fav.title=r.favorite?'Quitar de favoritas':'Marcar favorita';fav.setAttribute('aria-label',fav.title);fav.setAttribute('aria-pressed',String(r.favorite));head.append(fav);}root.append(head,make('p',r.modality+' · '+(r.circular?'Circular (aprox.)':'Abierta o discontinua'),'muted'));
    const grid=make('div',null,'plan-detail-metrics');for(const [label,v] of [['Distancia',km(r.distance)],['Ascenso',metres(r.ascent)],['Descenso',metres(r.descent)],['Altitud mín.',metres(r.alt_min)],['Altitud máx.',metres(r.alt_max)]]){const n=make('div',null,'plan-metric');n.append(make('small',label),make('strong',v));grid.append(n);}root.append(grid);if(!r.alt_complete){const missing=r.segments.reduce((n,g)=>n+g.filter(p=>!Number.isFinite(p[2])).length,0);root.append(make('small',`Datos de altura incompletos · ${missing} de ${r.point_count} puntos sin elevación`,'muted'));if(!trash){const repair=button('Completar elevaciones',async()=>{if(repair.disabled||host.editor.active())return;repair.disabled=true;try{if(!await C.askConfirm('¿Completar las elevaciones ausentes? Se conservarán el trazado, las alturas válidas y el GPX original. Se consultarán teselas de terreno del IGN o Mapterhorn.',false,'Completar'))return;repair.textContent='Completando elevaciones…';const result=await C.api(base+'/'+r.id+'/elevations',json('POST',{revision:r.revision}));if(active&&selected===r.id&&!host.editor.active())await reload();host.status(result.remaining?`${result.filled} alturas completadas; quedan ${result.remaining} sin datos.`:'Elevaciones completas.');}catch(e){error(e);}finally{repair.disabled=false;repair.textContent='Completar elevaciones';}});root.append(repair,make('small','Modelo de terreno: IGN / CNIG (CC BY 4.0) · Mapterhorn (mapterhorn.com/attribution).','muted'));}}
    if(r.pois?.length){root.append(make('h3','Puntos de interés'));for(const p of r.pois){const item=make('div',null,'poi');item.append(make('strong',p.name||'POI'),make('small',p.note||''));root.append(item);}}
    if(r.description)root.append(make('h3','Descripción'),make('p',r.description,'plan-description'));
    if(r.tags.length){const tags=make('div',null,'plan-tags');for(const t of r.tags)tags.append(make('span',t));root.append(tags);}
    const actions=make('div',null,'plan-detail-actions');if(trash)actions.append(button('Recuperar',()=>restore(r.id)),button('Eliminar definitivamente',()=>remove(r.id,true),'danger'));else actions.append(button('Editar ficha',()=>edit(r)),button('Editar recorrido',()=>startEditor(r)),button('Duplicar ruta',e=>duplicate(r,e)),link('Exportar GPX',base+'/'+r.id+'/gpx'));root.append(actions);if(!trash){roadbook(r,root);C.PlannerExploration.mount(r,root,{...host,active:()=>active&&selected===r.id&&!trash});}
    const original=make('div',null,'plan-original');original.append(make('span','Incorporada: '+date(r.created)),make('span','Modificada: '+date(r.modified)),make('span','Original: '+r.filename),link('Descargar GPX original',base+'/'+r.id+'/original'));root.append(original);
    if(!trash)root.append(button('Mover a papelera',()=>remove(r.id,false),'danger'));
  }
  let sending=false;
  async function roadbook(r,root){
    const area=make('div',null,'plan-original');const label=make('small','OnelapFit · Consultando…','muted');area.append(label);root.append(area);
    const path=base+'/'+r.id+'/onelap';
    async function refresh(){
      try{const state=await C.api(path);if(!area.isConnected)return;area.replaceChildren(label);
        const texts={ready:'OnelapFit · Pendiente de envío',modified:'OnelapFit · Recorrido modificado',sent:'OnelapFit · Enviado',unlinked:'OnelapFit · Cuenta sin vincular',unavailable:'OnelapFit · No disponible en demo',uncertain:'OnelapFit · Envío sin confirmar',uncertain_previous:'OnelapFit · Envío anterior sin confirmar'};
        label.dataset.state=state.state;label.textContent=(texts[state.state]||'OnelapFit')+(state.nid?' · ID '+state.nid:'');
        if(['ready','modified','uncertain_previous'].includes(state.state)){const b=button('Enviar a OnelapFit',async()=>{if(sending)return;sending=true;b.disabled=true;try{if(!await C.askConfirm('¿Enviar «'+r.name+'» a OnelapFit?'+(state.state==='modified'?' Se creará otra ruta remota.':state.state==='uncertain_previous'?' Comprueba antes el envío anterior.':''),false,'Enviar'))return;label.textContent='Validando y enviando…';const result=await C.api(path,json('POST',{confirm:true,revision:r.revision,name:r.name}));host.status(result.duplicate?'Ya enviada a OnelapFit.':'Enviada a OnelapFit.');}catch(e){error(e);}finally{sending=false;await refresh();}});area.append(b);}
      }catch(e){label.dataset.state='error';label.textContent='OnelapFit · Estado no disponible';}
    }
    await refresh();
  }
  let copying=false;
  async function duplicate(r,e){
    if(copying||host.editor.active())return;copying=true;const b=e.currentTarget;b.disabled=true;
    try{const name=await C.askRouteCopyName(r.name,'Duplicar ruta');if(!name)return;const result=await C.api(base+'/'+r.id+'/duplicate',json('POST',{name,revision:r.revision}));await editorFinished(result.id);host.status('Ruta duplicada.');}
    catch(err){error(err);}finally{copying=false;b.disabled=false;}
  }
  function startEditor(r){if(host.editor.active())return;clearTimeout(searchTimer);++ticket;++loadToken;host.editor.start(r);}
  $('planNew').onclick=()=>startEditor(null);
  async function editorFinished(id){if(id){selected=id;all=false;for(const k of ['planSearch','planModality','planDistance','planAscent'])$(k).value='';$('planFavorites').checked=false;}await reload();}
  async function render({fit=true}={}){
    const token=++ticket;if(!active||host.editor.active())return;error(null);const shown=visible();if(!shown.some(r=>r.id===selected))selected=shown[0]?.id||'';list();details(null);host.draw(null,[],false,fit);
    try{
      const r=selected?await C.api(base+'/'+selected):null;if(token!==ticket||!active)return;details(r);
      if(trash){host.draw(null,[],false,fit);return;}
      const others=[];if(all){const ids=shown.filter(x=>x.id!==selected).map(x=>x.id);for(let i=0;i<ids.length;i+=40){const result=await C.api(base+'/overview?ids='+encodeURIComponent(ids.slice(i,i+40).join(',')));if(token!==ticket||!active)return;others.push(...result);}}
      host.draw(r,others,all,fit);
    }catch(e){if(token===ticket&&active)error(e);}
  }
  async function reload(){const token=++loadToken;++ticket;error(null);$('planList').setAttribute('aria-busy','true');try{const result=await C.api(base+'?trash='+(trash?'1':'0'));if(token!==loadToken||!active)return;rows=result;await render();}catch(e){if(token===loadToken&&active)error(e);}finally{if(token===loadToken)$('planList').removeAttribute('aria-busy');}}
  function choose(id){selected=id;render();if(trash)host.showDetails();else host.showMap();}
  async function update(id,body){if(mutations)return;mutations++;++mutationEpoch;try{await C.api(base+'/'+id,json('PUT',body));await reload();}catch(e){error(e);}finally{mutations--;}}
  async function restore(id){await update(id,{restore:true});}
  async function remove(id,purge){if(!await C.askConfirm(purge?'¿Eliminar definitivamente el recorrido y su GPX original?':'¿Mover la ruta a la papelera?',true,purge?'Eliminar':'Mover a papelera'))return;try{await C.api(base+'/'+id+(purge?'?purge=1':''),{method:'DELETE'});await reload();}catch(e){error(e);}}
  let editModified;
  function edit(r){editId=r.id;editModified=r.modified;const f=$('planEditForm');for(const k of ['name','description','modality'])f.elements[k].value=r[k];if(f.elements.modality.selectedIndex<0)f.elements.modality.selectedIndex=0;f.elements.tags.value=r.tags.join(', ');f.elements.favorite.checked=r.favorite;$('planEditError').hidden=true;$('planEditDialog').showModal();}
  $('planEditForm').onsubmit=async e=>{e.preventDefault();const f=e.target,b=f.querySelector('[type=submit]');b.disabled=true;$('planEditError').hidden=true;try{await C.api(base+'/'+editId,json('PUT',{expected_modified:editModified,name:f.elements.name.value,description:f.elements.description.value,modality:f.elements.modality.value,tags:f.elements.tags.value.split(',').map(x=>x.trim()).filter(Boolean),favorite:f.elements.favorite.checked}));$('planEditDialog').close();await reload();}catch(err){$('planEditError').textContent=err.message;$('planEditError').hidden=false;}finally{b.disabled=false;}};
  $('planFilterToggle').onclick=()=>{$('planFilters').hidden=!$('planFilters').hidden;$('planFilterToggle').setAttribute('aria-expanded',String(!$('planFilters').hidden));};
  const refreshFilters=()=>{clearTimeout(searchTimer);list();searchTimer=setTimeout(()=>render(),180);};
  $('planSearch').oninput=refreshFilters;for(const id of ['planModality','planDistance','planAscent','planFavorites','planSort'])$(id).onchange=refreshFilters;
  $('planReset').onclick=()=>{for(const id of ['planSearch','planModality','planDistance','planAscent'])$(id).value='';$('planFavorites').checked=false;$('planSort').value='created:desc';refreshFilters();};
  $('planAll').onclick=()=>{all=!all;render();host.showMap();};$('planTrash').onclick=()=>{trash=!trash;all=false;selected='';reload();};$('planRefresh').onclick=reload;
  function busy(value){importBusy=value;for(const id of ['planFiles','planImportModality','planImportClose'])$(id).disabled=value;$('planImportApply').disabled=value||!imports.length;}
  function importText(s){$('planImportStatus').textContent=s;}
  async function upload(file,preview){const data=new FormData();data.append('file',file);if(preview)data.append('preview','1');else data.append('modality',$('planImportModality').value);return C.api(base+'/import',{method:'POST',body:data});}
  function mark(row,text,state){row.querySelector('small').textContent=text;row.dataset.state=state||'';}
  $('planImport').onclick=()=>{imports=[];$('planFiles').value='';$('planImportResults').replaceChildren();$('planImportModality').selectedIndex=0;$('planImportApply').textContent='Importar';busy(false);importText('Selecciona uno o varios archivos GPX. Al importar se completarán las alturas ausentes con el modelo de terreno cuando sea posible.');$('planImportDialog').showModal();};
  $('planImportClose').onclick=()=>{if(!importBusy)$('planImportDialog').close();};$('planImportDialog').addEventListener('cancel',e=>{if(importBusy)e.preventDefault();});
  $('planFiles').onchange=async()=>{if(importBusy)return;imports=[];$('planImportResults').replaceChildren();const files=[...$('planFiles').files],seen=new Set();busy(true);try{let i=0;for(const file of files){importText(`Analizando ${++i} de ${files.length}…`);const row=make('div',null,'plan-import-result');row.append(make('strong',file.name),make('small','Analizando…'));$('planImportResults').append(row);try{const p=await upload(file,true);if(p.duplicate||seen.has(p.digest))mark(row,p.deleted?'Ya existe en papelera · omitido':'Duplicado exacto · omitido','warning');else{seen.add(p.digest);imports.push({file,row});mark(row,km(p.distance)+' · '+metres(p.ascent),'success');}}catch(e){mark(row,e.message,'error');}}importText(`${imports.length} de ${files.length} archivos preparados.`);$('planImportApply').textContent='Importar '+imports.length;}finally{busy(false);}};
  $('planImportApply').onclick=async()=>{if(importBusy||!imports.length)return;busy(true);const batch=imports;imports=[];let i=0,ok=0,dup=0,failed=0,last='';try{for(const {file,row} of batch){importText(`Importando ${++i} de ${batch.length}…`);mark(row,'Guardando…');try{const r=await upload(file,false);if(r.duplicate){dup++;mark(row,'Duplicado exacto · omitido','warning');}else{ok++;last=r.id;mark(row,'Importado','success');}}catch(e){failed++;imports.push({file,row});mark(row,e.message,'error');}}if(last){selected=last;await reload();}importText(`Importación finalizada · ${ok} importados · ${dup} duplicados · ${failed} errores. Ya puedes cerrar.`);$('planImportApply').textContent=failed?'Reintentar '+failed:'Importar';}finally{busy(false);}};
  return {exportCatalogue(){if(trash){host.status('Sal de la papelera para exportar.',true);return;}C.Exports.open('planned',rows,visible());},startDraft(r){startEditor({...r,activityDraft:true});},async sync(){if(!active||mutations||host.editor.active()||document.querySelector('dialog[open],.activity-name-form:not([hidden]),input:focus,textarea:focus'))return;const t=loadToken,m=mutationEpoch, result=await C.api(base+'?trash='+(trash?'1':'0'),{snapshot:rows});if(t!==loadToken||m!==mutationEpoch||mutations||!active||host.editor.active()||document.querySelector('dialog[open],.activity-name-form:not([hidden]),input:focus,textarea:focus'))return;if(result!==rows&&JSON.stringify(result)!==JSON.stringify(rows)){rows=result;await render({fit:false});}},enter(){active=true;reload();},leave(){if(trash){trash=false;selected='';all=false;rows=[];}active=false;++ticket;++loadToken;clearTimeout(searchTimer);},choose,editorFinished,active:()=>active};
}
C.Planner={init,filtered};
})(globalThis.Ciclorutas ||= {});
