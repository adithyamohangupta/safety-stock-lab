"""The computer orders everything by itself. Three things fool it, and three small habits help it.

The computer sees only what a till and a stock record show. It does not see
1. items that vanish (broken, stolen, wrongly scanned), so its stock record is too high,
2. customers who found an empty shelf, so its sales forecast is too low,
3. why a week was busy, so it takes a one-time street party for the new normal.

This is a simple learning order program, not the software of any company.
"""
import json
from itertools import product as every
from pathlib import Path
import numpy as np
from .shop import DAYS, SEED
from .study import Study

ROOT = Path(__file__).resolve().parent.parent
VANISH = .005     # units that vanish, as a share of average sales: 1 in 200
LEARN = .2        # how fast the forecast follows new sales
CHECKS = 5        # suspects a person checks each evening, at most
QUIET = 1.5       # suspect: this many normal daily swings of sales are missing
SLACK = .8        # a day only counts as quiet below this share of the normal sales
PARTY, GUESS = 2.5, 2.0  # real extra demand in the party week, and what the person tells the computer
FIXES = ("count", "sold_out", "event")


def world(s, seed, runs, vanish=VANISH):
    """Same customers for every version: demand with one party week, and vanishing items."""
    r = np.random.default_rng(seed)
    p, want = s.p, s.want[:runs].copy()
    start = r.integers(8, 16, runs) * 7
    hot = p.group.isin(["Drinks", "Snacks"]).to_numpy()
    week = (np.arange(DAYS) >= start[:, None]) & (np.arange(DAYS) < start[:, None] + 7)
    party = hot[None, :, None] & week[:, None, :]
    want = want + np.where(party, r.poisson(want * (PARTY - 1)), 0)
    gone = r.poisson(vanish * p["mean"].to_numpy()[None, :, None], want.shape)
    return dict(want=want, late=s.late[:runs], party=party, vanish=gone)


def run(p, f0, ss, w, count=False, sold_out=False, event=False, every_days=0, trace=None):
    """Day by day. count, sold_out and event switch the three habits on.
    every_days: correct the whole stock record every so many days instead."""
    want, late, party, vanish = w["want"], w["late"], w["party"], w["vanish"]
    runs, n, days = want.shape
    lead, case, cost = (p[c].to_numpy() for c in ("lead", "case", "cost"))
    margin, life, cap = (p.price - p.cost).to_numpy(), p.life.to_numpy(), 60
    q = p.late.to_numpy()
    f = np.broadcast_to(f0, (runs, n, 7)).copy()
    I, J = np.indices((runs, n))
    pipe = np.zeros((runs, n, days + lead.max() + 3))
    known = np.concatenate([np.where(party & event, GUESS, 1.0), np.ones((runs, n, 9))], 2)

    def point(t):
        need = sum(f[:, :, (t + m) % 7] * known[:, :, t + m] * (m <= lead) for m in range(1, lead.max() + 1))
        return np.ceil(need + f.mean(2) * q + ss - 1e-9)

    stock = np.zeros((runs, n, cap + 1)); stock[:, :, 0] = point(-1)
    record = stock.sum(2)
    lost, waste, empty, checks = np.zeros((runs, days)), np.zeros((runs, days)), np.zeros((runs, days)), np.zeros(runs)
    usual, spread = f.copy(), np.sqrt(f0.mean(1) + (p.swing.to_numpy() * f0.mean(1)) ** 2)  # normal day-to-day swing
    quiet, awake, hits = np.zeros((runs, n)), f.copy(), np.zeros(runs)
    log = []
    for t in range(days):
        stock[:, :, 0] += pipe[:, :, t]; record = record + pipe[:, :, t]
        take = lambda k: np.minimum(stock, np.maximum(np.cumsum(stock[:, :, ::-1], 2)[:, :, ::-1] - k[:, :, None], 0))
        stock = take(np.minimum(vanish[:, :, t], stock.sum(2)))
        have = stock.sum(2); sold = np.minimum(want[:, :, t], have); stock = take(sold)
        gone = np.arange(cap + 1) >= (life - 1)[:, None]; gone[:, cap] &= life <= cap
        old = (stock * gone).sum(2); stock = np.where(gone, 0, stock)
        record = np.maximum(record - sold - old, 0)
        real = stock.sum(2)
        lost[:, t] = ((want[:, :, t] - sold) * margin).sum(1); waste[:, t] = (old * cost).sum(1)
        empty[:, t] = (want[:, :, t] > have).mean(1)
        expect = f[:, :, t % 7]
        # The computer finds the suspects from sales alone: it shows stock, but sales stay below the product's
        # own normal rhythm. Missing sales add up day by day, and good days take them away again.
        rhythm = usual[:, :, t % 7]
        quiet = np.where(record <= 0, 0, np.maximum(quiet + (SLACK * rhythm - sold) / spread, 0))
        usual[:, :, t % 7] = np.where(known[:, :, t] > 1, rhythm, .95 * rhythm + .05 * sold)
        awake = np.where((sold > 0)[:, :, None], f, awake)  # the forecast on the last day with a sale
        found = np.zeros((runs, n), bool)
        if count:
            odd = np.where(quiet >= QUIET, quiet, 0)
            look = ((-odd).argsort(1).argsort(1) < CHECKS) & (odd > 0)
            found = look & (real == 0); checks += look.sum(1); hits += found.sum(1)
            record = np.where(look, real, record); quiet = np.where(look, 0, quiet)
        if every_days and t % every_days == every_days - 1: record = real.copy()
        new = (1 - LEARN) * expect + LEARN * sold
        if sold_out: new = np.where((record <= 0) | found, np.maximum(new, expect), new)  # known to be sold out: demand was at least this
        if event: new = np.where(party[:, :, t], expect, new)
        f[:, :, t % 7] = new
        if sold_out: f = np.where(found[:, :, None], np.maximum(f, awake), f)  # the quiet days were sold-out days too
        short = point(t) - record - pipe[:, :, t + 1:].sum(2)
        order = np.where(short > 0, np.ceil(short / case) * case, 0)
        pipe[I, J, t + lead + late[:, :, t].astype(int)] += order
        if trace is not None: log.append((record[trace].copy(), real[trace].copy(), sold[trace].copy(), f[trace].mean(1).copy()))
        last = stock[:, :, cap].copy(); stock[:, :, 1:] = stock[:, :, :-1].copy(); stock[:, :, 0] = 0; stock[:, :, cap] += last
    out = dict(lost=lost, waste=waste, empty=empty, checks=checks / days, hits=hits / days, frozen=((real == 0) & (short <= 0) & (pipe[:, :, days:].sum(2) == 0)).sum(1))
    if trace is not None: out["log"] = log
    return out


