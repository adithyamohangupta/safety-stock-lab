"""A made-up grocery shop: 60 products and their daily demand. No real company data."""
import numpy as np
import pandas as pd

SEED = 2026
DAYS = 182  # 26 weeks to learn from, then 26 new weeks to test on

# group: shelf life (days), swing (extra day-to-day variation), delivery days, chance of a late delivery, cost, margin
GROUPS = {
    "Bakery":        ((2, 4),     (.18, .40), (1, 1), (.02, .06), (0.5, 1.8), (.45, .60)),
    "Fruit and veg": ((4, 8),     (.20, .50), (1, 2), (.03, .10), (0.6, 2.5), (.35, .50)),
    "Dairy":         ((9, 21),    (.12, .35), (1, 2), (.02, .08), (0.7, 2.8), (.25, .40)),
    "Drinks":        ((180, 365), (.15, .60), (2, 4), (.05, .15), (0.6, 4.5), (.30, .45)),
    "Snacks":        ((120, 240), (.15, .60), (2, 5), (.05, .20), (0.7, 2.4), (.35, .50)),
    "Household":     ((365, 720), (.15, .70), (3, 7), (.05, .25), (1.2, 6.0), (.30, .45)),
}
NAMES = {
    "Bakery": "Wheat rolls,Rye bread,Pretzels,Croissants,Toast,Baguette,Muffins,Bagels,Wraps,Raisin buns",
    "Fruit and veg": "Bananas,Apples,Tomatoes,Cucumbers,Peppers,Avocados,Lemons,Carrots,Salad mix,Strawberries",
    "Dairy": "Whole milk,Oat drink,Butter,Yoghurt,Quark,Gouda,Mozzarella,Cream,Eggs,Hummus",
    "Drinks": "Still water,Fizzy water,Cola,Juice,Iced tea,Spritzer,Energy drink,Beer,Coffee,Lemonade",
    "Snacks": "Crisps,Chocolate,Sweets,Peanuts,Crackers,Biscuits,Muesli bars,Popcorn,Pasta,Rice",
    "Household": "Toilet paper,Dish soap,Sponges,Bin bags,Detergent,Kitchen roll,Toothpaste,Shampoo,Batteries,Candles",
}


def products(seed=SEED):
    r, rows = np.random.default_rng(seed), []
    for group, (life, swing, lead, late, cost, margin) in GROUPS.items():
        for name in NAMES[group].split(","):
            mean = float(np.exp(r.uniform(np.log(4), np.log(60))))
            c = r.uniform(*cost)
            rows.append(dict(
                id=f"P{len(rows) + 1:02d}", name=name, group=group, mean=round(mean, 1),
                swing=round(r.uniform(*swing), 2), weekend=round(r.uniform(1.0, 1.7), 2),
                promo=round(float(r.choice([0, .03, .06])), 2),
                lead=int(r.integers(lead[0], lead[1] + 1)), late=round(r.uniform(*late), 2),
                case=int(r.choice([1, 2, 4, 6, 8, 12]) if mean > 12 else r.choice([1, 2, 4])),
                life=int(r.integers(life[0], life[1] + 1)), cost=round(c, 2),
                price=round(c / (1 - r.uniform(*margin)), 2)))
    return pd.DataFrame(rows)


def demand(p, days, rng, runs=1, swing=1.0):
    """Units customers want: weekday pattern, promotions and random swings. Shape (runs, products, days)."""
    wd = np.ones((len(p), 7))
    wd[:, 4:6] = p.weekend.to_numpy()[:, None]  # Friday and Saturday
    wd /= wd.mean(1, keepdims=True)
    mu = p["mean"].to_numpy()[:, None] * wd[:, np.arange(days) % 7]
    mu = np.broadcast_to(mu, (runs, len(p), days)).copy()
    mu *= np.where(rng.random(mu.shape) < p.promo.to_numpy()[:, None], 1.8, 1.0)
    s = p.swing.to_numpy()[:, None] * swing
    k = 1 / np.maximum(s, .01) ** 2
    return rng.poisson(mu * rng.gamma(np.broadcast_to(k, mu.shape), 1 / k)).astype(int)
