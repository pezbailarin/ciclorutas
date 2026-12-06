/* Optional Onelap configuration; no credential storage in the browser. */
(function(C){
  'use strict';
  const {api,$}=C,dialog=$('settingsDialog');if(!dialog)return;
  const demo=dialog.querySelector('.settings-scroll').dataset.demo==='1';
  const message=(id,text,state='ok')=>{const el=$(id);if(!el)return;el.textContent=text;el.hidden=!text;el.dataset.state=state;};
  const friendly=e=>e instanceof TypeError?'No se pudo comunicar con Ciclorutas. Comprueba la conexión e inténtalo de nuevo.':e.message;
  const send=(path,body,method='PUT')=>api('/api/settings'+path,{method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  let profileLoaded=false,profileTicket=0,systemTimer=null,systemBusy=false,systemJob=null;
  function age(){const raw=$('personalForm').elements.birth.value;let value='';if(raw){const today=new Date(),parts=raw.split('-').map(Number);let n=today.getFullYear()-parts[0];if(today.getMonth()+1<parts[1]||(today.getMonth()+1===parts[1]&&today.getDate()<parts[2]))n--;if(n>=0)value=n+' años';}$('profileAge').textContent=value;}
  function avatar(active){$('avatarImage').hidden=!active;$('avatarPlaceholder').hidden=active;$('avatarRemove').hidden=!active||demo;if(active)$('avatarImage').src='/api/settings/avatar?v='+Date.now();else $('avatarImage').removeAttribute('src');}
  function fillAppearance(){const p=C.getAppearance();const f=$('appearanceForm');for(const key of ['map_light','map_dark']){f.elements[key].replaceChildren(...C.availableMaps().map(n=>new Option(n,n)));}for(const [k,v] of Object.entries(p)){const el=f.elements[k];if(el.type==='checkbox')el.checked=v;else {el.value=v;if(el.tagName==='SELECT'&&el.selectedIndex<0)el.selectedIndex=0;}}}
  function showTab(tab){for(const b of dialog.querySelectorAll('[data-settings]'))b.setAttribute('aria-pressed',String(b.dataset.settings===tab));for(const [name,id] of [['personal','settingsPersonal'],['appearance','settingsAppearance'],['links','settingsLinks'],['system','settingsSystem']])$(id).hidden=name!==tab;if(tab!=='system'&&typeof systemTimer!=='undefined')clearTimeout(systemTimer);if(tab==='appearance')fillAppearance();if(tab==='links'&&!demo){check(true);checkIntegrationImmich();loadImmichConfig();loadMobvoi();}if(tab==='system'&&!demo)refreshSystem();}
  for(const b of dialog.querySelectorAll('[data-settings]'))b.onclick=()=>showTab(b.dataset.settings);
  async function fetchProfile(apply=false){const ticket=++profileTicket;try{const p=await api('/api/settings');if(ticket!==profileTicket)return;if(apply&&!demo)C.applyAppearance(p.appearance||{});if(dialog.open||!profileLoaded){for(const k of ['name','birth','height','weight','rest_hr','max_hr','ftp','hr_method'])$('personalForm').elements[k].value=p.profile?.[k]??(k==='hr_method'?'auto':'');if($('personalForm').elements.hr_method.selectedIndex<0)$('personalForm').elements.hr_method.value='auto';age();hrHint();avatar(p.avatar);profileLoaded=true;}}catch(e){if(dialog.open)message('personalMessage',e.message,'error');}}
  let appearanceQueue=Promise.resolve();function saveAppearance(p){const op=appearanceQueue.then(()=>send('',{appearance:p}));appearanceQueue=op.catch(()=>{});return op;}
  C.persistAppearance=p=>{if(!demo)saveAppearance(p).catch(e=>console.warn('Preferencias:',e.message));};
  function hrHint(){const f=$('personalForm').elements,p={birth:f.birth.value,max_hr:Number(f.max_hr.value)||null,rest_hr:Number(f.rest_hr.value)||null,hr_method:f.hr_method.value};const z=C.Performance.zoneConfig(p);$('hrProfileHint').textContent=z?`FC máxima: ${z.max} ppm (${z.estimated?'estimada por Tanaka':'introducida'}). Método: ${z.method==='reserve'?'Karvonen':'% FC máxima'}.`:'Introduce la fecha de nacimiento o FC máxima y, para Karvonen, FC en reposo válida.';}
  for(const k of ['birth','max_hr','rest_hr','hr_method'])$('personalForm').elements[k].addEventListener('input',()=>{age();hrHint();});
  $('personalForm').onsubmit=async e=>{e.preventDefault();if(demo)return;const f=e.currentTarget,profile={};for(const k of ['name','birth','height','weight','rest_hr','max_hr','ftp','hr_method']){const el=f.elements[k];profile[k]=el.type==='number'?(el.value===''?null:Number(el.value)):el.value;}try{await send('',{profile});C.Performance.cancel();hrHint();message('personalMessage','✓ Perfil guardado');}catch(e){message('personalMessage',e.message,'error');}};
  function closePassword(clearMessage=true){$('passwordForm').reset();$('passwordFields').hidden=true;$('passwordToggle').hidden=false;$('passwordToggle').setAttribute('aria-expanded','false');if(clearMessage)message('passwordMessage','');}
  $('passwordToggle').onclick=()=>{if(demo)return;message('passwordMessage','');$('passwordFields').hidden=false;$('passwordToggle').setAttribute('aria-expanded','true');$('passwordToggle').hidden=true;$('passwordForm').elements.current.focus();};
  $('passwordCancel').onclick=()=>{closePassword();$('passwordToggle').focus();};
  $('passwordForm').onsubmit=async e=>{e.preventDefault();if(demo)return;const f=e.currentTarget,b=f.querySelector('[type=submit]');b.disabled=true;$('passwordCancel').disabled=true;try{await send('/password',Object.fromEntries(new FormData(f)),'POST');closePassword(false);message('passwordMessage','✓ Contraseña cambiada.');}catch(e){message('passwordMessage',e.message,'error');}finally{b.disabled=false;$('passwordCancel').disabled=false;}};
  function closeAvatarMenu(){ $('avatarMenu').hidden=true;$('avatarButton').setAttribute('aria-expanded','false'); }
  $('avatarButton').onclick=()=>{if(demo)return;const menu=$('avatarMenu');menu.hidden=!menu.hidden;$('avatarButton').setAttribute('aria-expanded',String(!menu.hidden));};$('avatarChange').onclick=()=>{closeAvatarMenu();$('avatarFile').click();};document.addEventListener('click',e=>{if(!e.target.closest('.settings-avatar-row'))closeAvatarMenu();});dialog.addEventListener('close',closeAvatarMenu);$('avatarFile').onchange=async e=>{if(demo||!e.target.files[0])return;const body=new FormData();body.append('photo',e.target.files[0]);try{await api('/api/settings/avatar',{method:'POST',body});avatar(true);message('personalMessage','✓ Avatar actualizado');}catch(e){message('personalMessage',e.message,'error');}finally{e.target.value='';}};
  $('avatarRemove').onclick=async()=>{if(demo)return;closeAvatarMenu();try{await api('/api/settings/avatar',{method:'DELETE'});avatar(false);message('personalMessage','✓ Avatar eliminado');}catch(e){message('personalMessage',e.message,'error');}};
  $('appearanceForm').onsubmit=async e=>{e.preventDefault();const f=e.currentTarget,p={};for(const k of ['theme','map_light','map_dark','arrows','compass','telemetry','trophies']){const el=f.elements[k];p[k]=el.type==='checkbox'?el.checked:el.value;}try{if(!demo)await saveAppearance(p);C.applyAppearance(p);message('appearanceMessage','✓ Preferencias guardadas');}catch(e){message('appearanceMessage',e.message,'error');}};
  $('settingsToggle').onclick=()=>{$('brandOptions').hidden=true;$('brandToggle').setAttribute('aria-expanded','false');dialog.showModal();showTab('personal');fetchProfile();};
  dialog.addEventListener('close',()=>{closePassword();$('brandToggle').focus();});
  fetchProfile(true);
  if(demo)return;
  let elevationBusy=false;
  $('systemRepairElevations').onclick=async()=>{
    if(elevationBusy)return;
    const button=$('systemRepairElevations');elevationBusy=true;button.disabled=true;
    let completed=0,partial=0,failed=0;
    try{
      const rows=await api('/api/planned-routes');
      const pending=rows.filter(r=>!r.alt_complete);
      if(!pending.length){message('systemElevationStatus',`Las ${rows.length} rutas tienen elevaciones completas.`);return;}
      if(!confirm(`¿Completar las elevaciones pendientes de ${pending.length} rutas? Se consultará IGN o Mapterhorn.`))return;
      for(const [i,r] of pending.entries()){
        message('systemElevationStatus',`Completando elevaciones · ${i+1}/${pending.length}`,'pending');
        try{const result=await api('/api/planned-routes/'+encodeURIComponent(r.id)+'/elevations',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({revision:r.revision})});if(result.remaining)partial++;else completed++;}catch(e){failed++;}
      }
      message('systemElevationStatus',`${rows.length} analizadas · ${completed} reparadas · ${partial} incompletas · ${failed} errores.`,partial||failed?'error':'ok');
    }catch(e){message('systemElevationStatus',friendly(e),'error');}finally{elevationBusy=false;button.disabled=false;}
  };
  const bytes=n=>{const units=['B','KB','MB','GB','TB'];let i=0;while(n>=1024&&i<units.length-1){n/=1024;i++;}return Number(n).toLocaleString('es-ES',{maximumFractionDigits:1})+' '+units[i];};
  function paintSystemJob(j){systemJob=j;const busy=j.running||systemBusy;$('systemAnalyze').disabled=!!busy;$('systemOptimize').disabled=!!busy||j.phase!=='done'||j.action!=='analyze'||!j.candidates;
    const p=$('systemProgress');p.hidden=!j.running;p.max=Math.max(1,j.total||0);p.value=j.processed||0;
    const phases={idle:'Sin operación en curso',analyzing:'Analizando fotografías…',backup:'Creando y verificando copia previa…',optimizing:'Optimizando fotografías…',done:'Operación finalizada.',failed:'Operación interrumpida.'};
    let t=phases[j.phase]||'';if(j.running)t+=` ${j.processed||0}/${j.total||0}`;
    if(j.phase==='done'&&j.action==='analyze')t+=` ${Math.max(0,j.total-j.candidates-(j.errors||0))} no necesitan optimización · ${j.candidates} optimizables. Ahorro estimado: ${bytes(j.estimated)}.`;
    if(j.action==='optimize'&&['done','failed'].includes(j.phase))t+=` ${j.optimized||0} optimizadas; ${bytes(j.saved||0)} recuperados; ${j.skipped||0} omitidas.`;
    if(j.errors)t+=` ${j.errors} incidencias.`;if(j.backup)t+=` Copia previa: data/photo-optimization-backups/${j.backup}. El ahorro es bruto; la copia sigue ocupando espacio.`;if(j.error)t+=' '+j.error;
    message('systemJob',t,j.phase==='idle'?'idle':j.phase==='failed'?'error':j.running?'pending':'ok');
  }
  async function refreshDemo(){const d=await api('/api/settings/system/demo');$('systemDemoEnabled').checked=d.enabled;$('systemDemoEnabled').disabled=false;message('systemDemoStatus',`${d.active} de ${d.limit} sesiones activas · ${d.idle_minutes} min de inactividad.`);}
  $('systemDemoEnabled').onchange=async e=>{const el=e.target;el.disabled=true;try{await send('/system/demo',{enabled:el.checked});await refreshDemo();}catch(err){message('systemDemoStatus',err.message,'error');try{await refreshDemo();}catch(_){} }};
  async function refreshSystem(){clearTimeout(systemTimer);if(!dialog.open||$('settingsSystem').hidden)return;try{const d=await api('/api/settings/system');await refreshDemo();const dl=$('systemDetails');dl.replaceChildren();const rows=[['Versión',d.version],['Tiempo activo del servicio',Math.floor(d.uptime_seconds/60).toLocaleString('es-ES')+' min'],['Disco libre',bytes(d.disk.free)+' / '+bytes(d.disk.total)],['Base de datos y WAL',bytes(d.database_bytes)],['Fotografías (archivos y datos)',bytes(d.counts.photo_bytes)],['Originales FIT, GPX y TCX',bytes(d.folders.fits.bytes+d.folders.history.bytes+d.folders.imports.bytes)],['Resúmenes en caché',d.counts.route_summary],['Geometrías en caché',d.counts.route_overview],['Copias previas de fotos',bytes(d.folders['photo-optimization-backups'].bytes)]];for(const [k,v] of rows){const dt=document.createElement('dt'),dd=document.createElement('dd');dt.textContent=k;dd.textContent=String(v);dl.append(dt,dd);}
    const b=d.backups[0];$('systemBackups').textContent=!d.backup_visible?'Directorio de copias no disponible.':b?`${d.backup_count} copias visibles. Última: ${C.fmtDate({start_time:new Date(b.mtime*1000).toISOString()})} · ${bytes(b.bytes)}.`:'No se han encontrado copias locales.';const last=d.last_success;message('systemBackupAge',last?`Última copia correcta confirmada hace ${Math.floor(last.age_seconds/3600)} h ${Math.floor(last.age_seconds%3600/60)} min.${last.stale?' Advertencia: supera 36 horas.':''}`:'No hay una copia correcta confirmada por esta versión. Ejecuta backup.sh.',!last||last.stale?'error':'ok');paintSystemJob(d.job);message('systemError','');
    }catch(e){message('systemError',e.message,'error');}finally{if(dialog.open&&!$('settingsSystem').hidden&&systemJob?.running)systemTimer=setTimeout(pollSystem,1200);}}
  async function pollSystem(){if(!dialog.open||$('settingsSystem').hidden)return;try{const j=await api('/api/settings/system/photos');paintSystemJob(j);if(!j.running){refreshSystem();return;}}catch(e){message('systemError',e.message,'error');}if(dialog.open&&!$('settingsSystem').hidden)systemTimer=setTimeout(pollSystem,1500);}
  async function systemAction(action){if(systemBusy||systemJob?.running)return;if(action==='optimize'&&!confirm('¿Optimizar las fotografías existentes? Se creará una copia previa de las imágenes afectadas.'))return;systemBusy=true;$('systemAnalyze').disabled=$('systemOptimize').disabled=true;try{paintSystemJob(await send('/system/photos',{action},'POST'));}catch(e){message('systemError',e.message,'error');systemBusy=false;paintSystemJob(systemJob||{phase:'idle'});return;}finally{systemBusy=false;}refreshSystem();}
  $('systemAnalyze').onclick=()=>systemAction('analyze');$('systemOptimize').onclick=()=>systemAction('optimize');$('systemRefresh').onclick=refreshSystem;dialog.addEventListener('close',()=>clearTimeout(systemTimer));
  let busy=false,linked=false,seq=0,lastSuccess=null,lastCompleted=null,refreshPending=false,loaded=false,previousError=null,lastState=null;
  const ids=['onelapTest','onelapSave','onelapSync','onelapFull','onelapUnlink'];
  const stamp=d=>{if(!Number.isFinite(d.getTime()))return '—';const pad=n=>String(n).padStart(2,'0');return `${pad(d.getDate())}-${pad(d.getMonth()+1)}-${d.getFullYear()} · ${pad(d.getHours())}:${pad(d.getMinutes())}`;};
  const date=v=>v?stamp(new Date(v*1000)):'—';
  function controls(s=lastState){const blocked=busy||s?.running||s?.pending;ids.forEach(id=>$(id).disabled=!!blocked||(!linked&&['onelapSync','onelapFull','onelapUnlink'].includes(id)));}
  function paint(s,reset){
    linked=s.linked;loaded=true;lastState=s;
    if(reset){$('onelapAuto').checked=s.auto;$('onelapStartup').checked=s.startup;$('onelapInterval').value=String(s.interval);}
    $('onelapAccount').placeholder=s.account||'Correo o cuenta';
    $('onelapState').textContent=s.running?'Sincronizando…':s.pending?'Sincronización pendiente…':s.error?'Conexión con incidencias':s.linked?'Conectado · '+s.account:s.needs_relink?'Vuelve a vincular la cuenta':'Sin vincular';
    $('onelapState').dataset.state=s.running||s.pending?'pending':s.error?'error':s.linked?'ok':s.needs_relink?'error':'neutral';
    const r=s.result||{};
    $('integrationOnelapLast').textContent=s.last_success?'Última sincronización: '+date(s.last_success):'Sin sincronizaciones correctas registradas.';
    const rows=[['Región',s.region==='2'?'Europa':s.region||'—'],['Último intento',date(s.last_attempt)],['Última sincronización correcta',date(s.last_success)],['Próxima comprobación',s.next_at?date(s.next_at):'Desactivada'],['Originales en carpeta Onelap',s.files],['Última descarga',`${r.downloaded||0} nuevos · ${r.existing||0} existentes · ${r.failed||0} errores`],['Última revisión completa',date(s.last_full)]];
    const dl=$('onelapDetails');dl.replaceChildren();for(const [k,v] of rows){const dt=document.createElement('dt'),dd=document.createElement('dd');dt.textContent=k;dd.textContent=String(v);dl.append(dt,dd);}
    if(s.error&&!busy)message('onelapSyncMessage',s.error,'error');else if(previousError&&!s.error&&!busy&&$('onelapSyncMessage').textContent===previousError)message('onelapSyncMessage','');previousError=s.error;
    if(lastSuccess!==null&&s.last_success!==lastSuccess&&r.downloaded>0)refreshPending=true;
    if(!s.running&&!s.pending){if(lastCompleted!==null&&lastCompleted!==s.last_attempt&&r.downloaded>0)refreshPending=true;lastCompleted=s.last_attempt;}
    lastSuccess=s.last_success;controls(s);
    if(refreshPending&&!document.querySelector('dialog[open]')){refreshPending=false;$('refresh')?.click();}
  }
  async function check(reset=false){if(busy)return;const ticket=++seq;try{const s=await api('/api/onelap');if(ticket!==seq||busy)return;paint(s,reset||!loaded);}catch(e){if(dialog.open){$('onelapState').dataset.state='error';$('onelapState').textContent='Estado no disponible';message('onelapSyncMessage',friendly(e),'error');}}}
  const payload=()=>({account:$('onelapAccount').value,password:$('onelapPassword').value,auto:$('onelapAuto').checked,startup:$('onelapStartup').checked,interval:Number($('onelapInterval').value)});
  async function action(path,method,body,success){if(busy)return;busy=true;seq++;controls();const id=['/sync','/full'].includes(path)||method==='DELETE'?'onelapSyncMessage':'onelapMessage';const test=$('onelapTest');if(path==='/test')test.textContent='Comprobando…';message(id,'Procesando…','pending');
    try{const s=await api('/api/onelap'+path,{method,headers:{'Content-Type':'application/json'},...(body?{body:JSON.stringify(body)}:{})});if(path==='/test')message(id,'✓ Conexión correcta · '+(s.region==='2'?'Europa':s.region));else{message(id,'✓ '+success);if(method==='PUT'||method==='DELETE'){$('onelapAccount').value='';$('onelapPassword').value='';}paint(s,method==='PUT'||method==='DELETE');}}
    catch(e){message(id,e.message,'error');}finally{busy=false;test.textContent='Comprobar conexión';controls();await check();}}
  $('onelapForm').onsubmit=e=>{e.preventDefault();action('','PUT',payload(),'Configuración guardada.');};
  $('onelapTest').onclick=()=>action('/test','POST',payload(),'Conexión correcta.');
  $('onelapSync').onclick=()=>action('/sync','POST',{},'Sincronización solicitada.');
  $('onelapFull').onclick=()=>action('/full','POST',{},'Revisión completa solicitada.');
  $('onelapUnlink').onclick=()=>{if(confirm('¿Desvincular Onelap? Se conservarán todas las actividades.'))action('','DELETE',null,'Cuenta desvinculada.');};
  dialog.addEventListener('close',()=>{$('onelapPassword').value='';$('onelapAccount').value='';if(refreshPending){refreshPending=false;$('refresh')?.click();}});
  async function checkIntegrationImmich(){
    if(!dialog.open||$('settingsLinks').hidden)return;
    const state=$('integrationImmichState'),last=$('integrationImmichLast'),button=$('integrationImmichSync');
    try{const s=await api('/api/immich/status');
      state.textContent=!s.enabled?'Sin configurar o desactivado':s.running?'Buscando fotografías…':s.error?'Búsqueda con incidencias':s.last?'Conectado':'Configurado · pendiente de primera búsqueda';
      state.dataset.state=!s.enabled?'neutral':s.running?'pending':s.error?'error':s.last?'ok':'pending';
      last.textContent=s.enabled?(s.last?'Última búsqueda: '+stamp(new Date(s.last))+' · '+s.imported+' fotos nuevas.':'Todavía no hay resultados.')+(s.error?' '+s.error:''):'Configura o habilita la conexión en las opciones inferiores.';
      button.disabled=!s.enabled||s.running;
    }catch(e){state.textContent='Estado no disponible';state.dataset.state='error';last.textContent=friendly(e);button.disabled=true;}
  }
  let immichBusy=false, immichTicket=0;
  async function loadImmichConfig(){
    const ticket=++immichTicket;
    try{const s=await api('/api/settings/immich');if(ticket!==immichTicket||!dialog.open)return;
      $('immichServer').value=s.url||'';$('immichKey').value='';$('immichKey').placeholder=s.has_key?'Clave guardada · deja vacío para conservarla':'Introduce la clave API';$('immichEnabled').checked=s.enabled;
      message('immichConfigMessage',s.error||'',s.error?'error':'ok');
    }catch(e){if(ticket===immichTicket)message('immichConfigMessage',friendly(e),'error');}
  }
  async function immichConfigAction(test){
    if(immichBusy)return;immichBusy=true;immichTicket++;
    const controls=['immichServer','immichKey','immichEnabled','immichTest','immichSave'];controls.forEach(id=>$(id).disabled=true);
    message('immichConfigMessage',test?'Comprobando…':'Guardando…','pending');
    const body={url:$('immichServer').value.trim(),key:$('immichKey').value,enabled:$('immichEnabled').checked};
    try{const s=await api('/api/settings/immich'+(test?'/test':''),{method:test?'POST':'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
      if(!test){$('immichKey').value='';$('immichKey').placeholder=s.has_key?'Clave guardada · deja vacío para conservarla':'Introduce la clave API';$('immichServer').value=s.url||'';$('immichEnabled').checked=s.enabled;await checkIntegrationImmich();await C.checkImmich?.();}
      message('immichConfigMessage',test?'✓ Conexión correcta':'✓ Configuración guardada');
    }catch(e){message('immichConfigMessage',friendly(e),'error');}finally{immichBusy=false;controls.forEach(id=>$(id).disabled=false);}
  }
  $('immichConfigForm').onsubmit=e=>{e.preventDefault();immichConfigAction(false);};
  $('immichTest').onclick=()=>immichConfigAction(true);
  dialog.addEventListener('close',()=>{immichTicket++;$('immichKey').value='';});
  for(const button of dialog.querySelectorAll('.integration-toggle'))button.onclick=()=>{const panel=$(button.getAttribute('aria-controls'));panel.hidden=!panel.hidden;button.setAttribute('aria-expanded',String(!panel.hidden));};
  let probeBusy=false, probeTicket=0, mobvoiJob=false, mobvoiRefresh=false, mobvoiPollBusy=false;
  let mobvoiStatus=null;
  const localISO=d=>`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
  function mobvoiDates(days){const end=new Date(),start=new Date(end);start.setDate(start.getDate()-days+1);$('mobvoiFrom').value=localISO(start);$('mobvoiTo').value=localISO(end);}
  for(const b of dialog.querySelectorAll('[data-mobvoi-days]'))b.onclick=()=>mobvoiDates(Number(b.dataset.mobvoiDays));
  mobvoiDates(30);
  function mobvoiState(state,text){$('mobvoiState').dataset.state=state;$('mobvoiState').textContent=text;}
  function mobvoiControls(){const s=mobvoiStatus||{}, blocked=probeBusy||mobvoiJob||s.running||s.pending;
    $('mobvoiSave').disabled=!!blocked;$('mobvoiUnlink').disabled=!!blocked||!s.has_token;
    $('mobvoiSync').disabled=!!blocked||!s.has_token;
    $('mobvoiProbeForm').querySelector('button[type=submit]').disabled=!!blocked;}
  function paintMobvoi(s,reset=false){mobvoiStatus=s;
    if(reset){$('mobvoiAccount').value=s.account||'';$('mobvoiToken').value='';$('mobvoiAuto').checked=!!s.auto;}
    $('mobvoiToken').placeholder=s.has_token?'Token guardado · deja vacío para conservarlo':'Introduce WW_TOKEN';
    mobvoiState(s.error?'error':s.validated?'ok':s.has_token?'pending':'neutral',s.error?'Error de conexión':s.validated?'Conectado':s.has_token?'Credenciales guardadas · pendiente de validación':'Sin configurar');
    $('mobvoiLast').textContent=s.running?'Sincronizando…':s.pending?'Sincronización pendiente…':s.last_success?'Última sincronización: '+date(s.last_success):'Sin sincronizaciones correctas registradas.';
    mobvoiControls();}
  function renderMobvoiRows(rows){const target=$('mobvoiRows');target.replaceChildren();const table=document.createElement('table');const head=table.createTHead().insertRow();
    for(const name of ['Inicio','Distancia','Tiempo','Estado']){const th=document.createElement('th');th.textContent=name;head.append(th);}
    const body=table.createTBody();for(const r of rows||[]){if(!r.confirmed_cycling)continue;const tr=body.insertRow();tr.dataset.status=r.failed?'error':r.imported?'imported':r.eligible?'eligible':'discarded';
      const sec=r.motion_time_raw==null?null:Math.floor(r.motion_time_raw/1000);const time=sec==null?'—':`${String(Math.floor(sec/3600)).padStart(2,'0')}:${String(Math.floor(sec/60)%60).padStart(2,'0')}:${String(sec%60).padStart(2,'0')}`;
      for(const value of [r.start?stamp(new Date(r.start)):'—',r.distance_raw==null?'—':(r.distance_raw/1000).toLocaleString('es-ES',{minimumFractionDigits:2,maximumFractionDigits:2})+' km',time,r.reason||'No disponible'])tr.insertCell().textContent=value;}
    if(body.rows.length)target.append(table);else{const p=document.createElement('p');p.className='subtitle';p.textContent='No hay actividades de ciclismo entre las consultadas.';target.append(p);}target.hidden=false;}
  function showMobvoiResult(r){const rows=(r.activity_rows||[]).filter(x=>x.confirmed_cycling);const n=rows.filter(x=>x.eligible).length;
    const text=`${rows.length} ciclismo · ${n} importables · ${r.imported||0} importadas · ${rows.filter(x=>!x.eligible&&!x.imported&&!x.failed).length} descartadas${r.failed?' · '+r.failed+' errores':''}${r.complete?'':' · consulta parcial'}`;
    message('mobvoiMessage',text,r.failed?'error':r.complete?'ok':'pending');renderMobvoiRows(rows);}
  async function loadMobvoi(reset=true){if(mobvoiPollBusy||probeBusy)return;mobvoiPollBusy=true;try{const s=await api('/api/settings/mobvoi');if(!probeBusy){const was=mobvoiJob,previous=mobvoiStatus;mobvoiJob=!!(s.running||s.pending);if(dialog.open){paintMobvoi(s,reset);if(s.job_error)message('mobvoiMessage',s.job_error,'error');else if(s.error)message('mobvoiMessage',s.error,'error');else if(s.result&&(was||reset))showMobvoiResult(s.result);else if(mobvoiJob)message('mobvoiMessage','Sincronizando después de OnelapFit…','pending');}if(s.result?.imported>0&&(was||s.result!==null&&s.last_attempt!==previous?.last_attempt))mobvoiRefresh=true;}}catch(e){if(dialog.open)message('mobvoiMessage',friendly(e),'error');}finally{mobvoiPollBusy=false;}}
  const mobvoiPayload=()=>({account:$('mobvoiAccount').value.trim(),token:$('mobvoiToken').value,auto:$('mobvoiAuto').checked});
  const mobvoiRange=()=>({from:$('mobvoiFrom').value,to:$('mobvoiTo').value});
  async function mobvoiCredentials(remove){if(probeBusy||mobvoiJob)return;probeBusy=true;mobvoiControls();try{const s=remove?await api('/api/settings/mobvoi',{method:'DELETE'}):await send('/mobvoi',mobvoiPayload());if(dialog.open){paintMobvoi(s,true);message('mobvoiMessage',remove?'Cuenta desvinculada':'Configuración guardada');$('mobvoiRows').hidden=true;}}catch(e){if(dialog.open)message('mobvoiMessage',friendly(e),'error');}finally{probeBusy=false;mobvoiControls();}}
  $('mobvoiSave').onclick=()=>mobvoiCredentials(false);
  $('mobvoiUnlink').onclick=()=>{if(confirm('¿Eliminar las credenciales guardadas de Mobvoi?'))mobvoiCredentials(true);};
  $('mobvoiProbeForm').onsubmit=async e=>{e.preventDefault();if(probeBusy||mobvoiJob)return;probeBusy=true;mobvoiControls();const ticket=++probeTicket;$('mobvoiRows').hidden=true;message('mobvoiMessage','Consultando actividades…','pending');
    try{const result=await send('/mobvoi/probe',{...mobvoiPayload(),...mobvoiRange()},'POST');if(dialog.open&&ticket===probeTicket){mobvoiState(result.validated?'ok':'pending',result.validated?'Conectado':'Conexión correcta · guarda las credenciales');showMobvoiResult(result);}}catch(err){if(dialog.open&&ticket===probeTicket){mobvoiState('error','Error de comprobación');message('mobvoiMessage',friendly(err),'error');}}finally{probeBusy=false;mobvoiControls();$('mobvoiToken').value='';}};
  $('mobvoiSync').onclick=async()=>{if(probeBusy||mobvoiJob)return;if(!$('mobvoiProbeForm').reportValidity())return;if(!confirm('¿Sincronizar las actividades de Mobvoi del intervalo seleccionado? Primero se comprobará OnelapFit.'))return;
    probeBusy=true;mobvoiControls();try{await send('/mobvoi/sync',mobvoiRange(),'POST');mobvoiJob=true;message('mobvoiMessage','Sincronización solicitada…','pending');$('mobvoiConfigPanel').hidden=false;dialog.querySelector('[aria-controls=mobvoiConfigPanel]').setAttribute('aria-expanded','true');$('mobvoiRows').hidden=true;}catch(e){message('mobvoiMessage',friendly(e),'error');}finally{probeBusy=false;await loadMobvoi(false);mobvoiControls();}};
  setInterval(()=>{if(!probeBusy&&(mobvoiJob||(dialog.open&&!$('settingsLinks').hidden)))loadMobvoi(false);if(mobvoiRefresh&&!document.querySelector('dialog[open]')){mobvoiRefresh=false;$('refresh')?.click();}},3000);
  dialog.addEventListener('close',()=>{probeTicket++;$('mobvoiProbeForm').reset();mobvoiDates(30);$('mobvoiRows').hidden=true;$('mobvoiRows').replaceChildren();message('mobvoiMessage','');if(mobvoiRefresh){mobvoiRefresh=false;$('refresh')?.click();}});
  $('integrationImmichSync').onclick=()=>{dialog.close();$('immichSync').click();};
  check(true);setInterval(()=>{if(dialog.open||linked)check();if(dialog.open&&!$('settingsLinks').hidden)checkIntegrationImmich();},15000);
})(globalThis.Ciclorutas);
