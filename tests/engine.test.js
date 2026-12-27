// The page and the Python model must give the same answer for the same days.
const E = require('../app/engine.js'), c = require('./case.json'), assert = require('assert');
const L = E.learn(c.history);
c.products.forEach((p, i) => {
  L[i].f.forEach((v, d) => assert(Math.abs(v - c.forecast[i][d]) < 1e-9)); assert(Math.abs(L[i].error - c.error[i]) < 1e-9);
  assert.strictEqual(E.up(1.6448536269514722 * E.spread(p, L[i])), c.formula[i]);
  const o = E.simulate(p, L[i], c.want[i], c.late[i], c.ss[i]);
  for (const k of ['empty', 'wanted', 'sold', 'waste', 'stock']) assert(Math.abs(o[k] - c.out[k][i]) < 1e-6, `${p.name} ${k}: page ${o[k]}, Python ${c.out[k][i]}`);
});
const r = E.rng(5), P = [{ mean: 40, weekend: 1.5, swing: .3, promo: 0 }], d = Array.from({ length: 60 }, () => E.demand(P, 1, r)[0]).flat(), m = E.sum(d) / d.length, v = E.sum(d.map(x => (x - m) ** 2)) / d.length;
assert(Math.abs(m - 40) < 1, `mean ${m}`); assert(v > 150 && v < 300, `variance ${v}`);
console.log(`Page and Python agree on ${c.products.length} products over ${c.want[0].length} days.`);
