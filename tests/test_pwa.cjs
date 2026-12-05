const {test} = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');
const ORIGIN='https://node.example.ts.net:10000';
const release='test';
const script=fs.readFileSync(path.join(__dirname,'../static/pwa/sw.js'),'utf8').replace('/*__PWA_CONFIG__*/',`const RELEASE = '${release}'; const ASSETS = new Set(['/static/js/app.js','/static/css/app.css']);`);
function setup(){
  const handlers={}, stores=new Map(), calls=[], notifications=[];
  let failure=false, status=200, mime, headerRelease=release, windows=[], activated=0;
  const makeResponse=(body,contentType,code=status)=>({ok:code>=200&&code<300,status:code,type:'basic',redirected:false,headers:new Headers({'Content-Type':contentType,'X-Ciclorutas-Release':headerRelease}),body,clone(){return this;}});
  const caches={async open(name){if(!stores.has(name))stores.set(name,new Map());const store=stores.get(name);return {match:async k=>store.get(k),put:async(k,v)=>{store.set(k,v);}};},keys:async()=>[...stores.keys()],delete:async n=>stores.delete(n),match:async(k,{cacheName})=>stores.get(cacheName)?.get(k)};
  const self={location:{origin:ORIGIN},addEventListener:(name,fn)=>handlers[name]=fn,clients:{matchAll:async()=>windows},skipWaiting:async()=>{activated++;}};
  async function fetch(req,opts){calls.push({req,opts});if(failure)throw Error('offline');return makeResponse('public',mime|| (req.url.endsWith('.html')?'text/html':req.url.includes('.css')?'text/css':'application/javascript'));}
  vm.runInNewContext(script,{self,caches,fetch,URL,Request,Response,Headers});
  function trigger(name,extra={}){let result;handlers[name]({...extra,waitUntil:p=>result=p,respondWith:p=>result=p});return result;}
  const request=(url,options={})=>({url:new URL(url,ORIGIN).href,method:'GET',mode:'cors',destination:'script',headers:new Headers(),...options});
  return {stores,caches,calls,trigger,request,notifications,fail:()=>failure=true,setStatus:v=>status=v,setMime:v=>mime=v,setRelease:v=>headerRelease=v,windows:v=>windows=v,activated:()=>activated};
}
test('install stores only the generic fallback, without credentials',async()=>{
  const s=setup();await s.trigger('install');assert.equal(s.calls.length,1);assert.equal(s.calls[0].req.credentials,'omit');assert.equal(s.stores.get('ciclorutas-static-test').size,1);assert.equal(s.activated(),0);
});
test('private data, writes, external maps and unversioned resources are not intercepted',()=>{
  const s=setup();for(const url of ['/api/routes','/api/settings','/photos/test.jpg','/static/vendor/maplibre/maplibre-gl.js','/static/js/app.js','/static/js/app.js?v=other','https://maps.example/static/js/app.js?v=test'])assert.equal(s.trigger('fetch',{request:s.request(url)}),undefined,url);
  assert.equal(s.trigger('fetch',{request:s.request('/login',{method:'POST',mode:'navigate'})}),undefined);
  assert.equal(s.trigger('fetch',{request:s.request('/static/js/app.js?v=test',{destination:''})}),undefined);
});
test('code is cached only with the matching release and public content type',async()=>{
  const s=setup(),req=s.request('/static/js/app.js?v=test');s.setRelease('new');await s.trigger('fetch',{request:req});assert.equal(s.stores.get('ciclorutas-static-test').size,0);
  s.setRelease('test');s.setMime('text/html');await s.trigger('fetch',{request:req});assert.equal(s.stores.get('ciclorutas-static-test').size,0);
  s.setMime('application/javascript');await s.trigger('fetch',{request:req});assert.equal(s.stores.get('ciclorutas-static-test').size,1);assert.equal(s.calls.at(-1).req.credentials,'omit');await s.trigger('fetch',{request:req});assert.equal(s.calls.length,3);
});
test('navigations always go to network, offline returns only generic fallback',async()=>{
  const s=setup();await s.trigger('install');const req=s.request('/',{mode:'navigate',destination:'document'});await s.trigger('fetch',{request:req});assert.equal(s.calls.at(-1).opts.cache,'no-store');assert.equal(s.stores.get('ciclorutas-static-test').size,1);s.fail();const r=await s.trigger('fetch',{request:req});assert.equal(r.body,'public');assert.equal(s.stores.get('ciclorutas-static-test').size,1);
});
test('activation cleans only Ciclorutas caches, update waits for other windows',async()=>{
  const s=setup();await s.caches.open('ciclorutas-static-old');await s.caches.open('other-app');await s.trigger('install');await s.trigger('activate');assert.deepEqual([...s.stores.keys()].sort(),['ciclorutas-static-test','other-app']);const source={id:'a',postMessage:m=>s.notifications.push(m.type)};s.windows([{id:'a'},{id:'b'}]);await s.trigger('message',{source,data:{type:'CICLORUTAS_ACTIVATE'}});assert.equal(s.activated(),0);assert.deepEqual(s.notifications,['CICLORUTAS_UPDATE_BLOCKED']);s.windows([{id:'a'}]);await s.trigger('message',{source,data:{type:'CICLORUTAS_ACTIVATE'}});assert.equal(s.activated(),1);
});
