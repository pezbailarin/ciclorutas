const assert=require('node:assert/strict');
require('../static/js/map-location.js');
const {requestLocation}=globalThis.Ciclorutas.MapLocation;
(async()=>{
 let calls=0;
 const browser={isSecureContext:true,navigator:{geolocation:{getCurrentPosition(ok,fail,opts){calls++;assert.equal(opts.maximumAge,0);assert.equal(opts.timeout,15000);ok({coords:{latitude:40,longitude:-.1,accuracy:12}});}}}};
 await assert.rejects(requestLocation({...browser,isSecureContext:false}),/HTTPS/);assert.equal(calls,0);
 await assert.rejects(requestLocation({isSecureContext:true,navigator:{}}),/no disponible/);
 assert.deepEqual(await requestLocation(browser),{lat:40,lng:-.1,accuracy:12});assert.equal(calls,1);
 for(const [code,pattern] of [[1,/denegado/],[2,/obtener/],[3,/agotado/]])await assert.rejects(requestLocation({isSecureContext:true,navigator:{geolocation:{getCurrentPosition(ok,fail){fail({code});}}}}),pattern);
 await assert.rejects(requestLocation({isSecureContext:true,navigator:{geolocation:{getCurrentPosition(ok){ok({coords:{latitude:100,longitude:0}});}}}}),/no válida/);
 console.log('Ubicación: HTTPS, éxito, permisos, errores y coordenadas correctos');
})().catch(e=>{console.error(e);process.exitCode=1;});
