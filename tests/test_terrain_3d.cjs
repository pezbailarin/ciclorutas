'use strict';
const assert=require('node:assert/strict');
const test=require('node:test');
require('../static/js/terrain-3d.js');
const C=globalThis.Ciclorutas,T=C.Terrain3D;
const empty=()=>T.collection([]);

test('GeoJSON uses longitude first and does not join segments or invalid points',()=>{
  const lines=[{coords:[[],[[40,-1,100],[40.1,-1.1,150],null,[40.2,-1.2],[40.3,-1.3]],[[41,-2],[41.1,-2.1]]],color:'#287b68',width:5}];
  const original=JSON.stringify(lines),g=T.geometry(lines);
  assert.equal(g.features.length,3);
  assert.deepEqual(g.features[0].geometry.coordinates,[[-1,40],[-1.1,40.1]]);
  assert.deepEqual(g.features[2].geometry.coordinates,[[-2,41],[-2.1,41.1]]);
  assert.equal(g.features[0].properties.color,'#287b68');
  assert.equal(JSON.stringify(lines),original);
  assert.deepEqual(T.segments([{lat:40,lng:-1},{lat:41,lng:-2}]),[[[40,-1],[41,-2]]]);
  assert.deepEqual(T.segments([null,[40,-1],[41,-2]]),[[[40,-1],[41,-2]]]);
  assert.deepEqual(T.segments([[91,0],[40,-1]]),[]);
});
test('DEM and raster styles are independent, with real height and official attribution',()=>{
  assert.equal(T.provider([-0.05,39.99]),'ign');
  assert.equal(T.provider([-15.5,28.1]),'ign');
  assert.equal(T.provider([-105,40]),'global');
  assert.equal(T.provider([7,47]),'global');
  const data={lines:empty(),ends:empty(),pois:empty()};
  const a=T.style('topo','ign',data),b=T.style('dark','global',data);
  assert.deepEqual(a.terrain,{source:'dem',exaggeration:1});
  assert.equal(a.sources.dem.encoding,'mapbox');
  assert.equal(a.sources.dem.tileSize,512);
  assert.equal(a.sources.dem.minzoom,5);assert.equal(a.sources.dem.maxzoom,15);
  assert.match(a.sources.dem.attribution,/IGN/);
  assert.equal(b.sources.dem.encoding,'terrarium');assert.match(b.sources.dem.url,/tilejson/);
  assert.match(b.sources.dem.attribution,/mapterhorn/);
  assert.equal(b.layers[0].paint['raster-brightness-max'],0.55);
  assert.ok(a.layers.find(l=>l.id==='route'));
  assert.equal(T.style('sat','ign',data).sources.base.tiles[0].includes('arcgis'),true);
});

