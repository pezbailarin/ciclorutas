// Ciclorutas — local vector map dependencies
(function (namespace) {
    "use strict";
    let vectorAssets = null;

    function loadMapAsset(tag, url) {
        return new Promise((resolve, reject) => {
            const node = document.createElement(tag);
            if (tag === 'link') {
                node.rel = 'stylesheet';
                node.href = url;
            } else {
                node.src = url;
                node.async = true;
            }
            const timer = setTimeout(() => {
                node.remove();
                reject(Error('Tiempo de espera agotado'));
            }, 12000);
            node.onload = () => { clearTimeout(timer); resolve(); };
            node.onerror = () => {
                clearTimeout(timer);
                node.remove();
                reject(Error('No se pudo cargar ' + url));
            };
            document.head.append(node);
        });
    }

    function loadVectorAssets() {
        if (!vectorAssets) {
            vectorAssets = Promise.all([
                loadMapAsset('link', '/static/vendor/maplibre/maplibre-gl.css'),
                window.maplibregl ? Promise.resolve() :
                    loadMapAsset('script', '/static/vendor/maplibre/maplibre-gl.js')
            ]).then(() => typeof L.maplibreGL === 'function' ? null :
                loadMapAsset('script', '/static/vendor/maplibre/leaflet-maplibre-gl.js')
            ).then(() => {
                if (typeof L.maplibreGL !== 'function') throw Error('MapLibre no disponible');
            }).catch(error => {
                vectorAssets = null;
                throw error;
            });
        }
        return vectorAssets;
    }
    // Keep Leaflet authoritative. The upstream adapter can leave callbacks
    // queued after removal, and an exception in a Leaflet zoom listener stops
    // subsequent listeners (including the route SVG renderer).
    function createSafeVectorLayer(L, options, reportFailure) {
        const layer = L.maplibreGL(options);
        const add = layer.onAdd, remove = layer.onRemove;
        let active = false, failure = null, failed = false;
        let frame = null, animated = false, size = null, camera = null;
        function fail(error) {
            failure = error;
            if (failed) return;
            failed = true;
            Promise.resolve().then(() => { if (active) reportFailure?.(error); });
        }
        function ready() { return active && !failed && layer._map && layer._glMap; }
        function cancelFrame() {
            if (frame !== null) L.Util.cancelAnimFrame(frame);
            frame = null;
        }
        function sync() {
            if (!ready() || animated) return;
            try {
                const next = layer._map.getSize();
                // The WebGL canvas must not be resized on every camera event.
                if (!size || size.x !== next.x || size.y !== next.y) {
                    layer._resizeContainer();
                    layer._glMap.resize();
                    size = {x:next.x,y:next.y};
                }
                layer._update();
            } catch (error) { fail(error); }
        }
        function queueSync() {
            if (!ready() || animated || frame !== null) return;
            frame = L.Util.requestAnimFrame(() => { frame = null; sync(); });
        }
        function flush() { cancelFrame(); sync(); }
        layer._transformGL = function(gl) {
            if (!ready() || !gl) return;
            const center = this._map.getCenter(), zoom = this._map.getZoom()-1;
            if (camera && camera.lat === center.lat && camera.lng === center.lng && camera.zoom === zoom) return;
            gl.jumpTo({center:[center.lng,center.lat],zoom});
            camera = {lat:center.lat,lng:center.lng,zoom};
        };
        function animateZoom(event) {
            if (!ready()) return;
            cancelFrame();
            animated = true;
            try { layer._animateZoom(event); } catch (error) { fail(error); }
        }
        function finishZoom() {
            cancelFrame();
            if (!ready()) return;
            try {
                if (animated) L.DomUtil.setTransform(layer._glMap._actualCanvas, null, 1);
                animated = false;
                sync();
            } catch (error) { fail(error); }
        }
        // Use the adapter's CSS canvas animation with Leaflet's own zoom
        // lifecycle. Do not use its deferred transition callback: it can run
        // after the layer was removed. Pinch zoom uses ordinary camera updates.
        layer.getEvents = () => ({move:queueSync, moveend:flush, zoom:queueSync,
            zoomanim:animateZoom, zoomend:finishZoom, resize:flush});
        layer._transitionEnd = function() {};
        layer.onAdd = function(map) {
            active = true; failed = false; failure = null;
            animated = false; size = null; camera = null;
            try {
                add.call(this,map);
                if (ready()) {
                    const initial = map.getSize();
                    size = {x:initial.x,y:initial.y};
                    // A vector layer can finish loading during a Leaflet zoom.
                    if (map._animatingZoom && Number.isFinite(map._animateToZoom) && map._animateToCenter)
                        animateZoom({zoom:map._animateToZoom,center:map._animateToCenter});
                }
            } catch (error) { fail(error); }
        };
        layer.onRemove = function(map) {
            active = false; animated = false; cancelFrame();
            try {
                if (this._glMap && this._container?.parentNode) remove.call(this,map);
            } catch (error) { console.warn('Retirada de mapa vectorial:',error); }
            finally {
                if (map._proxy) L.DomEvent.off(map._proxy,L.DomUtil.TRANSITION_END,this._transitionEnd,this);
                if (this._glMap) { try { this._glMap.remove(); } catch (_) {} }
                this._glMap = null;
                this._container?.remove();
            }
        };
        layer.getLoadFailure = () => failure;
        return layer;
    }
    // Safari desktop emits GestureEvents; Chromium often emits ctrl+wheel.
    // Leave native touch pinch and ordinary wheel handling untouched.
    function installPinch(container, apply) {
        let scale=1, active=false, lastGesture=-Infinity;
        const excluded=e=>e.target?.closest?.('.leaflet-control,.leaflet-popup,.maplibregl-control-container,.maplibregl-popup,input,select,textarea,button');
        const consume=e=>{e.preventDefault();e.stopPropagation();};
        const start=e=>{if(excluded(e))return;active=true;scale=1;lastGesture=performance.now();consume(e);};
        const change=e=>{if(!active)return;consume(e);lastGesture=performance.now();if(e.scale>0&&Number.isFinite(e.scale)){apply(Math.log2(e.scale/scale),e);scale=e.scale;}};
        const end=e=>{if(active){consume(e);active=false;lastGesture=performance.now();}};
        const wheel=e=>{if(!e.ctrlKey||excluded(e))return;consume(e);if(active||performance.now()-lastGesture<120)return;const d=e.deltaY*(e.deltaMode===1?16:e.deltaMode===2?container.clientHeight||800:1);if(Number.isFinite(d))apply(-d/180,e);};
        const events={gesturestart:start,gesturechange:change,gestureend:end,wheel};
        for(const [type,fn] of Object.entries(events))container.addEventListener(type,fn,{capture:true,passive:false});
        return ()=>{for(const [type,fn] of Object.entries(events))container.removeEventListener(type,fn,true);};
    }
    // Handle actual wheel events rather than assuming a desktop pointer. Some
    // Android desktop modes emit the older mousewheel event instead.
    function installMapWheel(map) {
        const container = map.getContainer();
        let lastType = '', lastAt = -Infinity, lastStep = -Infinity;
        function wheel(event) {
            if (event.ctrlKey || event.target?.closest?.('.leaflet-control, .leaflet-popup, input, select, textarea, button')) return;
            const delta = event.type === 'wheel' ? -event.deltaY : event.wheelDeltaY ?? event.wheelDelta;
            if (!Number.isFinite(delta) || delta === 0 || !Number.isFinite(map.getZoom())) return;
            event.preventDefault();
            event.stopPropagation();
            const now = performance.now();
            // Avoid counting compatibility events twice, or zooming many levels
            // on a single high-frequency trackpad gesture.
            if (lastType !== event.type && now - lastAt < 50) return;
            lastType = event.type; lastAt = now;
            if (now - lastStep < 85) return;
            lastStep = now;
            const step = map.options.zoomDelta || 1;
            const zoom = Math.max(map.getMinZoom(), Math.min(map.getMaxZoom(), map.getZoom() + Math.sign(delta) * step));
            if (zoom !== map.getZoom()) map.setZoomAround(map.mouseEventToContainerPoint(event), zoom);
        }
        installPinch(container,(delta,e)=>{
            if(!Number.isFinite(delta)||!Number.isFinite(map.getZoom()))return;
            const z=Math.max(map.getMinZoom(),Math.min(map.getMaxZoom(),map.getZoom()+delta));
            if(z===map.getZoom())return;
            const snap=map.options.zoomSnap;
            // setZoomAround/setView limit the zoom synchronously. Disable snapping
            // only for this gesture update, not for native touch or ordinary wheel.
            try {
                map.options.zoomSnap=0;
                const anchor=Number.isFinite(e.clientX)&&Number.isFinite(e.clientY)?map.mouseEventToContainerPoint(e):map.getSize().divideBy(2);
                map.setZoomAround(anchor,z,{animate:false});
            } finally {map.options.zoomSnap=snap;}
        });
        map.scrollWheelZoom.disable();
        container.addEventListener('wheel', wheel, {capture:true, passive:false});
        container.addEventListener('mousewheel', wheel, {capture:true, passive:false});
    }

    function createRasterMaps(L,mapConfig={}) {
    const osm = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors';
    const baseMaps = {
      'OpenStreetMap': L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:osm}),
      'Topográfico': L.tileLayer('https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png',{maxNativeZoom:17,maxZoom:19,attribution:osm+' · <a href="https://opentopomap.org">OpenTopoMap</a> (CC-BY-SA)'}),
      'Satélite': L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',{maxZoom:19,attribution:'Tiles &copy; Esri — Sources: Esri, Maxar, Earthstar Geographics and the GIS User Community'}),
      'CyclOSM': L.tileLayer('https://{s}.tile-cyclosm.openstreetmap.fr/cyclosm/{z}/{x}/{y}.png',{maxZoom:19,attribution:osm+' · <a href="https://www.cyclosm.org/">CyclOSM</a> · OpenStreetMap France (CC BY-SA 2.0)'})
    };
    const ignAttr='© <a href="https://www.ign.es/">IGN</a> · <a href="https://www.ign.es/web/ign/portal/ide-area-nodo-ide-ign">CC BY 4.0</a>';
    const pnoaAttr='© PNOA · IGN / CNIG';
    const pnoaURL='https://www.ign.es/wmts/pnoa-ma?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=OI.OrthoimageCoverage&STYLE=default&TILEMATRIXSET=GoogleMapsCompatible&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}&FORMAT=image/jpeg';
    const pnoa=()=>L.tileLayer(pnoaURL,{maxNativeZoom:19,maxZoom:19,attribution:pnoaAttr});
    baseMaps['IGN Topográfico']=L.tileLayer('https://www.ign.es/wmts/mapa-raster?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=MTN&STYLE=default&TILEMATRIXSET=GoogleMapsCompatible&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}&FORMAT=image/jpeg',{maxNativeZoom:17,maxZoom:19,attribution:ignAttr});
    baseMaps['IGN Callejero gris']=L.tileLayer('https://tms-ign-base.idee.es/1.0.0/IGNBaseGris/{z}/{x}/{-y}.jpeg',{maxNativeZoom:19,maxZoom:19,attribution:ignAttr});
    baseMaps['PNOA España']=pnoa();
    baseMaps['IGN Híbrido']=L.layerGroup([pnoa(),L.tileLayer('https://tms-ign-base.idee.es/1.0.0/IGNBaseOrto/{z}/{x}/{-y}.png',{maxNativeZoom:19,maxZoom:19,attribution:ignAttr,zIndex:2})]);
    const cartoKey=mapConfig.cartoKey;
    if(cartoKey)for(const [name,style] of [['CARTO Voyager','voyager'],['CARTO Positron','light_all'],['CARTO Dark Matter','dark_all']])baseMaps[name]=L.tileLayer('https://basemaps.cartocdn.com/rastertiles/'+style+'/{z}/{x}/{y}.png?key='+encodeURIComponent(cartoKey),{maxZoom:19,attribution:osm+' · © <a href="https://carto.com/attributions">CARTO</a>'});
    return baseMaps;
    }
    Object.assign(namespace, { loadVectorAssets, createSafeVectorLayer, installMapWheel, installPinch, createRasterMaps });
})(globalThis.Ciclorutas ||= {});
