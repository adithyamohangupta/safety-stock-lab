"""Forecast, safety stock, reorder point and the day-by-day shop simulation."""
import numpy as np
from scipy.stats import norm


def learn(history):
    """Weekday forecast and its typical daily error, from past demand (products, days)."""
    wd = np.arange(history.shape[1]) % 7
    f = np.stack([history[:, wd == d].mean(1) for d in range(7)], 1)
    error = np.sqrt(((history - f[:, wd]) ** 2).sum(1) / (history.shape[1] - 7))
    return f, error


def safety_stock(p, forecast, error, service):
    """z * sqrt(L * error^2 + demand^2 * var(L)), rounded up to whole units."""
    q = p.late.to_numpy()
    d = forecast.mean(1)
    return np.ceil(norm.ppf(service) * np.sqrt(p.lead.to_numpy() * error ** 2 + d ** 2 * q * (1 - q)) - 1e-9)


def same_days(forecast, days):
    """The rule of thumb: the same days of cover for every product."""
    return np.ceil(forecast.mean(1) * days - 1e-9)


def simulate(p, want, late, forecast, ss):
    """Run the shop. want and late: (runs, products, days). ss: (products,).

    Each day: deliveries arrive, customers buy (oldest stock first), expired stock
    is thrown away, and an order is placed when stock on hand and on order is
    below the reorder point. An order placed in the evening arrives after `lead`
    mornings, or one day later if the supplier is late.
    """
    runs, n, days = want.shape
    lead, case, cost = p.lead.to_numpy(), p.case.to_numpy(), p.cost.to_numpy()
    cap = 60  # stock older than 60 days is treated as one group; only long-life goods get there
    life = p.life.to_numpy()
    d = forecast.mean(1)
    mornings = np.arange(1, lead.max() + 1)
    ahead = np.stack([(forecast[:, (t + mornings) % 7] * (mornings <= lead[:, None])).sum(1) for t in range(7)], 1)
    point = np.ceil(ahead + (d * p.late.to_numpy())[:, None] + ss[:, None] - 1e-9)

    stock = np.zeros((runs, n, cap + 1))  # last axis: days already spent in the shop
    pipe = np.zeros((runs, n, days + lead.max() + 3))
    stock[:, :, 0] = point[:, 6]
    out = {k: np.zeros((runs, n)) for k in ("empty", "wanted", "sold", "waste", "stock")}
    I, J = np.indices((runs, n))
    for t in range(days):
        stock[:, :, 0] += pipe[:, :, t]
        w = want[:, :, t].astype(float)
        have = stock.sum(2)
        left = np.minimum(w, have)
        out["wanted"] += w; out["sold"] += left; out["empty"] += w > have
        older = np.cumsum(stock[:, :, ::-1], 2)[:, :, ::-1]
        stock = np.minimum(stock, np.maximum(older - left[:, :, None], 0))
        gone = np.arange(cap + 1) >= (life - 1)[:, None]
        gone[:, cap] &= life <= cap
        out["waste"] += (stock * gone).sum(2)
        stock = np.where(gone, 0, stock)
        hand = stock.sum(2)
        out["stock"] += hand * cost
        short = point[:, t % 7] - hand - pipe[:, :, t + 1:].sum(2)
        order = np.where(short > 0, np.ceil(short / case) * case, 0)
        pipe[I, J, t + lead + late[:, :, t].astype(int)] += order
        last = stock[:, :, cap].copy()
        stock[:, :, 1:] = stock[:, :, :-1].copy(); stock[:, :, 0] = 0
        stock[:, :, cap] += last
    out["stock"] /= days
    return out


def totals(p, out, days):
    """Shop-wide results per run."""
    cost, margin = p.cost.to_numpy(), (p.price - p.cost).to_numpy()
    return {
        "empty_share": out["empty"].sum(1) / (len(p) * days),
        "served_share": out["sold"].sum(1) / out["wanted"].sum(1),
        "stock_value": out["stock"].sum(1),
        "waste_value_week": (out["waste"] * cost).sum(1) / days * 7,
        "lost_margin_week": ((out["wanted"] - out["sold"]) * margin).sum(1) / days * 7,
    }


LEVELS = np.round(np.arange(0, 4.01, .1), 1)  # safety factors z to try for each product


def rehearse(p, history, forecast, error, rng, runs=30):
    """Try every safety factor on shuffled weeks of the past. Never sees the test weeks."""
    n, days = history.shape
    weeks = history.reshape(n, days // 7, 7)
    pick = rng.integers(0, days // 7, (runs, days // 7))
    want = np.stack([weeks[:, w].reshape(n, days) for w in pick])
    late = rng.random(want.shape) < p.late.to_numpy()[:, None]
    q, d = p.late.to_numpy(), forecast.mean(1)
    spread = np.sqrt(p.lead.to_numpy() * error ** 2 + d ** 2 * q * (1 - q))
    cost, margin = p.cost.to_numpy(), (p.price - p.cost).to_numpy()
    stocks = np.ceil(LEVELS[:, None] * spread - 1e-9)
    loss, value = [], []
    for ss in stocks:
        o = simulate(p, want, late, forecast, ss)
        loss.append((((o["wanted"] - o["sold"]) * margin + o["waste"] * cost).mean(0)) / days * 7)
        value.append(o["stock"].mean(0))
    return stocks, np.array(loss), np.array(value)


def balanced(rehearsal, price_of_stock):
    """Per product: the safety stock with the lowest weekly loss, plus a price for money tied up in stock."""
    stocks, loss, value = rehearsal
    best = (loss + price_of_stock * value).argmin(0)
    return stocks[best, np.arange(stocks.shape[1])]
