(function(C){'use strict';
function open(kind,all,filtered){
  const dialog=document.createElement('dialog');dialog.className='export-dialog';
  const make=(tag,text)=>{const e=document.createElement(tag);if(text)e.textContent=text;return e;};
  const heading=make('h2',kind==='activities'?'Exportar actividades':'Exportar rutas planificadas');
  const scope=make('select'),format=make('select'),items=make('div'),count=make('p'),status=make('p'),progress=make('progress'),meta=make('input'),label=make('label'),actions=make('div'),start=make('button','Exportar'),close=make('button','Cerrar'),download=make('a','Descargar');
  function option(select,value,text){const o=make('option',text);o.value=value;select.append(o);}
  option(scope,'filtered','Actividades o rutas filtradas');option(scope,'all','Todo el catálogo');option(scope,'manual','Selección manual');
  option(format,'gpx','GPX actual');if(kind==='activities')option(format,'csv','CSV · Resumen');else option(format,'original','GPX original');
  meta.type='checkbox';meta.checked=true;try{const p=JSON.parse(localStorage.getItem('ciclorutas.export.'+kind)||'{}');if([...format.options].some(o=>o.value===p.format))format.value=p.format;meta.checked=p.metadata!==false;}catch(_){}
  label.append(meta,document.createTextNode(' Incluir metadatos propios'));items.className='export-items';status.setAttribute('role','status');progress.hidden=true;download.hidden=true;
  const chosen=new Set(filtered.map(r=>r.id));
  const ids=()=>scope.value==='all'?all.map(r=>r.id):scope.value==='filtered'?filtered.map(r=>r.id):filtered.filter(r=>chosen.has(r.id)).map(r=>r.id);
  function refresh(){items.hidden=scope.value!=='manual';count.textContent=ids().length+' seleccionadas';start.disabled=!ids().length;meta.disabled=format.value!=='gpx';}
  const toggle=make('button','Seleccionar / desmarcar todas');toggle.type='button';toggle.onclick=()=>{const select=chosen.size!==filtered.length;chosen.clear();for(const box of items.querySelectorAll('input')){box.checked=select;if(select)chosen.add(box.value);}refresh();};items.append(toggle);
  for(const r of filtered){const l=make('label'),box=make('input');box.type='checkbox';box.value=r.id;box.checked=true;box.onchange=()=>{if(box.checked)chosen.add(r.id);else chosen.delete(r.id);refresh();};l.append(box,document.createTextNode(' '+(r.name||r.filename||r.id)));items.append(l);}
  let job=null,busy=false;
  const hint=make('small','GPX conserva el recorrido y los sensores compatibles. Otras aplicaciones pueden ignorar las extensiones. CSV utiliza metros, segundos y m/s.');
  actions.className='export-actions';actions.append(close,start,download);dialog.append(heading,scope,items,count,format,label,hint,progress,status,actions);document.body.append(dialog);
  scope.onchange=format.onchange=refresh;refresh();
  close.onclick=async()=>{if(busy){if(job)try{await C.api('/api/exports/'+job,{method:'DELETE'});status.textContent='Cancelando…';}catch(e){status.textContent=e.message;}return;}dialog.close();};
  dialog.addEventListener('cancel',e=>{if(busy)e.preventDefault();});dialog.addEventListener('close',()=>dialog.remove());
  start.onclick=async()=>{const selection=ids();busy=true;start.disabled=true;scope.disabled=format.disabled=meta.disabled=true;items.hidden=true;close.textContent='Cancelar';download.hidden=true;progress.hidden=false;progress.max=selection.length;progress.value=0;status.textContent='Preparando…';
    try{try{localStorage.setItem('ciclorutas.export.'+kind,JSON.stringify({format:format.value,metadata:meta.checked}));}catch(_){}const res=await C.api('/api/exports',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({kind,format:format.value,ids:selection,metadata:meta.checked})});job=res.id;
      for(;;){const s=await C.api('/api/exports/'+job,{cache:'no-store'});progress.value=s.done;status.textContent=`${s.done} de ${s.total} · ${s.ok} exportadas · ${s.errors.length} incidencias`;if(s.state!=='running'){if(s.state==='ready'){download.href='/api/exports/'+job+'/download';download.hidden=false;}else status.textContent+=' · '+(s.state==='cancelled'?'Cancelada':'No completada');break;}await new Promise(r=>setTimeout(r,700));}
    }catch(e){status.textContent=e.message;}finally{busy=false;job=null;close.textContent='Cerrar';scope.disabled=format.disabled=false;refresh();}};
  dialog.showModal();
}
C.Exports={open};
})(globalThis.Ciclorutas ||= {});
