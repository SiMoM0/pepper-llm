// Logic checks + balance simulation: node game/test_bombabot.js
var assert = require('assert');
var L = require('./bombabot.js');

// a 5-cluster of symbol 0 with one bomb inside pays and explodes its 3x3 area
var g = [[0, 0, 6, 0, 0], [1, 2, 3, 4, 5], [2, 3, 4, 5, 1], [3, 4, 5, 1, 2], [4, 5, 1, 2, 3]];
var cl = L.clusters(g);
assert.strictEqual(cl.length, 1); assert.strictEqual(cl[0].cells.length, 5);
var st = L.step(g, 1, 2);
assert.strictEqual(st.win, 0.45 * 1 * 2);         // PAY[0] * (5-5+1) * mult 2
assert.strictEqual(st.bombs, 1);
assert.ok(st.removed[1 * 5 + 1] && st.removed[1 * 5 + 3]);  // bomb at (0,2) cleared its neighbours
st.grid.forEach(function (row) { assert.strictEqual(row.length, 5); });
assert.strictEqual(L.step([[0,1,0,1,0],[1,0,1,0,1],[0,1,0,1,0],[1,0,1,0,1],[0,1,0,1,0]], 1, 1), null);

var R = 200000, paid = 0, hits = 0, big = 0, maxw = 0, casc = 0;
for (var i = 0; i < R; i++) {
  var r = L.playRound(1);
  paid += r.win; if (r.win > 0) hits++; if (r.win >= 10) big++; if (r.win > maxw) maxw = r.win; casc += r.cascades;
}
console.log('RTP ' + (100 * paid / R).toFixed(1) + '%  vincite ' + (100 * hits / R).toFixed(1) +
  '%  grosse(>=10x) ' + (100 * big / R).toFixed(2) + '%  max ' + maxw + 'x  cascate medie ' + (casc / R).toFixed(2));
console.log('ok');
