const assert=require('node:assert/strict');require('../static/js/planner-exploration.js');
const {summarize}=globalThis.Ciclorutas.PlannerExploration;
const pieces=[[10,[[0,0],[0,1]]],[20,[[0,1],[0,2]]],[30,[[0,2],[0,3]]],[40,[[2,2],[2,3]]]];
let r=summarize(pieces,new Set([0,1,3]));assert.equal(r.total,100);assert.equal(r.covered,70);assert.equal(r.fresh,30);assert.equal(r.percentage,70);assert.equal(r.groups.known.length,2);assert.deepEqual(r.groups.known[0],[[0,0],[0,1],[0,2]]);
r=summarize(pieces,new Set());assert.equal(r.covered,0);assert.equal(r.groups.fresh.length,2);
assert.equal(summarize([],new Set()).percentage,0);
console.log('Exploración: suma de intervalos, unión sin saltos y cobertura ponderada: OK');
