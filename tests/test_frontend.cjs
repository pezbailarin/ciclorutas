'use strict';
const assert = require('node:assert/strict');
const path = require('node:path');
for (const name of ['ui', 'map-assets', 'api', 'format', 'profile-data', 'weather-view', 'tooltips']) {
    require(path.join(__dirname, '../static/js', name+'.js'));
}
const c = globalThis.Ciclorutas;
assert.equal(c.formatDistanceKm(1234), '1,2 km');
assert.equal(c.formatDuration(3661), '1 h 01 min 01 s');
assert.equal(c.formatSpeed(null), '—');
assert.equal(c.compactTime(4909), '01:21:49');
assert.equal(c.compactTime(null), '—');
assert.equal(c.compactTime(360000), '100:00:00');
assert.equal(c.windDir(90), 'E');
assert.equal(typeof c.installTooltips, 'function');
assert.ok(c.uiPaths.note);
const profile = c.decodeProfile({format:3,source:'FIT',length:1,columns:[[[40,-1]],[20],[123],[30],[100],[80],[0],[10],[15]]});
assert.deepEqual(profile.samples, [[10,30,[40,-1],20,123,100,80,15]]);
assert.equal(profile.track.length, 1);
assert.equal(c.decodeProfile({format:3,source:'GPS',length:0,columns:Array(9).fill(null)}).samples.length, 0);
console.log('Pruebas JavaScript de utilidades: OK');
