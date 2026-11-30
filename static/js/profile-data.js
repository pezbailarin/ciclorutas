// Ciclorutas — compact profile data
(function (namespace) {
    "use strict";
    function decodeProfile(d) {
        if (d.format !== 2 && d.format !== 3) return d;
        const c = d.columns, track = [], samples = [];
        const length = d.format === 3 ? d.length : c[0].length;
        for (let i = 0; i < length; i++) {
            const r = c.map(col => col ? col[i] : null);
            if (r[0]) track.push(r);
            if (Number.isFinite(r[3])) {
                samples.push([d.source === 'FIT' ? r[7] : r[6], r[3], r[0], r[1], r[2], r[4], r[5], r[8] ?? null]);
            }
        }
        return {source: d.source, track, samples};
    }
    Object.assign(namespace, { decodeProfile });
})(globalThis.Ciclorutas ||= {});
