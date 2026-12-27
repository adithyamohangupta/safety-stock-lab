// The same model as stocklab/model.py, for one shop at a time. tests/engine.test.js checks that both agree.
const Engine = (() => {
  const DAYS = 182, SERVICE_STEPS = Array.from({ length: 41 }, (_, i) => i / 10);
  const rng = a => () => { a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  const normal = r => Math.sqrt(-2 * Math.log(1 - r())) * Math.cos(2 * Math.PI * r());
  const up = x => Math.ceil(x - 1e-9), sum = a => a.reduce((x, y) => x + y, 0);
  function gamma(k, r) { // Marsaglia and Tsang
    if (k < 1) return gamma(k + 1, r) * Math.pow(1 - r(), 1 / k);
    const d = k - 1 / 3, c = 1 / Math.sqrt(9 * d);
    for (;;) { const x = normal(r), v = (1 + c * x) ** 3; if (v > 0 && Math.log(1 - r()) < x * x / 2 + d - d * v + d * Math.log(v)) return d * v; }
  }
  function poisson(m, r) {
    let n = 0;
    while (m > 30) { const k = Math.floor(m * 7 / 8), g = gamma(k, r); if (g > m) { let c = 0; for (let i = 0; i < k - 1; i++) if (r() < m / g) c++; return n + c; } n += k; m -= g; }
    const e = Math.exp(-m); let q = 1, i = -1; do { q *= r(); i++; } while (q > e); return n + i;
  }
  const demand = (P, swing, r) => P.map(p => {
    const avg = (5 + 2 * p.weekend) / 7, k = 1 / Math.max(p.swing * swing, .01) ** 2;
    return Array.from({ length: DAYS }, (_, t) => poisson(p.mean * (t % 7 === 4 || t % 7 === 5 ? p.weekend : 1) / avg * (r() < p.promo ? 1.8 : 1) * gamma(k, r) / k, r));
  });
  const lateDays = (P, r) => P.map(p => Array.from({ length: DAYS }, () => r() < p.late ? 1 : 0));
  function learn(hist) {
    return hist.map(h => {
      const f = Array.from({ length: 7 }, (_, d) => { const x = h.filter((_, t) => t % 7 === d); return sum(x) / x.length; });
      return { f, mean: sum(f) / 7, error: Math.sqrt(sum(h.map((v, t) => (v - f[t % 7]) ** 2)) / (h.length - 7)) };
    });
  }
  const spread = (p, l) => Math.sqrt(p.lead * l.error ** 2 + l.mean ** 2 * p.late * (1 - p.late));
  const sameDays = (L, days) => L.map(l => up(l.mean * days));
  function simulate(p, l, want, late, ss, log) {
    const D = want.length, point = Array.from({ length: 7 }, (_, t) => { let a = 0; for (let i = 1; i <= p.lead; i++) a += l.f[(t + i) % 7]; return up(a + l.mean * p.late + ss); });
    const pipe = new Float64Array(D + p.lead + 3), o = { empty: 0, wanted: 0, sold: 0, waste: 0, stock: 0 };
    let batches = [[0, point[6]]], onWay = 0, hand = point[6];
    for (let t = 0; t < D; t++) {
      if (pipe[t]) { batches.push([t, pipe[t]]); hand += pipe[t]; onWay -= pipe[t]; }
      const open = hand, w = want[t]; let left = Math.min(w, hand);
      o.wanted += w; o.sold += left; if (w > hand) o.empty++;
      const missed = w - left; hand -= left;
      while (left > 0) { const b = batches[0], x = Math.min(b[1], left); b[1] -= x; left -= x; if (!b[1]) batches.shift(); }
      let gone = 0; while (batches.length && t - batches[0][0] >= p.life - 1) gone += batches.shift()[1];
      hand -= gone; o.waste += gone; o.stock += hand * p.cost;
      const short = point[t % 7] - hand - onWay;
      if (short > 0) { const q = Math.ceil(short / p.case) * p.case; pipe[t + p.lead + late[t]] += q; onWay += q; }
      if (log) log.push({ open, hand, gone, missed });
    }
    o.stock /= D; return o;
  }
  const lossWeek = (p, o, days) => ((o.wanted - o.sold) * (p.price - p.cost) + o.waste * p.cost) / days * 7;
  // try every safety factor on shuffled weeks of the past
  function rehearse(P, L, hist, r, runs) {
    return P.map((p, i) => {
      const past = Array.from({ length: runs }, () => { const w = []; for (let k = 0; k < DAYS / 7; k++) { const j = Math.floor(r() * DAYS / 7) * 7; w.push(...hist[i].slice(j, j + 7)); } return [w, w.map(() => r() < p.late ? 1 : 0)]; });
      return SERVICE_STEPS.map(z => { const ss = up(z * spread(p, L[i])); let loss = 0, stock = 0; for (const [w, late] of past) { const o = simulate(p, L[i], w, late, ss); loss += lossWeek(p, o, DAYS) / runs; stock += o.stock / runs; } return { ss, loss, stock }; });
    });
  }
  const balanced = (R, price) => R.map(x => x.reduce((a, b) => b.loss + price * b.stock < a.loss + price * a.stock ? b : a).ss);
  const shop = (P, L, want, late, ss) => { const logs = P.map(() => []), out = P.map((p, i) => simulate(p, L[i], want[i], late[i], ss[i], logs[i])); return { ss, logs, out, stock: sum(out.map(o => o.stock)) }; };
  return { DAYS, rng, demand, lateDays, learn, spread, sameDays, simulate, rehearse, balanced, shop, lossWeek, up, sum };
})();
if (typeof module !== 'undefined') module.exports = Engine;
