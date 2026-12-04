/* One-shot browser location. No background tracking or server storage. */
(function(C){'use strict';
function requestLocation(env=globalThis){return new Promise((resolve,reject)=>{
  if(!env.isSecureContext){reject(Error('La ubicación requiere HTTPS.'));return;}
  if(!env.navigator?.geolocation){reject(Error('Ubicación no disponible en este navegador.'));return;}
  env.navigator.geolocation.getCurrentPosition(({coords:c})=>{
    if(!Number.isFinite(c.latitude)||Math.abs(c.latitude)>90||!Number.isFinite(c.longitude)||Math.abs(c.longitude)>180){reject(Error('Ubicación no válida.'));return;}
    resolve({lat:c.latitude,lng:c.longitude,accuracy:Number.isFinite(c.accuracy)&&c.accuracy>=0?c.accuracy:null});
  },e=>reject(Error(({1:'Permiso de ubicación denegado.',2:'No se pudo obtener la ubicación.',3:'Tiempo de espera agotado.'})[e.code]||'Ubicación no disponible.')),{enableHighAccuracy:true,timeout:15000,maximumAge:0});
});}
async function preciseLocation(env=globalThis){
  let best=await requestLocation(env);
  if(best.accuracy===null||best.accuracy>500){
    try{const second=await requestLocation(env);if(second.accuracy!==null&&(best.accuracy===null||second.accuracy<best.accuracy))best=second;}catch(_){/* Keep the best reading. */}
  }
  if(best.accuracy===null||best.accuracy>1000)throw Error('Ubicación poco precisa. Vuelve a intentarlo.');
  return best;
}
function init(map,L){
  let pending=false;
  const control=L.control({position:'topleft'});let button,message;
  control.onAdd=()=>{const box=L.DomUtil.create('div','map-location-control');button=document.createElement('button');button.type='button';button.title='Mi ubicación';button.setAttribute('aria-label','Centrar mapa en mi ubicación');button.append(C.uiIcon('locate'));message=document.createElement('span');message.className='map-location-message';message.setAttribute('role','status');message.hidden=true;box.append(button,message);button.onclick=async()=>{if(pending)return;pending=true;button.disabled=true;message.hidden=false;message.textContent='Buscando ubicación…';try{await locate();message.hidden=true;}catch(e){message.textContent=e.message;}finally{pending=false;button.disabled=false;}};L.DomEvent.disableClickPropagation(box);L.DomEvent.disableScrollPropagation(box);return box;};control.addTo(map);
  async function locate(){const p=await preciseLocation();map.setView([p.lat,p.lng],p.accuracy<=100?Math.max(map.getZoom()||0,16):Math.min(14,Math.max(map.getZoom()||0,13)));return p;}
  return {locate};
}
C.MapLocation={init,requestLocation,preciseLocation};
})(globalThis.Ciclorutas ||= {});
