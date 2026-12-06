    const { uiPaths, uiIcon, $, el, askConfirm, loadVectorAssets, api, fmtDate, formatDateES, ridingTime, formatDistanceKm, formatDistanceKmInt, formatSimple, formatSpeed, formatDuration, compactTime, routeComparator, decodeProfile, windDir, weatherNum, weatherIcon, windArrow, installTooltips } = globalThis.Ciclorutas;
    const Bikes=globalThis.Ciclorutas.Bikes, History=globalThis.Ciclorutas.History;
    const map = L.map('map',{zoomAnimation:true});
    globalThis.Ciclorutas.installMapWheel(map);
    const osm = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors';
    const mapConfig=JSON.parse(document.getElementById('ciclorutas-config').textContent);
    const baseMaps=globalThis.Ciclorutas.createRasterMaps(L,mapConfig);
    const mapGroups=[['Cartografía general',['OpenStreetMap','IGN Callejero gris','CARTO Voyager','CARTO Positron','CARTO Dark Matter','Immich Light','Immich Dark']],['Ciclismo y terreno',['CyclOSM','Topográfico','IGN Topográfico']],['Fotografía aérea',['Satélite','PNOA España','IGN Híbrido']]];
    const trailsPane=map.createPane('trailsPane');trailsPane.style.zIndex='350';trailsPane.style.pointerEvents='none';
    const trailLayers={cycling:L.tileLayer('https://tile.waymarkedtrails.org/cycling/{z}/{x}/{y}.png',{pane:'trailsPane',maxNativeZoom:18,maxZoom:19,attribution:osm+' · © <a href="https://cycling.waymarkedtrails.org/">Waymarked Trails</a> (CC BY-SA)'}),mtb:L.tileLayer('https://tile.waymarkedtrails.org/mtb/{z}/{x}/{y}.png',{pane:'trailsPane',maxNativeZoom:18,maxZoom:19,attribution:osm+' · © <a href="https://mtb.waymarkedtrails.org/">Waymarked Trails</a> (CC BY-SA)'})};
    // Keep raster maps usable while the optional vector renderer loads.
    const vectorStyles={'Immich Dark':mapConfig.immichDarkStyle,'Immich Light':mapConfig.immichLightStyle};
    const isVector=n=>Object.hasOwn(vectorStyles,n)&&!!vectorStyles[n];
    const hasBase=n=>Object.hasOwn(baseMaps,n)||isVector(n);
    const fallbackDark=()=>baseMaps['CARTO Dark Matter']?'CARTO Dark Matter':'CyclOSM';
    const fallbackLight=()=>baseMaps['CARTO Voyager']?'CARTO Voyager':'CyclOSM';
    const fallbackFor=n=>n==='Immich Dark'?fallbackDark():fallbackLight();
    const demoPrefix=document.querySelector('.settings-scroll')?.dataset.demo==='1'?'demo.':'';
    const readMapPref=k=>{try{return localStorage.getItem(demoPrefix+k)}catch(_){return null}};
    const writeMapPref=(k,v)=>{try{localStorage.setItem(demoPrefix+k,v)}catch(_){}};
    const effectiveTheme=()=>document.documentElement.dataset.theme==='dark'?'dark':'light';
        const desiredBase=theme=>{const n=readMapPref('ciclorutas.basemap.'+theme);const preferred=theme==='dark'?'Immich Dark':'Immich Light';return hasBase(n)?n:isVector(preferred)?preferred:fallbackFor(preferred);};
    let baseName=desiredBase(effectiveTheme());
    globalThis.Ciclorutas.currentBaseMap=()=>baseName;
    if(isVector(baseName))baseName=fallbackFor(baseName);
    baseMaps[baseName].addTo(map);
    let currentBase=baseMaps[baseName],baseSelect=null,baseRequest=0,pendingVector=null,lastMapTheme=null;
    let terrain=null, suspendedBase=null, suspended=false;
    function commitBase(name,layer){if(currentBase!==layer){if(!map.hasLayer(layer))layer.addTo(map);if(map.hasLayer(currentBase))map.removeLayer(currentBase);currentBase=layer;}baseName=name;if(baseSelect)baseSelect.value=name;updateSpeedTrack();renderDirectionMarkers();}
    async function chooseBase(name,manual=false){if(!hasBase(name))return;if(suspended){suspendedBase=name;return;}const ticket=++baseRequest;
      if(manual){writeMapPref('ciclorutas.basemap.'+effectiveTheme(),name);globalThis.Ciclorutas.persistAppearance?.({['map_'+effectiveTheme()]:name});}
      if(pendingVector){try{map.removeLayer(pendingVector)}catch(_){}pendingVector=null;}
      if(baseSelect){baseSelect.value=name;baseSelect.title='Tipo de mapa';}
      if(!isVector(name)){commitBase(name,baseMaps[name]);return;}
      if(baseName===name)return;
      let layer=null;
      try{await loadVectorAssets();if(ticket!==baseRequest)return;
        layer=globalThis.Ciclorutas.createSafeVectorLayer(L,{style:vectorStyles[name],pane:'tilePane',interactive:false,attribution:osm+' · <a href="https://immich.app/">Immich</a>'},error=>{
          if(currentBase===layer){const fallback=fallbackFor(name);commitBase(fallback,baseMaps[fallback]);console.warn(name+':',error);}
          else if(pendingVector===layer&&map.hasLayer(layer))map.removeLayer(layer);
        });pendingVector=layer;layer.addTo(map);
        if(layer.getLoadFailure())throw layer.getLoadFailure();
        const gl=layer.getMaplibreMap();
        await new Promise((resolve,reject)=>{let timer;const finish=(error)=>{clearTimeout(timer);gl.off('load',ready);gl.off('error',failed);error?reject(error):resolve();};const ready=()=>finish();const failed=e=>{if(!gl.isStyleLoaded())finish(e.error||Error('Error de mapa vectorial'));};timer=setTimeout(()=>finish(Error('Tiempo de espera del mapa agotado')),18000);gl.on('load',ready);gl.on('error',failed);if(gl.loaded())ready();});
        if(ticket!==baseRequest){if(map.hasLayer(layer))map.removeLayer(layer);return;}if(layer.getLoadFailure())throw layer.getLoadFailure();pendingVector=null;commitBase(name,layer);
      }catch(e){if(layer&&map.hasLayer(layer))try{map.removeLayer(layer)}catch(_){}if(ticket!==baseRequest)return;pendingVector=null;const fallback=fallbackFor(name);commitBase(fallback,baseMaps[fallback]);if(baseSelect)baseSelect.title=name+' no disponible; vuelve a seleccionarlo para reintentar';console.warn(name+':',e);}
    }
    function syncThemeMap(){const theme=effectiveTheme();if(theme===lastMapTheme)return;lastMapTheme=theme;const name=desiredBase(theme);if(name!==baseName||pendingVector)chooseBase(name);}
    let showArrows=readMapPref('ciclorutas.arrows')!=='false',showTrophies=readMapPref('ciclorutas.trophies')!=='false';
    let compassCheck=null,telemetryOption=null;
    let otherPois=readMapPref('ciclorutas.overlay.otherPois')==='true',otherPoiCheck;
    let telemetryVisible=false;try{telemetryVisible=readMapPref('ciclorutas.telemetry')==='true'}catch(_){}
    let weatherVisible=true, weatherTimer=null, weatherValue=null;
    try{weatherVisible=readMapPref('ciclorutas.weather.compass')!=='false';}catch(_){}
    const mapPicker = L.control({position:'topright'});
    mapPicker.onAdd = function() {
      const box = L.DomUtil.create('div','map-picker');
      const label = L.DomUtil.create('button','map-picker-label',box);
      label.type='button'; label.setAttribute('aria-expanded','false'); label.setAttribute('aria-controls','map-picker-options');
      label.textContent = 'Mapa'; label.title='Estilo de mapa';
      const options = L.DomUtil.create('div','map-picker-options',box); options.id='map-picker-options';
      const select = L.DomUtil.create('select','map-picker-select',options);
      function setOpen(open){box.classList.toggle('open',open);label.setAttribute('aria-expanded',String(open));}
      label.addEventListener('click',()=>setOpen(!box.classList.contains('open')));
      box.addEventListener('pointerenter',e=>{if(e.pointerType!=='touch'&&!e.buttons)setOpen(true)});
      box.addEventListener('pointerleave',e=>{if(e.pointerType!=='touch')setOpen(false)});
      box.addEventListener('keydown',e=>{if(e.key==='Escape'){setOpen(false);label.focus();}});
      document.addEventListener('pointerdown',e=>{if(!box.contains(e.target))setOpen(false)});
      select.setAttribute('aria-label','Tipo de mapa');
      for(const [category,names] of mapGroups){const group=document.createElement('optgroup');group.label=category;for(const name of names){if(!hasBase(name))continue;const option=document.createElement('option');option.value=name;option.textContent=name;group.append(option);}select.append(group);}
      const extra=el('div','','map-extra');extra.append(el('div','Capas adicionales','map-extra-title'));
      for(const [key,text] of [['cycling','Itinerarios ciclistas'],['mtb','Rutas MTB']]){const line=document.createElement('label');const check=document.createElement('input');check.type='checkbox';check.checked=readMapPref('ciclorutas.overlay.'+key)==='true';if(check.checked)trailLayers[key].addTo(map);check.onchange=()=>{if(check.checked)trailLayers[key].addTo(map);else map.removeLayer(trailLayers[key]);writeMapPref('ciclorutas.overlay.'+key,String(check.checked));};line.append(check,document.createTextNode(text));extra.append(line);
        {
          const opacityRow=el('div','','cycling-opacity');
          const opacityLabel=el('div','','cycling-opacity-label');
          opacityLabel.append(el('span','Opacidad'));const value=el('span','');opacityLabel.append(value);
          const slider=document.createElement('input');slider.type='range';slider.min='0';slider.max='100';slider.step='5';slider.setAttribute('aria-label','Opacidad de '+text.toLowerCase());
          const stored=readMapPref('ciclorutas.overlay.'+key+'.opacity');
          slider.value=stored!==null&&Number.isFinite(Number(stored))?String(Math.max(0,Math.min(100,Number(stored)))):'100';
          function applyOpacity(){const percent=Number(slider.value);trailLayers[key].setOpacity(percent/100);value.textContent=percent+'%';}
          slider.addEventListener('input',()=>{applyOpacity();writeMapPref('ciclorutas.overlay.'+key+'.opacity',slider.value);});
          opacityRow.append(opacityLabel,slider);extra.append(opacityRow);applyOpacity();
          opacityRow.hidden=!check.checked;check.addEventListener('change',()=>{opacityRow.hidden=!check.checked;});
        }
      }
      const poiLabel=el('label');poiLabel.classList.add('planner-hide');otherPoiCheck=document.createElement('input');otherPoiCheck.type='checkbox';otherPoiCheck.checked=otherPois;otherPoiCheck.onchange=()=>{otherPois=otherPoiCheck.checked;writeMapPref('ciclorutas.overlay.otherPois',String(otherPois));renderPois();};poiLabel.append(otherPoiCheck,document.createTextNode('POI de otras rutas'));extra.append(poiLabel);
      const windLabel=document.createElement('label');windLabel.classList.add('planner-hide');const windCheck=compassCheck=document.createElement('input');windCheck.type='checkbox';windCheck.checked=weatherVisible;windCheck.onchange=()=>{weatherVisible=windCheck.checked;try{writeMapPref('ciclorutas.weather.compass',String(weatherVisible));}catch(_){}paintCompass();globalThis.Ciclorutas.persistAppearance?.({compass:weatherVisible});};windLabel.append(windCheck,document.createTextNode('Rosa de los vientos'));extra.append(windLabel);
      const telemetryLabel=el('label');telemetryLabel.classList.add('planner-hide');const telemetryCheck=telemetryOption=document.createElement('input');telemetryCheck.type='checkbox';telemetryCheck.checked=telemetryVisible;telemetryCheck.onchange=()=>{telemetryVisible=telemetryCheck.checked;try{writeMapPref('ciclorutas.telemetry',String(telemetryVisible))}catch(_){}paintTelemetry();if(telemetryVisible&&!all&&!trash&&selected&&speedTrackId!==selected)fetchTrack(selected,drawVersion);globalThis.Ciclorutas.persistAppearance?.({telemetry:telemetryVisible});};telemetryLabel.append(telemetryCheck,document.createTextNode('Telemetría en ruta'));extra.append(telemetryLabel);
      options.append(extra);
      baseSelect=select;select.value=baseName;
      L.DomEvent.disableClickPropagation(box); L.DomEvent.disableScrollPropagation(box);
      select.addEventListener('change',()=>{
        setOpen(false);chooseBase(select.value,true);
      });
      return box;
    };

    function highContrastMap(){return Ciclorutas.Terrain3D.highContrastMap(baseName);}
    function routeStyle(){return {color:Ciclorutas.Terrain3D.routeColor(baseName),weight:highContrastMap()?5:4,opacity:1,className:'standard-track',smoothFactor:0};}
    function applyTrackStyle(line){line.setStyle({...routeStyle(),...(all&&bikeMapColor?{color:Bikes.get(line.options.bikeId)?.color||'#9ca3af'}:{})}); const path=line.getElement(); if(path)path.classList.remove('satellite-track');}

    map.setView(demoPrefix?[43.15,-1.65]:[39.9864,-0.0513], 11);
    const tracks = L.layerGroup().addTo(map);
    const outlines=L.layerGroup().addTo(map);const outlineRenderer=L.svg({pane:'overlayPane'});
    const heatPane=map.createPane('routeHeatPane');heatPane.style.zIndex='395';heatPane.style.pointerEvents='none';
    const heatLayer=L.layerGroup().addTo(map),heatRenderer=L.canvas({pane:'routeHeatPane',padding:0.2});
    let heatMode=false;
    const Heat=Ciclorutas.Heatmap;
    let overviewPaths=null,heatData=null,heatRequestedSize=null;
    let heatStatsScope=false;
    let heatPois=readMapPref('ciclorutas.heat.pois')!=='false';
    let heatOpacity=Heat.opacity(readMapPref('ciclorutas.heat.opacity'));
    function drawHeat(){
      if(plannerActive||!all||!heatMode||trash||!overviewPaths)return;
      const zoom=map.getZoom(),size=Heat.lineResolution(zoom),weight=Heat.lineWeight(zoom);
      if(heatData&&heatRequestedSize===size){heatLayer.eachLayer(layer=>layer.setStyle({weight:weight+(layer.options.heatHalo?3:0)}));heatKey.hidden=false;return;}
      heatRequestedSize=size;heatData=Heat.lines(overviewPaths,size);
      heatLayer.clearLayers();heatPane.style.opacity=String(heatOpacity/100);
      const groups=[...heatData.groups].sort((a,b)=>a[0]-b[0]);
      // A subtle halo under the narrow, continuous GPS lines; opacity is applied
      // to the pane as a whole so repeated passages do not darken it arbitrarily.
      for(const [bucket,paths] of groups)L.polyline(paths,{renderer:heatRenderer,pane:'routeHeatPane',color:Heat.color(bucket+1,12),weight:weight+3,opacity:0.18,heatHalo:true,interactive:false,smoothFactor:0,lineCap:'round',lineJoin:'round'}).addTo(heatLayer);
      for(const [bucket,paths] of groups)L.polyline(paths,{renderer:heatRenderer,pane:'routeHeatPane',color:Heat.color(bucket+1,12),weight,opacity:1,interactive:false,smoothFactor:0,lineCap:'round',lineJoin:'round'}).addTo(heatLayer);
      const fmt=n=>n.toLocaleString('es-ES');
      heatInfo.textContent=heatData.max?`${fmt(heatData.activities)} actividades · ${heatData.max===1?'1':'1–'+fmt(heatData.max)} por zona de paso`:'Sin recorridos GPS para estos filtros';
      heatInfo.title=`Frecuencia aproximada de actividades próximas; índice de ${fmt(Math.round(heatData.size))} m proyectados`;
      heatGradient.hidden=heatData.max<=1;heatScopeCheck.checked=heatStatsScope;heatKey.hidden=false;
    }
    const markers = L.layerGroup().addTo(map);
    const directions = L.layerGroup().addTo(map);

    let plannerActive=false, planner=null;
    let list = [];
    let recordInterval=null, recordLayer=null;
    let points = [];
    let selected = '';
    globalThis.Ciclorutas.currentComparisonActivity = () => !plannerActive && !all && !trash ? selected : null;
    let all = false;
    try{const saved=JSON.parse(localStorage.getItem('ciclorutas.selection')||'{}');selected=saved.id||'';all=!!saved.all;heatMode=all&&!!saved.heat;}catch(_){}
    let trash = false;
    let adding = false;
    let placementControl = null;
    function setAdding(active) {
      if(active)terrain?.leave();
      adding = !!active;terrain?.availability();
      map.getContainer().classList.toggle('placing-poi', adding);
      const button = document.getElementById('addPoiAction');
      if (button) {button.setAttribute('aria-pressed', String(adding));const label=adding ? 'Cancelar POI' : 'Añadir POI';button.dataset.tooltip=label;button.setAttribute('aria-label',label);}
      if (placementControl) {placementControl.remove();placementControl = null;}
      if (adding) {
        map.closePopup();
        placementControl = L.control({position:'bottomleft'});
        placementControl.onAdd = () => {
          const box = el('div','','poi-placement-control');
          const msg = el('span','Pulsa en el mapa para situar el POI');msg.setAttribute('role','status');
          const cancel = el('button','Cancelar');cancel.type='button';cancel.onclick=()=>setAdding(false);
          box.append(msg,cancel);L.DomEvent.disableClickPropagation(box);L.DomEvent.disableScrollPropagation(box);return box;
        };
        placementControl.addTo(map);
        status('Pulsa sobre el mapa para situar el punto.');
      } else {status('');}
    }
    let drawVersion = 0;
    let directionPoints = [];
    const mobile = matchMedia('(max-width:980px)');
    const main = document.querySelector('main');
    let pendingBounds = null, routeBounds = null, lastFrameKey=null;
    function frameBounds(bounds, initial=false){map.stop();map.fitBounds(bounds,{padding:[24,24],maxZoom:17,animate:!initial&&!matchMedia('(prefers-reduced-motion: reduce)').matches,duration:.35});}
    let speedTrack = [], speedTrackId = '', speedRequest = null, smoothProfile = [];
    const profileRequests=new Map();
    function getProfile(id){if(!profileRequests.has(id)){const req=api(`/api/routes/${id}/elevation`).then(decodeProfile).finally(()=>profileRequests.delete(id));profileRequests.set(id,req);}return profileRequests.get(id);}
    let bikeMapColor=false;try{bikeMapColor=localStorage.getItem('ciclorutas.track.bike')==='true'}catch(_){}
    let colorBySpeed = false;try{colorBySpeed=localStorage.getItem('ciclorutas.track.speed')==='true'}catch(_){}
    let speedScale='absolute';try{const v=localStorage.getItem('ciclorutas.track.scale');if(['absolute','relative','grade','hr','cad','alt'].includes(v))speedScale=v;}catch(_){}
    let kmMarks=false;try{kmMarks=localStorage.getItem('ciclorutas.track.km')==='true'}catch(_){}
    const kmLayer=L.layerGroup().addTo(map);
    const profilePane=map.createPane('profileCursorPane');profilePane.style.zIndex='450';profilePane.style.pointerEvents='none';
    const profileRenderer=L.svg({pane:'profileCursorPane'});
    const recordRenderer=L.canvas({pane:'profileCursorPane',padding:.3});
    function kmIcon(a,b,km){
      const v=map.project(L.latLng(b)).subtract(map.project(L.latLng(a)));const len=Math.hypot(v.x,v.y);
      let nx=len?-v.y/len:0,ny=len?v.x/len:-1;
      if(ny>0.01||(Math.abs(ny)<=0.01&&nx<0)){nx=-nx;ny=-ny;}
      // The label's bounding rectangle stays clear of the local track tangent.
      const reach=23*Math.abs(nx)+10*Math.abs(ny)+11;
      const x=nx*reach,y=ny*reach,angle=Math.atan2(ny,nx)*180/Math.PI;
      const edge=Math.min(Math.abs(nx)>1e-6?23/Math.abs(nx):Infinity,Math.abs(ny)>1e-6?10/Math.abs(ny):Infinity);
      const leader=Math.max(5,reach-edge);
      return L.divIcon({className:'km-marker',iconSize:[0,0],iconAnchor:[0,0],html:`<span class="km-leader" style="width:${leader}px;transform:rotate(${angle}deg)"></span><span class="km-label" style="left:${x}px;top:${y}px">${km} km</span>`});
    }
    const metricModes={grade:{title:'Pendiente · %',limits:[-3,0,3],colors:['#2563eb','#18a6bb','#f0b429','#e34b38']},hr:{title:'Frecuencia cardíaca · ppm',limits:[100,130,160]},cad:{title:'Cadencia · rpm',limits:[50,70,90]},alt:{title:'Altitud · m',relative:true}};
    function trackValues(){if(speedScale==='grade'){let l=0,r=0;return speedTrack.map((p,i)=>{while(l<i&&speedTrack[l][6]<p[6]-25)l++;while(r<speedTrack.length-1&&speedTrack[r][6]<p[6]+25)r++;const a=speedTrack[l],b=speedTrack[r],d=b[6]-a[6];return d>=20&&Number.isFinite(a[3])&&Number.isFinite(b[3])?100*(b[3]-a[3])/d:null;});}const idx={hr:4,cad:5,alt:3}[speedScale];return idx===undefined?smooth(speedTrack,1,2):smooth(speedTrack,idx,2);}
    function drawKmMarks(){kmLayer.clearLayers();if(!kmMarks||all||trash||speedTrackId!==selected)return;let next=5000;const useFit=speedTrack.every((p,i)=>Number.isFinite(p[7])&&(!i||p[7]>=speedTrack[i-1][7]))&&speedTrack.at(-1)?.[7]>0;const k=useFit?7:6;for(let i=1;i<speedTrack.length;i++){const a=speedTrack[i-1],b=speedTrack[i];while(next<=b[k]&&b[k]>a[k]){const t=Math.max(0,(next-a[k])/(b[k]-a[k]));const pos=a[0].map((v,j)=>v+t*(b[0][j]-v));L.marker(pos,{interactive:false,icon:kmIcon(a[0],b[0],next/1000)}).addTo(kmLayer);next+=5000;}}}
    const speedLayer=L.layerGroup().addTo(map);
    const speedPane=map.createPane('speedTrackPane');
    speedPane.style.zIndex='410';
    speedPane.style.pointerEvents='none';
    const speedRenderer=L.canvas({padding:0.3,pane:'speedTrackPane'});
    const bands=[['#2563eb','0–10'],['#18a6bb','10–20'],['#f0b429','20–30'],['#e34b38','30+']];
    function smooth(rows, valueIndex, timeIndex, halfWindow=2.5){
      return rows.map((row,i)=>{const v=row[valueIndex],t=row[timeIndex];if(!Number.isFinite(v)||!Number.isFinite(t))return v;
        let sum=v,n=1;for(const dir of [-1,1])for(let j=i+dir;j>=0&&j<rows.length;j+=dir){const q=rows[j],dt=q[timeIndex];if(!Number.isFinite(dt)||Math.abs(dt-t)>halfWindow||!Number.isFinite(q[valueIndex]))break;sum+=q[valueIndex];n++;}return sum/n;});
    }
    function speedThresholds(values,relative){
      if(!relative)return [10,20,30];
      let lo=Infinity,hi=-Infinity;for(const v of values)if(Number.isFinite(v)){lo=Math.min(lo,v);hi=Math.max(hi,v);}
      if(!Number.isFinite(lo))return [10,20,30];
      if(hi===lo)return [lo-1,lo,lo+1];
      return [lo+(hi-lo)/4,lo+(hi-lo)/2,lo+3*(hi-lo)/4];
    }
    function speedColor(v,limits){return !Number.isFinite(v)?'#8b9297':bands[v<limits[0]?0:v<limits[1]?1:v<limits[2]?2:3][0];}
    function renderSpeedKey(limits,values){
      keyNode.replaceChildren();keyNode.textContent=speedScale==='relative'?'Velocidad relativa · km/h':'Velocidad absoluta · km/h';
      let lo=Infinity,hi=-Infinity;for(const v of values)if(Number.isFinite(v)){lo=Math.min(lo,v);hi=Math.max(hi,v);}
      const f=v=>v.toLocaleString('es-ES',{maximumFractionDigits:2});
      const labels=speedScale==='relative'?[`< ${f(limits[0])}`,`${f(limits[0])}–${f(limits[1])}`,`${f(limits[1])}–${f(limits[2])}`,`≥ ${f(limits[2])}`]:bands.map(b=>b[1]);
      const row=el('div');for(const [color,label] of [...bands.map((b,i)=>[b[0],labels[i]]),['#8b9297','Sin dato']]){const span=el('span');const i=el('i');i.style.background=color;span.append(i,document.createTextNode(label));row.append(span);}keyNode.append(row);
      if(speedScale==='relative'&&Number.isFinite(lo)){const range=el('div',`Rango de la ruta: ${f(lo)}–${f(hi)} km/h`);keyNode.append(range);}
    }
    function drawOutline(coords,weight,colored=false){L.polyline(coords,{renderer:colored?speedRenderer:outlineRenderer,pane:colored?'speedTrackPane':'overlayPane',color:'#111',weight:weight+1.4,opacity:1,interactive:false,smoothFactor:0,lineCap:'round',lineJoin:'round'}).addTo(colored?speedLayer:outlines);}
    function speedStrokeWeight(){return highContrastMap()?5.2:4.8;}
    const toolControl=L.control({position:'topright'});let modeButton,fitButton,speedMenu;
    function syncSpeedMenu(){if(!speedMenu)return;for(const b of speedMenu.querySelectorAll('button')){b.hidden=b.dataset.mode==='bike'?(!all||!Bikes.has()):all&&b.dataset.mode!=='off';b.setAttribute('aria-checked',String(b.dataset.mode===(all?(bikeMapColor?'bike':'off'):(colorBySpeed?speedScale:'off'))));}speedMenu.querySelector('.km-option').hidden=all;}
    toolControl.onAdd=()=>{const box=L.DomUtil.create('div','track-tools');
      const picker=L.DomUtil.create('div','speed-picker',box);modeButton=el('button','Trazado ▾');modeButton.type='button';modeButton.setAttribute('aria-expanded','false');modeButton.setAttribute('aria-controls','speed-options');picker.append(modeButton);
      speedMenu=L.DomUtil.create('div','speed-picker-menu',picker);speedMenu.id='speed-options';speedMenu.hidden=true;speedMenu.setAttribute('role','menu');
      function open(v){speedMenu.hidden=!v;modeButton.setAttribute('aria-expanded',String(v));}
      modeButton.onclick=()=>open(speedMenu.hidden);
      picker.addEventListener('pointerenter',e=>{if(!modeButton.disabled&&e.pointerType!=='touch'&&!e.buttons)open(true)});
      picker.addEventListener('pointerleave',e=>{if(e.pointerType!=='touch')open(false)});
      picker.addEventListener('keydown',e=>{if(e.key==='Escape'){open(false);modeButton.focus()}});
      document.addEventListener('pointerdown',e=>{if(!picker.contains(e.target))open(false)});
      for(const [value,label] of [['off','Uniforme'],['absolute','Velocidad absoluta'],['relative','Velocidad relativa'],['grade','Pendiente'],['hr','Frecuencia cardíaca'],['cad','Cadencia'],['alt','Altitud'],['bike','Por bicicleta']]){const b=el('button',label);b.type='button';b.dataset.mode=value;b.setAttribute('role','menuitemradio');b.onclick=()=>{if(all){bikeMapColor=value==='bike';try{localStorage.setItem('ciclorutas.track.bike',String(bikeMapColor))}catch(_){}open(false);updateSpeedTrack();return;}colorBySpeed=value!=='off';if(colorBySpeed)speedScale=value;try{localStorage.setItem('ciclorutas.track.speed',String(colorBySpeed));localStorage.setItem('ciclorutas.track.scale',speedScale)}catch(_){}open(false);updateSpeedTrack();};speedMenu.append(b);}
      const kmLabel=el('label','','km-option');const kmCheck=document.createElement('input');kmCheck.type='checkbox';kmCheck.checked=kmMarks;kmCheck.onchange=()=>{kmMarks=kmCheck.checked;try{localStorage.setItem('ciclorutas.track.km',String(kmMarks))}catch(_){}updateSpeedTrack();};kmLabel.append(kmCheck,document.createTextNode(' Marcas cada 5 km'));speedMenu.append(kmLabel);
      syncSpeedMenu();fitButton=el('button','Encuadrar');fitButton.type='button';fitButton.title='Volver a encuadrar la ruta completa';fitButton.onclick=()=>{const bounds=plannerActive&&exploreBounds?.isValid()?exploreBounds:routeBounds;if(bounds?.isValid())frameBounds(bounds);};box.append(fitButton,mapPicker.onAdd());L.DomEvent.disableClickPropagation(box);L.DomEvent.disableScrollPropagation(box);return box;};toolControl.addTo(map);
    const keyControl=L.control({position:'bottomright'});let keyNode;
    keyControl.onAdd=()=>{keyNode=L.DomUtil.create('div','speed-key');keyNode.textContent='Velocidad · km/h';const row=el('div');for(const [color,label] of [...bands,['#8b9297','Sin dato']]){const span=el('span');const i=el('i');i.style.background=color;span.append(i,document.createTextNode(label));row.append(span);}keyNode.append(row);keyNode.hidden=true;return keyNode;};keyControl.addTo(map);
    const heatControl=L.control({position:'bottomright'});let heatKey,heatInfo,heatGradient,heatScopeCheck;
    heatControl.onAdd=()=>{
      heatKey=L.DomUtil.create('div','speed-key heat-key');heatKey.hidden=true;
      heatInfo=el('span');heatGradient=el('div','','heat-gradient');heatGradient.append(el('span','Menos'),el('i'),el('span','Más'));
      const label=el('label','Opacidad ','heat-opacity'),slider=document.createElement('input'),value=el('output',heatOpacity+' %');slider.type='range';slider.min=10;slider.max=100;slider.step=5;slider.value=heatOpacity;slider.setAttribute('aria-label','Opacidad del mapa de calor');
      slider.oninput=()=>{heatOpacity=Heat.opacity(slider.value);value.textContent=heatOpacity+' %';heatPane.style.opacity=String(heatOpacity/100);writeMapPref('ciclorutas.heat.opacity',String(heatOpacity));};label.append(slider,value);
      const scope=el('label','','heat-scope');heatScopeCheck=document.createElement('input');heatScopeCheck.type='checkbox';heatScopeCheck.onchange=()=>{heatStatsScope=heatScopeCheck.checked;draw().catch(e=>status(e.message,true));};scope.append(heatScopeCheck,document.createTextNode('Usar filtros de'));const statsLink=el('button','Estadísticas','heat-stats-link');statsLink.type='button';statsLink.onclick=()=>{$('statsToggle').click();};const poiScope=el('label','','heat-scope'),poiCheck=el('input');poiCheck.type='checkbox';poiCheck.checked=heatPois;poiCheck.onchange=()=>{heatPois=poiCheck.checked;writeMapPref('ciclorutas.heat.pois',String(heatPois));map.closePopup();renderPoiMarkers();};poiScope.append(poiCheck,document.createTextNode('Mostrar puntos de interés'));const scopeRow=el('div','','heat-scope-row');scopeRow.append(scope,statsLink);
      heatKey.append(heatInfo,heatGradient,label,scopeRow,poiScope);L.DomEvent.disableClickPropagation(heatKey);L.DomEvent.disableScrollPropagation(heatKey);return heatKey;
    };heatControl.addTo(map);
    map.on('zoomend',drawHeat);
    function updateSpeedTrack(){
      if(terrain?.active())queueMicrotask(()=>terrain?.update());
      if(plannerActive){plannerLayer.eachLayer(l=>{if(l.options.plannedSelected)l.setStyle({color:Ciclorutas.Terrain3D.routeColor(baseName)});});modeButton.disabled=true;fitButton.disabled=!routeBounds?.isValid();return;}
      const enabled=colorBySpeed&&!all&&!trash&&!!selected;modeButton.disabled=trash||(all?(heatMode||!Bikes.has()):!selected);modeButton.setAttribute('aria-pressed',String(enabled||(all&&!heatMode&&bikeMapColor&&!trash)));fitButton.disabled=!routeBounds?.isValid();syncSpeedMenu();if(modeButton.disabled){speedMenu.hidden=true;modeButton.setAttribute('aria-expanded','false');}
      speedLayer.clearLayers();outlines.clearLayers();keyNode.hidden=true;
      if(all&&heatMode&&!trash){tracks.eachLayer(line=>line.setStyle({opacity:0}));drawHeat();return;}
      heatLayer.clearLayers();heatKey.hidden=true;heatData=null;heatRequestedSize=null;
      tracks.eachLayer(line=>{applyTrackStyle(line);drawOutline(line.getLatLngs(),routeStyle().weight);line.bringToFront();});
      drawKmMarks();
      if(!enabled&&!kmMarks)return;
      if(all||trash||!selected)return;
      if(speedTrackId!==selected){fetchTrack(selected,drawVersion);return;}
      if(!enabled)return;
      const vs=trackValues(),metric=metricModes[speedScale];
      if(speedTrack.length<2||!vs.some(Number.isFinite)){modeButton.title='No hay datos para este modo';keyNode.textContent='Sin datos para '+(metric?.title||'velocidad');keyNode.hidden=false;return;}modeButton.title='Color del trazado';
      const limits=metric?.limits||speedThresholds(vs,speedScale==='relative'||!!metric?.relative);
      if(metric){keyNode.replaceChildren();keyNode.textContent=metric.title;const row=el('div');const f=v=>Number(v.toFixed(1)).toLocaleString('es-ES');const labels=[`< ${f(limits[0])}`,`${f(limits[0])}–${f(limits[1])}`,`${f(limits[1])}–${f(limits[2])}`,`≥ ${f(limits[2])}`,'Sin dato'];for(let i=0;i<5;i++){const span=el('span'),sw=el('i');sw.style.background=i===4?'#8b9297':bands[i][0];span.append(sw,document.createTextNode(labels[i]));row.append(span);}keyNode.append(row);}else renderSpeedKey(limits,vs);
      // Draw the border first in the SAME canvas as the colored segments.
      // Independent SVG and Canvas surfaces can repaint at different zoom frames.
      outlines.clearLayers();drawOutline(speedTrack.map(p=>p[0]),speedStrokeWeight(),true);
      let group=[],color=null;
      function flush(){if(group.length>1)L.polyline(group,{renderer:speedRenderer,pane:'speedTrackPane',color,weight:speedStrokeWeight(),opacity:1,interactive:false,smoothFactor:0,lineCap:'round',lineJoin:'round'}).addTo(speedLayer);}
      for(let i=1;i<speedTrack.length;i++){const a=speedTrack[i-1],b=speedTrack[i];const c=speedColor(Number.isFinite(vs[i-1])&&Number.isFinite(vs[i])?(vs[i-1]+vs[i])/2:null,limits);if(c!==color){flush();group=[a[0]];color=c;}group.push(b[0]);}flush();tracks.eachLayer(line=>{line.setStyle({opacity:0});line.getElement()?.classList.remove('satellite-track');});keyNode.hidden=false;
    }
    async function fetchTrack(id,version){if(plannerActive||!id||speedRequest===version)return;speedRequest=version;try{const d=await getProfile(id);if(version!==drawVersion||selected!==id)return;speedTrack=d.track||[];speedTrackId=id;updateSpeedTrack();paintTelemetry();}catch(e){if(version===drawVersion)status('No se pudo cargar la velocidad: '+e.message,true);}finally{if(speedRequest===version)speedRequest=null;}}
    const grip=document.querySelector('.profile-grip'),panel=document.querySelector('.elevation-panel');
    function setHeight(h){main.style.setProperty('--profile-height',Math.max(125,Math.min(main.clientHeight*.65,h))+'px');map.invalidateSize({pan:false});paintProfile();}
    let savedHeight;try{savedHeight=Number(localStorage.getItem('ciclorutas.profile.height'))}catch(_){}if(savedHeight>0)requestAnimationFrame(()=>setHeight(savedHeight));
    grip.addEventListener('pointerdown',e=>{e.preventDefault();grip.setPointerCapture(e.pointerId);const y=e.clientY,h=panel.offsetHeight;const move=ev=>setHeight(h+y-ev.clientY);const end=()=>{grip.removeEventListener('pointermove',move);grip.removeEventListener('pointerup',end);grip.removeEventListener('pointercancel',end);try{localStorage.setItem('ciclorutas.profile.height',String(panel.offsetHeight))}catch(_){}};grip.addEventListener('pointermove',move);grip.addEventListener('pointerup',end);grip.addEventListener('pointercancel',end);});
    let profile = [], profileRoute = '', profileSource = '', profileMarker = null, profileHover = null, profileMessage = 'Selecciona una ruta';
    const canvas = $('elevationChart');
    const profileDialog=$('profileDialog'),profileExpand=$('profileExpand');
    const profileHome=document.createComment('profile home');
    panel.before(profileHome);
    function updateProfileExpand(open){
      const label=open?'Cerrar perfil ampliado':'Ampliar perfil';
      profileExpand.setAttribute('aria-label',label);profileExpand.title=label;
      profileExpand.setAttribute('aria-expanded',String(open));
      profileExpand.querySelector('path').setAttribute('d',open?'M3 8h5V3m13 5h-5V3M8 21v-5H3m13 5v-5h5':'M8 3H3v5m13-5h5v5M3 16v5h5m13-5v5h-5');
    }
    profileExpand.addEventListener('click',()=>{
      if(profileDialog.open){profileDialog.close();return;}
      profileDialog.append(panel);updateProfileExpand(true);profileDialog.showModal();
      profileExpand.focus({preventScroll:true});requestAnimationFrame(paintProfile);
    });
    profileDialog.addEventListener('close',()=>{
      profileHome.after(panel);updateProfileExpand(false);
      profileExpand.focus({preventScroll:true});
      requestAnimationFrame(()=>{map.invalidateSize({pan:false});paintProfile();});
    });
    profileDialog.addEventListener('keydown',e=>{if(e.key==='Escape')e.stopPropagation();});
    const speedToggle=$('showSpeed');
    try{speedToggle.checked=localStorage.getItem('ciclorutas.profile.speed')!=='false'}catch(_){}
    speedToggle.addEventListener('change',()=>{try{localStorage.setItem('ciclorutas.profile.speed',String(speedToggle.checked))}catch(_){}paintProfile()});
    function speedVisible(){return speedToggle.checked && profile.some(p=>Number.isFinite(p[3]));}
    const extras=[{id:'showHR',index:5,color:'#b83d48',unit:'ppm',step:20},{id:'showCad',index:6,color:'#a16a15',unit:'rpm',step:20},{id:'showTemp',index:7,color:'#e87924',unit:'°C',step:5}];
    for(const e of extras){const b=$(e.id);try{b.checked=localStorage.getItem('ciclorutas.profile.'+e.id)==='true'}catch(_){}b.onchange=()=>{try{localStorage.setItem('ciclorutas.profile.'+e.id,String(b.checked))}catch(_){}paintProfile();};}
    function visibleExtras(){return extras.filter(e=>$(e.id).checked&&profile.some(p=>Number.isFinite(p[e.index])));}
    function profileRight(w){if(w<600)return w-12;return w-12-(speedVisible()?35:0)-visibleExtras().length*35;}
    function clearProfileMarker(){terrain?.locate(null);if(profileMarker){map.removeLayer(profileMarker);profileMarker=null;}}
    let plotCache=null;
    function plotIndices(width){
      const n=profile.length, step=Math.max(1,Math.ceil(n/Math.max(1,width)));
      if(plotCache?.profile===profile&&plotCache.step===step)return plotCache.indices;
      const ids=new Set([0,n-1]);
      for(let a=0;a<n;a+=step){const b=Math.min(n,a+step);ids.add(a);ids.add(b-1);for(const k of [1,3,5,6,7]){let lo=-1,hi=-1;for(let i=a;i<b;i++){const v=k===3?smoothProfile[i]:profile[i][k];if(!Number.isFinite(v)){if(i===a||Number.isFinite(k===3?smoothProfile[i-1]:profile[i-1][k]))ids.add(i);continue;}if(i>a&&!Number.isFinite(k===3?smoothProfile[i-1]:profile[i-1][k]))ids.add(i);const at=j=>k===3?smoothProfile[j]:profile[j][k];if(lo<0||v<at(lo))lo=i;if(hi<0||v>at(hi))hi=i;}if(lo>=0)ids.add(lo);if(hi>=0)ids.add(hi);}}
      const indices=[...ids].sort((a,b)=>a-b);plotCache={profile,step,indices};return indices;
    }
    function clearRecordHighlight(){if(recordLayer){map.removeLayer(recordLayer);recordLayer=null;}recordInterval=null;}
    async function openRecord(id,interval){
      if(plannerActive)return;clearRecordHighlight();if(!list.some(r=>r.id===id))return;
      $('bikeFilter').value='';$('filterYear').value='';$('filterMonth').value='';$('search').value='';calendarDay=null;calendarMonthFilter=false;selected=id;all=false;heatMode=false;if(mobile.matches)showView('map');
      await draw();const version=drawVersion;if(plannerActive||!interval||!Number.isFinite(interval.epoch)||selected!==id)return;
      const a=interval.epoch+interval.start_t,b=interval.epoch+interval.end_t;
      const decoded=await getProfile(id);if(version!==drawVersion||selected!==id)return;
      const timed=decoded.track.filter(p=>Number.isFinite(p[2]));
      function pointAt(t){for(let i=0;i<timed.length;i++){const p=timed[i];if(p[2]===t)return p[0];if(i&&timed[i-1][2]<t&&t<p[2]){const q=timed[i-1],f=(t-q[2])/(p[2]-q[2]);return [q[0][0]+f*(p[0][0]-q[0][0]),q[0][1]+f*((p[0][1]-q[0][1]+540)%360-180)];}}return null;}
      const coords=[pointAt(a),...timed.filter(p=>p[2]>a&&p[2]<b).map(p=>p[0]),pointAt(b)].filter(Boolean);
      if(coords.length>1){recordLayer=L.featureGroup().addTo(map);L.polyline(coords,{pane:'profileCursorPane',renderer:recordRenderer,color:'#e4a126',weight:7,opacity:.9,interactive:false}).addTo(recordLayer);
        for(const [t,label,m,color,dir] of [[a,'Inicio',interval.start_m,'#258552','top'],[b,'Fin',interval.end_m,'#b84444','bottom']]){const pt=pointAt(t);if(!pt)continue;const marker=L.circleMarker(pt,{pane:'profileCursorPane',renderer:profileRenderer,radius:7,color:'#fff',weight:2,fillColor:color,fillOpacity:1,interactive:false}).addTo(recordLayer);const text=el('span',label+(Number.isFinite(m)?' · km '+(m/1000).toLocaleString('es-ES',{minimumFractionDigits:2,maximumFractionDigits:2}):''));marker.bindTooltip(text,{permanent:true,direction:dir,offset:[0,dir==='top'?-8:8],className:'record-end-label',interactive:false});}
        map.fitBounds(recordLayer.getBounds(),{padding:[40,40]});}
      recordInterval={a,b};paintProfile();
    }
    function openRecordGroup(ids,title='Actividades del récord'){const root=$('recordReaderContent');root.replaceChildren();$('recordReaderTitle').textContent=title;for(const r of list.filter(r=>ids.includes(r.id))){const b=el('button',(r.name||r.filename)+' · '+fmtDate(r),'history-badge-detail');b.type='button';b.onclick=()=>{$('recordReader').close();openRecord(r.id).catch(e=>status(e.message,true));};root.append(b);}$('recordReader').showModal();}
    function paintProfile(){
      const w=canvas.clientWidth,h=canvas.clientHeight;if(!w||!h)return;
      const dpr=window.devicePixelRatio||1;canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);
      const ctx=canvas.getContext('2d');ctx.scale(dpr,dpr);ctx.font='10px system-ui';const css=getComputedStyle(document.documentElement);const ink=name=>css.getPropertyValue(name).trim();ctx.fillStyle=ink('--muted');
      $('elevationInfo').textContent=profileMessage;
      if(profile.length<2){ctx.fillText(profileMessage,12,24);return;}
      const l=44,r=profileRight(w),t=10,b=h-20;if(r<=l||b<=t)return;
      const maxD=profile[profile.length-1][0]||1;const plot=plannerActive?[]:plotIndices(r-l);
      let lo=Infinity,hi=-Infinity;for(const p of profile){if(!plannerActive||Number.isFinite(p[1])){lo=Math.min(lo,p[1]);hi=Math.max(hi,p[1]);}}if(!Number.isFinite(lo)||!Number.isFinite(hi)){ctx.fillText(profileMessage,12,24);return;}if(hi-lo<10){const mid=(hi+lo)/2;lo=mid-5;hi=mid+5;}
      const x=d=>l+d/maxD*(r-l),y=a=>b-(a-lo)/(hi-lo)*(b-t);
      if(recordInterval){const timed=profile.filter(p=>Number.isFinite(p[4])&&Number.isFinite(p[0]));const distAt=ts=>{for(let i=0;i<timed.length;i++){const p=timed[i];if(p[4]===ts)return p[0];if(i&&timed[i-1][4]<ts&&ts<p[4]){const q=timed[i-1];return q[0]+(p[0]-q[0])*(ts-q[4])/(p[4]-q[4]);}}return null;};const start=distAt(recordInterval.a),end=distAt(recordInterval.b);if(Number.isFinite(start)&&Number.isFinite(end)&&end>=start){ctx.fillStyle='rgba(228,161,38,.22)';ctx.fillRect(x(start),t,Math.max(2,x(end)-x(start)),b-t);}}
      ctx.strokeStyle=ink('--line');ctx.lineWidth=1;for(let i=0;i<=3;i++){const a=lo+(hi-lo)*i/3,yy=y(a);ctx.beginPath();ctx.moveTo(l,yy);ctx.lineTo(r,yy);ctx.stroke();ctx.fillText(Math.round(a)+' m',2,yy+3);}
      for(let i=0;i<=4;i++){const d=maxD*i/4;ctx.textAlign=i===4?'right':i===0?'left':'center';ctx.fillText((d/1000).toLocaleString('es-ES',{maximumFractionDigits:1})+' km',x(d),h-4);}ctx.textAlign='left';
      if(plannerActive){ctx.beginPath();let pen=false;for(const p of profile){if(p[8])pen=false;if(!Number.isFinite(p[1])){pen=false;continue;}if(pen)ctx.lineTo(x(p[0]),y(p[1]));else ctx.moveTo(x(p[0]),y(p[1]));pen=true;}ctx.strokeStyle=ink('--profile-alt');ctx.lineWidth=1.6;ctx.stroke();}else{ctx.beginPath();ctx.moveTo(x(profile[0][0]),b);for(const i of plot){const p=profile[i];ctx.lineTo(x(p[0]),y(p[1]));}ctx.lineTo(x(profile.at(-1)[0]),b);ctx.closePath();const fill=ctx.createLinearGradient(0,t,0,b);fill.addColorStop(0,ink('--profile-fill'));fill.addColorStop(1,'transparent');ctx.fillStyle=fill;ctx.fill();ctx.beginPath();plot.forEach((j,i)=>{const p=profile[j];i?ctx.lineTo(x(p[0]),y(p[1])):ctx.moveTo(x(p[0]),y(p[1]));});ctx.strokeStyle=ink('--profile-alt');ctx.lineWidth=1.6;ctx.stroke();}
      if(speedVisible()){
        let maxSpeed=0;for(const p of profile)if(Number.isFinite(p[3]))maxSpeed=Math.max(maxSpeed,p[3]);
        maxSpeed=Math.max(10,Math.ceil(maxSpeed/10)*10);
        const sy=v=>b-v/maxSpeed*(b-t);
        ctx.fillStyle=ink('--profile-speed');ctx.textAlign='left';
        if(w>=600)for(let i=0;i<=3;i++){const v=maxSpeed*i/3;ctx.fillText(Math.round(v)+'',r+5,sy(v)+3);}
        if(w>=600)ctx.fillText('km/h',r+5,b+15);
        ctx.beginPath();let pen=false;
        for(const i of plot){const p=profile[i],v=smoothProfile[i];if(!Number.isFinite(v)){pen=false;continue;}if(pen)ctx.lineTo(x(p[0]),sy(v));else ctx.moveTo(x(p[0]),sy(v));pen=true;}
        ctx.strokeStyle=ink('--profile-speed');ctx.lineWidth=1.0;ctx.globalAlpha=.7;ctx.stroke();ctx.globalAlpha=1;
        if(profileHover!==null && Number.isFinite(profile[profileHover][3])){const p=profile[profileHover];ctx.beginPath();ctx.arc(x(p[0]),sy(smoothProfile[profileHover]),3,0,Math.PI*2);ctx.fill();}
      }
      let axisOffset=speedVisible()?35:0;
      for(const e of visibleExtras()){
        const vals=profile.map(p=>p[e.index]).filter(Number.isFinite);const isTemp=e.id==='showTemp';let min=isTemp?Math.floor(vals.reduce((a,b)=>Math.min(a,b),Infinity)/e.step)*e.step:0;let max=isTemp?Math.ceil(vals.reduce((a,b)=>Math.max(a,b),-Infinity)/e.step)*e.step:Math.max(e.step,Math.ceil(vals.reduce((a,b)=>Math.max(a,b),0)/e.step)*e.step);if(max-min<e.step){min-=isTemp?e.step:0;max+=e.step;}const yy=v=>b-(v-min)/(max-min)*(b-t);
        ctx.fillStyle=ink(e.id==='showTemp'?'--profile-temp':e.id==='showHR'?'--profile-hr':'--profile-cad');ctx.textAlign='left';if(w>=600){for(let i=0;i<=3;i++)ctx.fillText(Math.round(min+(max-min)*i/3),r+5+axisOffset,yy(min+(max-min)*i/3)+3);ctx.fillText(e.unit,r+5+axisOffset,b+15);}
        ctx.beginPath();let pen=false;for(const i of plot){const p=profile[i],v=p[e.index];if(!Number.isFinite(v)){pen=false;continue;}if(pen)ctx.lineTo(x(p[0]),yy(v));else ctx.moveTo(x(p[0]),yy(v));pen=true;}ctx.strokeStyle=ink(e.id==='showTemp'?'--profile-temp':e.id==='showHR'?'--profile-hr':'--profile-cad');ctx.lineWidth=isTemp?1.7:1;ctx.stroke();if(isTemp){for(const i of plot){const p=profile[i];if(Number.isFinite(p[e.index])&&(!Number.isFinite(profile[i-1]?.[e.index])||!Number.isFinite(profile[i+1]?.[e.index]))){ctx.beginPath();ctx.arc(x(p[0]),yy(p[e.index]),2.3,0,Math.PI*2);ctx.fill();}}}axisOffset+=35;
      }
      if(profileHover!==null){const p=profile[profileHover];ctx.strokeStyle=ink('--profile-hover');ctx.beginPath();ctx.moveTo(x(p[0]),t);ctx.lineTo(x(p[0]),b);ctx.stroke();ctx.fillStyle=ink('--profile-hover');ctx.beginPath();if(Number.isFinite(p[1])){ctx.arc(x(p[0]),y(p[1]),3.5,0,Math.PI*2);ctx.fill();}$('elevationInfo').textContent=(p[0]/1000).toFixed(2).replace('.',',')+' km · '+(Number.isFinite(p[1])?Math.round(p[1])+' m':'Sin altura')+(Number.isFinite(p[3])?' · '+p[3].toLocaleString('es-ES',{maximumFractionDigits:1})+' km/h':'')+extras.filter(e=>Number.isFinite(p[e.index])).map(e=>' · '+Math.round(p[e.index])+' '+e.unit).join('');}
    }
    function locateProfilePoint(e){if(profile.length<2)return;const rect=canvas.getBoundingClientRect();const target=Math.max(0,Math.min(1,(e.clientX-rect.left-44)/Math.max(1,profileRight(rect.width)-44)))*profile.at(-1)[0];let lo=0,hi=profile.length-1;while(lo<hi){const m=(lo+hi)>>1;if(profile[m][0]<target)lo=m+1;else hi=m;}if(lo>0&&Math.abs(profile[lo-1][0]-target)<Math.abs(profile[lo][0]-target))lo--;profileHover=lo;const p=profile[lo];if(p[2])telemetryAt({lat:p[2][0],lng:p[2][1]},p[4]);clearProfileMarker();if(profile[lo][2])terrain?.locate(profile[lo][2]);if(profile[lo][2])profileMarker=L.circleMarker(profile[lo][2],{pane:'profileCursorPane',renderer:profileRenderer,radius:7,color:'#202522',weight:1.3,fillColor:'#fff',fillOpacity:1,interactive:false}).addTo(map);paintProfile();}
    canvas.addEventListener('pointermove',locateProfilePoint);
    canvas.addEventListener('pointerdown',locateProfilePoint);
    canvas.addEventListener('pointerleave',()=>{profileHover=null;clearProfileMarker();paintProfile();});
    new ResizeObserver(paintProfile).observe(canvas);
    const themeToggle=$('themeToggle');
    let themeChoice=readMapPref('ciclorutas.theme')||'auto';if(!['auto','light','dark'].includes(themeChoice))themeChoice='auto';
    const systemTheme=matchMedia('(prefers-color-scheme: dark)');
    function saveTheme(){try{writeMapPref('ciclorutas.theme',themeChoice)}catch(_){}}
    function applyTheme(){
      const dark=themeChoice==='dark'||(themeChoice==='auto'&&systemTheme.matches);document.documentElement.dataset.theme=dark?'dark':'light';
      document.querySelector('meta[name="theme-color"]').content=dark?'#102b22':'#153c30';
      themeToggle.setAttribute('aria-label',dark?'Activar tema claro':'Activar tema oscuro');
      themeToggle.dataset.tooltip=dark?'Activar tema claro':'Activar tema oscuro';
      themeToggle.querySelector('svg').innerHTML=dark?'<path d="M20.5 14.5A9 9 0 0 1 9.5 3.5 9 9 0 1 0 20.5 14.5Z"/>':'<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l2 2m10 10 2 2M19 5l-2 2M7 17l-2 2"/>';
      paintProfile();queueMicrotask(syncThemeMap);
    }
    themeToggle.addEventListener('click',()=>{themeChoice=effectiveTheme()==='dark'?'light':'dark';saveTheme();applyTheme();globalThis.Ciclorutas.persistAppearance?.({theme:themeChoice})});
    systemTheme.addEventListener('change',()=>{if(themeChoice==='auto')applyTheme()});saveTheme();applyTheme();

    function resetProfile(message){profile=[];smoothProfile=[];profileRoute='';profileHover=null;telemetryPoint=null;paintTelemetry();clearProfileMarker();profileMessage=message;paintProfile();}
    async function loadProfile(id,version){if(plannerActive||!id)return;profileRoute=id;profileMessage='Cargando perfil…';paintProfile();try{const data=await getProfile(id);if(version!==drawVersion||profileRoute!==id)return;profile=data.samples||[];smoothProfile=smooth(profile,3,4,7.5);speedTrack=data.track||[];speedTrackId=id;updateSpeedTrack();paintTelemetry();profileSource=data.source;speedToggle.disabled=!profile.some(p=>Number.isFinite(p[3]));for(const e of extras)$(e.id).disabled=!profile.some(p=>Number.isFinite(p[e.index]));profileMessage=profile.length<2?'Sin datos de altura suficientes':(profileSource==='GPS'?'Distancia calculada por GPS':'Distancia registrada')+(mobile.matches?' · desliza el dedo sobre el perfil':' · mueve el ratón para localizar un punto');paintProfile();}catch(e){if(version===drawVersion&&profileRoute===id){profileMessage='No se pudo cargar el perfil: '+e.message;paintProfile();}}}
    function setPanel(button,visible){const name=button.dataset.panel;main.classList.toggle('hide-'+name,!visible);button.setAttribute('aria-checked',String(visible));try{localStorage.setItem('ciclorutas.panel.'+name,String(visible))}catch(_){};requestAnimationFrame(()=>{if(!mobile.matches){map.invalidateSize({pan:false});renderDirectionMarkers();paintProfile();if(!plannerActive&&name==='elevation'&&visible&&!all&&!trash&&selected&&!profile.length)loadProfile(selected,drawVersion);}});}
    for(const b of document.querySelectorAll('.desktop-layout button')){let visible=true;try{visible=localStorage.getItem('ciclorutas.panel.'+b.dataset.panel)!=='false'}catch(_){};main.classList.toggle('hide-'+b.dataset.panel,!visible);b.setAttribute('aria-checked',String(visible));b.onclick=()=>setPanel(b,b.getAttribute('aria-checked')!=='true');}

    function showView(view) {
      if (!mobile.matches && view === 'elevation') view = 'map';
      main.dataset.view = view;
      for (const b of document.querySelectorAll('.mobile-nav button')) b.setAttribute('aria-pressed', String(b.dataset.view === view));
      if (view === 'elevation') requestAnimationFrame(paintProfile);
      if (view === 'map' || !mobile.matches) requestAnimationFrame(() => {
        map.invalidateSize({pan:false});
        if (pendingBounds?.isValid()) { frameBounds(pendingBounds,true); pendingBounds = null; }
        renderDirectionMarkers();
      });
    }
    for (const b of document.querySelectorAll('.mobile-nav button')) b.onclick = () => showView(b.dataset.view);
    mobile.addEventListener('change', () => {showView(main.dataset.view);if(!plannerActive&&!mobile.matches&&!all&&!trash&&selected&&!profile.length)loadProfile(selected,drawVersion);});


    function status(message = '', isError = false) {
      $('status').textContent = message;
      $('mobileMapStatus').textContent = message;
      $('status').className = 'status' + (isError ? ' error' : '');
      $('mobileMapStatus').classList.toggle('error',isError);$('mobileMapStatus').classList.remove('success');
    }

    const monthNames=['Enero','Febrero','Marzo','Abril','Mayo','Junio','Julio','Agosto','Septiembre','Octubre','Noviembre','Diciembre'];
    let calendarDay=null, calendarMonthFilter=false;let restorePeriod=true;const nowCal=new Date();let calYear=nowCal.getFullYear(),calMonth=nowCal.getMonth();
    function periodRoutes(){const y=$('filterYear').value,m=$('filterMonth').value;return list.filter(r=>{const d=new Date(r.start_time||'');return Bikes.match(r,$('bikeFilter').value)&&(!y||d.getFullYear()===Number(y))&&(!m||d.getMonth()+1===Number(m))&&(!calendarDay||d.getDate()===calendarDay);});}
    function setupPeriods(){const y=$('filterYear'),m=$('filterMonth'),oldY=y.value,oldM=m.value;y.replaceChildren(new Option('Todos los años',''));for(const n of [...new Set(list.map(r=>new Date(r.start_time||'').getFullYear()).filter(Number.isFinite))].sort((a,b)=>b-a))y.add(new Option(n,n));if(calendarMonthFilter&&oldY&&![...y.options].some(o=>o.value===oldY))y.add(new Option(oldY,oldY));y.value=[...y.options].some(o=>o.value===oldY)?oldY:'';m.replaceChildren(new Option('Todos los meses',''));monthNames.forEach((n,i)=>m.add(new Option(n,i+1)));m.value=oldM;}
    // Statistics use only existing activity summaries.
    const S=globalThis.Ciclorutas.Statistics;
    const statMetrics={distance:['Distancia','total_distance',v=>formatDistanceKm(v)],time:['Tiempo activo','total_timer_time',v=>formatDuration(v,false).replace(/^0 h /,'')],ascent:['Desnivel positivo','total_ascent',v=>formatSimple(v,'m')],count:['Salidas',null,String]};
    function statValue(rows,k){return k==='count'?{v:rows.length,n:rows.length}:S.sum(rows,statMetrics[k][1]);}
    function metricDisplay(value){const strong=el('strong'),m=/^(.*?)(?: (km\/h|km|m|h|min|kcal|rpm|ppm|W))$/.exec(value);if(m){strong.append(document.createTextNode(m[1]+' '),el('span',m[2],'stat-unit'));}else strong.textContent=value;return strong;}
    function renderStats(){
      globalThis.Ciclorutas.Goals.render(list);
      const {r,base,rows}=S.selection(list),mode=$('statsPeriod').value,key=$('statsMetric').value,compare=$('statsCompare').checked&&r.prev,cumulative=$('statsCumulative').checked;
      const prior=compare?S.filter(base,r.prev):[],totals=$('statsTotals');totals.replaceChildren();
      for(const [k,[label,,fmt]] of Object.entries(statMetrics)){const box=el('div','','stats-total'),v=statValue(rows,k),p=statValue(prior,k);box.append(el('small',label),metricDisplay(v.v===null?'—':fmt(v.v)));if(v.n<rows.length)box.append(el('small',`${v.n}/${rows.length} con dato`));if(compare&&v.v!==null&&p.v!==null&&v.n===rows.length&&p.n===prior.length)box.append(el('small',p.v>0?`${v.v>=p.v?'+':''}${((v.v-p.v)/p.v*100).toLocaleString('es-ES',{minimumFractionDigits:1,maximumFractionDigits:1})} %`:p.v===0&&v.v===0?'Sin cambio':'Sin base anterior'));totals.append(box);}
      const t=S.summary(rows),secondary=$('statsSecondary');secondary.replaceChildren();
      const items=[['Distancia media',t.avgDistance,formatDistanceKm,t.dist.n],['Duración media',t.avgTime,v=>formatDuration(v,false).replace(/^0 h /,''),t.time.n],['Velocidad global',t.speed,formatSpeed,t.paired],['Días activos',t.days,String,rows.length],['Calorías',rows.length?t.calories.v:null,v=>formatSimple(v,'kcal'),t.calories.n]];
      for(const [k,label,unit] of [['avg_heart_rate','FC media','ppm'],['avg_cadence','Cadencia media','rpm'],['avg_power','Potencia media','W']]){const m=History.mean(rows,k);items.push([label,m?.v,v=>formatSimple(v,unit),m?.n??0,m?.weighted?'ponderada por tiempo activo':'media de resúmenes']);}
      for(const [label,v,fmt,n,method] of items){if(v==null)continue;const box=el('div','','stats-secondary-item');box.append(el('small',label),metricDisplay(v==null?'—':fmt(v)));if(n<rows.length)box.append(el('small',`${n}/${rows.length} con dato`));if(method)box.title=method;secondary.append(box);}
      $('statsScope').textContent=r.invalid?'Intervalo de fechas inválido.':`${S.countLabel(rows.length)} · ${statMetrics[key][0]}${compare?' · comparación con '+formatDateES(r.prev.a)+' – '+formatDateES(new Date(r.prev.b-1)):''}`;
      const chart=$('statsChart');chart.replaceChildren();if(!rows.length&&!prior.length){chart.append(el('div','No hay salidas en este periodo.','list-empty'));return;}
      const bins=S.bins(rows,mode,r),old=compare?S.bins(prior,mode,r.prev):[];let acc=0,oldAcc=0,known=0,oldKnown=0,missing=false,oldMissing=false;
      const data=bins.map((b,i)=>{const x=statValue(b.rows,key),y=old[i]?statValue(old[i].rows,key):null,v=x.v,p=y?.v??null;let partial=x.n<b.rows.length,priorPartial=!!y&&y.n<old[i].rows.length;if(cumulative){missing=missing||partial;oldMissing=oldMissing||priorPartial;acc+=v??0;oldAcc+=p??0;known+=x.n;oldKnown+=y?.n??0;partial=missing;priorPartial=oldMissing;}return {...b,priorRows:old[i]?.rows||[],priorKey:old[i]?.k,v:cumulative?(missing&&!known?null:acc):v,p:cumulative&&y?(oldMissing&&!oldKnown?null:oldAcc):p,partial,priorPartial};});
      const max=data.reduce((m,b)=>Math.max(m,b.v??0,b.p??0),1),fmt=statMetrics[key][2];
      if(data.some(b=>b.partial||b.priorPartial))chart.append(el('p','≥ indica un mínimo conocido: faltan datos en alguna actividad.','muted tiny'));
      if(compare)chart.append(el('p','Verde: periodo seleccionado · gris: anterior (intervalos por orden; semanas parciales pueden diferir).','muted tiny'));
      const detail=el('div',cumulative?'Selecciona un punto para consultar sus datos.':'Selecciona una columna para consultar sus datos.','stat-chart-detail');
      function show(b,previous=false){const rr=previous?b.priorRows:b.rows,v=previous?b.p:b.v,partial=previous?b.priorPartial:b.partial,k=previous?b.priorKey:b.k;detail.replaceChildren(el('strong',(previous?'Anterior · ':'')+(k?S.periodLabel(k,mode):'Sin periodo')+' · '+(v===null?'—':(partial?'≥ ':'')+fmt(v))+(cumulative?' acumulado':'')),el('span',S.countLabel(rr.length)+' en el intervalo'));if(rr.length){const go=el('button','Ver actividades');go.type='button';go.onclick=()=>{$('statsDialog').close();openRecordGroup(rr.map(x=>x.id),'Actividades del periodo');};detail.append(go);}}
      if(cumulative){
        const wrap=el('div','','stat-line-scroll'),svg=document.createElementNS('http://www.w3.org/2000/svg','svg'),NS=svg.namespaceURI,w=Math.max(280,Math.min(1100,chart.clientWidth||640)-85,data.length*48),h=190;
        svg.setAttribute('viewBox',`0 0 ${w} ${h+40}`);svg.setAttribute('class','stat-cumulative-svg');svg.style.minWidth=w+'px';svg.setAttribute('role','group');svg.setAttribute('aria-label','Evolución acumulada');
        const add=(tag,attrs,text)=>{const node=document.createElementNS(NS,tag);for(const [k,v] of Object.entries(attrs))node.setAttribute(k,v);if(text!=null)node.textContent=text;svg.append(node);return node;};const x=i=>20+(w-40)*(data.length===1?.5:i/(data.length-1)),y=v=>h-(h-12)*v/max;
        for(let i=0;i<=4;i++)add('line',{x1:0,x2:w,y1:y(max*i/4),y2:y(max*i/4),stroke:'var(--line)'});
        for(const [field,color,previous] of [['v','var(--green)',false],...(compare?[['p','var(--muted)',true]]:[])]){let path='',pen=false;data.forEach((b,i)=>{if(b[field]===null){pen=false;return;}path+=(pen?' L':' M')+x(i)+' '+y(b[field]);pen=true;});add('path',{d:path,stroke:color,fill:'none','stroke-width':2.5});data.forEach((b,i)=>{if(b[field]===null)return;const dot=add('circle',{cx:x(i),cy:y(b[field]),r:5,fill:color,stroke:'var(--panel)','stroke-width':1,tabindex:0,role:'button','aria-label':(previous?'Anterior · ':'')+S.periodLabel(previous?b.priorKey:b.k,mode)+' · '+fmt(b[field])});dot.addEventListener('click',()=>show(b,previous));dot.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();show(b,previous);}});});}
        const stride=Math.max(1,Math.ceil(data.length/Math.max(2,Math.floor(w/90))));data.forEach((b,i)=>{if(i%stride===0)add('text',{x:x(i),y:h+23,'text-anchor':i===0?'start':i===data.length-1?'end':'middle','font-size':12,fill:'var(--muted)'},S.shortPeriod(b.k,mode));});wrap.append(svg);chart.append(S.plotFrame(wrap,max,fmt),detail);
      }else{const plot=el('div','','stat-columns');for(const b of data){const group=el('div','','stat-column-group'),bars=el('div','','stat-column-bars');for(const [v,partial,previous,cls] of [[b.v,b.partial,false,''],...(compare?[[b.p,b.priorPartial,true,'stats-previous']]:[])]){const bar=el('button','','stat-column '+cls);bar.type='button';bar.style.setProperty('--bar-height',100*(v??0)/max+'%');bar.dataset.missing=String(v===null);const display=(v===null?'—':(partial?'≥ ':'')+fmt(v));bar.title=(previous?'Anterior · ':'')+S.periodLabel(previous?(b.priorKey||b.k):b.k,mode)+' · '+display;bar.setAttribute('aria-label',bar.title);bar.onclick=()=>show(b,previous);bars.append(bar);}group.append(bars,el('small',S.shortPeriod(b.k,mode)));plot.append(group);}chart.append(S.plotFrame(plot,max,fmt),detail);}
      chart.append(S.info('Los totales proceden de los resúmenes de actividad. Las medias de sensores se ponderan por tiempo activo cuando está disponible para todos los resúmenes válidos.'));
    }
    $('statsHeat').onclick=()=>{heatStatsScope=true;all=true;heatMode=true;$('statsDialog').close();if(mobile.matches)showView('map');};
    $('statsDialog').addEventListener('close',()=>{if(all&&heatMode&&!trash&&heatStatsScope)draw().catch(e=>status(e.message,true));});
    $('statsToggle').onclick=()=>{if(trash)return;$('statsDialog').showModal();History.open();};
    for(const id of ['statsPeriod','statsMetric','statsCompare','statsCumulative'])$(id).onchange=renderStats;
    $('statsBike').onchange=()=>History.refreshFilters();
    function renderTotals() {
      const root = $('totals');
      root.replaceChildren();
      if (trash) {
        root.style.display = 'none';
        return;
      }
      root.style.display = 'grid';
      const period=S.validRows(periodRoutes()); const totalRoutes = period.length;
      const distance=S.sum(period,'total_distance'),time=S.sum(period,'total_timer_time');
      const totalMeters=distance.v,totalSeconds=time.v;
      const chips = [
        ['Rutas', String(totalRoutes),'routes'],
        ['Distancia', distance.n?formatDistanceKmInt(totalMeters):'—', ''],
        ['Tiempo', time.n?formatDuration(totalSeconds, false).replace(' min',' m'):'—', '']
      ];
      for (const [label, value, extra] of chips) {
        const item = el('div', '', 'total-chip ' + extra);
        item.title = label; item.append(el('strong', value), el('small', label));
        root.append(item);
      }
    }

    const noteTooltip = document.createElement('div');
    noteTooltip.className = 'route-note-tooltip';
    noteTooltip.hidden = true;
    noteTooltip.setAttribute('role', 'tooltip');
    noteTooltip.id = 'route-note-tooltip';
    document.body.append(noteTooltip);
    let noteTimer, noteAnchor;
    const noteIconSelector = ".route-bike,.poi-flag,.pending-dot,.note-badge,[data-tooltip]";
    const overNoteIcon = node => node instanceof Element && !!node.closest(noteIconSelector);
    function hideNoteTooltip() {
      clearTimeout(noteTimer);
      if (noteAnchor) noteAnchor.removeAttribute('aria-describedby');
      noteAnchor = null;
      noteTooltip.hidden = true;
    }
    function scheduleNoteTooltip(anchor, note) {
      if ($("noteReader").open) return;
      hideNoteTooltip();
      noteAnchor = anchor;
      noteTimer = setTimeout(() => {
        if (!anchor.isConnected || noteAnchor !== anchor || globalThis.Ciclorutas.hasButtonTooltip?.()) return;
        noteTooltip.textContent = note.length > 450 ? note.slice(0, 450) + '…\nSelecciona la ruta para leer la anotación completa.' : note;
        noteTooltip.hidden = false;
        anchor.removeAttribute('title');
        anchor.setAttribute('aria-describedby', noteTooltip.id);
        const r = anchor.getBoundingClientRect();
        const w = noteTooltip.offsetWidth, h = noteTooltip.offsetHeight;
        const x = r.right + 12 + w <= innerWidth ? r.right + 12 : Math.max(12, Math.min(r.left, innerWidth - w - 12));
        const y = Math.max(12, Math.min(r.top, innerHeight - h - 12));
        noteTooltip.style.left = x + 'px';
        noteTooltip.style.top = y + 'px';
      }, 450);
    }
    document.addEventListener('ciclorutas:tooltip-priority', hideNoteTooltip);
    document.querySelector('.left').addEventListener('scroll', hideNoteTooltip, {passive:true,capture:true});
    window.addEventListener('resize', hideNoteTooltip);
    document.addEventListener('keydown', e => { if(e.key === 'Escape') hideNoteTooltip(); });
    function searchText(value){return String(value??'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();}
    function heatRoutes(){return heatStatsScope?S.selection(list).rows:filteredRoutes();}
    function filteredRoutes(){const query=searchText($('search').value.trim());return periodRoutes().filter(r=>searchText([r.name,r.filename,fmtDate(r),r.note,r.poi_search].join(' ')).includes(query)).sort(routeComparator($('sort').value));}
    if($('exportCatalogue')) $('exportCatalogue').onclick=()=>{
      $('brandOptions').hidden=true;$('brandToggle').setAttribute('aria-expanded','false');
      if(plannerActive){planner?.exportCatalogue();return;}
      if(trash){status('Sal de la papelera para exportar.',true);return;}
      globalThis.Ciclorutas.Exports.open('activities',list.filter(r=>!r.error),filteredRoutes().filter(r=>!r.error));
    };
    function syncRouteTrophy(wrapper,route){
      const button=wrapper.querySelector('.routeitem');if(!button)return;
      let trophy=wrapper.querySelector('.record-badge');const records=!trash&&showTrophies?History.badges(route.id):[];
      if(!records.length){trophy?.remove();button.classList.remove('has-record-badge');button.style.removeProperty('--record-indent');return;}
      if(!trophy){trophy=el('button','🏆','record-badge');trophy.type='button';wrapper.append(trophy);}
      const right=10+(button.classList.contains('unpersonalized')?22:0)+(button.classList.contains('has-poi-flags')?26:0)+(button.classList.contains('with-note')?30:0);
      trophy.style.right=right+'px';button.classList.add('has-record-badge');button.style.setProperty('--record-indent',(right+25)+'px');
      trophy.dataset.tooltip=records.map(r=>r.label+' · '+r.display).join(' · ');
      trophy.setAttribute('aria-label','Récords personales: '+records.length);trophy.onclick=()=>History.showBadge(route.id);
    }
    function updateRecordBadges(){const byId=new Map(list.map(r=>[r.id,r]));for(const wrapper of $('routes').querySelectorAll('.route-card')){const route=byId.get(wrapper.dataset.routeId);if(route)syncRouteTrophy(wrapper,route);}}
    function renderList() {
      hideNoteTooltip();
      syncFilterSummary();
      if(!$('routeCalendar').hidden)renderCalendar();
      renderTotals();
      const rows = filteredRoutes();
      $('routeCount').textContent = `${rows.length} de ${periodRoutes().length} rutas`;
      const container = $('routes');
      container.replaceChildren();
      if(!rows.length){const empty=el('div', '', 'list-empty');empty.append(el('strong',trash?'Papelera vacía':list.length?'No hay coincidencias':'Todavía no hay rutas'),el('p',trash?'Las rutas eliminadas aparecerán aquí.':list.length?'Prueba a cambiar la búsqueda o los filtros.':'Las próximas actividades sincronizadas aparecerán aquí.'));container.append(empty);}
      for (const route of rows) {
        const button = document.createElement('button');
        button.className = 'routeitem' + (!all && route.id === selected ? ' active' : '') + (route.personalized===false?' unpersonalized':'');
        button.type = 'button';
        const poiFlags = [];
        if (route.poi_has_photo) poiFlags.push(['camera', 'Contiene POIs con imágenes']);
        else if (route.poi_text_only) poiFlags.push(['pin', 'Contiene POIs solo de texto']);
        if (poiFlags.length) {
          button.classList.add('has-poi-flags');
          button.style.setProperty('--poi-indent', `${28 + (poiFlags.length - 1) * 24}px`);
          const flagBox = el('div', '', 'poi-flags');
          for (const [icon, tooltip] of poiFlags) {
            const flag = el('span', '', 'poi-flag'); flag.append(uiIcon(icon));
            flag.title = tooltip;
            flag.setAttribute('aria-label', tooltip);
            flagBox.append(flag);
          }
          button.append(flagBox);
        }
        const title = el('strong', route.name || route.filename);
        if (route.note && route.note.trim()) {
          title.classList.add('has-note');
          button.dataset.note = route.note;
          button.addEventListener('pointerover', e => {
            if(e.pointerType === 'touch' || e.buttons) return;
            if(overNoteIcon(e.target)) { hideNoteTooltip(); return; }
            if(!button.contains(e.relatedTarget) || overNoteIcon(e.relatedTarget)) scheduleNoteTooltip(button, route.note);
          });
          button.addEventListener('pointerleave', hideNoteTooltip);
          button.addEventListener('focus', () => { if(button.matches(':focus-visible')) scheduleNoteTooltip(title, route.note); });
          button.addEventListener('blur', hideNoteTooltip);
          button.addEventListener('click', hideNoteTooltip);
        }
        const dateLine=el('div',fmtDate(route),'meta route-date');
        if(route.personalized===false){const dot=el('span','','pending-dot');dot.title='Pendiente de personalizar';dot.setAttribute('aria-label',dot.title);button.append(dot);}
        button.append(dateLine,title);
        const facts=el('div','','route-facts');facts.append(el('span',formatDistanceKm(route.total_distance,1),'route-distance'));
        const duration=el('span',formatDuration(ridingTime(route),false));duration.prepend(uiIcon('clock'));
        const ascent=el('span',formatSimple(route.total_ascent,'m'));ascent.prepend(uiIcon('mountain'));facts.append(duration,ascent);button.append(facts);
        if(Bikes.has()){const bike=Bikes.get(route.bike_id),indicator=el('span','','route-bike');indicator.append(Bikes.icon(!!bike));indicator.style.color=bike?.color||'var(--muted)';indicator.title=route.bike_source==='conflict'?'Sensores contradictorios: selecciona la bicicleta manualmente':bike?.name||'Sin bicicleta asignada';if(route.bike_source==='conflict'){const warn=el('span','!','bike-conflict');warn.title=indicator.title;indicator.prepend(warn);button.classList.add('has-bike-conflict');}indicator.setAttribute('aria-label',indicator.title);button.append(indicator);button.classList.add('has-bike');}
        const wrapper = el('div', '', 'route-card');
        wrapper.append(button);
        if (route.note && route.note.trim()) {
          button.classList.add('with-note');
          const read = el('button', '', 'note-badge'); read.append(uiIcon('note'));
          read.dataset.tooltip = 'Leer anotaciones';
          read.type = 'button';
          read.setAttribute('aria-label', 'Leer anotaciones de ' + (route.name || route.filename));
          read.onclick = () => {
            globalThis.Ciclorutas.hideButtonTooltip();
            hideNoteTooltip();
            $('noteReaderTitle').textContent = route.name || route.filename;
            $('noteReaderText').textContent = route.note;
            $('noteReader').showModal();
          };
          wrapper.append(read);
        }
        wrapper.dataset.routeId=route.id;
        syncRouteTrophy(wrapper,route);
        if (trash) {
          const actions = el('div','','trash-actions');
          const restore = el('button','Recuperar');
          const purge = el('button','Eliminar definitivamente','danger');
          purge.prepend(uiIcon('trash'));
          const recover = async () => {
            if (!await askConfirm('¿Recuperar esta ruta?')) return;
            try { await api(`/api/routes/${route.id}/restore`, {method:'POST'}); await load(); }
            catch(error){ status(error.message,true); }
          };
          button.onclick = recover; restore.onclick = recover;
          purge.onclick = async () => {
            if (!await askConfirm('¿Eliminar definitivamente «'+(route.name||route.filename)+'»? Se borrarán sus anotaciones, POI y copias de fotos en Ciclorutas. No se podrá recuperar desde la papelera. Los FIT originales, Endurain e Immich no se modifican.',true)) return;
            purge.disabled=true; restore.disabled=true;
            try { await api(`/api/routes/${route.id}/permanent`,{method:'DELETE'}); await load(); status('Ruta eliminada definitivamente.'); }
            catch(error){ status(error.message,true); purge.disabled=false; restore.disabled=false; }
          };
          actions.append(restore,purge); wrapper.append(actions);
        } else {
          button.onclick = () => {
            selected = route.id;
            all = false;
            if (mobile.matches) showView('map');
            draw().catch(error => status(error.message, true));
          };
        }
        container.append(wrapper);
      }
    }

    function renderHeatSummary(rows){
      const root=$('summary'),t=S.summary(rows);root.replaceChildren();const section=el('section','','heat-summary'),heading=el('h3','Mapa de calor');heading.title='El color indica la frecuencia aproximada de actividades próximas al trazado.';section.append(heading);const grid=el('div','','heat-summary-grid');for(const [label,value] of [['Actividades',String(t.count)],['Distancia',t.dist.v==null?'—':formatDistanceKm(t.dist.v)],['Tiempo activo',t.time.v==null?'—':S.time(t.time.v)],['Desnivel positivo',t.ascent.v==null?'—':formatSimple(t.ascent.v,'m')]]){const item=el('div');item.append(el('small',label),el('strong',value));grid.append(item);}section.append(grid);root.append(section);if(!rows.length)return;
      const measures={distance:['Distancia','total_distance',v=>formatDistanceKm(v)],count:['Salidas',null,v=>String(v)],time:['Tiempo activo','total_timer_time',v=>S.time(v)],ascent:['Desnivel positivo','total_ascent',v=>formatSimple(v,'m')]};
      const groups=new Map();for(const r of rows){const id=r.bike_id||'';if(!groups.has(id))groups.set(id,[]);groups.get(id).push(r);}
      section.append(el('h3','Distribución por bicicleta'));const label=el('label','Magnitud','heat-measure'),select=el('select');for(const [key,[name]] of Object.entries(measures))select.add(new Option(name,key));const saved=readMapPref('heat.measure');select.value=Object.hasOwn(measures,saved)?saved:'distance';label.append(select);section.append(label);const chart=el('div');section.append(chart);
      function paint(){const [,field,format]=measures[select.value]||measures.distance;const metric=rr=>field?S.sum(rr,field):{v:rr.length,n:rr.length};const total=metric(rows),fmt=v=>v==null?'—':format(v);chart.replaceChildren();const ring=el('div','','heat-donut'),svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 120 120');svg.setAttribute('aria-hidden','true');const circle=(color,pct,offset)=>{const c=document.createElementNS(svg.namespaceURI,'circle');for(const [k,v] of Object.entries({cx:60,cy:60,r:44,fill:'none',stroke:color,'stroke-width':18,pathLength:100,'stroke-dasharray':`${pct} ${100-pct}`,'stroke-dashoffset':-offset,transform:'rotate(-90 60 60)'}))c.setAttribute(k,v);svg.append(c);};circle('var(--line)',100,0);let offset=0;const legend=el('div','','heat-bike-legend');const entries=[...groups].map(([id,rr])=>({id,...metric(rr)})).sort((a,b)=>(b.v??-1)-(a.v??-1));for(const {id,v} of entries){const bike=Bikes.get(id),color=bike?.color||'var(--muted)',pct=total.v>0&&v!=null?100*v/total.v:null;if(pct>0){circle(color,pct,offset);offset+=pct;}const row=el('div','','heat-bike-row'),sw=el('span','','stat-bike-color');sw.style.background=color;row.append(sw,el('span',bike?.name||(id?'Bicicleta no disponible':'Sin asignar')),el('strong',fmt(v),'heat-bike-value'),el('strong',pct==null?'—':pct.toLocaleString('es-ES',{minimumFractionDigits:1,maximumFractionDigits:1})+' %','heat-bike-pct'));legend.append(row);}ring.append(svg,el('strong',fmt(total.v),'heat-donut-total'));chart.append(ring,legend);if(total.n<rows.length)chart.append(el('p',`${total.n}/${rows.length} actividades con dato`,'muted tiny'));}
      select.onchange=()=>{writeMapPref('heat.measure',select.value);paint();};paint();
    }
    function emptySummary(message) {
      const root = $('summary');
      root.replaceChildren();
      const box = el('div', message, 'empty-panel');
      root.append(box);
    }

    let metadataEpoch=0;
    async function saveRouteName(detail, input) {
      const routeId=detail.id;
      metadataEpoch++;
      const response = await api(`/api/routes/${routeId}/name`, {
        method: 'PUT',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({name: input.value,base_name:detail.base_name})
      });
      const route = list.find(item => item.id === routeId);
      if (route) {route.name = response.name;route.personalized=true;}
      metadataEpoch++;
      detail.base_name=response.base_name;detail.name=response.name;
      input.value = response.name;
      renderList();
      status('Nombre guardado.');
    }

    async function saveRouteNote(routeId, textarea) {
      metadataEpoch++;
      const response = await api(`/api/routes/${routeId}/note`, {
        method: 'PUT',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({note: textarea.value,base_note:textarea.dataset.baseNote})
      });
      const route = list.find(item => item.id === routeId);
      if (route) {route.note = response.note;if(response.note)route.personalized=true;}
      metadataEpoch++;
      textarea.value = response.note;
      renderList();
      status(response.note ? 'Anotaciones guardadas.' : 'Anotaciones borradas.');
    }

    const windControl=L.control({position:'bottomleft'});let windBox;
    windControl.onAdd=()=>{windBox=L.DomUtil.create('div','weather-compass');windBox.hidden=true;L.DomEvent.disableClickPropagation(windBox);L.DomEvent.disableScrollPropagation(windBox);return windBox;};windControl.addTo(map);
    let telemetryPoint=null;
    const telemetryControl=L.control({position:'bottomright'});let telemetryBox;
    telemetryControl.onAdd=()=>{telemetryBox=L.DomUtil.create('div','point-telemetry');telemetryBox.hidden=true;L.DomEvent.disableClickPropagation(telemetryBox);L.DomEvent.disableScrollPropagation(telemetryBox);return telemetryBox;};telemetryControl.addTo(map);
    function paintTelemetry(){
      if(!telemetryBox)return;
      telemetryBox.hidden=plannerActive||!telemetryVisible||all||trash||!selected;
      if(telemetryBox.hidden)return;
      const head=el('div','','telemetry-head');head.append(el('strong','Telemetría'));
      if(weatherValue?.wind?.weather_code!=null)head.append(weatherIcon(weatherValue.wind.weather_code));
      telemetryBox.replaceChildren(head);
      if(telemetryPoint===null||speedTrackId!==selected){telemetryBox.append(el('small','Selecciona un punto de la ruta'));return;}
      const i=telemetryPoint,p=speedTrack[i];if(!p)return;
      const grid=el('div','','telemetry-grid');
      const add=(name,v,unit,digits=0)=>{if(!Number.isFinite(v))return;const cell=el('div');cell.append(el('small',name),el('strong',formatSimple(v,unit,digits)));grid.append(cell);};
      let a=i,b=i;while(a>0&&p[6]-speedTrack[a][6]<25)a--;while(b<speedTrack.length-1&&speedTrack[b][6]-p[6]<25)b++;
      const x=speedTrack[a],y=speedTrack[b],d=y[6]-x[6];const grade=d>=20&&Number.isFinite(x[3])&&Number.isFinite(y[3])?100*(y[3]-x[3])/d:null;
      add('Distancia',Number.isFinite(p[7])?p[7]/1000:p[6]/1000,'km',2);add('Velocidad',p[1],'km/h',1);add('Pulsaciones',p[4],'ppm');add('Altitud',p[3],'m');add('Pendiente',grade,'%',1);add('Cadencia',p[5],'rpm');add('Temperatura',p[8],'°C',1);add('Potencia',p[9],'W');
      if(Number.isFinite(p[2])){const cell=el('div','','telemetry-clock');cell.append(el('small','Hora'),el('strong',new Date(p[2]*1000).toLocaleTimeString('es-ES',{hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23'})));grid.append(cell);const start=speedTrack.find(r=>Number.isFinite(r[2]))?.[2];if(Number.isFinite(start)&&p[2]>=start){const time=el('div','','telemetry-clock');time.append(el('small','Transcurrido'),el('strong',compactTime(p[2]-start)));grid.append(time);}}
      telemetryBox.append(grid);
    }
    function telemetryAt(pos,ts){if(plannerActive||!telemetryVisible||speedTrackId!==selected||!speedTrack.length)return;let best=Infinity,index=0;const scale=Math.cos(pos.lat*Math.PI/180);for(let i=0;i<speedTrack.length;i++){const p=speedTrack[i];const d=Number.isFinite(ts)&&Number.isFinite(p[2])?Math.abs(p[2]-ts):(p[0][0]-pos.lat)**2+((p[0][1]-pos.lng)*scale)**2;if(d<best){best=d;index=i;}}if(telemetryPoint!==index){telemetryPoint=index;paintTelemetry();} if(mobile.matches){clearProfileMarker();profileMarker=L.circleMarker(speedTrack[index][0],{pane:'profileCursorPane',renderer:profileRenderer,radius:7,color:'#202522',weight:1.3,fillColor:'#fff',fillOpacity:1,interactive:false}).addTo(map);}}
    function paintCompass(){windBox.replaceChildren();const w=weatherValue?.wind;windBox.hidden=plannerActive||!weatherVisible||!w||all||trash;if(windBox.hidden)return;const rose=el('div','','weather-rose');for(const d of ['N','E','S','O'])rose.append(el('span',d,'rose-'+d));rose.append(windArrow(w,true));windBox.append(rose,el('strong',weatherNum(w.speed)+' km/h'),el('small','del '+windDir(w.direction)));windBox.title='Viento estimado hacia donde apunta la flecha · Open-Meteo';}
    function clearWeather(){clearTimeout(weatherTimer);weatherValue=null;paintCompass();}
    async function loadWeather(route,box,version){
      try{const d=await api(`/api/routes/${route.id}/weather`);if(version!==drawVersion||!box.isConnected)return;weatherValue=d;paintCompass();paintTelemetry();const t=d.temperature,w=d.wind;box.hidden=!t&&!w;if(box.hidden){if(d.state==='pending'||d.state==='retry')weatherTimer=setTimeout(()=>loadWeather(route,box,version),d.state==='pending'?10000:60000);return;}const row=el('div','','weather-line');const avg=el('span','','weather-temp');avg.append(weatherIcon(w?.weather_code),el('span',t?weatherNum(t.avg)+' °C':'—','weather-temp-value'));avg.lastChild.title='Temperatura media registrada';const range=el('span',t?weatherNum(t.min)+'° / '+weatherNum(t.max)+'°':'—','weather-range');range.title='Temperatura mínima / máxima';const wind=el('span','','weather-wind');if(w){wind.append(windArrow(w),document.createTextNode(weatherNum(w.speed)+' km/h '+windDir(w.direction)));wind.title='Viento estimado del '+windDir(w.direction)+(w.gust!=null?' · Rachas '+weatherNum(w.gust)+' km/h':'')+' · '+(formatDateES(w.hour)+' '+new Date(w.hour).toLocaleTimeString('es-ES',{hour:'2-digit',minute:'2-digit'}));}else{wind.textContent=d.state==='pending'?'Viento…':'Viento —';wind.title=d.state==='retry'?'Consulta no disponible; se reintentará':'Sin datos de viento';}if(t)row.append(avg,range);if(w)row.append(wind);box.replaceChildren(row,el('div','Temperatura: dispositivo · Meteorología: Open-Meteo','weather-source'));if(d.state==='pending'||d.state==='retry')weatherTimer=setTimeout(()=>loadWeather(route,box,version),d.state==='pending'?10000:60000);
      }catch(e){if(version===drawVersion&&box.isConnected)box.textContent='Meteorología no disponible';}
    }
    function renderDetails(route) {
      const root = $('summary');
      root.replaceChildren();

      const card = el('div', '', 'panel-card');
      const bikePicker=Bikes.has()?Bikes.compactSelect(route.bike_id):null;
      card.append(globalThis.Ciclorutas.routeHeader({
        name:route.name||route.filename,
        date:route.start_time?fmtDate(route):'',
        bikePicker,
        saveName:input=>saveRouteName(route,input),
        assignBike:async value=>{
          await Bikes.assign([route.id],value);
          // Assignment is already committed; a subsequent refresh failure is not a failed save.
          const item=list.find(r=>r.id===route.id);
          if(item)item.bike_id=value==='none'?null:value;
          route.bike_id=value==='none'?null:value;
          if(await load())status('Bicicleta guardada.');
        }
      }));

      const convert=el('button','','');convert.type='button';convert.append(uiIcon('map-edit'));convert.setAttribute('aria-label','Crear recorrido planificado');convert.title='Crear recorrido planificado';convert.dataset.tooltip=convert.title;
      convert.onclick=async()=>{try{const draft=await api('/api/routes/'+encodeURIComponent(route.id)+'/planned-draft');if(!draft.segments.length)throw Error('La actividad no tiene trazado');switchWorkspace(true);planner.startDraft(draft);}catch(e){status(e.message,true);}};
      const metrics = el('div', '', 'metrics');

      function splitValue(value){
        const raw=(value||'—').trim();
        if(raw==='—') return ['—',''];
        const m=raw.match(/^(.+?)\s*([A-Za-zÀ-ÿ/%]+)$/);
        return m?[m[1],m[2]]:[raw,''];
      }
      function heroMetric(icon,label,value){
        const [main,unit]=splitValue(value);
        const wrap=el('div','', 'hero-block');
        const head=el('div','', 'hero-head');
        head.append(uiIcon(icon), el('span',label));
        const val=el('div','', 'hero-value');
        if(icon==='clock') val.classList.add('hero-time');
        val.append(document.createTextNode(main));
        if(unit) val.append(el('span',unit,'unit'));
        wrap.append(head,val);
        return wrap;
      }
      function pairMetric(label,value){
        const wrap=el('div','', 'pair-card');
        wrap.append(el('small',label), el('strong',value));
        return wrap;
      }
      function statRow(icon,label,mainValue,rightLabel,rightValue){
        const row=el('div','', 'stat-row');
        const left=el('div','', 'stat-left');
        const iconBox=el('div','', 'stat-icon'); iconBox.append(uiIcon(icon));
        const text=el('div','', 'stat-text');
        const main=el('div','','stat-main'); const [number,unit]=splitValue(mainValue); main.append(document.createTextNode(number)); if(unit)main.append(el('span',unit,'stat-unit')); text.append(el('div',label,'stat-label'),main);
        left.append(iconBox,text);
        const right=el('div','', 'stat-right');
        if(rightValue && rightValue!=='—'){
          right.append(document.createTextNode(rightLabel+' '), el('b', rightValue));
        }else{
          right.textContent='';
        }
        row.append(left,right);
        return row;
      }

      const heroes=el('div','', 'hero-summary');
      heroes.append(
        heroMetric('map','Distancia', formatDistanceKm(route.total_distance,1)),
        heroMetric('clock','Tiempo activo', compactTime(ridingTime(route)))
      );
      metrics.append(heroes);

      const pairs=el('div','', 'detail-pairs');
      pairs.append(
        pairMetric('Tiempo total', compactTime(route.total_elapsed_time)),
        pairMetric('Calorías', formatSimple(route.total_calories,'kcal'))
      );
      metrics.append(pairs);

      const stats=el('div','', 'stat-list');
      stats.append(
        statRow('speed','Velocidad', formatSpeed(route.enhanced_avg_speed ?? route.avg_speed), 'Máx.', formatSpeed(route.enhanced_max_speed ?? route.max_speed)),
        statRow('heart','Frecuencia cardíaca', formatSimple(route.avg_heart_rate, 'ppm'), 'Máx.', formatSimple(route.max_heart_rate, 'ppm')),
        statRow('cadence','Cadencia', formatSimple(route.avg_cadence, 'rpm'), 'Máx.', formatSimple(route.max_cadence, 'rpm')),
        statRow('mountain','Desnivel', Number.isFinite(route.total_ascent)?'+'+formatSimple(route.total_ascent, 'm'):'—', '−', formatSimple(route.total_descent, 'm'))
      );
      metrics.append(stats);

      card.append(metrics);
      const weather=el('div','Cargando meteorología…','weather-summary');card.append(weather);

      const actions = el('div', '', 'route-actions');
      const addPoi = el('button', '', 'primary');addPoi.dataset.tooltip='Añadir POI';addPoi.setAttribute('aria-label','Añadir POI');
      addPoi.prepend(uiIcon('pin'));
      addPoi.type='button';addPoi.id='addPoiAction';addPoi.setAttribute('aria-pressed','false');
      addPoi.onclick = event => {event.preventDefault();event.stopPropagation();if(adding){setAdding(false);return;}if(mobile.matches)showView('map');setAdding(true);requestAnimationFrame(()=>map.invalidateSize({pan:false}));};
      const exportGpx = el('button', '');exportGpx.dataset.tooltip='Exportar GPX';exportGpx.setAttribute('aria-label','Exportar GPX');
      exportGpx.prepend(uiIcon('download'));
      exportGpx.type='button';
      exportGpx.onclick = () => { const a=document.createElement('a');a.href=`/api/gpx/${route.id}`;a.download='';document.body.append(a);a.click();a.remove(); };
      const removeRoute = el('button', '', 'danger');removeRoute.dataset.tooltip='Eliminar ruta';removeRoute.setAttribute('aria-label','Eliminar ruta');
      removeRoute.prepend(uiIcon('trash'));
      removeRoute.onclick = async () => {
        if (!await askConfirm('¿Eliminar esta ruta de Ciclorutas? Podrás recuperarla desde la papelera. El FIT, sus POI y las fotos se conservan. Endurain no se modifica.',true)) return;
        try {
          await api(`/api/routes/${route.id}`, {method: 'DELETE'});
          selected = '';
          await load();
          status('Ruta enviada a la papelera.');
        } catch (error) {
          status(error.message, true);
        }
      };
      removeRoute.type='button';
      const compareButton=el('button');compareButton.type='button';
      compareButton.dataset.tooltip='Comparar actividad';compareButton.setAttribute('aria-label','Comparar actividad');
      compareButton.append(uiIcon('compare'));
      compareButton.onclick=()=>globalThis.Ciclorutas.Comparisons.open(route.id);
      actions.append(addPoi, compareButton, exportGpx, convert, removeRoute);
      card.append(actions);

      const annotation = document.createElement('details');
      annotation.className = 'detail-fold annotation-box';
      annotation.open = false;
      const heading = document.createElement('summary');
      heading.append(el('strong', 'Anotaciones de la ruta'));
      const indicator = el('span', route.note ? 'Con notas' : 'Sin notas', 'fold-count');
      heading.append(indicator);
      const content = el('div', '', 'annotation-content');
      const read = el('div', route.note || 'Todavía no hay anotaciones.', 'annotation-read');
      const edit = el('button', 'Editar', 'annotation-edit');edit.prepend(uiIcon('pencil'));
      edit.type = 'button';
      const noteArea = document.createElement('textarea');
      noteArea.value = route.note || ''; noteArea.maxLength = Math.max(5000,noteArea.value.length);
      noteArea.setAttribute('aria-label','Anotaciones de la ruta');
      noteArea.placeholder = 'Añade aquí observaciones sobre la ruta…';
      const form = el('div', '', 'annotation-form'); form.hidden = true;
      const noteActions = el('div', '', 'annotation-actions');
      const cancel = el('button', 'Cancelar'), saveNote = el('button', 'Guardar');
      cancel.type = saveNote.type = 'button';
      function finishEdit() { form.hidden=true; read.hidden=false; edit.hidden=false; }
      const draftKey=demoPrefix+'ciclorutas.note-draft.'+route.id;
      const clearDraft=()=>{try{localStorage.removeItem(draftKey)}catch(_){}};
      noteArea.oninput=()=>{try{localStorage.setItem(draftKey,JSON.stringify({text:noteArea.value,base:noteArea.dataset.baseNote}))}catch(_){}};
      edit.onclick=()=>{noteArea.value=read.dataset.note||'';noteArea.dataset.baseNote=noteArea.value;try{const d=JSON.parse(localStorage.getItem(draftKey));if(d){noteArea.value=d.text;noteArea.dataset.baseNote=d.base;}}catch(_){};form.hidden=false;read.hidden=true;edit.hidden=true;noteArea.focus();};
      cancel.onclick=()=>{clearDraft();finishEdit();};
      saveNote.onclick=async()=>{
        saveNote.disabled=cancel.disabled=true;
        try { await saveRouteNote(route.id,noteArea); clearDraft(); read.dataset.note=noteArea.value;read.textContent=noteArea.value||'Todavía no hay anotaciones.';indicator.textContent=noteArea.value?'Con notas':'Sin notas';finishEdit(); }
        catch(error){status(error.message,true);}
        finally{saveNote.disabled=cancel.disabled=false;}
      };
      read.dataset.note=route.note||'';
      noteActions.append(cancel,saveNote);form.append(noteArea,noteActions);content.append(read,edit,form);
      annotation.append(heading,content);card.append(annotation);

      if(route.sources?.length>1){
        const sourceDetails=el('details','','detail-fold'),title=el('summary','Archivos de origen · '+route.sources.length),body=el('div','','annotation-content');
        const primary=route.source_provenance?.primary;
        for(const source of route.sources)body.append(el('div',source.filename+(source.id===primary?' · principal':'')));
        const manage=el('button','Gestionar duplicados');manage.type='button';manage.onclick=()=>globalThis.Ciclorutas.Duplicates.open();body.append(manage);sourceDetails.append(title,body);card.append(sourceDetails);
      }
      root.append(card);loadWeather(route,weather,drawVersion);
    }

    function renderDirectionMarkers() {
      directions.clearLayers();
      for (const pts of directionPoints) {
        if (!pts || pts.length < 2) continue;
        const start = L.latLng(pts[0]);
        const end = L.latLng(pts[pts.length - 1]);
        const close = map.latLngToLayerPoint(start).distanceTo(map.latLngToLayerPoint(end)) < 26;
        const endpoints = [
          [start, '<span class="start"></span>', close ? 24 : 12],
          [end, '<span class="finish-flag"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 22V3h15v12H5" fill="white" stroke="#263e33" stroke-width="1.5"/><path d="M5 3h5v4H5m10-4h5v4h-5m-5 0h5v4h-5m-5 0h5v4H5m10-4h5v4h-5" fill="#263e33"/></svg></span>', close ? 0 : 12]
        ];
        for (const [position, html, offset] of (plannerActive&&directionPoints.length>1?endpoints.filter((_,i)=>i===0?pts===directionPoints[0]:pts===directionPoints.at(-1)):endpoints)) {
          L.marker(position, {
            icon: L.divIcon({className: 'endpoint', html, iconSize: [24, 24], iconAnchor: [offset, 12]}),
            interactive: false,
            keyboard: false,
            zIndexOffset: 200
          }).addTo(directions);
        }

        if(!showArrows)continue;
        const pixels = pts.map(point => map.latLngToLayerPoint(point));
        for(const candidate of globalThis.Ciclorutas.directionMarkers(pixels)){
          const p=L.point(candidate.x,candidate.y),latlng=map.layerPointToLatLng(p);
          if(p.distanceTo(pixels[0])<=30||p.distanceTo(pixels[pixels.length-1])<=30||!map.getBounds().contains(latlng))continue;
          const angle=candidate.angle;
          L.marker(latlng, {
            interactive:false, keyboard:false,
            icon:L.divIcon({className:'direction-arrow',iconSize:[12,12],iconAnchor:[6,6],
              html:`<svg width="12" height="12" viewBox="0 0 12 12" style="transform:rotate(${angle}deg);display:block"><path d="M3 2.5 L9 6 L3 9.5" fill="none" stroke="${highContrastMap()?'#202020':'#fff'}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>`})
          }).addTo(directions);
        }
      }
    }
    map.on('zoomend moveend', renderDirectionMarkers);

    const photoViewer=$('photoViewer');
    photoViewer.addEventListener('click', e=>{if(e.target===photoViewer){const r=photoViewer.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)photoViewer.close();}});
    photoViewer.addEventListener('close',()=>{$('photoViewerImage').removeAttribute('src');});
    function photoButton(point,img){
      const b=el('button','','poi-photo-button');b.type='button';b.title='Ampliar fotografía';b.setAttribute('aria-label','Ampliar fotografía de '+(point.name||'POI'));b.append(img);
      b.addEventListener('click',e=>{e.stopPropagation();const url='/photos/'+encodeURIComponent(point.photo);$('photoViewerTitle').textContent=point.name||'Fotografía del POI';$('photoViewerImage').alt=point.name||'Fotografía del punto de interés';$('photoViewerImage').src=url;$('photoViewerLink').href=url;photoViewer.showModal();});return b;
    }
    const poiTypes={general:['General','#a66a29','pin'],photo:['Fotografía','#3185c4','camera'],water:['Fuente','#0891b2','water'],monument:['Monumento','#8056a6','monument'],viewpoint:['Mirador','#287b68','mountain'],danger:['Peligro','#dc4646','danger'],crossing:['Indicaciones','#d48b23','crossing'],food:['Avituallamiento','#92643b','food'],interest:['Lugar de interés','#c49b27','interest']};
    Object.assign(uiPaths,{
      water:'<path d="M12 2C9 7 5 11 5 15a7 7 0 0 0 14 0c0-4-4-8-7-13z"/>',
      monument:'<path d="M3 8 12 3l9 5H3zm2 3v7m5-7v7m4-7v7m5-7v7M3 21h18"/>',
      danger:'<path d="M12 3 2 21h20L12 3zm0 6v5m0 3h.01"/>',
      crossing:'<path d="M12 3v18M4 5h13l3 3-3 3H4zm16 8H7l-3 3 3 3h13"/>',
      food:'<path d="M3 7h14v7a5 5 0 0 1-5 5H8a5 5 0 0 1-5-5zm14 1h2a3 3 0 0 1 0 6h-2M2 22h19"/>',
      interest:'<path d="m12 2 3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1z"/>'});
    const effectivePoiType=p=>Object.hasOwn(poiTypes,p.category)?p.category:(p.photo?'photo':'general');
    function poiTypeIcon(kind){const [label,color,icon]=poiTypes[kind];const node=uiIcon(icon);node.style.color=color;return node;}
    let existingPoiPhoto=false;
    function updatePoiType(){const f=$('form'),kind=effectivePoiType({category:f.elements.category.value,photo:existingPoiPhoto||f.elements.photo.files.length});const current=$('poiTypeCurrent');current.replaceChildren(poiTypeIcon(kind));const toggle=$('poiTypeToggle');toggle.title='Tipo POI: '+poiTypes[kind][0];toggle.setAttribute('aria-label',toggle.title);for(const b of $('poiTypeMenu').children)b.setAttribute('aria-pressed',String(b.dataset.kind===f.elements.category.value));}
    function setPoiTypeMenu(open){$('poiTypeMenu').hidden=!open;$('poiTypeToggle').setAttribute('aria-expanded',String(open));}
    $('poiTypeToggle').onclick=()=>setPoiTypeMenu($('poiTypeMenu').hidden);
    $('editor').addEventListener('click',e=>{if(!e.target.closest('.poi-type-picker'))setPoiTypeMenu(false);});
    $('editor').addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('poiTypeMenu').hidden){e.preventDefault();e.stopPropagation();setPoiTypeMenu(false);$('poiTypeToggle').focus();}});
    $('editor').addEventListener('close',()=>setPoiTypeMenu(false));
    // Display rounded coordinates while keeping the original value until edited.
    function setPoiCoordinate(field,value){const input=$('form').elements[field];const raw=String(value??'');input.dataset.precise=raw;input.value=raw!==''&&Number.isFinite(Number(raw))?Number(raw).toFixed(6):raw;input.dataset.display=input.value;}
    function poiCoordinate(field){const input=$('form').elements[field];return input.value===input.dataset.display?input.dataset.precise:input.value;}
    for(const field of ['lat','lon'])$('form').elements[field].addEventListener('input',e=>{delete e.target.dataset.precise;delete e.target.dataset.display;});

    for(const kind of ['auto',...Object.keys(poiTypes)]){const b=el('button');b.type='button';b.dataset.kind=kind;if(kind==='auto'){b.append(el('span','?','poi-type-question'),document.createTextNode('Automático'));}else b.append(poiTypeIcon(kind),document.createTextNode(poiTypes[kind][0]));b.onclick=()=>{$('form').elements.category.value=kind;updatePoiType();setPoiTypeMenu(false);$('poiTypeToggle').focus();};$('poiTypeMenu').append(b);}
    let poiEntries=[], poiExpanded=false;
    function renderPoiMarkers(){
      markers.clearLayers();
      if(plannerActive)return;
      poiExpanded=false;
      if(all&&heatMode&&!heatPois)return;
      const groups=[];
      // Distance in screen pixels, independent of arbitrary grid boundaries.
      for(const entry of poiEntries){
        const p=map.project(entry.marker.getLatLng(),map.getZoom());
        const group=groups.find(g=>g.p.distanceTo(p)<40);
        if(group)group.entries.push(entry);else groups.push({p,entries:[entry]});
      }
      for(const {entries:group} of groups){
        if(group.length===1){group[0].marker.addTo(markers);continue;}
        const bounds=L.latLngBounds(group.map(e=>e.marker.getLatLng()));
        const center=bounds.getCenter();
        const cluster=L.marker(center,{title:group.length+' puntos de interés',icon:L.divIcon({className:'poi-cluster',html:String(group.length),iconSize:[34,34],iconAnchor:[17,17]})}).addTo(markers);
        cluster.on('click',()=>{
          if(map.getZoom()<17 && bounds.getNorthEast().distanceTo(bounds.getSouthWest())>8){map.fitBounds(bounds,{padding:[65,65],maxZoom:17});return;}
          poiExpanded=true;
          markers.removeLayer(cluster);
          const origin=map.latLngToLayerPoint(center), radius=Math.max(42,group.length*7);
          group.forEach((entry,i)=>{
            const angle=2*Math.PI*i/group.length-Math.PI/2;
            const pos=map.layerPointToLatLng(origin.add(L.point(radius*Math.cos(angle),radius*Math.sin(angle))));
            L.polyline([entry.marker.getLatLng(),pos],{color:'#888',weight:1.5,interactive:false}).addTo(markers);
            const proxy=L.marker(pos,{icon:entry.marker.options.icon,title:entry.marker.options.title}).addTo(markers);
            proxy.on('click',()=>entry.marker.getPopup().setLatLng(pos).openOn(map));
          });
        });
      }
    }
    map.on('zoomend',renderPoiMarkers);
    map.on('click',()=>{if(poiExpanded)renderPoiMarkers();});
    function renderPois(incremental=false) {
      if(terrain?.active())queueMicrotask(()=>terrain?.update());
      if(plannerActive)return;
      const previous=new Map(incremental?poiEntries.map(e=>[e.point.id,e]):[]);
      markers.clearLayers();poiEntries=[];
      const container = $('pois');
      if(!incremental)container.replaceChildren();
      const section=$('poiSection');section.hidden=trash||(!all&&!selected);const sectionKey=trash?'trash':all?'all':selected||'';if(section.dataset.route!==sectionKey){section.open=false;section.dataset.route=sectionKey;}
      const visibleIds=new Set((all&&heatMode?heatRoutes():periodRoutes()).map(r=>r.id));
      otherPoiCheck.disabled=all||trash||!selected;
      const validIds=new Set(list.filter(r=>Bikes.match(r,$('bikeFilter').value)).map(r=>r.id));
      const visible = trash?[]:points.filter(point => all ? visibleIds.has(point.route) : point.route === selected || (otherPois&&selected&&validIds.has(point.route)));
      $('poiCount').textContent=String(visible.filter(point=>all||point.route===selected).length);
      if (!visible.length) {
        container.replaceChildren();container.append(el('div', 'Todavía no hay puntos de interés.', 'poi-empty'));
        return;
      }
      const cards=[];
      for (const point of visible) {
        const prior=previous.get(point.id);
        if(prior&&JSON.stringify(prior.point)===JSON.stringify(point)){poiEntries.push(prior);if(prior.card)cards.push(prior.card);continue;}
        const kind=effectivePoiType(point),[,color,icon]=poiTypes[kind];
        const marker = L.marker([point.lat, point.lon],{title:point.name||'POI',icon:L.divIcon({className:'poi-symbol category',html:kind==='general'?'<span><b>•</b></span>':`<span style="background:${color}"><svg viewBox="0 0 24 24" aria-hidden="true">${uiPaths[icon]}</svg></span>`,iconSize:[24,24],iconAnchor:[12,29],popupAnchor:[0,-20]})});poiEntries.push({point,marker});
        const popup = document.createElement('div');
        popup.className = 'poi-popup-body';
        popup.append(el('strong', point.name || 'POI'));
        if(!all&&point.route!==selected)popup.append(el('small',list.find(r=>r.id===point.route)?.name||'Otra ruta','poi-category-caption'));
        if (point.note) popup.append(el('p', point.note));
        if (point.photo) {
          const img = document.createElement('img');
          img.loading = 'lazy'; img.src = '/photos/' + point.photo;
          img.alt = point.name || 'Fotografía del punto de interés';
          img.addEventListener('load', () => { if (marker.isPopupOpen()) marker.getPopup().update(); });
          popup.append(photoButton(point,img));
        }
        const edit = el('button', '✎ Editar', 'poi-popup-edit');
        edit.type = 'button';
        edit.onclick = () => openEditor(point);
        popup.append(edit);
        marker.bindPopup(popup, {className: 'poi-map-popup', minWidth: 150, maxWidth: 260});

        if(!all&&point.route!==selected)continue;
        const card = el('div', '', 'poi');
        const heading=el('strong',point.name||'POI');if(kind!=='general'&&kind!=='photo')heading.prepend(poiTypeIcon(kind));card.append(heading);
        if (point.note) card.append(el('small', point.note));
        if (point.photo) {
          const image = document.createElement('img');
          image.loading = 'lazy'; image.src = '/photos/' + point.photo;
          image.alt = point.name || 'Fotografía del punto de interés';
          card.append(photoButton(point,image));
        }
        card.onclick = () => {
          if (mobile.matches) showView('map');
          terrain?.leave();requestAnimationFrame(() => { map.invalidateSize({pan:false}); map.setView([point.lat, point.lon], Math.max(map.getZoom(), 14)); marker.getPopup().setLatLng(marker.getLatLng()).openOn(map); });
        };
        poiEntries.at(-1).card=card;cards.push(card);
      }
      for(const node of [...container.children])if(!cards.includes(node))node.remove();
      cards.forEach((card,i)=>{if(container.children[i]!==card)container.insertBefore(card,container.children[i]||null);});
      if(!container.children.length)container.append(el('div','Todavía no hay puntos de interés en esta ruta.','poi-empty'));
      renderPoiMarkers();
    }

    let hoverFrame=0,hoverPos=null;
    function hoverFromMap(pos){if(all||trash)return;telemetryAt(pos);if(!profile.length)return;hoverPos=pos;if(hoverFrame)return;const ver=drawVersion;hoverFrame=requestAnimationFrame(()=>{hoverFrame=0;if(ver!==drawVersion||!hoverPos||!profile.length)return;const q=hoverPos;let best=Infinity,index=null;const scale=Math.cos(q.lat*Math.PI/180);for(let i=0;i<profile.length;i++){const p=profile[i][2];if(!p)continue;const d=(p[0]-q.lat)**2+((p[1]-q.lng)*scale)**2;if(d<best){best=d;index=i;}}if(index!==null){profileHover=index;paintProfile();}});}
    // Listen on the map, not the thin SVG path (which may be hidden by another pane).
    let routeTouch=null, lastTouchMenu=0;
    const touchMap=map.getContainer();
    function stopRouteTouch(){if(routeTouch)clearTimeout(routeTouch.timer);routeTouch=null;}
    function nearestRouteTouch(t){
      const rect=touchMap.getBoundingClientRect(), q=L.point(t.clientX-rect.left,t.clientY-rect.top);
      let best=18*18, result=null;
      for(const pts of directionPoints){let a=null;for(const ll of pts){const b=map.latLngToContainerPoint(ll);if(a){const dx=b.x-a.x,dy=b.y-a.y,den=dx*dx+dy*dy;const f=den?Math.max(0,Math.min(1,((q.x-a.x)*dx+(q.y-a.y)*dy)/den)):0;const p=L.point(a.x+f*dx,a.y+f*dy),d=(q.x-p.x)**2+(q.y-p.y)**2;if(d<=best){best=d;result=map.containerPointToLatLng(p);}}a=b;}}
      return result;
    }
    touchMap.addEventListener('touchstart',e=>{
      stopRouteTouch();if(plannerActive||e.touches.length!==1||all||trash||adding||moveSession||!selected||e.target.closest('.leaflet-control,.leaflet-popup,.leaflet-marker-icon'))return;
      const t=e.touches[0], pos=nearestRouteTouch(t);if(!pos)return;
      const state={x:t.clientX,y:t.clientY,id:selected,version:drawVersion,timer:null,fired:false};routeTouch=state;
      state.timer=setTimeout(()=>{if(routeTouch!==state||state.id!==selected||state.version!==drawVersion||all||trash||adding||moveSession)return;state.fired=true;lastTouchMenu=Date.now();poiMenu(pos);},550);
    },{capture:true,passive:true});
    touchMap.addEventListener('touchmove',e=>{if(!routeTouch)return;const t=e.touches[0];if(e.touches.length!==1||!t||Math.hypot(t.clientX-routeTouch.x,t.clientY-routeTouch.y)>10)stopRouteTouch();},{capture:true,passive:true});
    touchMap.addEventListener('touchend',e=>{if(routeTouch?.fired){e.preventDefault();}stopRouteTouch();},{capture:true,passive:false});
    touchMap.addEventListener('touchcancel',stopRouteTouch,{capture:true,passive:true});
    touchMap.addEventListener('click',e=>{if(Date.now()-lastTouchMenu<700&&!e.target.closest('.leaflet-popup')){e.preventDefault();e.stopPropagation();}},{capture:true});
    touchMap.addEventListener('contextmenu',e=>{if(routeTouch||Date.now()-lastTouchMenu<900){e.preventDefault();e.stopPropagation();}},{capture:true});
    function poiMenu(pos){if(plannerActive||all||trash||!selected||moveSession)return;const box=el('div','','poi-context');for(const [label,photo] of [['Añadir POI de texto',false],['Añadir fotografía',true]]){const b=el('button',label,photo?'poi-context-photo':'poi-context-text');b.type='button';b.prepend(uiIcon(photo?'camera':'pin'));b.onclick=()=>{map.closePopup();openEditor({lat:pos.lat,lon:pos.lng});if(photo)$('form').elements.photo.click();};box.append(b);}L.popup({className:'poi-context-popup',closeButton:true,autoPan:!mobile.matches,minWidth:172,maxWidth:210}).setLatLng(pos).setContent(box).openOn(map);}
    let gpsCoords=null,gpsCheck=0;
    let moveSession=null;
    function finishMove(accept,reopen=true){if(!moveSession)return;const {marker,control}=moveSession;moveSession=null;const p=marker.getLatLng();map.removeLayer(marker);control.remove();if(accept){setPoiCoordinate('lat',p.lat);setPoiCoordinate('lon',p.lng);}if(reopen)$('editor').showModal();terrain?.availability();status('');}
    $('movePoi').onclick=()=>{terrain?.leave();
      const form=$('form'),lat=Number(poiCoordinate('lat')),lon=Number(poiCoordinate('lon'));if(!Number.isFinite(lat)||!Number.isFinite(lon)||Math.abs(lat)>90||Math.abs(lon)>180)return;
      $('editor').close();map.closePopup();if(mobile.matches)showView('map');
      const marker=L.marker([lat,lon],{draggable:true,zIndexOffset:2000,icon:L.divIcon({className:'poi-move-marker',html:'✥',iconSize:[32,32],iconAnchor:[16,16]})}).addTo(map);
      const control=L.control({position:'topleft'});control.onAdd=()=>{const box=el('div','','poi-move-control');box.append(el('strong','Arrastra el marcador'));for(const [label,accept] of [['Cancelar',false],['Usar ubicación',true]]){const b=el('button',label,accept?'primary':'');b.onclick=()=>finishMove(accept);box.append(b);}L.DomEvent.disableClickPropagation(box);L.DomEvent.disableScrollPropagation(box);return box;};control.addTo(map);moveSession={marker,control};terrain?.availability();map.setView([lat,lon],Math.max(map.getZoom(),15));
    };
    function openEditor(point) {if(moveSession)return;terrain?.leave();
      setAdding(false);
      $('form').reset();gpsCheck++;gpsCoords=null;$('gps').hidden=true;
      for (const field of ['id', 'route', 'name', 'note', 'lat', 'lon']) {
        $('form').elements[field].value = point[field] ?? (field === 'route' ? selected : '');
      }
      setPoiCoordinate('lat',point.lat);setPoiCoordinate('lon',point.lon);
      existingPoiPhoto=!!point.photo;$('form').elements.category.value=Object.hasOwn(poiTypes,point.category)?point.category:'auto';setPoiTypeMenu(false);updatePoiType();
      $('delete').hidden = !point.id; $('movePoi').hidden=!point.id;
      $('editstatus').textContent = '';$('editstatus').classList.remove('error');
      $('editor').showModal();
      status('');
    }

    let catalogLoadToken=0;
    async function load(force=false, importedIds=[]) {
      const token=++catalogLoadToken;
      $('routeCount').textContent = 'Cargando rutas…';$('routeCount').classList.remove('error');
      $('routes').setAttribute('aria-busy','true');
      if(!$('routes').children.length){for(let i=0;i<5;i++){const sk=el('div','','route-skeleton');sk.setAttribute('aria-hidden','true');for(let j=0;j<3;j++)sk.append(el('span'));$('routes').append(sk);}}
      if(!plannerActive)status('Cargando rutas…');
      try {
        const incoming = await api('/api/routes?' + new URLSearchParams({trash:trash?'1':'0',refresh:force===true?'1':'0'}));
        if (!Array.isArray(incoming)) throw new Error('El servidor no ha devuelto un listado de rutas.');
        await Bikes.refresh();if(token!==catalogLoadToken)return false;list = incoming;setupPeriods();if(restorePeriod&&!trash){restorePeriod=false;try{const p=activePeriod||JSON.parse(localStorage.getItem('ciclorutas.period')||'{}');activePeriod=null;if(p.year&&p.calendar&&![...$('filterYear').options].some(o=>o.value===p.year))$('filterYear').add(new Option(p.year,p.year));$('filterYear').value=p.year||'';$('filterMonth').value=p.month||'';calendarDay=p.day||null;calendarMonthFilter=!!p.calendar;if(p.year)calYear=Number(p.year);if(p.month)calMonth=Number(p.month)-1;}catch(_){}}
        if(importedIds.length){
          const newest=list.filter(r=>importedIds.includes(r.id)).sort(routeComparator('date:desc'))[0];
          if(newest){$('bikeFilter').value='';selected=newest.id;all=false;heatMode=false;calendarDay=null;calendarMonthFilter=false;$('filterYear').value='';$('filterMonth').value='';$('search').value='';setCalendarOpen(false);if(mobile.matches)showView('map');}
        }
        if (trash) {
          selected = '';
          all = false;
        } else if (!periodRoutes().some(route => route.id === selected)) {
          selected = [...periodRoutes()].sort(routeComparator('date:desc'))[0]?.id || '';
        }
        if(!trash)History.scan(list);else History.cancel();
        await draw();
        return true;
      } catch (error) {
        if(token!==catalogLoadToken)return false;
        $('routeCount').textContent = 'Error al cargar rutas: ' + error.message;$('routeCount').classList.add('error');
        if(!plannerActive)status(error.message, true);
        if($('routes').querySelector('.route-skeleton'))$('routes').replaceChildren(el('div','No se pudieron cargar las rutas. Pulsa Actualizar para reintentar.','list-empty'));
        return false;
      } finally {if(token===catalogLoadToken)$('routes').removeAttribute('aria-busy');}
    }

    async function draw() {
      if(plannerActive)return;terrain?.leave();$('terrainToggle').disabled=true;
      clearRecordHighlight();
      stopRouteTouch();if(moveSession)finishMove(false,false);poiEntries=[];
      const previousPending=pendingBounds;const version = ++drawVersion;clearWeather();
      if(!trash)try{localStorage.setItem('ciclorutas.selection',JSON.stringify({id:selected,all,heat:all&&heatMode}));localStorage.setItem('ciclorutas.period',JSON.stringify({year:$('filterYear').value,month:$('filterMonth').value,day:calendarDay,calendar:calendarMonthFilter}));}catch(_){}
      kmLayer.clearLayers();map.closePopup();
      overviewPaths=null;heatData=null;heatRequestedSize=null;
      const heatActive=all&&heatMode&&!trash;
      main.classList.toggle('heat-active',heatActive);
      const heightSwitch=document.querySelector('.desktop-layout [data-panel="elevation"]');
      heightSwitch.disabled=heatActive;
      heightSwitch.setAttribute('aria-checked',String(!heatActive&&!main.classList.contains('hide-elevation')));
      document.querySelector('.mobile-nav [data-view="elevation"]').disabled=heatActive;
      if(heatActive&&main.dataset.view==='elevation')showView('map');
      map.invalidateSize({pan:false});
      resetProfile(all ? "Selecciona una sola ruta para ver su perfil" : trash ? "Papelera" : "Selecciona una ruta");
      pendingBounds = null;routeBounds=null;speedTrack=[];speedTrackId="";speedRequest=null;speedLayer.clearLayers();keyNode.hidden=true;fitButton.disabled=true;modeButton.disabled=true;
      tracks.clearLayers();outlines.clearLayers();heatLayer.clearLayers();heatKey.hidden=true;
      markers.clearLayers();otherPoiCheck.disabled=all||trash||!selected;
      directions.clearLayers();
      directionPoints = [];
      setAdding(false);
      $('listTitle').textContent = trash ? 'Papelera' : 'Mis rutas';$('listTitle').classList.toggle('sr-only',!trash);
      $('bikesToggle').disabled=trash;$('statsToggle').disabled=trash;$('importToggle').disabled=trash;
      $('all').disabled = trash;$('all').setAttribute('aria-pressed',String(all&&!heatMode&&!trash));$('trash').setAttribute('aria-pressed',String(trash));$('heatToggle').disabled=trash;$('heatToggle').setAttribute('aria-pressed',String(all&&heatMode&&!trash));
      renderList();
      status('');
      if(!all&&!trash)emptySummary('Cargando actividad…');

      const bounds = L.latLngBounds([]);
      if (trash) {
        emptySummary('Puedes recuperar una ruta o eliminarla definitivamente desde su tarjeta.');
        points = [];
        renderPois();
        return;
      }

      if (all) {
        if(heatMode)emptySummary('Cargando mapa de calor…');else emptySummary('Vista conjunta de todas las rutas. Pulsa una línea del mapa o una ruta del listado para volver al detalle de una sola salida.');
      }

      const shownRoutes = all ? (heatMode?heatRoutes():periodRoutes()) : list.filter(route => route.id === selected);
      if (!shownRoutes.length) {
        if(all&&heatMode){overviewPaths=[];drawHeat();}
        if(all&&heatMode)renderHeatSummary([]);else emptySummary('No hay rutas disponibles.');
        points = [];
        renderPois();
        return;
      }

      let batch=null;
      if(all){
        const result=await api('/api/tracks',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ids:shownRoutes.filter(r=>!r.error).map(r=>r.id),heat:false})});
        if(version!==drawVersion)return;
        batch=new Map(result.tracks.map(r=>[r.id,r]));
        if(heatMode){overviewPaths=result.tracks.map(r=>r.points||[]);const ids=new Set(result.tracks.filter(r=>Heat.hasLine(r.points)).map(r=>r.id));renderHeatSummary(shownRoutes.filter(r=>ids.has(r.id)));}
        if(result.errors.length)status('No se pudieron leer '+result.errors.length+' rutas.',true);
      }
      for (const route of shownRoutes) {
        if (route.error) {
          if(!all)emptySummary('No se pudo leer esta actividad.');
          status(route.error, true);
          continue;
        }
        try {
          const detail = batch ? batch.get(route.id) : await api(`/api/routes/${route.id}`);
          if(!detail)continue;
          if (version !== drawVersion) return;
          if (detail.points.length) {
            if (!all) directionPoints.push(detail.points);
            if(all&&heatMode){bounds.extend(L.latLngBounds(detail.points));continue;}
            const line = L.polyline(detail.points, {...routeStyle(),renderer:outlineRenderer,bubblingMouseEvents:false,bikeId:route.bike_id}).addTo(tracks);
            if(!all){line.on('mousemove',e=>hoverFromMap(e.latlng));line.on('mouseout',()=>{hoverPos=null;profileHover=null;clearProfileMarker();paintProfile();});line.on('contextmenu',e=>{if(!all&&!trash){L.DomEvent.preventDefault(e.originalEvent);poiMenu(e.latlng);}});}
            bounds.extend(line.getBounds());
            line.on('click', errorOrEvent => {
              const event = errorOrEvent;
              if(!all&&!trash)telemetryAt(event.latlng);
              if (adding && !all) {
                openEditor({lat: event.latlng.lat, lon: event.latlng.lng});
              } else if (all) {
                selected = route.id;
                all = false;
                draw().catch(error => status(error.message, true));
              } else if(!mobile.matches&&!matchMedia('(pointer:coarse)').matches) {poiMenu(event.latlng);}
            });
          }
          if (!all) {loadProfile(detail.id,version);renderDetails(detail);}
        } catch (error) {
          if (version !== drawVersion) return;
          if(!all)emptySummary('No se pudo cargar esta actividad.');
          status(error.message, true);
        }
      }

      points = await api('/api/poi');
      if (version !== drawVersion) return;
      renderPois();
      renderDirectionMarkers();
      routeBounds=bounds;updateSpeedTrack();terrain?.availability();
      const frameKey=JSON.stringify([all,heatMode,shownRoutes.map(r=>r.id).sort(),bounds.isValid()?bounds.toBBoxString():null]);
      const firstFrame=lastFrameKey===null, shouldFrame=lastFrameKey!==frameKey;lastFrameKey=frameKey;
      if (bounds.isValid() && (shouldFrame || previousPending?.isValid())) {
        if (mobile.matches && main.dataset.view !== 'map') pendingBounds = bounds;
        else { map.invalidateSize({pan:false}); frameBounds(bounds,firstFrame); }
      }
    }

    for(const id of ['filterYear','filterMonth'])$(id).onchange=()=>{calendarDay=null;calendarMonthFilter=false;if(!all&&!periodRoutes().some(r=>r.id===selected))selected=periodRoutes()[0]?.id||'';draw().catch(e=>status(e.message,true));};
    $('filterToggle').onclick=()=>{const panel=$('routeFilters');panel.hidden=!panel.hidden;$('filterToggle').setAttribute('aria-expanded',String(!panel.hidden));};
    function syncFilterSummary(){const y=$('filterYear').value,m=$('filterMonth').value;const active=!!(y||m||$('bikeFilter').value||$('sort').value!=='date:desc');$('filterToggle').classList.toggle('has-filter',active);$('periodSummary').textContent=[calendarDay?String(calendarDay):'',m?monthNames[Number(m)-1]:'',y].filter(Boolean).join(' · ');const filtered=!trash&&calendarMonthFilter;$('calendarClear').hidden=!(y||m||calendarDay);$('calendarToggle').setAttribute('aria-pressed',String(!trash&&(!$('routeCalendar').hidden||filtered)));const tip=filtered?'Quitar filtro del calendario':$('routeCalendar').hidden?'Calendario de actividades':'Cerrar calendario';$('calendarToggle').title=tip;$('calendarToggle').dataset.tooltip=tip;$('calendarToggle').setAttribute('aria-label',tip);}

    function setCalendarOpen(open){$('routeCalendar').hidden=!open;$('calendarToggle').setAttribute('aria-expanded',String(open));if(open)renderCalendar();syncFilterSummary();}
    function renderCalendar(){
      $('calTitle').textContent=monthNames[calMonth]+' '+calYear;
      const days=new Map();let total=0,meters=0,seconds=0;
      for(const r of list){if(!Bikes.match(r,$('bikeFilter').value))continue;const d=new Date(r.start_time||'');if(d.getFullYear()!==calYear||d.getMonth()!==calMonth)continue;const n=d.getDate();const v=days.get(n)||{count:0,meters:0,bikes:new Map()};v.count++;const bid=r.bike_id||'';v.bikes.set(bid,(v.bikes.get(bid)||0)+1);v.meters+=r.total_distance||0;days.set(n,v);total++;meters+=r.total_distance||0;seconds+=ridingTime(r)||0;}
      const grid=$('calGrid');grid.replaceChildren();for(const d of ['L','M','X','J','V','S','D'])grid.append(el('span',d,'cal-weekday'));
      const offset=(new Date(calYear,calMonth,1).getDay()+6)%7;for(let i=0;i<offset;i++)grid.append(el('span'));
      const today=new Date();const legend=$('calBikeLegend');legend.replaceChildren();const ids=new Set([...days.values()].flatMap(v=>[...v.bikes.keys()]));for(const id of ids){const bike=Bikes.get(id),item=el('span','','cal-bike-key'),dot=el('i');dot.style.background=bike?.color||'var(--bike-unknown)';if(!bike){dot.classList.add('cal-unassigned-key');dot.textContent='?';}item.append(dot,document.createTextNode(bike?.name||'Sin asignar'));legend.append(item);}
      for(let n=1;n<=new Date(calYear,calMonth+1,0).getDate();n++){const b=el('button',String(n),'cal-day');b.type='button';const v=days.get(n);if(v){b.classList.add('has-ride');const colors=[...v.bikes.keys()].sort().map(id=>Bikes.get(id)?.color||'var(--bike-unknown)');b.style.setProperty('--heat',colors.length===1?colors[0]:`conic-gradient(${colors.map((c,i)=>`${c} ${i*100/colors.length}% ${(i+1)*100/colors.length}%`).join(',')})`);b.classList.add('bike-calendar-day');b.classList.add('cal-ink-'+Bikes.calendarInk(colors));if(v.bikes.size===1&&!Bikes.get([...v.bikes.keys()][0]))b.classList.add('cal-unassigned-day');}if(today.getFullYear()===calYear&&today.getMonth()===calMonth&&today.getDate()===n)b.classList.add('today');const desc=`${n} de ${monthNames[calMonth]} de ${calYear}: ${v?v.count+' rutas · '+formatDistanceKmInt(v.meters)+' · '+[...v.bikes].map(([id,count])=>(Bikes.get(id)?.name||'Sin asignar')+': '+count).join(', '):'sin actividades'}`;b.title=desc;b.setAttribute('aria-label',desc);b.setAttribute('aria-pressed',String(calendarDay===n&&Number($('filterYear').value)===calYear&&Number($('filterMonth').value)===calMonth+1));b.onclick=()=>applyCalendar(n);grid.append(b);}
      $('calTotals').textContent=`${total} rutas · ${formatDistanceKmInt(meters)} · ${formatDuration(seconds,false)}`;
    }
    function applyCalendar(day,clear=false){const y=$('filterYear');if(!clear&&![...y.options].some(o=>o.value===String(calYear)))y.add(new Option(calYear,calYear));y.value=clear?'':String(calYear);$('filterMonth').value=clear?'':String(calMonth+1);calendarDay=clear?null:day;calendarMonthFilter=!clear;setCalendarOpen(false);if(!all&&!periodRoutes().some(r=>r.id===selected))selected=periodRoutes()[0]?.id||'';draw().catch(e=>status(e.message,true));}
    $('calendarToggle').onclick=()=>{if(trash)return;if(calendarMonthFilter){applyCalendar(null,true);return;}if($('routeCalendar').hidden){const y=$('filterYear').value,m=$('filterMonth').value;if(y)calYear=Number(y);if(m)calMonth=Number(m)-1;}setCalendarOpen($('routeCalendar').hidden);};
    function moveCal(step){const d=new Date(calYear,calMonth+step,1);calYear=d.getFullYear();calMonth=d.getMonth();renderCalendar();}
    $('calPrev').onclick=()=>moveCal(-1);$('calNext').onclick=()=>moveCal(1);$('calToday').onclick=()=>{const d=new Date();calYear=d.getFullYear();calMonth=d.getMonth();renderCalendar();};$('calMonth').onclick=()=>applyCalendar(null);$('calendarClear').onclick=()=>applyCalendar(null,true);
    document.addEventListener('keydown',e=>{
      if(plannerActive||e.defaultPrevented||e.altKey||e.ctrlKey||e.metaKey||e.shiftKey||document.querySelector('dialog[open]'))return;
      if(e.key==='Escape'){if(moveSession){finishMove(false);return;}if(adding){setAdding(false);}map.closePopup();setCalendarOpen(false);$('routeFilters').hidden=true;$('filterToggle').setAttribute('aria-expanded','false');speedMenu.hidden=true;modeButton.setAttribute('aria-expanded','false');document.querySelector('.map-picker.open .map-picker-label')?.click();return;}
      if(!['ArrowLeft','ArrowRight'].includes(e.key)||trash||moveSession||e.target.closest?.('input,textarea,select,button,[contenteditable],#map'))return;
      const rows=filteredRoutes();if(!rows.length)return;const i=rows.findIndex(r=>r.id===selected);const next=i<0||all?0:i+(e.key==='ArrowRight'?1:-1);if(next<0||next>=rows.length)return;e.preventDefault();selected=rows[next].id;all=false;draw().catch(err=>status(err.message,true));
    });
    let heatSearchTimer;
    $('search').oninput = ()=>{renderList();clearTimeout(heatSearchTimer);if(all&&heatMode&&!trash&&!heatStatsScope)heatSearchTimer=setTimeout(()=>{if(all&&heatMode&&!trash&&!heatStatsScope)draw().catch(e=>status(e.message,true));},350);};
    $('sort').onchange = () => {
      try { localStorage.setItem('ciclorutas.sort', $('sort').value); } catch (_) {}
      renderList();
    };
    try {
      const savedSort = localStorage.getItem('ciclorutas.sort');
      if ([...$('sort').options].some(option => option.value === savedSort)) $('sort').value = savedSort;
    } catch (_) {}

    $('heatToggle').onclick=()=>{heatMode=!(all&&heatMode);all=true;if(mobile.matches)showView('map');draw().catch(e=>status(e.message,true));};
    $('all').onclick = () => { heatMode=false;all = !all; if (mobile.matches) showView('map'); draw().catch(error => status(error.message, true)); };
    const importDialog=$('importDialog'),importInput=$('importFiles'),importApply=$('importApply'),importResults=$('importResults');
    let importFiles=[],importBusy=false,importBatch=null;
    function importState(busy){importBusy=busy;importInput.disabled=busy;$('importBike').disabled=busy;$('importCancel').disabled=busy;importApply.disabled=busy||!importFiles.length;$('importReview').disabled=busy;}
    async function sendImport(file,preview){const data=new FormData();data.append('file',file);if(preview)data.append('preview','1');else data.append('bike_id',$('importBike').value||'auto');return api('/api/import',{method:'POST',body:data});}
    function importMessage(row,file,message,kind=''){row.textContent=file.name+' · '+message;row.className=kind?'import-'+kind:'';}
    function importProgress(title,done,total,message){$('importProgress').hidden=false;$('importHeadline').textContent=title;$('importMeter').max=Math.max(1,total);$('importMeter').value=done;$('importSummary').textContent=message;}
    function updateImportButton(retry=false){importApply.hidden=!importFiles.length;importApply.textContent=(retry?'Reintentar ':'Importar ')+importFiles.length+(importFiles.length===1?' actividad':' actividades');}
    async function inspectImports(files){
      if(importBusy||!files.length)return;
      importBatch={total:files.length,imported:0,duplicates:0,invalid:0,failed:0,matches:0};importFiles=[];importResults.replaceChildren();$('importReview').hidden=true;importState(true);importApply.hidden=false;
      let done=0;
      for(const file of files){
        importProgress(`Comprobando archivo ${done+1} de ${files.length}…`,done,files.length,'Todavía no se están guardando actividades.');
        const row=el('div',file.name+' · comprobando…');importResults.append(row);
        try{const r=await sendImport(file,true);if(r.status==='duplicate'){importBatch.duplicates++;importMessage(row,file,'Duplicado exacto · omitido','warning');}else if(r.status==='ready'){importMessage(row,file,(r.matches?'Posible duplicado · ':'Preparado')+(Number.isFinite(r.distance)?' · '+formatDistanceKm(r.distance):'')+(Number.isFinite(r.duration)?' · '+formatDuration(r.duration,false):''));importFiles.push({file,row});}else throw new Error('Archivo inválido o no se pudo cargar');}catch(e){importBatch.invalid++;importMessage(row,file,e.message||'Archivo inválido o no se pudo cargar','error');}done++;
      }
      importProgress('Comprobación finalizada',done,files.length,`${importFiles.length} preparados · ${importBatch.duplicates} duplicados · ${importBatch.invalid} errores. `+(importFiles.length?'Pulsa Importar para guardar las actividades.':'No hay archivos preparados. Puedes cerrar la ventana.'));
      importState(false);updateImportButton();
    }
    $('importToggle').onclick=()=>{importFiles=[];importBatch=null;importInput.value='';importResults.replaceChildren();$('importProgress').hidden=true;$('importReview').hidden=true;importApply.hidden=false;importApply.textContent='Importar';importState(false);importDialog.showModal();};
    $('importCancel').onclick=()=>{if(!importBusy)importDialog.close();};importDialog.addEventListener('cancel',e=>{if(importBusy)e.preventDefault();});importInput.onchange=()=>inspectImports([...importInput.files]);
    $('importDrop').ondragover=e=>{e.preventDefault();};$('importDrop').ondrop=e=>{e.preventDefault();inspectImports([...e.dataTransfer.files]);};
    $('importReview').onclick=()=>{if(!importBusy){importDialog.close();globalThis.Ciclorutas.Duplicates.open();}};
    importApply.onclick=async()=>{
      if(importBusy||!importFiles.length||!importBatch)return;
      importState(true);const ids=[],failed=[],batch=importBatch,attempt=importFiles.length;let done=0,reloadWarning='';
      for(const {file,row} of importFiles){
        importProgress(`Importando archivo ${done+1} de ${attempt}…`,done,attempt,'Guardando actividades. No cierres esta ventana.');importMessage(row,file,'Guardando…');
        try{const r=await sendImport(file,false);if(r.status==='duplicate'){batch.duplicates++;importMessage(row,file,'Duplicado exacto · omitido','warning');}else if(r.status==='imported'&&r.id){ids.push(r.id);batch.imported++;if(r.matches)batch.matches++;importMessage(row,file,r.matches?'Importado · revisar en Duplicados':'Importado',r.matches?'warning':'success');}else throw new Error('Archivo inválido o no se pudo cargar');}catch(e){importMessage(row,file,e.message||'No se pudo confirmar la importación','error');failed.push({file,row});}done++;
      }
      batch.failed=failed.length;importFiles=failed;
      try{if(ids.length){importProgress('Actualizando listado…',attempt,attempt,'Los archivos confirmados ya están guardados.');const loaded=await load(true,ids);if(!loaded)reloadWarning=' No se pudo actualizar el listado; pulsa Actualizar después de cerrar.';}}catch(e){reloadWarning=' No se pudo actualizar el listado; pulsa Actualizar después de cerrar.';}
      finally{const errors=batch.invalid+batch.failed;importProgress(errors?'Importación finalizada con incidencias':'Importación finalizada',attempt,attempt,`${batch.total} archivos · ${batch.imported} importados · ${batch.duplicates} duplicados omitidos · ${errors} errores${batch.matches?' · '+batch.matches+' posibles coincidencias pendientes':''}. `+(batch.failed?'Puedes reintentar los archivos no confirmados; los duplicados exactos se omiten. ':'')+'Ya puedes cerrar con seguridad: no se cancelarán las actividades guardadas.'+reloadWarning);$('importReview').hidden=!batch.matches;importState(false);updateImportButton(true);globalThis.Ciclorutas.Duplicates.refreshCount();}
    };
    globalThis.Ciclorutas.Duplicates.init({reload:()=>load(true)});
    History.init({renderSummary:renderStats,badgesChanged:()=>{if(!trash)updateRecordBadges();},open:(id,interval)=>openRecord(id,interval).catch(e=>status(e.message,true)),openGroup:openRecordGroup});
    Bikes.init({routes:()=>trash?[]:list,filtered:()=>trash?[]:filteredRoutes(),reload:()=>load(),error:e=>status(e,true)});
    $('bikeFilter').onchange=()=>{if(!all&&!periodRoutes().some(r=>r.id===selected))selected=periodRoutes()[0]?.id||'';draw().catch(e=>status(e.message,true));};
    $('refresh').onclick = () => load(true);
    let immichLast=null,immichRefreshPending=false;
    let syncBusy=false;
    function editingNow(){return !!document.querySelector('dialog[open],.activity-name-form:not([hidden]),.annotation-form:not([hidden]),input:focus,textarea:focus,[contenteditable=true]:focus')||adding||moveSession||plannedEditor.active();}
    async function synchronize(){
      if(syncBusy||document.hidden||editingNow()||terrain?.active()||(!plannerActive&&$('routes').getAttribute('aria-busy')==='true'))return;
      syncBusy=true;const ver=drawVersion,wasTrash=trash,wasPlanner=plannerActive,loadAtStart=catalogLoadToken,editAtStart=metadataEpoch;
      try{
        if(wasPlanner){await planner.sync();return;}
        const [incoming,nextPoints]=await Promise.all([api('/api/routes?'+new URLSearchParams({trash:trash?'1':'0'}),{snapshot:list}),api('/api/poi',{snapshot:points})]);
        if(editAtStart!==metadataEpoch||ver!==drawVersion||loadAtStart!==catalogLoadToken||wasTrash!==trash||wasPlanner!==plannerActive||editingNow())return;
        if(!Array.isArray(incoming)||!Array.isArray(nextPoints))return;
        const old=list.find(r=>r.id===selected),next=incoming.find(r=>r.id===selected);
        const changed=list!==incoming&&JSON.stringify(list)!==JSON.stringify(incoming),poiChanged=points!==nextPoints&&JSON.stringify(points)!==JSON.stringify(nextPoints);
        if(!changed&&!poiChanged)return;
        if((old&&!next)||(!selected&&incoming.length)||all&&changed){list=incoming;const preserve=all&&changed,center=map.getCenter(),zoom=map.getZoom();if(!all&&!trash)selected=periodRoutes()[0]?.id||'';await draw();if(preserve&&drawVersion===ver+1){map.stop();map.setView(center,zoom,{animate:false});}return;}
        let detail=null;
        if(old&&next&&(old.name!==next.name||old.note!==next.note||old.bike_id!==next.bike_id)){
          detail=await api('/api/routes/'+encodeURIComponent(selected));
          if(editAtStart!==metadataEpoch||ver!==drawVersion||loadAtStart!==catalogLoadToken||wasTrash!==trash||wasPlanner!==plannerActive||editingNow())return;
        }
        list=incoming;setupPeriods();renderList();
        if(detail)renderDetails(detail);
        if(poiChanged){points=nextPoints;renderPois(true);}
      }catch(e){console.warn('Sincronización:',e.message);}finally{syncBusy=false;}
    }
    window.addEventListener('focus',()=>synchronize());
    document.addEventListener('visibilitychange',()=>{if(!document.hidden)synchronize();});
    setInterval(synchronize,30000);
    function renderImmichStatus(s){const button=$('immichSync'),msg=$('immichStatus');button.hidden=!s.enabled;msg.hidden=!s.enabled;button.setAttribute('aria-busy',String(!!s.running));button.classList.toggle('immich-warning',!!s.error&&!s.running);button.dataset.tooltip=s.running?'Immich: buscando fotografías…':s.error?'Immich: búsqueda con incidencias. Pulsa para ver detalles.':'Buscar fotos en Immich';button.setAttribute('aria-label',button.dataset.tooltip);msg.classList.toggle('error',!!s.error&&!s.running);msg.textContent=s.running?'Buscando fotografías…':s.error?'Búsqueda con incidencias: '+s.error+'. Las actividades no se ven afectadas. Fotos incorporadas: '+s.imported+'.':s.last?'Última búsqueda: '+s.imported+' fotos nuevas.':'Todavía no se ha realizado una búsqueda.';$('immichForm').querySelector('[value=accept]').disabled=!!s.running;}
    async function checkImmich(){try{const s=await api('/api/immich/status');renderImmichStatus(s);if(!s.enabled)return;if(immichLast!==null&&s.last!==immichLast&&s.imported>0)immichRefreshPending=true;immichLast=s.last||'';if(immichRefreshPending&&!adding&&!moveSession&&!document.querySelector('dialog[open]')){immichRefreshPending=false;await synchronize();}}catch(e){console.warn('Immich status unavailable');}}
    $('logoutForm').onsubmit=async e=>{e.preventDefault();if(await askConfirm('¿Cerrar sesión?',true,'Cerrar sesión'))e.target.submit();};
    $('immichSync').onclick=()=>{const dialog=$('immichDialog'),form=$('immichForm');form.reset();const current=form.querySelector('[value=route]');current.disabled=all||trash||!selected;form.elements.scope.value=current.disabled?'all':'route';const rid=selected;dialog.returnValue='cancel';dialog.addEventListener('close',async()=>{if(dialog.returnValue!=='accept')return;try{await api('/api/immich/sync',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({scope:form.elements.scope.value,route:rid,restore:form.elements.restore.checked})});renderImmichStatus({enabled:true,running:true});}catch(e){renderImmichStatus({enabled:true,error:e.message,imported:0});status('No se pudo solicitar la búsqueda de fotos.',true);}},{once:true});dialog.showModal();checkImmich();};
    globalThis.Ciclorutas.checkImmich=checkImmich;
    checkImmich();setInterval(()=>{if(!document.hidden)checkImmich();},15000);
    document.addEventListener('visibilitychange',()=>{if(!document.hidden)checkImmich();});
    let activePeriod=null,activityCatalogNeedsReload=false;
    function leaveActivityTrash(){trash=false;selected='';all=false;restorePeriod=!!activePeriod;calendarDay=null;calendarMonthFilter=false;$('calendarToggle').disabled=false;activityCatalogNeedsReload=true;++catalogLoadToken;}
    $('trash').onclick = () => {
      if(trash){leaveActivityTrash();activityCatalogNeedsReload=false;load();return;}
      activePeriod={year:$('filterYear').value,month:$('filterMonth').value,day:calendarDay,calendar:calendarMonthFilter};
      try{localStorage.setItem('ciclorutas.period',JSON.stringify(activePeriod));}catch(_){}
      trash=true;selected='';all=false;calendarDay=null;calendarMonthFilter=false;$('filterYear').value='';$('filterMonth').value='';setCalendarOpen(false);$('calendarToggle').disabled=true;load();
    };
    map.on('click', event => { if (!plannerActive && adding && !all && !trash) openEditor({lat: event.latlng.lat, lon: event.latlng.lng}); });

    $('cancel').onclick = () => $('editor').close();
    $('form').elements.photo.onchange=async()=>{updatePoiType();const check=++gpsCheck;gpsCoords=null;$('gps').hidden=true;const file=$('form').elements.photo.files[0];if(!file)return;const data=new FormData();data.append('photo',file);try{const result=await api('/api/geotag',{method:'POST',body:data});if(check!==gpsCheck||!$('editor').open)return;gpsCoords=result;$('gps').hidden=false;}catch(_){} };
    $('gps').onclick=()=>{if(!gpsCoords)return;setPoiCoordinate('lat',gpsCoords.lat);setPoiCoordinate('lon',gpsCoords.lon);$('editstatus').textContent='Ubicación GPS recuperada.';$('editstatus').classList.remove('error');};
    $('form').onsubmit = async event => {
      event.preventDefault();
      try {
        const data=new FormData($('form'));for(const field of ['lat','lon'])data.set(field,poiCoordinate(field));
        await api('/api/poi', {method: 'POST', body: data});
        const edited=list.find(r=>r.id===data.get('route'));if(edited)edited.personalized=true;
        $('editor').close();
        points = await api('/api/poi');
        for (const route of list) {
          const own = points.filter(p => p.route === route.id);
          route.poi_has_photo = own.some(p => !!p.photo);
          route.poi_text_only = own.some(p => !p.photo);
          route.poi_search = own.map(p=>[p.name,p.note].join(' ')).join(' ');
        }
        renderList();
        renderPois();
      } catch (error) {
        $('editstatus').textContent = error.message;$('editstatus').classList.add('error');
      }
    };
    $('delete').onclick = async () => {
      if (!await askConfirm('¿Eliminar este punto y su foto?',true)) return;
      try {
        await api('/api/poi/' + $('form').elements.id.value, {method: 'DELETE'});
        $('editor').close();
        points = await api('/api/poi');
        for (const route of list) {
          const own = points.filter(p => p.route === route.id);
          route.poi_has_photo = own.some(p => !!p.photo);
          route.poi_text_only = own.some(p => !p.photo);
          route.poi_search = own.map(p=>[p.name,p.note].join(' ')).join(' ');
        }
        renderList();
        renderPois();
      } catch (error) {
        $('editstatus').textContent = error.message;$('editstatus').classList.add('error');
      }
    };

    globalThis.Ciclorutas.getAppearance=()=>({theme:themeChoice,map_light:desiredBase('light'),map_dark:desiredBase('dark'),arrows:showArrows,compass:weatherVisible,telemetry:telemetryVisible,trophies:showTrophies});
    globalThis.Ciclorutas.availableMaps=()=>mapGroups.flatMap(([,names])=>names.filter(hasBase));
    globalThis.Ciclorutas.applyAppearance=p=>{
      if(['auto','light','dark'].includes(p.theme)){themeChoice=p.theme;saveTheme();applyTheme();}
      for(const t of ['light','dark'])if(hasBase(p['map_'+t]))writeMapPref('ciclorutas.basemap.'+t,p['map_'+t]);
      if(typeof p.arrows==='boolean'){showArrows=p.arrows;writeMapPref('ciclorutas.arrows',String(p.arrows));renderDirectionMarkers();}
      if(typeof p.trophies==='boolean'){showTrophies=p.trophies;writeMapPref('ciclorutas.trophies',String(p.trophies));updateRecordBadges();}
      if(typeof p.compass==='boolean'){weatherVisible=p.compass;if(compassCheck)compassCheck.checked=p.compass;writeMapPref('ciclorutas.weather.compass',String(p.compass));paintCompass();}
      if(typeof p.telemetry==='boolean'){telemetryVisible=p.telemetry;if(telemetryOption)telemetryOption.checked=p.telemetry;writeMapPref('ciclorutas.telemetry',String(p.telemetry));paintTelemetry();if(telemetryVisible&&!all&&!trash&&selected&&speedTrackId!==selected)fetchTrack(selected,drawVersion);}
      const target=desiredBase(effectiveTheme());if(target!==baseName||pendingVector)chooseBase(target);
    };
    const plannerPane=map.createPane('plannerTrackPane');plannerPane.style.zIndex='415';
    const plannerRenderer=L.canvas({pane:'plannerTrackPane',padding:.3});
    const plannerLayer=L.layerGroup().addTo(map);
    let terrainPlanSegments=[];
    let activityView='map',planView='routes';
    const explorationLayer=L.layerGroup().addTo(map),plannerHeatLayer=L.layerGroup().addTo(map);
    let exploreBounds=null,planHeatToken=0,planHeatPaths=null,planHeatSize=null;
    const explorationColors=Ciclorutas.PlannerExploration.colors;
    let explorationKey;
    const explorationControl=L.control({position:'topright'});
    explorationControl.onAdd=()=>{explorationKey=L.DomUtil.create('div','plan-explore-key');explorationKey.hidden=true;L.DomEvent.disableClickPropagation(explorationKey);L.DomEvent.disableScrollPropagation(explorationKey);return explorationKey;};explorationControl.addTo(map);
    function clearExploreHeat(){++planHeatToken;planHeatPaths=null;planHeatSize=null;plannerHeatLayer.clearLayers();}
    function clearExplore(){explorationLayer.clearLayers();clearExploreHeat();exploreBounds=null;explorationKey.hidden=true;terrain?.availability();}
    function drawExplore(groups,actual=null){
      if(!plannerActive||plannedEditor.active())return;terrain?.leave();$('terrainToggle').disabled=true;
      explorationLayer.clearLayers();exploreBounds=null;
      if(actual)clearExploreHeat();
      const opts={renderer:plannerRenderer,pane:'plannerTrackPane',interactive:false,smoothFactor:0,lineCap:'round',lineJoin:'round'};
      for(const key of ['known','fresh'])if(groups[key]?.length)L.polyline(groups[key],{...opts,color:explorationColors[key],weight:5,opacity:1}).addTo(explorationLayer);
      if(actual?.length){L.polyline(actual,{...opts,color:explorationColors.actual,weight:4,opacity:1,dashArray:'6 6'}).addTo(explorationLayer);exploreBounds=L.latLngBounds([]);if(routeBounds?.isValid())exploreBounds.extend(routeBounds);for(const path of actual)if(path.length)exploreBounds.extend(L.latLngBounds(path));if(exploreBounds.isValid()){if(mobile.matches&&main.dataset.view!=='map')pendingBounds=exploreBounds;else frameBounds(exploreBounds);}}
      explorationKey.replaceChildren();for(const [k,t] of [['known','Conocido'],['fresh','Sin coincidencia'],...(actual?[['actual','Realizado']]:[])]){const n=el('span'),i=el('i');i.style.background=explorationColors[k];n.append(i,document.createTextNode(t));explorationKey.append(n);}explorationKey.hidden=false;
    }
    function drawPlannerHeat(){
      if(!plannerActive||!planHeatPaths)return;
      const zoom=map.getZoom(),size=Heat.lineResolution(zoom),weight=Heat.lineWeight(zoom);
      if(planHeatSize===size){plannerHeatLayer.eachLayer(l=>l.setStyle({weight:weight+(l.options.heatHalo?3:0)}));return;}
      planHeatSize=size;const data=Heat.lines(planHeatPaths,size);plannerHeatLayer.clearLayers();heatPane.style.opacity=String(heatOpacity/100);
      for(const [bucket,paths] of [...data.groups].sort((a,b)=>a[0]-b[0]))L.polyline(paths,{renderer:heatRenderer,pane:'routeHeatPane',color:Heat.color(bucket+1,12),weight:weight+3,opacity:.18,heatHalo:true,interactive:false,smoothFactor:0}).addTo(plannerHeatLayer);
      for(const [bucket,paths] of [...data.groups].sort((a,b)=>a[0]-b[0]))L.polyline(paths,{renderer:heatRenderer,pane:'routeHeatPane',color:Heat.color(bucket+1,12),weight,opacity:1,interactive:false,smoothFactor:0}).addTo(plannerHeatLayer);
    }
    map.on('zoomend',drawPlannerHeat);
    async function exploreHeat(enable,valid=()=>true){
      clearExploreHeat();if(!enable||!plannerActive){terrain?.availability();return;}terrain?.leave();$('terrainToggle').disabled=true;
      const token=planHeatToken,alive=()=>plannerActive&&!plannedEditor.active()&&token===planHeatToken&&valid();
      const activities=await api('/api/routes');if(!alive())return;
      const ids=activities.filter(r=>!r.error).map(r=>r.id),paths=[];let errors=0;
      for(let i=0;i<ids.length;i+=10){const data=await api('/api/tracks',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ids:ids.slice(i,i+10)})});if(!alive())return;paths.push(...data.tracks.map(r=>r.points||[]));errors+=data.errors.length;}
      if(!alive())return;planHeatPaths=paths;drawPlannerHeat();return {errors,count:paths.length};
    }
    function clearPlannerMap(){clearExplore();terrainPlanSegments=[];plannerLayer.clearLayers();directionPoints=[];directions.clearLayers();pendingBounds=null;routeBounds=null;clearProfileMarker();}
    function drawPlanned(route,others,showAll,fit){
      if(!plannerActive)return;terrain?.leave();clearPlannerMap();profile=[];smoothProfile=[];profileHover=null;profileRoute='';
      const bounds=L.latLngBounds([]);const add=(segments,chosen,id)=>{for(const pts of segments){if(!pts.length)continue;const coords=chosen?pts.map(p=>p.slice(0,2)):pts;bounds.extend(L.latLngBounds(coords));if(coords.length<2)continue;const opts={renderer:plannerRenderer,pane:'plannerTrackPane',smoothFactor:0,lineCap:'round',lineJoin:'round',bubblingMouseEvents:false};if(chosen)L.polyline(coords,{...opts,color:'#202522',weight:7,opacity:.85,interactive:false}).addTo(plannerLayer);const line=L.polyline(coords,{...opts,plannedSelected:chosen,color:chosen?Ciclorutas.Terrain3D.routeColor(baseName):'#608d86',weight:chosen?4.8:3,opacity:chosen?1:.6,interactive:!chosen}).addTo(plannerLayer);if(!chosen)line.on('click',()=>planner.choose(id));}};
      for(const r of others)add(r.segments,false,r.id);
      if(route){for(const p of route.pois||[]){const kind=effectivePoiType(p),[,color,icon]=poiTypes[kind];const marker=L.marker([p.lat,p.lon],{title:p.name||'POI',icon:L.divIcon({className:'poi-symbol category',html:`<span style="background:${color}"><svg viewBox="0 0 24 24" aria-hidden="true">${uiPaths[icon]}</svg></span>`,iconSize:[24,24],iconAnchor:[12,29]})}).addTo(plannerLayer);const popup=el('div');popup.append(el('strong',p.name||'POI'),el('p',p.note||''));marker.bindPopup(popup);}terrainPlanSegments=route.segments;add(route.segments,true,route.id);directionPoints=route.overview||route.segments.map(seg=>seg.map(p=>p.slice(0,2)));profile=route.segments.flatMap(seg=>seg.map((p,i)=>[p[3],p[2],p.slice(0,2),null,null,null,null,null,i===0]));profileMessage=route.alt_min==null?'Sin datos de altura':route.alt_complete?'Desliza sobre el perfil para localizar un punto':'Datos de altura incompletos';$('mobileMapStatus').textContent=route.name+' · '+formatDistanceKm(route.distance);}
      else{profileMessage='Selecciona una ruta';$('mobileMapStatus').textContent='';}
      routeBounds=bounds;fitButton.disabled=!bounds.isValid();modeButton.disabled=true;
      if(bounds.isValid()&&fit){if(mobile.matches&&main.dataset.view!=='map')pendingBounds=bounds;else {map.invalidateSize({pan:false});frameBounds(bounds);}}
      renderDirectionMarkers();paintProfile();terrain?.availability();
    }
    function switchWorkspace(planned){
      if(plannerActive===planned||plannedEditor.active())return;lastFrameKey=null;terrain?.leave();$('terrainToggle').disabled=true;
      if(planned){activityView=main.dataset.view;if(trash)leaveActivityTrash();plannerActive=true;++drawVersion;stopRouteTouch();if(moveSession)finishMove(false,false);setAdding(false);clearWeather();clearRecordHighlight();map.closePopup();
        tracks.clearLayers();outlines.clearLayers();heatLayer.clearLayers();speedLayer.clearLayers();kmLayer.clearLayers();markers.clearLayers();poiEntries=[];clearPlannerMap();speedTrack=[];speedTrackId='';speedRequest=null;overviewPaths=null;heatData=null;heatKey.hidden=true;keyNode.hidden=true;speedMenu.hidden=true;modeButton.disabled=true;otherPoiCheck.disabled=true;resetProfile('Selecciona una ruta');main.classList.remove('heat-active');const hs=document.querySelector('.desktop-layout [data-panel="elevation"]');hs.disabled=false;hs.setAttribute('aria-checked',String(!main.classList.contains('hide-elevation')));document.querySelector('.mobile-nav [data-view="elevation"]').disabled=false;
        $('statsToggle').disabled=true;$('compareToggle').disabled=true;$('duplicatesToggle').disabled=true;paintTelemetry();paintCompass();
      }else{planView=main.dataset.view;planner.leave();clearPlannerMap();plannerActive=false;++drawVersion;$('compareToggle').disabled=false;$('duplicatesToggle').disabled=false;$('statsToggle').disabled=trash;}
      document.body.classList.toggle('planner-active',planned);$('activitiesMode').setAttribute('aria-pressed',String(!planned));$('plannerMode').setAttribute('aria-pressed',String(planned));$('plannerCatalog').hidden=!planned;$('planDetails').hidden=!planned;document.querySelector('.right').setAttribute('aria-label',planned?'Detalles de ruta planificada':'Detalles de actividad');status('');
      showView(planned?planView:activityView);if(planned)planner.enter();else if(activityCatalogNeedsReload){activityCatalogNeedsReload=false;load();}else draw().catch(e=>status(e.message,true));
    }
    const mapLocation=Ciclorutas.MapLocation.init(map,L);
    const plannedEditor=Ciclorutas.PlannedEditor.init({map,L,draw:drawPlanned,showMap:()=>{terrain?.leave();$('terrainToggle').disabled=true;showView('map');},finish:id=>planner.editorFinished(id),confirm:Ciclorutas.askConfirm});
    planner=Ciclorutas.Planner.init({editor:plannedEditor,draw:drawPlanned,explore:drawExplore,clearExplore,exploreHeat,status,showMap:()=>{if(mobile.matches)showView('map');},showDetails:()=>{if(mobile.matches)showView('details');}});
    $('activitiesMode').onclick=()=>switchWorkspace(false);$('plannerMode').onclick=()=>switchWorkspace(true);
    terrain=Ciclorutas.Terrain3D.init({leaf:map,
      allowed:()=>!!routeBounds?.isValid()&&!adding&&!moveSession&&(!plannerActive?(!all&&!trash&&!!selected):(!plannedEditor.active()&&!exploreBounds&&!planHeatPaths&&explorationKey.hidden&&directionPoints.length>0)),
      bounds:()=>routeBounds,
      suspend:()=>{suspended=true;suspendedBase=baseSelect?.value||baseName;++baseRequest;if(pendingVector){map.removeLayer(pendingVector);pendingVector=null;}if(isVector(baseName)){map.removeLayer(currentBase);const fallback=fallbackFor(baseName);currentBase=baseMaps[fallback];baseName=fallback;currentBase.addTo(map);}map.closePopup();},
      resume:()=>{if(!suspended)return;suspended=false;const name=suspendedBase;suspendedBase=null;map.invalidateSize({pan:false});if(name)chooseBase(name);},
      snapshot:base=>{const lines=[];if(plannerActive){for(const coords of terrainPlanSegments)lines.push({coords,color:Ciclorutas.Terrain3D.routeColor(base),width:5});}else{const colored=colorBySpeed&&speedLayer.getLayers().some(l=>l.options.color!=='#111');const group=colored?speedLayer:tracks;group.eachLayer(l=>{if(l.options.color!=='#111')lines.push({coords:l.getLatLngs(),color:colored||(all&&bikeMapColor)?l.options.color:Ciclorutas.Terrain3D.routeColor(base),width:5});});}const seg=Ciclorutas.Terrain3D.segments(plannerActive?terrainPlanSegments:directionPoints);return {lines,ends:seg.length?[seg[0][0],seg.at(-1).at(-1)]:[],pois:plannerActive?[]:poiEntries.map(e=>e.point),legend:!plannerActive&&!keyNode.hidden?keyNode.cloneNode(true):null};},
      poi:p=>{const box=el('div','','poi-popup-body');box.append(el('strong',p.name||'POI'));if(p.note)box.append(el('p',p.note));if(p.photo){const img=document.createElement('img');img.src='/photos/'+encodeURIComponent(p.photo);img.alt=p.name||'Fotografía';box.append(photoButton(p,img));}const edit=el('button','Editar');edit.onclick=()=>openEditor(p);box.append(edit);return box;},
      hover:p=>{if(!plannerActive)hoverFromMap(p);},unhover:()=>{hoverPos=null;profileHover=null;clearProfileMarker();paintProfile();}
    });
    installTooltips();
    load();
  