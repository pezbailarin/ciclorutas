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
    Object.assign(namespace, { loadVectorAssets });
})(globalThis.Ciclorutas ||= {});
