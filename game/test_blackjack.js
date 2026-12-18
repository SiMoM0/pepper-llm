// Blackjack logic checks: node game/test_blackjack.js
var assert = require('assert');
var B = require('./blackjack.js');
function h(s) { return s.split(' ').map(function (r) { return { r: r, s: '\u2660' }; }); }

assert.deepStrictEqual(B.value(h('A 6')), { total: 17, soft: true });
assert.deepStrictEqual(B.value(h('A 6 10')), { total: 17, soft: false });
assert.deepStrictEqual(B.value(h('A A 9')), { total: 21, soft: true });
assert.strictEqual(B.value(h('K Q 5')).total, 25);
assert.ok(B.isBJ(h('A K'))); assert.ok(!B.isBJ(h('7 7 7')));

// dealer stands on soft 17, draws on 16
var src = h('5 2'), k = 0, draw = function () { return src[k++]; };
assert.strictEqual(B.value(B.dealerPlay(h('A 6'), draw)).total, 17);
k = 0; assert.strictEqual(B.dealerPlay(h('10 6'), draw).length, 3);

assert.strictEqual(B.settle(h('A K'), 10, h('10 9')), 15);     // blackjack 3:2
assert.strictEqual(B.settle(h('A K'), 10, h('A Q')), 0);       // both blackjack: push
assert.strictEqual(B.settle(h('10 9 2'), 10, h('A Q')), -10);  // 21 loses to dealer blackjack
assert.strictEqual(B.settle(h('10 9 5'), 10, h('10 6 9')), -10); // player bust loses even if dealer busts
assert.strictEqual(B.settle(h('10 8'), 20, h('10 6 9')), 20);  // dealer bust
assert.strictEqual(B.settle(h('10 8'), 10, h('10 8')), 0);     // push
assert.strictEqual(B.newShoe().length, 312);
console.log('ok');
