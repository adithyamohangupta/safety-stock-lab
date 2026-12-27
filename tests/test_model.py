import json
import numpy as np
import pandas as pd
from stocklab import autopilot
from stocklab.model import balanced, learn, rehearse, safety_stock, simulate
from stocklab.shop import DAYS, demand, products


def one(**k):
    base = dict(id="A", name="A", group="G", mean=10, swing=.1, weekend=1, promo=0, lead=1, late=0.0, case=1, life=365, cost=1.0, price=2.0)
    return pd.DataFrame([{**base, **k}])


def flat(p, units, days, ss):
    want = np.full((1, 1, days), units)
    return simulate(p, want, np.zeros_like(want), np.full((1, 7), float(units)), np.array([ss]))


def test_formula_by_hand():
    p = one(lead=4)  # 1.645 * sqrt(4 * 5^2) = 16.45, rounded up
    assert safety_stock(p, np.full((1, 7), 10.), np.array([5.]), .95)[0] == 17


def test_late_deliveries_raise_safety_stock():
    f, e = np.full((1, 7), 10.), np.array([5.])
    assert safety_stock(one(late=.3), f, e, .95) > safety_stock(one(), f, e, .95)


def test_steady_demand_never_runs_out():
    o = flat(one(), 10, 28, 0)
    assert o["empty"].sum() == 0 and o["waste"].sum() == 0 and o["sold"][0, 0] == 280


def test_too_much_fresh_stock_is_thrown_away():
    assert flat(one(life=2), 10, 28, 30)["waste"].sum() > 0
    assert flat(one(life=365), 10, 28, 30)["waste"].sum() == 0


def test_sales_never_exceed_demand():
    p = products(); r = np.random.default_rng(0); w = demand(p, 60, r, 3)
    o = simulate(p, w, r.random(w.shape) < .1, w[0].reshape(60, -1)[:, :7].astype(float), np.zeros(60))
    assert (o["sold"] <= o["wanted"]).all() and (o["sold"] >= 0).all() and (o["waste"] >= 0).all()


def test_same_seed_same_shop():
    assert products().equals(products())


def test_dearer_stock_means_less_stock():
    p = products(); h = demand(p, DAYS, np.random.default_rng(1))[0]; f, e = learn(h)
    r = rehearse(p, h, f, e, np.random.default_rng(2), runs=4)
    assert balanced(r, 1.0).sum() < balanced(r, 0.0).sum()


def shelf(vanish, days=120):
    p = one(case=1); want = np.full((1, 1, days), 10); z = np.zeros_like(want)
    return p, np.full((1, 7), 10.), np.array([5.]), dict(want=want, late=z, party=z.astype(bool), vanish=z + vanish)


def test_computer_alone_is_fine_when_nothing_vanishes():
    o = autopilot.run(*shelf(0)); assert o["lost"].sum() == 0


def test_vanishing_items_freeze_the_computer_and_a_check_wakes_it():
    alone, told = autopilot.run(*shelf(1)), autopilot.run(*shelf(1), count=True)
    assert alone["empty"][0, -7:].all() and told["lost"].sum() < alone["lost"].sum() / 2


def test_sold_out_days_do_not_lower_the_forecast():
    a = shelf(1); plain, kept = (autopilot.run(*a, count=True, sold_out=k)["lost"].sum() for k in (False, True))
    assert kept <= plain


def test_published_numbers_match_the_versions():
    r = json.loads((autopilot.ROOT / "results/autopilot.json").read_text()); v = r["versions"]
    assert abs(1 - v["habits"]["loss_week"] / v["alone"]["loss_week"] - r["less_than_alone"]) < .001
    assert r["page"]["mean"]["111"] == round(v["habits"]["loss_week"]) and r["better_than_alone"] == r["runs"]
