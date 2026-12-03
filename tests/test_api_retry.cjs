'use strict';
const assert=require('node:assert/strict');
require('../static/js/api.js');
const api=globalThis.Ciclorutas.api;
global.document={querySelector:()=>({content:'test'})};
(async()=>{
 let calls=0;
 global.fetch=async()=>{if(++calls<3)throw new TypeError('Failed to fetch');return new Response('[]',{headers:{'content-type':'application/json'}});};
 assert.deepEqual(await api('/api/routes?refresh=0'),[]);assert.equal(calls,3);
 calls=0;global.fetch=async()=>{if(++calls<2)throw new TypeError('Failed to fetch');return new Response('{}',{headers:{'content-type':'application/json'}});};
 assert.deepEqual(await api('/api/immich/status'),{});assert.equal(calls,2);
 calls=0;global.fetch=async()=>{calls++;throw new TypeError('Failed to fetch');};
 await assert.rejects(api('/api/routes',{method:'POST'}),TypeError);assert.equal(calls,1);
 calls=0;global.fetch=async()=>{calls++;return new Response('{"error":"denegado"}',{status:403,headers:{'content-type':'application/json'}});};
 await assert.rejects(api('/api/routes'),/denegado/);assert.equal(calls,1);
 console.log('Reintentos GET y ausencia de reintentos POST/403: OK');
})().catch(e=>{console.error(e);process.exitCode=1;});
