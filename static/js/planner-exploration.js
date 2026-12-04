/* Exploration of the current planned route, independent of activity statistics. */
(function(C){'use strict';
const base='/api/planner-exploration/';
const colors={known:'#25865f',fresh:'#327cca',actual:'#b268c7'};
const km=m=>Number(m/1000).toLocaleString('es-ES',{minimumFractionDigits:1,maximumFractionDigits:1})+' km';
const pct=n=>Number(n).toLocaleString('es-ES',{maximumFractionDigits:1})+' %';
function summarize(pieces,known){
  let total=0,covered=0;const groups={known:[],fresh:[]};let prev=null,last=null;
  for(let i=0;i<pieces.length;i++){
    const [weight,points]=pieces[i];total+=weight;
    const key=known.has(i)?'known':'fresh';if(key==='known')covered+=weight;
    // Never bridge discontinuous GPX segments. Intervals share the exact same
    // interpolated endpoint when they belong to the same segment.
    const a=points[0],connected=prev&&Math.abs(prev[0]-a[0])<1e-10&&Math.abs(prev[1]-a[1])<1e-10;
    if(last===key&&connected)groups[key].at(-1).push(...points.slice(1));else groups[key].push([...points]);
    prev=points.at(-1);last=key;
  }
  return {total,covered,fresh:Math.max(0,total-covered),percentage:total?covered/total*100:0,groups};
}
function mount(r,root,host){
  const el=C.el,button=(t,fn)=>{const b=el('button',t);b.type='button';b.onclick=fn;return b;};
  const box=el('details','','plan-exploration');box.append(el('summary','Exploración y seguimiento'));root.append(box);
  const body=el('div','','plan-exploration-body');box.append(body);
  const note=el('p','Analiza el recorrido con tu historial de actividades.','muted');body.append(note);
  const controls=el('div','','plan-detail-actions');const run=button('Analizar recorrido',()=>analyse());const cancel=button('Cancelar',()=>{++sequence;run.disabled=false;cancel.hidden=true;note.textContent='Análisis cancelado.';});cancel.hidden=true;controls.append(run,cancel);body.append(controls);
  const results=el('div','','plan-exploration-results');body.append(results);
  const linksBox=el('details','','plan-linked-activities');linksBox.append(el('summary','Actividades vinculadas'));body.append(linksBox);
  const linksBody=el('div','','plan-exploration-body');linksBox.append(linksBody);
  let sequence=0,comparisonSequence=0,linkSequence=0,activities=null,links=[],loadedLinks=false,linkBusy=false,analysis=null,chosenMatch=null;
  const valid=()=>box.isConnected&&host.active()&&!host.editor.active();
  const request=(suffix='',params={})=>C.api(base+encodeURIComponent(r.id)+suffix+(Object.keys(params).length?'?'+new URLSearchParams(params):''));
  const json=(method,body)=>({method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  async function getActivities(){if(!activities)activities=(await C.api('/api/routes')).filter(x=>!x.error);return activities;}
  function name(id){const a=activities?.find(x=>x.id===id);return a?.name||a?.filename||'Actividad no disponible';}
  function label(a){const d=a.start_time?C.fmtDate(a):'';return [a.name||a.filename,d,Number.isFinite(a.total_distance)?km(a.total_distance):''].filter(Boolean).join(' · ');}
  function stat(t,v,kind){const n=el('div','','plan-metric');n.append(el('small',t),el('strong',v,kind?'plan-exploration-'+kind:''));return n;}
  function paintMap(){if(!analysis||!valid())return;host.explore(analysis.summary.groups);host.showMap();}
  function showResult(){
    results.replaceChildren();if(!analysis)return;const {summary,usable,skipped,processed,matches}=analysis;
    const metrics=el('div','','plan-detail-metrics');metrics.append(stat('Conocido',km(summary.covered),'known'),stat(skipped?'No identificado':'Aparentemente nuevo',km(summary.fresh),'fresh'));results.append(metrics);
    const bar=el('div','','plan-exploration-bar');bar.setAttribute('role','img');bar.setAttribute('aria-label',pct(summary.percentage)+' conocido');const fill=el('i');fill.style.width=summary.percentage+'%';bar.append(fill);results.append(bar);
    results.append(el('small',pct(summary.percentage)+' conocido · '+usable+' actividades analizadas'+(skipped?' · '+skipped+' sin analizar':''),'muted'));
    if(!usable)results.append(el('small','No hay historial GPS suficiente para confirmar coincidencias.','muted'));
    results.append(el('small','Estimación por proximidad GPS (40 m), no identificación exacta de caminos.','muted'));
    const actions=el('div','','plan-detail-actions');const show=button('Ver en mapa',paintMap);const reset=button('Ocultar',()=>{host.clearExplore();heat.checked=false;});actions.append(show,reset);results.append(actions);
    const row=el('label','','plan-explore-heat');const heat=document.createElement('input');heat.type='checkbox';heat.onchange=async()=>{if(!valid())return;try{if(heat.checked){paintMap();note.textContent='Cargando mapa de calor…';const data=await host.exploreHeat(true,()=>valid()&&heat.checked);if(data&&valid()&&heat.checked)note.textContent=data.errors?'Mapa de calor · '+data.errors+' actividades no disponibles.':'Mapa de calor visible.';}else{await host.exploreHeat(false);note.textContent='Análisis finalizado.';}}catch(e){if(valid()){heat.checked=false;note.textContent=e.message;}}};row.append(heat,document.createTextNode('Superponer mapa de calor'));results.append(row);
    if(matches.length){const suggestions=el('div','','plan-exploration-suggestions');suggestions.append(el('strong','Posibles coincidencias'));for(const m of matches.sort((a,b)=>Math.min(b.planned_pct,b.activity_pct)-Math.min(a.planned_pct,a.activity_pct)).slice(0,5)){const line=el('div','','plan-linked-row');line.append(el('span',name(m.id)+' · '+pct(m.planned_pct)),button('Vincular',()=>saveLink(m.id)));suggestions.append(line);}results.append(suggestions);}
  }
  async function analyse(){
    if(!valid()||run.disabled)return;const token=++sequence;++comparisonSequence;run.disabled=true;cancel.hidden=false;results.replaceChildren();analysis=null;host.clearExplore();let after='',pieces=[],known=new Set(),processed=0,skipped=0,usable=0,matches=[];
    try{do{note.textContent='Analizando '+processed+' actividades…';const data=await request('',{revision:r.revision,after});if(token!==sequence||!valid())return;if(!after)pieces=data.pieces;for(const i of data.known)known.add(i);processed+=data.processed;skipped+=data.skipped;usable+=data.usable;matches.push(...data.matches);after=data.next_after||'';}while(after);
      if(matches.length){try{await getActivities();}catch(_){/* results remain usable without names */}}
      if(token!==sequence||!valid())return;analysis={summary:summarize(pieces,known),processed,skipped,usable,matches};note.textContent='Análisis finalizado.';showResult();host.explore(analysis.summary.groups);
    }catch(e){if(token===sequence&&valid())note.textContent=e.message;}finally{if(token===sequence){run.disabled=false;cancel.hidden=true;}}
  }
  async function loadLinks(){const t=++linkSequence;linksBody.replaceChildren(el('small','Cargando actividades…','muted'));try{const [items,linked]=await Promise.all([getActivities(),request('/links')]);if(t!==linkSequence||!valid())return;activities=items;links=linked;loadedLinks=true;renderLinks();}catch(e){if(t===linkSequence&&valid())linksBody.replaceChildren(el('small',e.message,'muted'),button('Reintentar',loadLinks));}}
  linksBox.ontoggle=()=>{if(linksBox.open&&!loadedLinks)loadLinks();};
  async function saveLink(id){if(!valid()||linkBusy||!id)return;linkBusy=true;try{await C.api(base+encodeURIComponent(r.id)+'/links',json('POST',{activity_id:id}));if(valid()){linksBox.open=true;await loadLinks();}}catch(e){if(valid())note.textContent=e.message;}finally{linkBusy=false;}}
  function renderLinks(){
    linksBody.replaceChildren();if(!links.length)linksBody.append(el('small','Sin actividades vinculadas.','muted'));
    for(const entry of links){const line=el('div','','plan-linked-row');line.append(el('span',name(entry.id)));const actions=el('div','','plan-detail-actions');const b=button('Comparar',()=>compare(entry.id));b.disabled=!entry.available;const del=button('Desvincular',async()=>{if(linkBusy||!valid())return;linkBusy=true;try{await C.api(base+encodeURIComponent(r.id)+'/links/'+encodeURIComponent(entry.id),{method:'DELETE'});if(valid()){++comparisonSequence;chosenMatch=null;host.clearExplore();await loadLinks();}}catch(e){if(valid())note.textContent=e.message;}finally{linkBusy=false;}});actions.append(b,del);line.append(actions);linksBody.append(line);}
    const select=document.createElement('select');select.setAttribute('aria-label','Actividad para vincular');select.append(new Option('Selecciona una actividad…',''));for(const a of activities||[])if(!links.some(x=>x.id===a.id))select.append(new Option(label(a),a.id));const add=button('Vincular actividad',()=>saveLink(select.value));add.disabled=true;select.onchange=()=>{add.disabled=!select.value;};linksBody.append(select,add);
    const comparison=el('div','','plan-comparison-result');linksBody.append(comparison);if(chosenMatch)renderComparison(comparison,chosenMatch);
  }
  function renderComparison(node,data){const {match,paths,summary,id}=data;node.replaceChildren(el('strong','Comparación · '+name(id)));const grid=el('div','','plan-detail-metrics');grid.append(stat('Previsto',km(match.planned_m)),stat('Realizado (GPS)',km(match.activity_m)),stat('Previsto cubierto',pct(match.planned_pct)),stat('Realizado coincidente',pct(match.activity_pct)));node.append(grid,el('small','Coincidencia aproximada, respecto al recorrido planificado vigente.','muted'));node.append(button('Ver comparación en mapa',()=>{if(valid()){host.explore(summary.groups,paths);host.showMap();}}));}
  async function compare(id){
    if(!valid())return;++sequence;run.disabled=false;cancel.hidden=true;const heat=results.querySelector('input[type=checkbox]');if(heat)heat.checked=false;host.clearExplore();const token=++comparisonSequence;const node=linksBody.querySelector('.plan-comparison-result');if(!node)return;node.replaceChildren(el('small','Comparando…','muted'));
    try{const data=await request('',{revision:r.revision,activity:id});if(token!==comparisonSequence||!valid()||!node.isConnected)return;const match=data.matches[0];if(!match)throw Error('Sin geometría suficiente.');chosenMatch={id,match,paths:data.activity_paths,summary:summarize(data.pieces,new Set(data.known))};renderComparison(node,chosenMatch);host.explore(chosenMatch.summary.groups,chosenMatch.paths);}catch(e){if(token===comparisonSequence&&valid()&&node.isConnected)node.textContent=e.message;}
  }
  box.ontoggle=()=>{if(!box.open){++sequence;++comparisonSequence;run.disabled=false;cancel.hidden=true;const heat=results.querySelector('input[type=checkbox]');if(heat)heat.checked=false;if(valid())host.clearExplore();}};
}
C.PlannerExploration={summarize,mount,colors};
})(globalThis.Ciclorutas ||= {});
