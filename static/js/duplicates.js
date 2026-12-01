(function(ns){
  'use strict';
  const {$,el,api,askConfirm,formatDistanceKm,formatDuration,formatSpeed}=ns;
  let context,busy=false;
  const post=body=>({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const button=(label,action,cls='')=>{const b=el('button',label,cls);b.type='button';b.onclick=action;return b;};
  const labels={alta:'Coincidencia elevada',parcial:'Registro parcial',posible:'Posible duplicado','sin fecha':'Sin fecha · revisar manualmente'};
  const channels={primary:'Trazado, distancia y tiempos',heart_rate:'Frecuencia cardíaca',cadence:'Cadencia',power:'Potencia',temperature:'Temperatura',altitude:'Altitud',speed:'Velocidad'};
  const value=(n,f)=>Number.isFinite(n)?f(n):'—';
  const localDate=x=>{if(!x)return 'Sin fecha';const d=new Date(x);return Number.isNaN(d.getTime())?'Sin fecha':d.toLocaleString('es-ES');};
  async function refreshCount(){try{const {count}=await api('/api/duplicates/count');const n=$('duplicateBadge');n.textContent=count?String(count):'';n.hidden=!count;}catch(_){}}
  function candidate(row){
    const card=el('section','','duplicate-card');
    card.append(el('h3',labels[row.level]||row.level));
    card.append(el('p',`${row.geographic} % de coincidencia GPS · ${row.samples} muestras`+(row.overlap_a===null?' · Sin comparación temporal':` · Solapamiento ${row.overlap_a} % / ${row.overlap_b} %`),'muted'));
    if(row.method==='spatial')card.append(el('p','Trazado coincidente en orden y sentido, pero con desfase horario compatible con pausas. Los sensores solo se incorporan si se pueden alinear con seguridad.','import-warning'));
    if(row.level==='sin fecha')card.append(el('p','Un recorrido idéntico sin fecha puede ser una salida diferente. Compruébalo antes de fusionar.','import-warning'));
    const table=el('table','','duplicate-table');const tr=el('tr');tr.append(el('th','Dato'),el('th',row.a_name),el('th',row.b_name));table.append(tr);
    function line(label,a,b){const r=el('tr');r.append(el('th',label),el('td',String(a??'—')),el('td',String(b??'—')));table.append(r);}
    line('Archivo',row.a_file,row.b_file);line('Inicio',localDate(row.a_start),localDate(row.b_start));
    for(const [key,label,fmt] of [
      ['total_distance','Distancia',n=>formatDistanceKm(n,2)],['total_elapsed_time','Tiempo transcurrido',n=>formatDuration(n,false)],['total_timer_time','Tiempo activo',n=>formatDuration(n,false)],['avg_speed','Velocidad media',n=>formatSpeed(n)],['avg_heart_rate','FC media',n=>Math.round(n)+' ppm'],['max_heart_rate','FC máxima',n=>Math.round(n)+' ppm'],['avg_cadence','Cadencia',n=>Math.round(n)+' rpm'],['total_ascent','Desnivel',n=>Math.round(n)+' m'],['total_calories','Calorías',n=>Math.round(n)+' kcal']]){
      line(label,value(row.a_summary[key],fmt),value(row.b_summary[key],fmt));
    }
    line('POI (incluye fotos)',row.a_poi,row.b_poi);line('Bicicleta',row.a_bike?.name||'Sin asignar',row.b_bike?.name||'Sin asignar');
    line('Fuentes adicionales',row.a_group,row.b_group);card.append(table);
    const select=el('select');select.append(new Option(row.a_name+' · '+row.a_file,row.a),new Option(row.b_name+' · '+row.b_file,row.b));
    // Existing groups stay intact and are extended, never silently flattened.
    if(row.a_group||row.b_group){select.value=row.b_group>row.a_group?row.b:row.a;}
    else if(Number.isFinite(row.b_added)&&(!Number.isFinite(row.a_added)||row.b_added<row.a_added))select.value=row.b;
    const keepLabel=el('label','Conservar la identidad y los datos personales de:');keepLabel.append(select);card.append(keepLabel);
    card.append(el('p','El trazado principal se seleccionará automáticamente según la cobertura y los datos originales. Se incorporarán sensores complementarios y todos los POI.','muted'));
    let bikeChoice=null;
    if(row.a_bike?.source==='manual'&&row.b_bike?.source==='manual'&&row.a_bike.bike_id!==row.b_bike.bike_id){
      bikeChoice=el('select');bikeChoice.append(new Option('Selecciona una bicicleta',''),new Option(row.a_bike.name||'Sin asignar (primera actividad)',row.a),new Option(row.b_bike.name||'Sin asignar (segunda actividad)',row.b));
      const l=el('label','Conflicto de bicicletas asignadas manualmente');l.append(bikeChoice);card.append(l);
    }
    const actions=el('div','','duplicate-actions');
    const merge=button('Fusionar',async()=>{
      if(busy)return;if(bikeChoice&&!bikeChoice.value){$('duplicatesStatus').textContent='Selecciona la bicicleta que quieres conservar.';return;}
      if(!await askConfirm('¿Fusionar estas actividades? Se conservarán los originales y podrás deshacer la fusión.',false,'Fusionar'))return;
      await perform(async()=>{await api('/api/duplicates/merge',post({a:row.a,b:row.b,keep:select.value,bike_choice:bikeChoice?.value}));await context.reload();});
    },'primary');
    actions.append(merge,button('Son actividades distintas',async()=>{if(busy)return;if(!await askConfirm('¿Registrar que son actividades distintas? No se volverá a proponer esta pareja.',false,'Mantener ambas'))return;await perform(()=>api('/api/duplicates/reject',post({a:row.a,b:row.b})));}));card.append(actions);return card;
  }
  function group(g){
    const card=el('section','','duplicate-card');card.append(el('h3',g.name),el('p',`${g.sources.length} archivos · 1 actividad`,'muted'));
    const list=el('ul');for(const s of g.sources)list.append(el('li',s.filename+(s.id===g.provenance.primary?' · principal':'')));card.append(list);
    for(const [key,ids] of Object.entries(g.provenance)){if(key==='primary')continue;card.append(el('p',`${channels[key]||key}: ${(Array.isArray(ids)?ids:[ids]).map(id=>g.sources.find(s=>s.id===id)?.filename||id).join(' + ')}`,'muted tiny'));}
    card.append(button('Deshacer última fusión',async()=>{if(busy)return;if(!await askConfirm('¿Deshacer la última unión? Si se añadió un grupo, recuperará su composición anterior. Los cambios posteriores se mantienen y los POI originales recuperan su actividad.',false,'Separar'))return;await perform(async()=>{await api('/api/duplicates/undo',post({id:g.id}));await context.reload();});}));return card;
  }
  function clusterCard(cluster,rows){
    const card=el('section','','duplicate-card');
    const entries=new Map();for(const r of rows)for(const k of ['a','b'])entries.set(r[k],{id:r[k],name:r[k+'_name'],file:r[k+'_file'],bike:r[k+'_bike'],group:r[k+'_group'],added:r[k+'_added']});
    card.append(el('h3',`${entries.size} actividades relacionadas`),el('p',`${rows.length} coincidencias · ${cluster.complete?'Todos los pares coinciden':'No todos los pares coinciden; revisar individualmente'}`,'muted'));
    const list=el('ul');for(const e of entries.values())list.append(el('li',`${e.name} · ${e.file}${e.group?' · '+(e.group+1)+' fuentes':''}`));card.append(list);
    if(cluster.complete&&entries.size<=20){
      const select=el('select');for(const e of entries.values())select.append(new Option(e.name+' · '+e.file,e.id));
      const sorted=[...entries.values()].sort((a,b)=>(b.group||0)-(a.group||0)||(a.added??Infinity)-(b.added??Infinity));select.value=sorted[0].id;
      const label=el('label','Conservar la identidad y los datos personales de:');label.append(select);card.append(label);
      const manual=[...entries.values()].filter(e=>e.bike?.source==='manual');let bike=null;
      if(new Set(manual.map(e=>e.bike.bike_id)).size>1){bike=el('select');bike.append(new Option('Selecciona una bicicleta',''));for(const e of manual)bike.append(new Option(e.bike.name||'Sin asignar',e.id));const l=el('label','Bicicleta manual que se conservará:');l.append(bike);card.append(l);}
      card.append(button(`Fusionar las ${entries.size} actividades`,async()=>{
        if(busy)return;if(bike&&!bike.value){$('duplicatesStatus').textContent='Selecciona la bicicleta que quieres conservar.';return;}
        if(!await askConfirm('¿Fusionar todas estas actividades? Los archivos originales se conservan. Podrás deshacer cada unión en orden inverso.',false,'Fusionar'))return;
        await perform(async()=>{await api('/api/duplicates/merge',post({ids:cluster.ids,keep:select.value,bike_choice:bike?.value}));await context.reload();});
      },'primary'));
    }
    const details=el('details');details.append(el('summary','Comparar o resolver parejas individualmente'));for(const r of rows)details.append(candidate(r));card.append(details);return card;
  }
  function render(data){const root=$('duplicatesBody');root.replaceChildren();const clusters=data.clusters||[];root.append(el('h3',`Pendientes (${clusters.length})`));if(!data.candidates.length)root.append(el('p','No hay coincidencias pendientes. Puedes analizar todo el histórico.','muted'));for(const c of clusters){const ids=new Set(c.ids);const rows=data.candidates.filter(r=>ids.has(r.a)&&ids.has(r.b));if(rows.length===1)root.append(candidate(rows[0]));else root.append(clusterCard(c,rows));}root.append(el('h3',`Actividades fusionadas (${data.groups.length})`));if(!data.groups.length)root.append(el('p','Todavía no hay actividades fusionadas.','muted'));for(const g of data.groups)root.append(group(g));if(data.errors)root.append(el('p',`${data.errors} archivos no pudieron analizarse.`,'import-warning'));refreshCount();}

  async function perform(action){if(busy)return;busy=true;$('duplicatesScan').disabled=true;$('duplicatesStatus').textContent='Procesando…';try{await action();render(await api('/api/duplicates'));$('duplicatesStatus').textContent='';}catch(e){$('duplicatesStatus').textContent=e.message;}finally{busy=false;$('duplicatesScan').disabled=false;}}
  async function open(){const dialog=$('duplicatesDialog');$('brandOptions').hidden=true;$('brandToggle').setAttribute('aria-expanded','false');if(!dialog.open)dialog.showModal();await perform(async()=>{});}
  function init(ctx){context=ctx;$('duplicatesToggle').onclick=open;$('duplicatesScan').onclick=async()=>{if(busy)return;busy=true;$('duplicatesScan').disabled=true;$('duplicatesStatus').textContent='Analizando histórico…';try{const data=await api('/api/duplicates',{method:'POST'});render(data);$('duplicatesStatus').textContent=data.errors?`${data.errors} archivos no analizados`:'Análisis terminado';}catch(e){$('duplicatesStatus').textContent=e.message;}finally{busy=false;$('duplicatesScan').disabled=false;}};refreshCount();setInterval(refreshCount,60000);}
  ns.Duplicates={init,open,refreshCount};
})(globalThis.Ciclorutas);
