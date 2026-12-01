'use strict';
const assert = require('node:assert/strict');
const path = require('node:path');
for (const name of ['ui', 'map-assets', 'api', 'format', 'profile-data', 'weather-view', 'tooltips', 'bikes']) {
    require(path.join(__dirname, '../static/js', name+'.js'));
}
const c = globalThis.Ciclorutas;
assert.equal(c.formatDateES('2025-08-01'),'01-08-2025');
assert.equal(c.formatDateES(new Date(2026,10,29)),'29-11-2026');
assert.equal(c.parseDateES('29-02-2024'),'2024-02-29');
assert.equal(c.parseDateES('29-02-2025'),null);
assert.equal(c.parseDateES('2025-08-01'),null);
assert.equal(typeof c.Bikes.compactSelect,'function');
assert.equal(c.formatDistanceKm(1234), '1,2 km');
assert.equal(c.formatDuration(3661), '1 h 01 min 01 s');
assert.equal(c.formatSpeed(null), '—');
assert.equal(c.compactTime(4909), '01:21:49');
assert.equal(c.compactTime(null), '—');
assert.equal(c.compactTime(360000), '100:00:00');
assert.equal(c.windDir(90), 'E');
assert.equal(typeof c.installTooltips, 'function');
assert.ok(c.uiPaths.note);
assert.ok(c.uiPaths.bike.includes('bike-frame-outline'));
assert.ok(c.uiPaths.bikeUnassigned);
assert.ok(c.Bikes.swatches.includes('#ffffff'));
assert.equal(c.Bikes.calendarInk(['#ffffff','#c4c9cc']), 'dark');
assert.equal(c.Bikes.calendarInk(['#171b1d','#ffffff']), 'light');
const profile = c.decodeProfile({format:3,source:'FIT',length:1,columns:[[[40,-1]],[20],[123],[30],[100],[80],[0],[10],[15]]});
assert.deepEqual(profile.samples, [[10,30,[40,-1],20,123,100,80,15]]);
assert.equal(profile.track.length, 1);
assert.equal(c.decodeProfile({format:3,source:'GPS',length:0,columns:Array(9).fill(null)}).samples.length, 0);
console.log('Pruebas JavaScript de utilidades: OK');

const addedRoutes=[{id:'a',added_at:100,start_time:'2026-01-01'},{id:'b',added_at:200,start_time:'2025-01-01'},{id:'c'}];
assert.deepEqual([...addedRoutes].sort(c.routeComparator('added:desc')).map(r=>r.id),['b','a','c']);
assert.deepEqual([...addedRoutes].sort(c.routeComparator('added:asc')).map(r=>r.id),['a','b','c']);

// External mouse wheel must work even when the primary input is touch.
{
  const handlers = {}, calls = []; let zoom = 12, disabled = false;
  const map = {getContainer:()=>({addEventListener:(name, fn, options)=>{assert.equal(options.passive,false);handlers[name]=fn;}}),scrollWheelZoom:{disable:()=>{disabled=true;}},getZoom:()=>zoom,getMinZoom:()=>1,getMaxZoom:()=>19,options:{zoomDelta:1},mouseEventToContainerPoint:()=>[50,60],setZoomAround:(p,z)=>{calls.push([p,z]);zoom=z;}};
  c.installMapWheel(map); assert.ok(disabled); assert.equal(typeof handlers.mousewheel,'function');
  const event={type:'wheel',deltaY:-100,target:{closest:()=>null},preventDefault(){this.prevented=true;},stopPropagation(){}};
  handlers.wheel(event);assert.equal(event.prevented,true);assert.deepEqual(calls,[[[50,60],13]]);
  handlers.mousewheel({...event,type:'mousewheel',wheelDelta:120});assert.equal(calls.length,1);
  const other={...map, getContainer:map.getContainer}; c.installMapWheel(other);
  handlers.mousewheel({...event,type:'mousewheel',wheelDelta:-120});assert.equal(zoom,12);
  console.log('Pruebas de rueda externa: OK');
}

require('../static/js/comparisons.js');
const closest=c.Comparisons.closest;
const sample=[{d:0,values:{speed:0}},{d:10,values:{speed:null}},{d:20,values:{speed:5},paused:true},{d:30,values:{speed:12}}];
assert.equal(closest(sample,'d',0,'speed').values.speed,0);
assert.equal(closest(sample,'d',10,'speed'),null);
assert.equal(closest(sample,'d',20,'speed'),null);
assert.equal(closest(sample,'d',30,'speed').values.speed,12);
console.log('Pruebas de comparación JavaScript: OK');

// Independent layer instances for the main and comparison maps.
const fakeLeaflet={tileLayer:(url,options)=>({url,options}),layerGroup:layers=>({layers})};
const rasterA=c.createRasterMaps(fakeLeaflet,{cartoKey:'test'});
const rasterB=c.createRasterMaps(fakeLeaflet,{cartoKey:'test'});
assert.deepEqual(Object.keys(rasterA),Object.keys(rasterB));
assert.notEqual(rasterA.OpenStreetMap,rasterB.OpenStreetMap);
assert.ok(rasterA.OpenStreetMap.options.attribution.includes('copyright'));
assert.ok(rasterA['IGN Híbrido']);
assert.ok(rasterA['CARTO Voyager']);
assert.equal(c.createRasterMaps(fakeLeaflet)['CARTO Voyager'],undefined);
console.log('Pruebas de catálogo cartográfico compartido: OK');
