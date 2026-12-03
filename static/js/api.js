// Ciclorutas — api
(function (namespace) {
    "use strict";
    async function api(url, options = {}) {
      const headers = new Headers(options.headers || {});
      if (!['GET','HEAD','OPTIONS'].includes((options.method || 'GET').toUpperCase())) headers.set('X-CSRF-Token', document.querySelector('meta[name="csrf-token"]')?.content || '');
      let response;
      const retry=(options.method||'GET').toUpperCase()==='GET' && /^\/api\/(routes(?:[/?]|$)|bikes(?:[/?]|$)|poi(?:[/?]|$)|immich\/status(?:[?]|$)|settings\/immich(?:[?]|$))/.test(url);
      for(let attempt=0;;attempt++){
        try{response=await fetch(url,{...options,headers});break;}
        catch(e){if(!retry||attempt>=2||options.signal?.aborted||!(e instanceof TypeError))throw e;await new Promise(resolve=>setTimeout(resolve,500*(attempt+1)));}
      }
      if (response.status === 401) { location.assign('/login'); throw new Error('Sesión caducada'); }
      const type = response.headers.get('content-type') || '';
      const body = await response.text();
      if (!response.ok) {
        let detail = body || response.statusText;
        if (type.includes('application/json')) {
          try {
            const data = JSON.parse(body);
            detail = data.error || data.message || body || response.statusText;
          } catch (_) {}
        }
        throw new Error(detail || 'Error de comunicación');
      }
      if (type.includes('application/json')) return body ? JSON.parse(body) : {};
      return body;
    }

    Object.assign(namespace, { api });
})(globalThis.Ciclorutas ||= {});
