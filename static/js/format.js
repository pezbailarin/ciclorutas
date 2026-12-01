// Ciclorutas — format
(function (namespace) {
    "use strict";
    function fmtDate(route) {
      if (!route.start_time) return route.filename;
      const d = new Date(route.start_time);
      return formatDateES(d)+', '+d.toLocaleTimeString('es-ES',{hour:'2-digit',minute:'2-digit'});
    }

    function formatDateES(value) {
      if (!value) return '';
      if (typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value)) return value.split('-').reverse().join('-');
      const d = value instanceof Date ? value : new Date(value);
      if (!Number.isFinite(d.getTime())) return '—';
      return [String(d.getDate()).padStart(2,'0'),String(d.getMonth()+1).padStart(2,'0'),String(d.getFullYear()).padStart(4,'0')].join('-');
    }
    function parseDateES(value) {
      if (!value) return '';
      const m = /^(\d{2})-(\d{2})-(\d{4})$/.exec(value.trim());
      if (!m) return null;
      const iso = `${m[3]}-${m[2]}-${m[1]}`;
      const d = new Date(iso+'T00:00:00Z');
      return Number.isFinite(d.getTime()) && d.toISOString().slice(0,10)===iso ? iso : null;
    }
    function ridingTime(route) {
      return route.total_timer_time ?? null;
    }

    function formatDistanceKm(meters, digits = 1) {
      if (typeof meters !== 'number' || !Number.isFinite(meters)) return '—';
      return (meters / 1000).toLocaleString('es-ES', {minimumFractionDigits: digits, maximumFractionDigits: digits}) + ' km';
    }

    function formatDistanceKmInt(meters) {
      if (typeof meters !== 'number' || !Number.isFinite(meters)) return '—';
      return Math.round(meters / 1000).toLocaleString('es-ES') + ' km';
    }

    function formatSimple(value, unit, digits = 0) {
      if (typeof value !== 'number' || !Number.isFinite(value)) return '—';
      return value.toLocaleString('es-ES', {minimumFractionDigits: digits, maximumFractionDigits: digits}) + ' ' + unit;
    }

    function formatSpeed(value) {
      if (typeof value !== 'number' || !Number.isFinite(value)) return '—';
      return (value * 3.6).toLocaleString('es-ES', {minimumFractionDigits: 1, maximumFractionDigits: 1}) + ' km/h';
    }

    function formatDuration(seconds, showSeconds = true) {
      if (typeof seconds !== 'number' || !Number.isFinite(seconds)) return '—';
      seconds = Math.round(seconds);
      const hours = Math.floor(seconds / 3600);
      const minutes = Math.floor((seconds % 3600) / 60);
      const secs = seconds % 60;
      if (!showSeconds) return `${hours} h ${String(minutes).padStart(2, '0')} min`;
      return `${hours} h ${String(minutes).padStart(2, '0')} min ${String(secs).padStart(2, '0')} s`;
    }

    function compactTime(seconds) {
      if (!Number.isFinite(seconds)) return '—';
      const total = Math.max(0, Math.round(seconds));
      return [Math.floor(total/3600), Math.floor(total/60)%60, total%60].map(n=>String(n).padStart(2,'0')).join(':');
    }

    function sortValue(route, field) {
      if (field === 'date') return route.start_time ? Date.parse(route.start_time) : null;
      if (field === 'added') return Number.isFinite(route.added_at) ? route.added_at : null;
      if (field === 'distance') return route.total_distance ?? null;
      if (field === 'ascent') return route.total_ascent ?? null;
      return ridingTime(route);
    }

    function routeComparator(order) {
      const [field, direction] = order.split(':');
      return (a, b) => {
        const x = sortValue(a, field), y = sortValue(b, field);
        if (x === null && y !== null) return 1;
        if (y === null && x !== null) return -1;
        if (x !== null && y !== null && x !== y) return direction === 'asc' ? x - y : y - x;
        const da = sortValue(a, 'date'), db = sortValue(b, 'date');
        if (da !== db) {
          if (da === null) return 1;
          if (db === null) return -1;
          return db - da;
        }
        return (a.filename || '').localeCompare(b.filename || '', 'es') || a.id.localeCompare(b.id);
      };
    }

    Object.assign(namespace, { fmtDate, formatDateES, parseDateES, ridingTime, formatDistanceKm, formatDistanceKmInt, formatSimple, formatSpeed, formatDuration, compactTime, routeComparator });
})(globalThis.Ciclorutas ||= {});
