// Independent, read-only terrain viewer. No network activity until enter().
(function(C){
  'use strict';
  const ign='© <a href="https://www.ign.es/">IGN / CNIG</a> (CC BY 4.0)';
  const osm='© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors';
  const dem={
    ign:{type:'raster-dem',tiles:['https://xyz-mdt.idee.es/1.0.0/raster-dem/{z}/{x}/{y}.png'],encoding:'mapbox',tileSize:512,minzoom:5,maxzoom:15,attribution:ign},
    global:{type:'raster-dem',url:'https://tiles.mapterhorn.com/tilejson.json',encoding:'terrarium',tileSize:512,attribution:'<a href="https://mapterhorn.com/attribution">© Mapterhorn</a>'}
  };
  const bases={
    topo:{tiles:['https://a.tile.opentopomap.org/{z}/{x}/{y}.png','https://b.tile.opentopomap.org/{z}/{x}/{y}.png','https://c.tile.opentopomap.org/{z}/{x}/{y}.png'],maxzoom:17,attribution:osm+' · <a href="https://opentopomap.org">OpenTopoMap</a> (CC BY-SA)'},
    sat:{tiles:['https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'],maxzoom:19,attribution:'Tiles © Esri — Esri, Maxar, Earthstar Geographics and GIS User Community'},
    light:{tiles:['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],maxzoom:19,attribution:osm},
    dark:{tiles:['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],maxzoom:19,attribution:osm}
  };
  const collection=features=>({type:'FeatureCollection',features});
  const point=(p,properties={})=>({type:'Feature',geometry:{type:'Point',coordinates:[p[1],p[0]]},properties});
  const isPosition=p=>p&&((Array.isArray(p)&&p.length>=2&&!Array.isArray(p[0])&&typeof p[0]!=='object')||(!Array.isArray(p)&&typeof p==='object'&&'lat' in p));
  function segments(input){
    if(!Array.isArray(input)||!input.length)return [];
    if(!input.some(isPosition))return input.flatMap(segments);
    const result=[];let part=[];
    const flush=()=>{if(part.length>1)result.push(part);part=[];};
    for(const p of input){
      const lat=p?.lat??p?.[0],lng=p?.lng??p?.[1];
      if(Number.isFinite(lat)&&Number.isFinite(lng)&&Math.abs(lat)<=90&&Math.abs(lng)<=180)part.push([lat,lng]);
      else flush();
    }
    flush();return result;
  }
  const highContrastMap=base=>['sat','dark','Satélite','PNOA España','IGN Híbrido','CARTO Dark Matter','Immich Dark'].includes(base);
  const routeColor=base=>highContrastMap(base)?'#ffdf38':'#287b68';
  function geometry(lines){
    return collection(lines.flatMap(l=>segments(l.coords).map(s=>({type:'Feature',geometry:{type:'LineString',coordinates:s.map(p=>[p[1],p[0]])},properties:{color:l.color||'#36a67c',width:l.width||5}}))));
  }
  function provider(center){
    // Approximate bounds, not political boundaries or a guaranteed data extent.
    // IGN is preferred here; missing coverage falls back to Mapterhorn.
    const [x,y]=center;
    return ((x>=-10&&x<=4.5&&y>=35.5&&y<=44)||(x>=-18.5&&x<=-13&&y>=27&&y<=30))?'ign':'global';
  }
  function style(base,source,data){
    return {version:8,
      sources:{base:{type:'raster',tileSize:256,...bases[base]},dem:{...dem[source]},route:{type:'geojson',data:data.lines},ends:{type:'geojson',data:data.ends},pois:{type:'geojson',data:data.pois},cursor:{type:'geojson',data:collection([])}},
      terrain:{source:'dem',exaggeration:1},
      layers:[
        {id:'base',type:'raster',source:'base',paint:base==='dark'?{'raster-brightness-max':0.55,'raster-saturation':-0.65}:{}},
        {id:'shade',type:'hillshade',source:'dem',paint:{'hillshade-exaggeration':0.22}},
        {id:'outline',type:'line',source:'route',layout:{'line-cap':'round','line-join':'round'},paint:{'line-color':'#172321','line-width':['+', ['get','width'],2]}},
        {id:'route',type:'line',source:'route',layout:{'line-cap':'round','line-join':'round'},paint:{'line-color':['get','color'],'line-width':['get','width']}},
        ...['ends','pois','cursor'].map(id=>({id,type:'circle',source:id,paint:{'circle-radius':id==='cursor'?7:6,'circle-color':id==='cursor'?'#ffffff':['get','color'],'circle-stroke-color':id==='cursor'?'#202522':'#fff','circle-stroke-width':2}}))
      ]
    };
  }
  function init(opts){
    const byId=id=>document.getElementById(id);
    const legend=byId('terrainLegend');
    const host=byId('terrainMap'),toggle=byId('terrainToggle'),controls=byId('terrainControls'),baseSelect=byId('terrainBase'),notice=byId('terrainNotice'),key=byId('terrainProvider');
    let gl=null,active=false,ticket=0,base='topo',source='global',timer=null,loaded=false,cursor=null,poiPopup=null,rawPois=[],fallbackMessage='';
    function syncToggle(){
      const label=active?'Volver al mapa 2D':'Activar relieve 3D';
      toggle.setAttribute('aria-pressed',String(active));
      toggle.setAttribute('title',label);
      toggle.setAttribute('aria-label',label);
    }
    syncToggle();
    function report(s){notice.textContent=s;notice.hidden=!s;}
    let removePinch=null;
    function destroy(){
      removePinch?.();removePinch=null;
      clearTimeout(timer);timer=null;loaded=false;poiPopup=null;rawPois=[];
      const old=gl;gl=null;
      try{old?.remove();}catch(e){console.warn('Retirada del mapa 3D:',e);}
      host.replaceChildren();legend.replaceChildren();legend.hidden=true;
    }
    function leave(message=''){
      if(!active)return;
      ++ticket;active=false;cursor=null;destroy();host.hidden=true;controls.hidden=true;
      opts.leaf.getContainer().style.visibility='';syncToggle();
      opts.resume();report(message);
    }
    function data(){
      const d=opts.snapshot(base);
      legend.replaceChildren();if(d.legend)legend.append(d.legend);legend.hidden=!d.legend;
      rawPois=d.pois.filter(p=>Number.isFinite(p.lat)&&Number.isFinite(p.lon));
      return {lines:geometry(d.lines),ends:collection(d.ends.map((p,i)=>point(p,{color:i===0?'#23874e':'#c23b3b'}))),pois:collection(rawPois.map((p,i)=>point([p.lat,p.lon],{color:'#ad7437',index:i})))};
    }
    function update(){
      if(!gl||!loaded)return;
      const d=data();
      for(const k of ['route','ends','pois'])gl.getSource(k)?.setData(k==='route'?d.lines:d[k]);
    }
    function locate(p){
      // Do not retain profile data for inactive routes.
      if(!active)return;
      cursor=p;
      if(gl&&loaded)gl.getSource('cursor')?.setData(collection(p?[point(p)]:[]));
    }
    function camera(){const c=gl.getCenter();return [[c.lng,c.lat],gl.getZoom(),gl.getPitch(),gl.getBearing()];}
    function startStyle(center,zoom,pitch,bearing,t){
      const d=data(),api=window.maplibregl;
      let errors=0,baseErrors=0;
      gl=new api.Map({container:host,style:style(base,source,d),center,zoom:Math.max(3,zoom),pitch,bearing,maxPitch:60,maxZoom:19,attributionControl:true,renderWorldCopies:false});
      removePinch=C.installPinch?.(host,(delta,e)=>{const rect=host.getBoundingClientRect(),p=[e.clientX-rect.left,e.clientY-rect.top];const around=Number.isFinite(p[0])&&Number.isFinite(p[1])?gl.unproject(p):gl.getCenter();gl.zoomTo(Math.max(gl.getMinZoom(),Math.min(gl.getMaxZoom(),gl.getZoom()+delta)),{around,duration:0});});
      const instance=gl,live=()=>active&&ticket===t&&gl===instance;
      key.textContent=source==='ign'?'Relieve: IGN':'Relieve: Mapterhorn';
      gl.addControl(new api.NavigationControl({visualizePitch:true}),'top-right');
      function fail(outside=false){
        if(!live())return;
        if(source==='ign'){
          const view=camera();destroy();source='global';
          fallbackMessage=outside?'Fuera del área de IGN; usando Mapterhorn.':'IGN no disponible; usando Mapterhorn.';
          report(fallbackMessage);
          try{startStyle(...view,t);}catch(e){console.warn(e);leave('No se pudo iniciar el relieve 3D.');}
        }else leave('Relieve 3D no disponible. Se ha recuperado el mapa 2D.');
      }
      timer=setTimeout(()=>{if(!loaded)fail();},22000);
      gl.on('error',e=>{
        if(!live())return;
        const msg=String(e.error?.message||'');
        const id=e.sourceId||e.tile?.source||(msg.includes('xyz-mdt.idee.es')||msg.includes('mapterhorn.com')?'dem':null);
        if(id==='dem')fail();
        else if(id==='base'){if(++baseErrors>=6)leave('Cartografía 3D no disponible.');}
        else if(!loaded&&++errors>=4)fail();
      });
      gl.on('load',()=>{
        if(!live())return;
        clearTimeout(timer);timer=null;loaded=true;update();locate(cursor);report(fallbackMessage);
      });
      gl.on('webglcontextlost',()=>{if(live())leave('El dispositivo ha perdido el contexto 3D.');});
      gl.on('moveend',()=>{if(live()&&source==='ign'&&provider(camera()[0])==='global')fail(true);});
      gl.on('click','pois',e=>{
        if(!live())return;
        const p=rawPois[e.features?.[0]?.properties?.index];if(!p)return;
        poiPopup?.remove();poiPopup=new api.Popup().setLngLat([p.lon,p.lat]).setDOMContent(opts.poi(p)).addTo(gl);
      });
      gl.on('mousemove','route',e=>{if(live())opts.hover(e.lngLat);});
      gl.on('mouseleave','route',()=>{if(live())opts.unhover();});
    }
    async function enter(){
      if(active||!opts.allowed())return;
      active=true;const t=++ticket;fallbackMessage='';
      syncToggle();report('Cargando relieve…');
      try{
        const center=opts.leaf.getCenter(),zoom=opts.leaf.getZoom()-1;
        await C.loadVectorAssets();
        if(!active||ticket!==t)return;
        if(!opts.allowed()){leave();return;}
        if(!window.maplibregl?.Map||(typeof window.maplibregl.supported==='function'&&!window.maplibregl.supported()))throw Error('WebGL no disponible');
        opts.suspend();host.hidden=false;controls.hidden=false;opts.leaf.getContainer().style.visibility='hidden';
        source=provider([center.lng,center.lat]);base=baseSelect.value;
        startStyle([center.lng,center.lat],zoom,45,0,t);
      }catch(e){if(active&&ticket===t){console.warn(e);leave('No se pudo iniciar el mapa 3D.');}}
    }
    toggle.onclick=()=>active?leave():enter();
    baseSelect.onchange=()=>{
      base=baseSelect.value;if(!gl)return;
      const view=camera();destroy();report('Cargando cartografía…');
      try{startStyle(...view,++ticket);}catch(e){console.warn(e);leave('No se pudo cambiar la cartografía 3D.');}
    };
    byId('terrainFit').onclick=()=>{
      if(!gl)return;
      const b=opts.bounds();if(b?.isValid())gl.fitBounds([[b.getWest(),b.getSouth()],[b.getEast(),b.getNorth()]],{padding:40,duration:globalThis.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches?0:350,maxZoom:17});
    };
    if(typeof ResizeObserver!=='undefined')new ResizeObserver(()=>{if(gl&&host.clientWidth&&host.clientHeight)gl.resize();}).observe(host);
    return {active:()=>active,leave,update,locate,availability:()=>{toggle.disabled=!opts.allowed();if(active&&toggle.disabled)leave();}};
  }
  C.Terrain3D={init,segments,geometry,provider,style,collection,highContrastMap,routeColor};
})(globalThis.Ciclorutas ||= {});