def week(o): return (o["lost"] + o["waste"]).sum(1) / DAYS * 7


VERSIONS = {"alone": {}, "monthly": dict(every_days=28), "habits": dict(count=True, sold_out=True, event=True),
            "only_count": dict(count=True), "only_sold_out": dict(sold_out=True), "only_event": dict(event=True)}


def main():
    s = Study(SEED, 40); ss = s.fair()["Balanced"]; w = world(s, SEED + 7, 40)
    o = {k: run(s.p, s.f, ss, w, **v) for k, v in VERSIONS.items()}
    loss = {k: week(v) for k, v in o.items()}
    less = lambda a, b: round(float(1 - loss[a].mean() / loss[b].mean()), 4)
    res = dict(products=len(s.p), days=DAYS, runs=40, vanish=VANISH, party=PARTY, told=GUESS, checks_max=CHECKS,
               versions={k: dict(loss_week=round(float(loss[k].mean()), 1), missed_week=round(float(v["lost"].sum(1).mean() / DAYS * 7), 1),
                                 waste_week=round(float(v["waste"].sum(1).mean() / DAYS * 7), 1), empty_share=round(float(v["empty"].mean()), 4),
                                 empty_last_4_weeks=round(float(v["empty"][:, -28:].mean()), 4), checks_day=round(float(v["checks"].mean()), 2), ghosts_found_day=round(float(v["hits"].mean()), 2)) for k, v in o.items()},
               less_than_alone=less("habits", "alone"), less_than_monthly=less("habits", "monthly"),
               better_than_alone=int((loss["habits"] < loss["alone"]).sum()), better_than_monthly=int((loss["habits"] < loss["monthly"]).sum()))
    res["sensitivity"] = []
    for v in (0, .0025, .005, .01):
        x = world(s, SEED + 7, 40, v); a, m, h = (week(run(s.p, s.f, ss, x, **VERSIONS[k])).mean() for k in ("alone", "monthly", "habits"))
        res["sensitivity"].append(dict(vanish=v, alone=round(a, 1), monthly=round(m, 1), habits=round(h, 1)))
    res["other_shops"] = []
    for seed in range(1, 9):
        t = Study(seed, 15); b = t.fair()["Balanced"]; x = world(t, seed + 7, 15)
        a, m, h = (week(run(t.p, t.f, b, x, **VERSIONS[k])).mean() for k in ("alone", "monthly", "habits"))
        res["other_shops"].append(dict(shop=seed, alone=round(a, 1), monthly=round(m, 1), habits=round(h, 1)))
    # one run for the page: the one whose saving is closest to the average
    r = int(np.abs((1 - loss["habits"] / loss["alone"]) - res["less_than_alone"]).argmin())
    page = dict(run=r, party_day=int(w["party"][r].any(0).argmax()), day={}, empty={})
    for c in every((False, True), repeat=3):
        k = "".join(str(int(b)) for b in c); x = run(s.p, s.f, ss, w, *c)
        page["day"][k] = np.cumsum(x["lost"][r] + x["waste"][r]).round().astype(int).tolist(); page["empty"][k] = (x["empty"][r] * len(s.p)).round().astype(int).tolist()
        page.setdefault("mean", {})[k] = round(float(week(x).mean()))
    x = run(s.p, s.f, ss, w, every_days=28); page["day"]["m"] = np.cumsum(x["lost"][r] + x["waste"][r]).round().astype(int).tolist()
    # the ghost: a product whose shelf stays empty while the computer sees stock
    logs = {k: [np.array(a) for a in zip(*run(s.p, s.f, ss, w, **VERSIONS[k], trace=r)["log"])] for k in ("alone", "habits")}
    rec, real = logs["alone"][:2]
    stuck = ((real == 0) & (rec > 0))[::-1].cumprod(0).sum(0)  # days in a row until the end
    ghost = int((stuck * (s.p.life > 7).to_numpy()).argmax())
    page["stuck"] = int(stuck[ghost])
    g = {k: dict(zip(("record", "real", "sold"), (a[:, ghost].astype(int).tolist() for a in v[:3])), forecast=v[3][:, ghost].round(1).tolist()) for k, v in logs.items()}
    page["products_frozen"] = int((((real == 0) & (rec > 0))[-7:].all(0)).sum())
    page["ghost"] = dict(name=s.p.name[ghost], want=w["want"][r, ghost].tolist(), **g)
    res["page"] = page
    (ROOT / "results/autopilot.json").write_text(json.dumps(res))
    print(json.dumps({k: v for k, v in res.items() if k != "page"}, indent=1)); print(page["ghost"]["name"], page["party_day"], page["mean"], [(k, v[-1]) for k, v in page["day"].items()]); print(g["alone"]["record"], g["alone"]["real"])


if __name__ == "__main__":
    main()
