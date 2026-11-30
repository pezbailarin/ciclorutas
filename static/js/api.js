// Ciclorutas — api
(function (namespace) {
    "use strict";
    async function api(url, options = {}) {
      const response = await fetch(url, options);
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
