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
    Object.assign(namespace, { loadVectorAssets, installMapWheel });
})(globalThis.Ciclorutas ||= {});