function harness({pending=false,center={lng:-0.05,lat:40}}={}){
  const nodes=new Map(),instances=[];
  let requests=0,suspends=0,resumes=0,allowed=true,resolve,hovered=null;
  const leafNode={style:{visibility:''}};
  global.document={getElementById(id){if(!nodes.has(id))nodes.set(id,{hidden:true,style:{},value:id==='terrainBase'?'topo':'',attrs:{},children:[],setAttribute(k,v){this.attrs[k]=v;},replaceChildren(...args){this.children=args;},append(x){this.children.push(x);}});return nodes.get(id);}};
  class MapMock{
    constructor(o){this.options=o;this.events=new Map();this.removed=0;this.center={lng:o.center[0],lat:o.center[1]};this.sources=Object.fromEntries(Object.entries(o.style.sources).map(([k,v])=>[k,{data:v.data,setData(d){this.data=d;}}]));instances.push(this);}
    addControl(){} on(name,...args){this.events.set(name+(args.length===2?':'+args[0]:''),args.at(-1));return this;}
    emit(name,e={}){this.events.get(name)?.(e);} remove(){this.removed++;} getSource(k){return this.sources[k];}
    getCenter(){return this.center;} getZoom(){return this.options.zoom;} getPitch(){return this.options.pitch;} getBearing(){return this.options.bearing;}
    fitBounds(b,o){this.fit=[b,o];}
  }
  class PopupMock {setLngLat(p){this.position=p;return this;}setDOMContent(d){this.dom=d;return this;}addTo(m){m.popup=this;return this;}remove(){this.removed=true;}}
  global.window={maplibregl:{Map:MapMock,NavigationControl:class{},Popup:PopupMock}};
  C.loadVectorAssets=()=>{requests++;return pending?new Promise(r=>resolve=r):Promise.resolve();};
  const controller=T.init({leaf:{getCenter:()=>center,getZoom:()=>12,getContainer:()=>leafNode},allowed:()=>allowed,
    suspend:()=>suspends++,resume:()=>resumes++,bounds:()=>({isValid:()=>true,getWest:()=>-1,getSouth:()=>39,getEast:()=>0,getNorth:()=>40}),
    snapshot:base=>({lines:[{coords:[[39,-1],[40,0]],color:T.routeColor(base)},{coords:[[39,-1],[40,0]],color:'#123456'}],ends:[[39,-1],[40,0]],pois:[{lat:39.5,lon:-0.5,name:'POI'}],legend:null}),
    poi:p=>p.name,hover:p=>hovered=p,unhover:()=>hovered=null});
  controller.availability();
  return {controller,nodes,instances,leafNode,get requests(){return requests;},get suspends(){return suspends;},get resumes(){return resumes;},get hovered(){return hovered;},resolve:()=>resolve(),allow:v=>{allowed=v;controller.availability();}};
}
test('lazy entry, cursor, POI, framing, style changes, IGN fallback and context loss',async()=>{
  const h=harness(),t=h.nodes.get('terrainToggle');
  assert.equal(h.requests,0);assert.equal(h.instances.length,0);assert.equal(t.disabled,false);assert.equal(t.attrs.title,'Activar relieve 3D');assert.equal(t.attrs['aria-pressed'],'false');
  await t.onclick();assert.equal(t.attrs.title,'Volver al mapa 2D');assert.equal(t.attrs['aria-label'],t.attrs.title);assert.equal(t.attrs['aria-pressed'],'true');assert.equal(h.requests,1);assert.equal(h.suspends,1);assert.equal(h.leafNode.style.visibility,'hidden');
  const a=h.instances[0];assert.equal(a.sources.route.data.features[0].properties.color,'#287b68');assert.equal(a.sources.route.data.features[1].properties.color,'#123456');assert.equal(a.options.pitch,45);assert.equal(a.options.zoom,11);assert.equal(a.options.style.terrain.exaggeration,1);
  a.emit('load');h.controller.locate([39.3,-0.5]);assert.deepEqual(a.sources.cursor.data.features[0].geometry.coordinates,[-0.5,39.3]);
  a.emit('click:pois',{features:[{properties:{index:0}}]});assert.equal(a.popup.dom,'POI');
  a.emit('mousemove:route',{lngLat:{lng:-0.4,lat:39.5}});assert.equal(h.hovered.lat,39.5);a.emit('mouseleave:route');assert.equal(h.hovered,null);
  h.nodes.get('terrainFit').onclick();assert.deepEqual(a.fit[0],[[-1,39],[0,40]]);
  const select=h.nodes.get('terrainBase');select.value='sat';select.onchange();assert.equal(a.removed,1);assert.equal(h.instances.length,2);
  const b=h.instances[1];assert.equal(b.sources.route.data.features[0].properties.color,'#ffdf38');assert.equal(b.sources.route.data.features[1].properties.color,'#123456');b.emit('error',{sourceId:'dem'});assert.equal(b.removed,1);assert.equal(h.instances.length,3);
  const c=h.instances[2];assert.equal(c.options.style.sources.dem.encoding,'terrarium');assert.equal(h.suspends,1);
  // Late callbacks from removed maps cannot tear down the new instance.
  a.emit('error',{sourceId:'dem'});b.emit('load');assert.equal(h.instances.length,3);
  c.emit('load');c.emit('webglcontextlost');assert.equal(c.removed,1);assert.equal(h.controller.active(),false);assert.equal(h.leafNode.style.visibility,'');assert.equal(h.resumes,1);assert.equal(t.attrs.title,'Activar relieve 3D');assert.equal(t.attrs['aria-label'],t.attrs.title);assert.equal(t.attrs['aria-pressed'],'false');
});
test('cancelled lazy load never creates a WebGL instance; blocked editor cannot enter',async()=>{
  const h=harness({pending:true}),t=h.nodes.get('terrainToggle');
  const waiting=t.onclick();h.controller.leave();h.resolve();await waiting;
  assert.equal(h.suspends,0);assert.equal(h.instances.length,0);
  h.allow(false);assert.equal(t.disabled,true);await t.onclick();assert.equal(h.requests,1);
});
test('global DEM failure returns to the original map without recreating IGN',async()=>{
  const h=harness({center:{lng:-105,lat:40}}),t=h.nodes.get('terrainToggle');await t.onclick();
  const a=h.instances[0];assert.equal(a.options.style.sources.dem.encoding,'terrarium');a.emit('error',{sourceId:'dem'});
  assert.equal(a.removed,1);assert.equal(h.instances.length,1);assert.equal(h.controller.active(),false);assert.equal(h.resumes,1);
});

test('uniform route palette matches equivalent 2D and 3D basemaps',()=>{
 for(const [a,b] of [['topo','Topográfico'],['light','Immich Light'],['dark','Immich Dark'],['sat','Satélite']]) assert.equal(T.routeColor(a),T.routeColor(b));
 assert.equal(T.routeColor('topo'),'#287b68');assert.equal(T.routeColor('dark'),'#ffdf38');
});
