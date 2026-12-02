/* Optional Onelap configuration; no credential storage in the browser. */
(function(C){
  'use strict';
  const {api,$}=C,dialog=$('settingsDialog');if(!dialog)return;
  const demo=dialog.querySelector('.settings-scroll').dataset.demo==='1';
  const message=(id,text,state='ok')=>{const el=$(id);if(!el)return;el.textContent=text;el.hidden=!text;el.dataset.state=state;};
  const send=(path,body,method='PUT')=>api('/api/settings'+path,{method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  let profileLoaded=false,profileTicket=0;
  function age(){const raw=$('personalForm').elements.birth.value;let value='';if(raw){const today=new Date(),parts=raw.split('-').map(Number);let n=today.getFullYear()-parts[0];if(today.getMonth()+1<parts[1]||(today.getMonth()+1===parts[1]&&today.getDate()<parts[2]))n--;if(n>=0)value=n+' años';}$('profileAge').textContent=value;}
  function avatar(active){$('avatarImage').hidden=!active;$('avatarPlaceholder').hidden=active;$('avatarRemove').hidden=!active||demo;if(active)$('avatarImage').src='/api/settings/avatar?v='+Date.now();else $('avatarImage').removeAttribute('src');}
  function fillAppearance(){const p=C.getAppearance();const f=$('appearanceForm');for(const key of ['map_light','map_dark']){f.elements[key].replaceChildren(...C.availableMaps().map(n=>new Option(n,n)));}for(const [k,v] of Object.entries(p)){const el=f.elements[k];if(el.type==='checkbox')el.checked=v;else el.value=v;}}
  function showTab(tab){for(const b of dialog.querySelectorAll('[data-settings]'))b.setAttribute('aria-pressed',String(b.dataset.settings===tab));for(const [name,id] of [['personal','settingsPersonal'],['appearance','settingsAppearance'],['links','settingsLinks']])$(id).hidden=name!==tab;if(tab==='appearance')fillAppearance();if(tab==='links'&&!demo)check(true);}
  for(const b of dialog.querySelectorAll('[data-settings]'))b.onclick=()=>showTab(b.dataset.settings);
  async function fetchProfile(apply=false){const ticket=++profileTicket;try{const p=await api('/api/settings');if(ticket!==profileTicket)return;if(apply&&!demo)C.applyAppearance(p.appearance||{});if(dialog.open||!profileLoaded){for(const k of ['name','birth','height','weight','rest_hr','max_hr'])$('personalForm').elements[k].value=p.profile?.[k]??'';age();avatar(p.avatar);profileLoaded=true;}}catch(e){if(dialog.open)message('personalMessage',e.message,'error');}}
  let appearanceQueue=Promise.resolve();function saveAppearance(p){const op=appearanceQueue.then(()=>send('',{appearance:p}));appearanceQueue=op.catch(()=>{});return op;}
  C.persistAppearance=p=>{if(!demo)saveAppearance(p).catch(e=>console.warn('Preferencias:',e.message));};
  $('personalForm').elements.birth.onchange=age;
  $('personalForm').onsubmit=async e=>{e.preventDefault();if(demo)return;const f=e.currentTarget,profile={};for(const k of ['name','birth','height','weight','rest_hr','max_hr']){const el=f.elements[k];profile[k]=el.type==='number'?(el.value===''?null:Number(el.value)):el.value;}try{await send('',{profile});message('personalMessage','✓ Perfil guardado');}catch(e){message('personalMessage',e.message,'error');}};
  $('passwordForm').onsubmit=async e=>{e.preventDefault();if(demo)return;const f=e.currentTarget,b=f.querySelector('button');b.disabled=true;try{await send('/password',Object.fromEntries(new FormData(f)),'POST');f.reset();message('passwordMessage','✓ Contraseña cambiada.');}catch(e){message('passwordMessage',e.message,'error');}finally{b.disabled=false;}};
  $('avatarButton').onclick=()=>{if(!demo)$('avatarFile').click();};$('avatarFile').onchange=async e=>{if(demo||!e.target.files[0])return;const body=new FormData();body.append('photo',e.target.files[0]);try{await api('/api/settings/avatar',{method:'POST',body});avatar(true);message('personalMessage','✓ Avatar actualizado');}catch(e){message('personalMessage',e.message,'error');}finally{e.target.value='';}};
  $('avatarRemove').onclick=async()=>{if(demo)return;try{await api('/api/settings/avatar',{method:'DELETE'});avatar(false);message('personalMessage','✓ Avatar eliminado');}catch(e){message('personalMessage',e.message,'error');}};
  $('appearanceForm').onsubmit=async e=>{e.preventDefault();const f=e.currentTarget,p={};for(const k of ['theme','map_light','map_dark','arrows','compass','telemetry','trophies']){const el=f.elements[k];p[k]=el.type==='checkbox'?el.checked:el.value;}try{if(!demo)await saveAppearance(p);C.applyAppearance(p);message('appearanceMessage','✓ Preferencias guardadas');}catch(e){message('appearanceMessage',e.message,'error');}};
  $('settingsToggle').onclick=()=>{$('brandOptions').hidden=true;$('brandToggle').setAttribute('aria-expanded','false');dialog.showModal();showTab('personal');fetchProfile();};
  dialog.addEventListener('close',()=>{$('passwordForm').reset();});
  fetchProfile(true);
  if(demo)return;
  let busy=false,linked=false,seq=0,lastSuccess=null,lastCompleted=null,refreshPending=false,loaded=false,previousError=null,lastState=null;
  const ids=['onelapTest','onelapSave','onelapSync','onelapFull','onelapUnlink'];
  const date=v=>v?new Date(v*1000).toLocaleString('es-ES'):'—';
  function controls(s=lastState){const blocked=busy||s?.running||s?.pending;ids.forEach(id=>$(id).disabled=!!blocked||(!linked&&['onelapSync','onelapFull','onelapUnlink'].includes(id)));}
  function paint(s,reset){
    linked=s.linked;loaded=true;lastState=s;
    if(reset){$('onelapAuto').checked=s.auto;$('onelapStartup').checked=s.startup;$('onelapInterval').value=String(s.interval);}
    $('onelapAccount').placeholder=s.account||'Correo o cuenta';
    $('onelapState').textContent=s.running?'Sincronizando…':s.pending?'Sincronización pendiente…':s.linked?'Vinculado · '+s.account:s.needs_relink?'Vuelve a vincular la cuenta':'Sin vincular';
    const r=s.result||{};
    const rows=[['Región',s.region==='2'?'Europa':s.region||'—'],['Último intento',date(s.last_attempt)],['Última sincronización correcta',date(s.last_success)],['Próxima comprobación',s.next_at?date(s.next_at):'Desactivada'],['Originales en carpeta Onelap',s.files],['Última descarga',`${r.downloaded||0} nuevos · ${r.existing||0} existentes · ${r.failed||0} errores`],['Última revisión completa',date(s.last_full)]];
    const dl=$('onelapDetails');dl.replaceChildren();for(const [k,v] of rows){const dt=document.createElement('dt'),dd=document.createElement('dd');dt.textContent=k;dd.textContent=String(v);dl.append(dt,dd);}
    if(s.error&&!busy)message('onelapSyncMessage',s.error,'error');else if(previousError&&!s.error&&!busy&&$('onelapSyncMessage').textContent===previousError)message('onelapSyncMessage','');previousError=s.error;
    if(lastSuccess!==null&&s.last_success!==lastSuccess&&r.downloaded>0)refreshPending=true;
    if(!s.running&&!s.pending){if(lastCompleted!==null&&lastCompleted!==s.last_attempt&&r.downloaded>0)refreshPending=true;lastCompleted=s.last_attempt;}
    lastSuccess=s.last_success;controls(s);
    if(refreshPending&&!document.querySelector('dialog[open]')){refreshPending=false;$('refresh')?.click();}
  }
  async function check(reset=false){if(busy)return;const ticket=++seq;try{const s=await api('/api/onelap');if(ticket!==seq||busy)return;paint(s,reset||!loaded);}catch(e){if(dialog.open)message('onelapSyncMessage',e.message,'error');}}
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
  check(true);setInterval(()=>{if(dialog.open||linked)check();},15000);
})(globalThis.Ciclorutas);
