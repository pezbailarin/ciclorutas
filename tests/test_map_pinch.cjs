const assert=require('node:assert/strict');
require('../static/js/map-assets.js');
const handlers={},steps=[];
const root={addEventListener:(n,f)=>handlers[n]=f,removeEventListener:n=>delete handlers[n]};
const cleanup=Ciclorutas.installPinch(root,d=>steps.push(d));
const event={preventDefault(){this.prevented=true;},stopPropagation(){},target:{closest:()=>null}};
handlers.wheel({...event,ctrlKey:false,deltaY:-100});assert.equal(steps.length,0);
handlers.wheel({...event,ctrlKey:true,deltaY:-180});assert.equal(steps[0],1);
handlers.gesturestart({...event});handlers.gesturechange({...event,scale:2});handlers.gesturechange({...event,scale:1});handlers.gestureend({...event});assert.deepEqual(steps,[1,1,-1]);cleanup();assert.equal(Object.keys(handlers).length,0);

// The Leaflet adapter must not round small desktop pinch increments, and
// must restore the original snap setting before native wheel/touch resumes.
const events={};let zoom=12;const calls=[];const anchor={x:100,y:80};
const container={addEventListener:(type,fn)=>{(events[type]??=[]).push(fn);},clientHeight:800};
const map={options:{zoomSnap:1,zoomDelta:1},getContainer:()=>container,getZoom:()=>zoom,getMinZoom:()=>3,getMaxZoom:()=>19,mouseEventToContainerPoint:()=>anchor,scrollWheelZoom:{disable(){}},setZoomAround(p,z,opts){calls.push({p,z,opts,snap:this.options.zoomSnap});zoom=this.options.zoomSnap?Math.round(z/this.options.zoomSnap)*this.options.zoomSnap:z;}};
Ciclorutas.installMapWheel(map);
const send=(type,props={})=>events[type].forEach(fn=>fn({...event,type,clientX:100,clientY:80,...props}));
send('gesturestart');send('gesturechange',{scale:1.04});assert.ok(zoom>12&&zoom<12.1);assert.equal(calls[0].snap,0);assert.equal(calls[0].p,anchor);assert.equal(map.options.zoomSnap,1);send('gesturechange',{scale:1.08});assert.ok(Math.abs(zoom-(12+Math.log2(1.08)))<1e-10);send('gestureend');assert.equal(map.options.zoomSnap,1);send('wheel',{deltaY:-100,ctrlKey:false});assert.equal(calls.at(-1).snap,1);assert.equal(zoom,13);
