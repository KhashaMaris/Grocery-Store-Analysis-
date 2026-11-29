"""One function per insight card. Each takes the shared Context and returns the card as a dict
(or None when there is not enough data for it), with these keys:

    id, section, title, value, valueLabel, implies, evidence, method, chart, chartTitle, axes
"""
from .descriptives import summary_stats, type_spread
from .outlook import growth, next_90_days, weekday
from .products import abc_summary, movers, staples
from .spread import daily_spread, price_spread, product_spread
from .types import bulk_dependence, mix, momentum

# Page order. It also fixes the order the random draws are made in, which keeps the numbers the same on every build.
CARDS = [
    movers, staples, abc_summary,                  # products
    momentum, mix, bulk_dependence,                # types
    growth, next_90_days, weekday,                 # forecast
    daily_spread, product_spread, price_spread,    # spread
    summary_stats, type_spread,                    # descriptives
]
