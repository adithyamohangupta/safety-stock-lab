import numpy as np
import pandas as pd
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
