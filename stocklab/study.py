"""Rebuild every number: python -m stocklab.study"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from .shop import DAYS, SEED, demand, products
from .model import balanced, learn, rehearse, safety_stock, same_days, simulate, totals

ROOT = Path(__file__).resolve().parent.parent
SERVICE = [.60, .70, .80, .85, .90, .93, .95, .97, .98, .99, .995]
COVER = [.4, .6, .8, 1, 1.25, 1.5, 1.75, 2, 2.5]
PRICE = [2, 1, .6, .4, .3, .22, .16, .12, .09, .06, .04, .02, 0]
SAME, FORMULA, BALANCED = "Same days for all", "Formula", "Balanced"


class Study:
    """One made-up shop: learn from 26 weeks, test on 26 new ones."""

    def __init__(self, seed, runs):
        self.p = p = products(seed)
        self.hist = demand(p, DAYS, np.random.default_rng(seed + 1))[0]
        self.f, self.err = learn(self.hist)
        r = np.random.default_rng(seed + 2)
        self.want = demand(p, DAYS, r, runs)
        self.late = r.random(self.want.shape) < p.late.to_numpy()[:, None]
        self.reh = rehearse(p, self.hist, self.f, self.err, np.random.default_rng(seed + 3))

    def raw(self, ss): return simulate(self.p, self.want, self.late, self.f, ss)
    def run(self, ss): return totals(self.p, self.raw(ss), DAYS)

    def match(self, make, goal, lo, hi, rising):
        """Find the setting whose average stock value equals the goal."""
        for _ in range(20):
            mid = (lo + hi) / 2
            if (self.run(make(mid))["stock_value"].mean() < goal) == rising: lo = mid
            else: hi = mid
        return mid

    def fair(self, service=.95):
        """Three methods with the same average stock value."""
        ss = {FORMULA: safety_stock(self.p, self.f, self.err, service)}
        goal = self.run(ss[FORMULA])["stock_value"].mean()
        self.cover = self.match(lambda x: same_days(self.f, x), goal, 0, 4, True)
        self.price = self.match(lambda x: balanced(self.reh, x), goal, 0, 2, False)
        ss[SAME] = same_days(self.f, self.cover)
        ss[BALANCED] = balanced(self.reh, self.price)
        return {k: ss[k] for k in (SAME, FORMULA, BALANCED)}


def loss(t): return t["waste_value_week"] + t["lost_margin_week"]


def main():
    s = Study(SEED, 40)
    p, ss = s.p, s.fair()
    raw = {k: s.raw(v) for k, v in ss.items()}
    tot = {k: totals(p, v, DAYS) for k, v in raw.items()}
    saved = 1 - loss(tot[BALANCED]) / loss(tot[SAME])
    fair = dict(products=len(p), days=DAYS, runs=40, days_cover=round(s.cover, 2),
                methods={k: {**{a: round(float(b.mean()), 4) for a, b in t.items()}, "loss_week": round(float(loss(t).mean()), 2)} for k, t in tot.items()},
                less_loss=round(float(1 - loss(tot[BALANCED]).mean() / loss(tot[SAME]).mean()), 4),
                less_loss_range=[round(float(saved.min()), 4), round(float(saved.max()), 4)])
    shops = []
    for seed in (1, 2, 3, 4, 5, 6, 7, 8):
        o = Study(seed, 15); t = {k: o.run(v) for k, v in o.fair().items()}
        shops.append({"shop": seed, **{f"loss_{k.split()[0].lower()}": round(float(loss(v).mean()), 1) for k, v in t.items()},
                      "served_same": round(float(t[SAME]["served_share"].mean()), 4), "served_balanced": round(float(t[BALANCED]["served_share"].mean()), 4)})
    shops = pd.DataFrame(shops); shops["less_loss"] = (1 - shops.loss_balanced / shops.loss_same).round(4)
    fair["other_shops"] = shops.to_dict("records")

    rows = []
    for name, settings, make in ((SAME, COVER, lambda x: same_days(s.f, x)), (FORMULA, SERVICE, lambda x: safety_stock(p, s.f, s.err, x)), (BALANCED, PRICE, lambda x: balanced(s.reh, x))):
        for x in settings:
            t = s.run(make(x)); rows.append(dict(method=name, setting=x, **{k: v.mean() for k, v in t.items()}, loss_week=loss(t).mean()))
    curve = pd.DataFrame(rows).round(4)

    facts = []
    for k, o in raw.items():
        facts.append(pd.DataFrame(dict(product_id=p.id, method=k, safety_stock=ss[k].astype(int), wanted_week=o["wanted"].mean(0) / DAYS * 7,
            missed_week=(o["wanted"] - o["sold"]).mean(0) / DAYS * 7, waste_week=o["waste"].mean(0) / DAYS * 7,
            empty_share=o["empty"].mean(0) / DAYS, stock_value=o["stock"].mean(0))))
    d = s.f.mean(1); lead = p.lead + p.late
    money = pd.concat(facts).merge(p, left_on="product_id", right_on="id")
    money["loss"] = money.waste_week * money.cost + money.missed_week * (money.price - money.cost)
    by = money.pivot_table(index="group", columns="method", values="loss", aggfunc="sum")
    gain = by[SAME] - by[BALANCED]
    fair["bakery_share_of_saving"] = round(float(gain["Bakery"] / gain.sum()), 2)
    sap = pd.DataFrame(dict(MATNR=p.id, MAKTX=p.name, DISMM="VB", PLIFZ=p.lead, EISBE=ss[BALANCED].astype(int),
                            MINBE=np.ceil(d * lead + ss[BALANCED]).astype(int), BSTRF=p.case))
    p.to_csv(ROOT / "data/products.csv", index=False)
    pd.DataFrame(s.hist.T, columns=p.id).rename_axis("day").to_csv(ROOT / "data/demand_history.csv")
    curve.to_csv(ROOT / "results/curve.csv", index=False)
    pd.concat(facts).round(4).to_csv(ROOT / "powerbi/fact_results.csv", index=False)
    p.rename(columns={"id": "product_id"}).to_csv(ROOT / "powerbi/dim_product.csv", index=False)
    sap.to_csv(ROOT / "results/sap_mm_values.csv", index=False)
    (ROOT / "results/fair_test.json").write_text(json.dumps(fair, indent=1))

    # one small case that the page's engine must reproduce exactly
    small = simulate(p, s.want[:1], s.late[:1], s.f, ss[BALANCED])
    (ROOT / "tests/case.json").write_text(json.dumps(dict(
        products=p.to_dict("records"), history=s.hist.tolist(), want=s.want[0].tolist(), late=s.late[0].astype(int).tolist(),
        forecast=s.f.tolist(), error=s.err.tolist(), ss=ss[BALANCED].tolist(), formula=ss[FORMULA].tolist(), service=.95,
        out={k: v[0].tolist() for k, v in small.items()})))
    print(json.dumps(fair, indent=1)); print(curve.to_string())


if __name__ == "__main__":
    main()
