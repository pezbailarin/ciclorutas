'use strict';
const assert=require('node:assert/strict');
require('../static/js/heatmap.js');
const H=globalThis.Ciclorutas.Heatmap;
assert.equal(H.resolution(16),25);
assert.equal(H.resolution(19),25);
assert.equal(H.resolution(14),100);
assert.equal(H.resolution(11),800);
const routes=[[[0,0],[1,1],[1,1],[-1,-1]],[[2,2],[-2,-2]],[]];
let r=H.aggregate(routes,100);
assert.equal(r.activities,2);
assert.equal(r.max,2);
assert.equal(r.counts.size,2);
assert.equal(r.counts.get('0,0'),2);
assert.equal(r.counts.get('-1,-1'),2);
r=H.aggregate(routes,25);assert.equal(r.max,1);assert.equal(r.counts.size,5);
r=H.aggregate([[[0,0],[null,1],['1',2]],null,[]],25);assert.equal(r.counts.size,1);
assert.equal(H.aggregate([],25).max,0);
r=H.bounded([Array.from({length:100},(_,i)=>[i,0])],25,4);assert.ok(r.counts.size<=4);assert.equal(r.max,1);assert.ok(r.size>25);
assert.equal(H.opacity(null),65);assert.equal(H.opacity(''),65);assert.equal(H.opacity('bad'),65);assert.equal(H.opacity(0),10);assert.equal(H.opacity(120),100);assert.equal(H.opacity('45'),45);
assert.equal(H.color(1,1),'hsl(220,90%,48%)');assert.equal(H.color(5,5),'hsl(0,90%,48%)');
console.log('Mapa de calor: resolución, agrupación, negativos, límites, escala y opacidad OK');
// Continuous geometry: sparse segments are subdivided, frequency is per activity,
// nearby GPS offsets are grouped, and gaps are not bridged.
const a=[39.98,-0.05],b=[39.98,-0.04],c=[39.98,-0.03];
let line=H.lines([[a,b,a,b]],12);
assert.equal(line.max,1);assert.equal(line.activities,1);assert.ok(line.segments>100);
assert.equal(line.groups.size,1);
const pts=line.groups.get(0)[0];assert.ok(Math.abs(pts[0][0]-a[0])<1e-8);assert.ok(Math.abs(pts.at(-1)[1]-b[1])<1e-8);
line=H.lines([[a,b,c],[[39.98002,-0.05],[39.98002,-0.04]]],12);
assert.equal(line.max,2);assert.equal(line.activities,2);assert.ok(line.groups.has(0));assert.ok(line.groups.has(11));
line=H.lines([[a,b,null,b,c]],12);assert.equal(line.max,1);assert.equal(line.groups.get(0).length,2);
assert.equal(H.lines([[a,a],[],[null]],12).activities,0);
line=H.lines([[a,c]],12,30);assert.ok(line.segments<=30);assert.ok(line.size>12);
assert.equal(H.lineResolution(19),12);assert.ok(H.lineWeight(19)>H.lineWeight(11));
console.log('Mapa de calor continuo: geometría, proximidad, deduplicación, huecos y presupuesto OK');

assert.equal(H.hasLine([]),false);assert.equal(H.hasLine([a,a]),false);assert.equal(H.hasLine([a,null,b]),false);assert.equal(H.hasLine([a,b]),true);
