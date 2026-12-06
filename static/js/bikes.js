(function(ns){
  const {api,el,$,askConfirm,uiIcon,formatDistanceKm,formatDuration,ridingTime,formatDateES,parseDateES}=ns;
  // The frame has a contrasting outline, even when its chosen color is white.
  const frame='M5 16 L9 6 L13 16 H5 M9 6 L17 7 L13 16 M17 7 L20 16';
  ns.uiPaths.bike='<g class="bike-wheels"><circle cx="5" cy="16" r="4"/><circle cx="20" cy="16" r="4"/><path d="M9 6 L8 3 M6 3 H11 M17 7 L16 3 H19 Q22 3 21 6"/></g><path class="bike-frame-outline" d="'+frame+'"/><path class="bike-frame-color" d="'+frame+'"/>';
  ns.uiPaths.bikeUnassigned='<circle cx="12" cy="12" r="9"/><path d="M9.3 8.5a2.8 2.8 0 1 1 4.1 2.5c-1.1.6-1.4 1.2-1.4 2.5"/><circle cx="12" cy="16.9" r=".65" fill="currentColor" stroke="none"/>';
  const icon=assigned=>{const svg=uiIcon(assigned?'bike':'bikeUnassigned');svg.classList.add(assigned?'bike-symbol':'bike-unassigned');return svg;};
  const swatches=['#32846b','#3985ce','#d34c40','#e49b32','#9162bd','#d469a1','#28a5ad','#806044','#ffffff','#c4c9cc','#70777b','#171b1d'];
  // White or light paint needs dark text in calendar cells.
  function calendarInk(colors){const luminance=c=>{const m=/^#([0-9a-f]{6})$/i.exec(c);if(!m)return .6;const rgb=m[1].match(/../g).map(v=>{const x=parseInt(v,16)/255;return x<=.04045?x/12.92:((x+.055)/1.055)**2.4;});return .2126*rgb[0]+.7152*rgb[1]+.0722*rgb[2];};return colors.every(c=>luminance(c)>.179)?'dark':'light';}

  const json=(method,body)=>({method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  let items=[], current='', tab='summary', context;
  const get=id=>items.find(b=>b.id===id);
  function options(node,mode,value){
    const first=mode==='filter'?[['','Todas las bicicletas'],['none','Sin asignar']]:mode==='import'?[['auto','Detección automática'],['none','Sin asignar']]:[['none','Sin asignar']];
    node.replaceChildren(...first.map(([v,t])=>new Option(t,v)),...items.filter(b=>mode==='filter'||!b.archived||b.id===value).map(b=>new Option(b.name+(b.archived?' (archivada)':''),b.id)));
    if([...node.options].some(o=>o.value===value))node.value=value;
  }
  async function refresh(){items=await api('/api/bikes');for(const [id,mode] of [['bikeFilter','filter'],['statsBike','filter'],['importBike','import']]){const n=$(id);options(n,mode,n.value);n.parentElement.hidden=!items.length;}}
  function match(route,value){return !value||(value==='none'?!route.bike_id:route.bike_id===value);}
  function select(value){const n=el('select');options(n,'assign',value||'none');n.setAttribute('aria-label','Bicicleta de la ruta');return n;}
  let activeRoutePicker=null;
  if(typeof document!=='undefined')document.addEventListener('pointerdown',e=>{if(activeRoutePicker&&!activeRoutePicker.wrap.contains(e.target))activeRoutePicker.close();});
  function compactSelect(value){
    const selectNode=select(value), wrap=el('div','','route-bike-picker');
    selectNode.hidden=true;
    const trigger=el('button','','route-bike-trigger');trigger.type='button';trigger.setAttribute('aria-expanded','false');
    const menu=el('div','','route-bike-menu');menu.hidden=true;
    const paint=()=>{const b=get(selectNode.value);trigger.replaceChildren(icon(!!b),el('span','▾','route-bike-chevron'));trigger.style.color=b?.color||'var(--bike-unknown)';trigger.title=b?'Bicicleta: '+b.name:'Sin bicicleta asignada';trigger.setAttribute('aria-label',trigger.title+'; cambiar bicicleta');};
    const close=()=>{menu.hidden=true;trigger.setAttribute('aria-expanded','false');if(activeRoutePicker?.wrap===wrap)activeRoutePicker=null;};
    const open=()=>{activeRoutePicker?.close();activeRoutePicker={wrap,close};menu.replaceChildren();for(const option of selectNode.options){const b=get(option.value),item=el('button');item.type='button';const symbol=icon(!!b);symbol.style.color=b?.color||'var(--bike-unknown)';item.append(symbol,el('span',option.text),el('span',option.value===selectNode.value?'✓':''));item.setAttribute('aria-pressed',String(option.value===selectNode.value));item.onclick=()=>{const changed=selectNode.value!==option.value;selectNode.value=option.value;paint();close();trigger.focus();if(changed)selectNode.dispatchEvent(new Event('change',{bubbles:true}));};menu.append(item);}menu.hidden=false;trigger.setAttribute('aria-expanded','true');};
    trigger.onclick=()=>menu.hidden?open():close();
    wrap.addEventListener('focusout',e=>{if(!wrap.contains(e.relatedTarget))close();});
    wrap.addEventListener('keydown',e=>{if(e.key==='Escape'&&!menu.hidden){e.stopPropagation();close();trigger.focus();}});
    wrap.append(selectNode,trigger,menu);paint();return {wrap,selectNode,setValue:v=>{selectNode.value=v;paint();},setDisabled:v=>{trigger.disabled=v;if(v)close();}};
  }
  async function assign(ids,value){await api('/api/route-bikes',json('PUT',{ids,bike_id:value==='none'||value==='auto'?null:value,auto:value==='auto'}));}
  function button(text,fn){const b=el('button',text);b.type='button';b.onclick=async()=>{try{await fn();}catch(e){$('bikeError').textContent=e.message;}};return b;}
  const fields=[['name','Nombre','text'],['kind','Tipo','text'],['acquired','Fecha de adquisición','date'],['price','Precio de compra (€)','number'],['seller','Vendedor','text'],['serial','Número de serie','text']];
  function dateInput(n,value){n.type='text';n.placeholder='dd-mm-aaaa';n.inputMode='numeric';n.maxLength=10;n.value=formatDateES(value);const validate=()=>n.setCustomValidity(parseDateES(n.value)===null?'Introduce una fecha válida en formato dd-mm-aaaa.':'');n.addEventListener('input',validate);validate();}
  function field(form,key,label,type,value){const l=el('label',label),n=el('input');n.name=key;n.type=type;n.value=value??'';if(type==='date')dateInput(n,value);if(type==='number'){n.min='0';n.step='any';}l.append(n);form.append(l);return n;}
  function palette(n){
    const l=n.parentElement;l.classList.add('bike-palette-field');
    const wrap=el('div','','bike-color-control'),trigger=el('button','','bike-color-trigger'),row=el('div','','bike-palette');
    trigger.type='button';trigger.title='Elegir color';trigger.setAttribute('aria-expanded','false');row.hidden=true;
    const preview=icon(true);trigger.append(preview,el('span','▾'));wrap.append(trigger,row);l.append(wrap);
    const close=()=>{row.hidden=true;trigger.setAttribute('aria-expanded','false');};
    const sync=()=>{preview.style.color=n.value;for(const x of row.querySelectorAll('button'))x.setAttribute('aria-pressed',String(x.dataset.color===n.value));};
    trigger.onclick=()=>{row.hidden=!row.hidden;trigger.setAttribute('aria-expanded',String(!row.hidden));};
    l.closest('form').addEventListener('pointerdown',e=>{if(!wrap.contains(e.target))close();});
    wrap.addEventListener('focusout',e=>{if(e.relatedTarget&&!wrap.contains(e.relatedTarget))close();});
    wrap.addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();e.stopPropagation();close();trigger.focus();}});
    for(const c of swatches){const x=el('button','','bike-swatch');x.type='button';x.dataset.color=c;x.style.background=c;x.title=c;x.setAttribute('aria-label','Color '+c);x.onclick=()=>{n.value=c;sync();close();trigger.focus();};row.append(x);}
    n.title='Color personalizado';n.setAttribute('aria-label','Color personalizado');n.oninput=sync;row.append(n);sync();
  }
  const euros=v=>v==null?'—':Number(v).toLocaleString('es-ES',{style:'currency',currency:'EUR'});
  async function render(){
    const root=$('bikeBody');root.replaceChildren();root.scrollTop=0;$('bikeError').textContent='';
    const picker=$('bikePicker');picker.replaceChildren(new Option('Nueva bicicleta',''),...items.map(b=>new Option(b.name+(b.archived?' (archivada)':''),b.id)));picker.value=current;if(picker.selectedIndex<0){current='';picker.value='';}
    const b=get(current);$('bikeTabs').hidden=!b;for(const x of $('bikeTabs').querySelectorAll('button'))x.setAttribute('aria-pressed',String(x.dataset.tab===tab));
    if(!b||tab==='info'){
      const form=el('form','','bike-fields');for(const [key,label,type] of fields)field(form,key,label,type,b?.[key]??'');
      const heading=t=>{const h=el('h3',t,'bike-section');form.append(h);};
      heading('Transmisión y peso');
      for(const [k,l,t] of [['weight','Peso (kg)','number'],['chainrings','Platos (ej. 46/30)','text'],['cassette','Cassette (ej. 11-13-15-...)','text']])field(form,k,l,t,b?.[k]);
      for(const [side,label] of [['front','delantera'],['rear','trasera']]){
        heading('Rueda '+label);
        field(form,side+'_cover','Cubierta','text',[b?.[side+'_brand'],b?.[side+'_model']].filter(Boolean).join(' '));
        const l=el('label','Montaje'),n=el('select');n.name=side+'_mount';for(const v of ['','Cámara','Tubeless','Cámara con autosellante'])n.append(new Option(v||'Sin especificar',v));n.value=b?.[n.name]||'';l.append(n);form.append(l);
        field(form,side+'_etrto','ETRTO','text',b?.[side+'_etrto']);
        field(form,'pressure_'+side,'Presión recomendada (bar)','number',b?.['pressure_'+side]);
      }
      const calc=el('div','','bike-section');form.append(calc);const calculate=()=>{const f=form.elements;const teeth=v=>/^\d+(?:[-/]\d+)*$/.test(v)?v.split(/[-/]/).map(Number).filter(x=>x>0):[];const a=teeth(f.chainrings.value),c=teeth(f.cassette.value);const m=f.rear_etrto.value.trim().replace(/^700\s*c?\s*[x×]\s*(\d+)\s*c?$/i,'$1-622').match(/^(\d+)-(\d+)$/);const circ=(m?Math.PI*(Number(m[2])+2*Number(m[1])):0);calc.replaceChildren();if(a.length&&c.length){const lo=Math.min(...a)/Math.max(...c),hi=Math.max(...a)/Math.min(...c);calc.append(el('p',`${a.length} × ${c.length} velocidades · Rango ${Math.round(hi/lo*100)} % · Relaciones ${lo.toFixed(2)}–${hi.toFixed(2)}`));if(circ){const table=el('table');const tr=el('tr');for(const v of ['Plato/piñón','m/pedalada','60 rpm','80 rpm','100 rpm'])tr.append(el('th',v));table.append(tr);for(const x of a)for(const y of c){const d=circ/1000*x/y,r=el('tr');for(const v of [x+'/'+y,d.toFixed(2),...( [60,80,100].map(n=>(d*n*.06).toFixed(1)))])r.append(el('td',v));table.append(r);}const details=el('details');details.append(el('summary','Desarrollos y velocidades (km/h)'),table);calc.append(details);}}};form.addEventListener('input',calculate);calculate();
      const flags=el('div' ,'','bike-form-options');form.append(flags);palette(field(flags,'color','Color','color',b?.color||'#32846b'));
      form.elements.name.required=true;
      for(const [key,label] of [['is_default','Predeterminada'],['archived','Archivada']]){const l=el('label',label),n=el('input');n.type='checkbox';n.name=key;n.checked=!!b?.[key];l.prepend(n);l.classList.add('bike-check');flags.append(l);}
      const actions=el('div','','bike-form-actions'),photo=el('input'),photoLabel=el('span','','bike-photo-filename');photo.type='file';photo.accept='image/*';photo.hidden=true;let removePhoto=false;
      const choose=button(b?.has_photo?'Cambiar fotografía':'Fotografía',()=>photo.click());choose.classList.add('bike-choose-photo');
      const remove=button('',async()=>{if(!await askConfirm('¿Quitar la fotografía?',true))return;removePhoto=true;photo.value='';photoLabel.textContent='Se quitará al guardar';choose.textContent='Fotografía';remove.hidden=true;});remove.append(uiIcon('trash'));remove.classList.add('bike-remove-photo');remove.title='Quitar fotografía';remove.setAttribute('aria-label','Quitar fotografía');remove.hidden=!b?.has_photo;
      photo.onchange=()=>{if(photo.files[0]){removePhoto=false;photoLabel.textContent=photo.files[0].name;remove.hidden=false;}};
      const save=el('button','Guardar datos','primary bike-save');save.type='submit';actions.append(photo,...(b?[]:[choose]),remove,photoLabel,save);form.append(actions);
      form.onsubmit=async e=>{e.preventDefault();if(save.disabled)return;save.disabled=true;try{const data=Object.fromEntries(new FormData(form));data.acquired=parseDateES(data.acquired||'');for(const side of ['front','rear']){const cover=data[side+'_cover'].trim();const old=[b?.[side+'_brand'],b?.[side+'_model']].filter(Boolean).join(' ');if(cover!==old){data[side+'_brand']=cover;data[side+'_model']='';}delete data[side+'_cover'];}if(b)data.expected_bike=b;data.is_default=form.elements.is_default.checked;data.archived=form.elements.archived.checked;const existing=get(current);const result=await api('/api/bikes'+(existing?'/'+existing.id:''),json(existing?'PUT':'POST',data));current=result.id; if(photo.files[0]){const upload=new FormData();upload.append('photo',photo.files[0]);await api('/api/bikes/'+current+'/photo',{method:'POST',body:upload});}else if(removePhoto&&b?.has_photo){await api('/api/bikes/'+current+'/photo',{method:'DELETE'});}await refresh();await context.reload();tab='summary';await render();}catch(e){$('bikeError').textContent=e.message;await refresh();}finally{save.disabled=false;}};root.append(form);
      return;
    }
    if(tab==='summary'){
      const hero=el('div','','bike-summary-hero');const photo=el('div','','bike-summary-photo');if(b.has_photo){photo.classList.add('has-photo');const img=el('img');img.className='bike-photo';img.src='/api/bikes/'+b.id+'/photo';img.alt=b.name;photo.append(img);}else{photo.append(icon(true),el('small','Pulsa para añadir fotografía'));photo.style.color='#888';}photo.classList.add('bike-photo-edit');photo.tabIndex=0;photo.setAttribute('role','button');photo.title='Cambiar fotografía';photo.setAttribute('aria-label',photo.title);const pick=el('input');pick.type='file';pick.accept='image/*';pick.hidden=true;photo.onclick=()=>pick.click();photo.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();pick.click();}};pick.onchange=async()=>{if(!pick.files[0])return;try{const data=new FormData();data.append('photo',pick.files[0]);await api('/api/bikes/'+b.id+'/photo',{method:'POST',body:data});await refresh();await render();const img=root.querySelector('.bike-photo');if(img)img.src+='?v='+Date.now();}catch(e){$('bikeError').textContent=e.message;}};hero.append(photo,pick);root.append(hero);
      const rows=context.routes().filter(r=>r.bike_id===b.id&&!r.error);const sum=fn=>{const values=rows.map(fn).filter(Number.isFinite);return values.length?values.reduce((a,v)=>a+v,0):null;};const km=sum(r=>r.total_distance),secs=sum(ridingTime),both=rows.filter(r=>Number.isFinite(r.total_distance)&&ridingTime(r)>0),d=both.reduce((a,r)=>a+r.total_distance,0),t=both.reduce((a,r)=>a+ridingTime(r),0);
      const entries=await api('/api/bikes/'+b.id+'/history');if(tab!=='summary'||current!==b.id)return;const expenses=entries.reduce((a,r)=>a+Number(r.price||0),0);const tco=km>0&&(b.price!=null||entries.some(r=>r.price!=null))?((Number(b.price||0)+expenses)/(km/1000)).toLocaleString('es-ES',{minimumFractionDigits:2,maximumFractionDigits:2})+' €/km':'—';
      const fmt=(v,unit)=>v==null?'—':v.toLocaleString('es-ES',{maximumFractionDigits:1})+' '+unit;
      const stats=[['Salidas',rows.length],['Distancia registrada',km==null?'—':formatDistanceKm(km)],['Tiempo activo',secs==null?'—':formatDuration(secs,false)],['Kilometraje total',formatDistanceKm(km||0)],['Tiempo total',sum(r=>r.total_elapsed_time)==null?'—':formatDuration(sum(r=>r.total_elapsed_time),false)],['Desnivel +',fmt(sum(r=>r.total_ascent),'m')],['Desnivel −',fmt(sum(r=>r.total_descent),'m')],['Velocidad media',t?fmt(d/t*3.6,'km/h'):'—'],['Dist. media por salida',km!=null?formatDistanceKm(km/rows.filter(r=>Number.isFinite(r.total_distance)).length):'—'],['Calorías',fmt(sum(r=>r.total_calories),'kcal')],['TCO',tco]];
      const card=([label,value])=>{const x=el('div');x.append(el('small',label),el('strong',String(value)));return x;};const main=el('div','','bike-main-stats');main.append(card(stats[3]));const pair=el('div','','bike-main-pair');pair.append(card(stats[0]),card(stats[2]));main.append(pair);hero.append(main);const grid=el('div','','bike-stat-grid');for(const i of [1,4,5,6,7,8,9,10])grid.append(card(stats[i]));root.append(grid);const dates=rows.map(r=>r.start_time).filter(Boolean).sort();if(dates.length){const datesBox=el('div','','bike-summary-dates');datesBox.append(el('div','Primera: '+formatDateES(dates[0])),el('div','Última: '+formatDateES(dates.at(-1))));main.append(datesBox);}
      root.append(button('Asignar rutas sin bicicleta',async()=>{const ids=context.routes().filter(r=>!r.bike_id&&!r.error).map(r=>r.id);if(ids.length&&await askConfirm('¿Asignar '+ids.length+' rutas sin bicicleta a '+b.name+'?')){await assign(ids,b.id);await context.reload();await render();}}),button('Asignar rutas del listado filtrado',async()=>{const ids=context.filtered().filter(r=>!r.error).map(r=>r.id);if(ids.length&&await askConfirm('¿Asignar '+ids.length+' rutas visibles a '+b.name+'?')){await assign(ids,b.id);await context.reload();await render();}}));return;
    }
    if(tab==='history'){
      const url='/api/bikes/'+b.id+'/history', entries=await api(url);if(tab!=='history'||current!==b.id)return;
      const head=el('div','','bike-history-head'),total=el('strong'),search=el('input');search.placeholder='Buscar concepto';search.setAttribute('aria-label','Buscar concepto');head.append(total,button('+ Nueva fila',()=>{search.value='';const row={id:null,date:new Date().toLocaleDateString('sv-SE'),item:'',price:null,type:'Otros'};entries.unshift(row);draw();table.querySelector('input[data-field=item]')?.focus();}));root.append(head,search);const table=el('div','','bike-history-table');root.append(table);let sort='date',dir=-1;
      function draw(){table.replaceChildren();total.textContent='Gastos registrados: '+euros(entries.filter(r=>r.id).reduce((sum,r)=>sum+Number(r.price||0),0));const heading=el('div','','bike-history-row bike-history-heading');for(const [k,label] of [['date','Fecha'],['item','Concepto'],['type','Tipo'],['price','Precio (€)']])heading.append(button(label+(sort===k?(dir===1?' ↑':' ↓'):''),()=>{if(sort===k)dir=-dir;else{sort=k;dir=1;}draw();}));heading.append(el('span'));table.append(heading);const visible=entries.filter(r=>!r.id||r.item.toLowerCase().includes(search.value.toLowerCase())).sort((a,b)=>!a.id?-1:!b.id?1:dir*(sort==='price'?Number(a.price||0)-Number(b.price||0):String(a[sort]).localeCompare(String(b[sort]),'es')));for(const r of visible){const line=el('div','','bike-history-row');const inputs={};let busy=false,queued=false;const save=async()=>{if(busy){queued=true;return;}if(!parseDateES(inputs.date.value)||!inputs.item.value.trim()||!inputs.price.validity.valid){if(inputs.date.value&&!inputs.date.validity.valid)inputs.date.reportValidity();return;}const data={date:parseDateES(inputs.date.value),item:inputs.item.value.trim(),price:inputs.price.value,type:inputs.type.value};if(r.id&&data.date===r.date&&data.item===r.item&&data.type===r.type&&String(r.price??'')===data.price)return;busy=true;try{const result=await api(url+(r.id?'/'+r.id:''),json(r.id?'PUT':'POST',data));r.id=r.id||result.id;Object.assign(r,data,{price:data.price===''?null:Number(data.price)});total.textContent='Gastos registrados: '+euros(entries.filter(x=>x.id).reduce((sum,x)=>sum+Number(x.price||0),0));$('bikeError').textContent='';}catch(e){$('bikeError').textContent=e.message;}finally{busy=false;if(queued){queued=false;save();}}};for(const [k,type] of [['date','date'],['item','text'],['type','select'],['price','number']]){const n=el(type==='select'?'select':'input');if(type==='select'){for(const v of ['Reparación','Accesorios','Consumibles','Otros'])n.append(new Option(v,v));}else n.type=type;n.dataset.field=k;n.setAttribute('aria-label',k==='item'?'Concepto':k==='date'?'Fecha':k==='type'?'Tipo':'Precio');n.value=r[k]??'';if(k==='date')dateInput(n,r[k]);if(k==='price'){n.min='0';n.step='0.01';}n.onchange=save;n.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();n.blur();}};inputs[k]=n;line.append(n);}line.append(button('×',async()=>{if(busy)return;if(r.id&&!await askConfirm('¿Eliminar esta entrada?',true))return;if(r.id)await api(url+'/'+r.id,{method:'DELETE'});entries.splice(entries.indexOf(r),1);draw();}));table.append(line);}}search.oninput=draw;draw();return;
    }
    if(tab==='sensors'){
      const rows=await api('/api/bike-sensors');if(tab!=='sensors'||current!==b.id)return;
      root.append(el('p','Sensores ANT+ de velocidad, cadencia y potencia detectados en los FIT. No se utilizan pulsómetros ni ciclocomputadores.'));
      if(!rows.length)root.append(el('p','No se han detectado identificadores compatibles. Puedes asignar las rutas manualmente.'));
      for(const s of rows){const line=el('div','','bike-sensor-row'),text=el('div');text.append(el('strong',s.label),el('small',s.key+' · '+s.count+' rutas'));line.append(text,button(s.bike_id===b.id?'Desasociar':'Asociar',async()=>{if(s.bike_id&&s.bike_id!==b.id&&!await askConfirm('¿Cambiar la asociación de este sensor?'))return;await api('/api/bike-sensors',json('PUT',{key:s.key,bike_id:s.bike_id===b.id?null:b.id}));await context.reload();await render();}));if(s.bike_id&&s.bike_id!==b.id)text.append(el('small','Asociado a '+(get(s.bike_id)?.name||'otra bicicleta')));root.append(line);}
    }
  }
  function init(ctx){context=ctx;
    const brand=$('brandToggle'),menu=$('brandOptions');
    const setMenu=open=>{menu.hidden=!open;brand.setAttribute('aria-expanded',String(open));};
    brand.onclick=()=>setMenu(menu.hidden);
    document.addEventListener('pointerdown',e=>{if(!brand.parentElement.contains(e.target))setMenu(false);});
    brand.parentElement.addEventListener('keydown',e=>{if(e.key==='Escape'){setMenu(false);brand.focus();}});
    $('bikePicker').onchange=()=>{current=$('bikePicker').value;tab=current?'summary':'info';render().catch(e=>$('bikeError').textContent=e.message);};for(const n of $('bikeTabs').querySelectorAll('button'))n.onclick=()=>{tab=n.dataset.tab;for(const x of $('bikeTabs').querySelectorAll('button'))x.setAttribute('aria-pressed',String(x===n));render().catch(e=>$('bikeError').textContent=e.message);};$('bikesToggle').onclick=async()=>{setMenu(false);try{await refresh();current=items[0]?.id||'';tab=current?'summary':'info';$('bikeDialog').showModal();await render();}catch(e){ctx.error(e.message);}};}
  ns.Bikes={refresh,get,match,select,compactSelect,assign,init,icon,calendarInk,swatches,all:()=>items.slice(),has:()=>items.length};
})(globalThis.Ciclorutas);
