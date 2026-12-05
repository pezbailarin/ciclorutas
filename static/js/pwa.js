/* Install and update only; no personal data is stored by this module. */
(() => {
  'use strict';
  const install = document.getElementById('pwaInstall');
  const menuUpdate = document.getElementById('pwaMenuUpdate');
  const standalone = matchMedia('(display-mode: standalone)');
  const installed = () => standalone.matches || navigator.standalone === true;
  const appleMobile = /iPad|iPhone|iPod/.test(navigator.userAgent) ||
    (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  const safariDesktop = /Macintosh/.test(navigator.userAgent) && /Safari\//.test(navigator.userAgent) && !/Chrome\/|Chromium\/|Edg\//.test(navigator.userAgent);
  let promptEvent, registration, requested = false, dismissed = false, notice;
  const supported = window.isSecureContext && 'serviceWorker' in navigator;
  function syncInstall() {
    if (install) install.hidden = !supported || installed() || !(promptEvent || appleMobile || safariDesktop);
  }
  window.addEventListener('beforeinstallprompt', event => {
    if (!install || installed()) return;
    event.preventDefault(); promptEvent = event; syncInstall();
  });
  window.addEventListener('appinstalled', () => { promptEvent = null; syncInstall(); });
  standalone.addEventListener?.('change', syncInstall);
  if (install) install.addEventListener('click', async () => {
    if (promptEvent) {
      const event = promptEvent; promptEvent = null;
      try { await event.prompt(); await event.userChoice; } catch (_) {}
      syncInstall();
    } else if (appleMobile) {
      alert('En Safari, pulsa Compartir y después «Añadir a pantalla de inicio». Si aparece «Abrir como app web», actívalo.');
    } else if (safariDesktop) {
      alert('En Safari, abre Archivo y selecciona «Añadir al Dock», si está disponible.');
    }
  });
  syncInstall();
  if (!supported) return;
  function busy() {
    // Avoid reloading when a dialog or a map-editing session is open.
    return !!document.querySelector('dialog[open], .planner-editor-control, [aria-busy="true"]');
  }
  function inform(text) {
    if (!notice) return;
    notice.querySelector('[role=status]').textContent = text;
  }
  function showUpdate() {
    if (!registration?.waiting || !navigator.serviceWorker.controller) return;
    if (menuUpdate) menuUpdate.hidden = false;
    if (dismissed) return;
    if (!notice) {
      notice = document.createElement('section');
      notice.className = 'pwa-notice';
      notice.setAttribute('aria-label','Actualización de Ciclorutas');
      const message = document.createElement('span'); message.setAttribute('role','status');
      const update = document.createElement('button'); update.type='button'; update.className='primary'; update.textContent='Actualizar';
      const later = document.createElement('button'); later.type='button'; later.textContent='Más tarde';
      update.addEventListener('click',applyUpdate);
      later.addEventListener('click',()=>{dismissed=true;notice.hidden=true;});
      notice.append(message,update,later); document.body.append(notice);
    }
    notice.hidden = false;
    inform('Actualización disponible');
  }
  function applyUpdate() {
    if (!registration?.waiting || requested) return;
    if (busy()) {
      dismissed=false; showUpdate(); inform('Termina las operaciones abiertas antes de actualizar.'); return;
    }
    if (!confirm('¿Actualizar Ciclorutas y recargar la aplicación? Guarda primero cualquier cambio pendiente.')) return;
    requested = true;
    registration.waiting.postMessage({type:'CICLORUTAS_ACTIVATE'});
    dismissed=false;showUpdate();inform('Preparando actualización…');
  }
  menuUpdate?.addEventListener('click',applyUpdate);
  navigator.serviceWorker.addEventListener('message',event=>{
    if (event.data?.type === 'CICLORUTAS_UPDATE_BLOCKED') {
      requested=false;dismissed=false;showUpdate();inform('Cierra las otras ventanas de Ciclorutas y vuelve a pulsar Actualizar.');
    }
  });
  navigator.serviceWorker.addEventListener('controllerchange',()=>{
    if (requested) {requested=false;location.reload();}
  });
  navigator.serviceWorker.register('/sw.js',{scope:'/',updateViaCache:'none'}).then(reg=>{
    registration=reg; showUpdate();
    reg.addEventListener('updatefound',()=>{
      const worker=reg.installing;
      worker?.addEventListener('statechange',()=>{if(worker.state==='installed')showUpdate();});
    });
    let last=0;
    const check=()=>{
      if(document.visibilityState==='hidden'||Date.now()-last<60000)return;
      last=Date.now();reg.update().then(showUpdate).catch(()=>{});
    };
    document.addEventListener('visibilitychange',check);
    window.addEventListener('online',check);
    setInterval(check,15*60*1000);
  }).catch(()=>{/* HTTP / unsupported storage: the conventional web app remains usable. */});
})();
