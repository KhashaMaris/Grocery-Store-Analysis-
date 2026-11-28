"""Generate made-up sales data with the same shape as a Shopify "Sales by product" export.

Every product, price and amount here is invented from a fixed random seed: none of it comes
from a real shop. The columns, the one-row-per-product-per-day layout, the long tail of slow
sellers, busier weekends, a few bulk-order days, discounts and the odd return mimic what a
real small grocery export looks like, so the dashboard has something realistic to show.

    uv run --with pandas --with numpy python make_replica_data.py
writes replica-sales.csv next to this script.
"""
from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(2025)
OUT = Path(__file__).resolve().parent / 'replica-sales.csv'

# (product type keyword-friendly names, price range, growth over the period)
CATALOGUE = {
    'beverages': (['Green tea', 'Jasmine tea', 'Black coffee beans', 'Instant coffee', 'Orange juice', 'Apple juice',
                   'Sparkling water', 'Still water', 'Cola', 'Ginger soda', 'Oat milk', 'Whole milk', 'Cocoa drink',
                   'Mango juice', 'Energy drink', 'Iced tea lemon', 'Herbal tea chamomile', 'Malt drink'],
                  (1.2, 9.0), 0.35),
    'snacks': (['Potato chips salted', 'Tortilla chips', 'Chocolate bar milk', 'Dark chocolate', 'Butter cookies',
                'Oat biscuit', 'Wafer hazelnut', 'Popcorn sweet', 'Rice cracker', 'Gummy candy', 'Banana cake slice',
                'Blueberry muffin', 'Glazed donut', 'Cheese crackers', 'Ice cream cone vanilla', 'Peanut snack'],
               (0.9, 6.5), -0.15),
    'fresh': (['Chicken breast', 'Beef mince', 'Free-range eggs', 'Bananas', 'Mangoes', 'Spinach bunch', 'Tomatoes',
               'Fresh tofu', 'Tempeh block', 'Salmon fillet', 'Shrimp peeled', 'Fried rice meal', 'Chicken noodle soup',
               'Fresh fruit salad', 'Carrots', 'Avocados'],
              (1.5, 14.0), 0.10),
    'pantry': (['Jasmine rice', 'Basmati rice', 'Egg noodles', 'Instant noodles curry', 'Soy sauce', 'Sweet chili sauce',
                'Coconut cream', 'Plain flour', 'Brown sugar', 'Sunflower cooking spray', 'Canned sardines',
                'Peanut butter', 'Strawberry jam', 'Ketchup', 'Corn flakes', 'Rolled oats', 'Chickpeas can',
                'Lentils red', 'Spaghetti', 'Tomato paste'],
               (1.0, 12.0), 0.0),
    'care': (['Bath soap lavender', 'Shampoo 400 ml', 'Toothpaste mint', 'Deodorant spray', 'Body lotion',
              'Hand soap refill', 'Toothbrush soft', 'Hair conditioner'],
             (2.0, 11.0), 0.05),
}
SIZES = ['small', 'medium', 'large', 'family pack', '250 g', '500 g', '1 kg', '330 ml', '1 L', '6 pack']
START, DAYS = pd.Timestamp('2025-03-03'), 104
WEEKDAY_LIFT = [0.95, 0.85, 0.9, 0.95, 1.15, 1.35, 1.0]   # Mon..Sun

products = []
for cat, (names, (lo, hi), growth) in CATALOGUE.items():
    for name in names:
        for size in rng.choice(SIZES, size=rng.integers(1, 4), replace=False):
            products.append(dict(title=f'{name} {size}', price=round(float(rng.uniform(lo, hi)), 2), growth=growth))
rng.shuffle(products)
# long tail: a few products sell a lot, most sell rarely (Pareto-like daily rates)
rates = np.sort(rng.pareto(1.6, len(products)) * 0.9 + 0.05)[::-1]
for p, r in zip(products, rates):
    p['rate'] = float(min(r, 25))

bulk_days = set(rng.choice(range(10, DAYS), size=4, replace=False).tolist())
rows = []
for d in range(DAYS):
    day = START + pd.Timedelta(days=d)
    lift = WEEKDAY_LIFT[day.weekday()]
    for p in products:
        mu = p['rate'] * lift * (1 + p['growth'] * (d / DAYS - 0.5))
        qty = int(rng.poisson(max(mu, 0.01)))
        if d in bulk_days and p['rate'] > 1 and rng.random() < 0.25:
            qty += int(rng.integers(15, 60))      # wholesale / event order
        if qty == 0:
            continue
        gross = round(qty * p['price'], 2)
        disc = -round(gross * float(rng.choice([0, 0, 0, 0.05, 0.1, 0.15])), 2)
        ret = -round(p['price'], 2) if rng.random() < 0.01 else 0.0
        rows.append([day.date().isoformat(), p['title'], '', gross, round(gross + disc + ret, 2),
                     qty - (1 if ret else 0), disc, ret])
    # service lines, marked as fees in the dashboard
    if rng.random() < 0.6:
        n = int(rng.integers(1, 5))
        rows.append([day.date().isoformat(), 'Delivery charge', '', 5.0 * n, 5.0 * n, n, 0, 0])
    if rng.random() < 0.3:
        v = float(rng.choice([10, 20, 50]))
        rows.append([day.date().isoformat(), 'Gift card top-up', '', v, v, 1, 0, 0])

df = pd.DataFrame(rows, columns=['Day', 'Product title', 'Product type', 'Gross sales', 'Net sales',
                                 'Net items sold', 'Discounts', 'Returns'])
df.to_csv(OUT, index=False)
print(f'{len(df):,} rows, {df["Product title"].nunique()} products, net {df["Net sales"].sum():,.2f} -> {OUT.name}')
