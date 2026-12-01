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
    Object.assign(namespace, { loadVectorAssets, installMapWheel, createRasterMaps });
})(globalThis.Ciclorutas ||= {});
