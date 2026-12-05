// Ciclorutas — api
(function (namespace) {
    "use strict";
    // Validators belong to a particular in-memory snapshot, never to persistent storage.
    const snapshots = new WeakMap();
    function catalogueKey(url) {
      const [path, query=''] = url.split('?');
      if (!['/api/routes','/api/poi','/api/planned-routes'].includes(path)) return null;
      const params = new URLSearchParams(query);
      if ([...params.keys()].some(k=>!['trash','refresh'].includes(k))) return null;
      return path + '?trash=' + (params.get('trash')==='1'?'1':'0');
    }
    async function api(url, options = {}) {
      const {snapshot, ...fetchOptions} = options;
      const key = (options.method || 'GET').toUpperCase()==='GET' ? catalogueKey(url) : null;
      const previous = snapshot && snapshots.get(snapshot);
      const conditional = key && previous?.key===key && previous.body===JSON.stringify(snapshot)
        && new URLSearchParams(url.split('?')[1]||'').get('refresh')!=='1';
      const headers = new Headers(options.headers || {});
      if (!['GET','HEAD','OPTIONS'].includes((options.method || 'GET').toUpperCase())) headers.set('X-CSRF-Token', document.querySelector('meta[name="csrf-token"]')?.content || '');
      if (conditional) headers.set('If-None-Match', previous.etag);
      let response;
      const retry=(options.method||'GET').toUpperCase()==='GET' && /^\/api\/(routes(?:[/?]|$)|bikes(?:[/?]|$)|poi(?:[/?]|$)|immich\/status(?:[?]|$)|settings\/immich(?:[?]|$))/.test(url);
      for(let attempt=0;;attempt++){
        try{response=await fetch(url,{...fetchOptions,headers,...(conditional?{cache:'no-store'}:{})});break;}
        catch(e){if(!retry||attempt>=2||options.signal?.aborted||!(e instanceof TypeError))throw e;await new Promise(resolve=>setTimeout(resolve,500*(attempt+1)));}
      }
      if (response.status === 401) { location.assign('/login'); throw new Error('Sesión caducada'); }
      if (response.status === 304 && conditional) return snapshot;
      const type = response.headers.get('content-type') || '';
      const body = await response.text();
      if (!response.ok) {
        let detail = `Error HTTP ${response.status}`;
        if (type.includes('application/json')) {
          try {
            const data = JSON.parse(body);
            detail = data.error || data.message || detail;
          } catch (_) {}
        }
        throw new Error(detail || 'Error de comunicación');
      }
      if (type.includes('application/json')) {
        const result = body ? JSON.parse(body) : {};
        const etag = response.headers.get('etag');
        if (key && etag && Array.isArray(result)) {
          const body = JSON.stringify(result);
          // A local edit may already match the new server representation.
          // Refresh its validator without replacing objects used by the UI.
          if (Array.isArray(snapshot) && JSON.stringify(snapshot)===body) {
            snapshots.set(snapshot,{key,etag,body});
            return snapshot;
          }
          snapshots.set(result,{key,etag,body});
        }
        return result;
      }
      return body;
    }

    Object.assign(namespace, { api });
})(globalThis.Ciclorutas ||= {});
