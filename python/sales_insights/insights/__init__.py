"""Statistical insight cards for the analysis dashboard.

build_insights() turns the sales rows into a list of cards. Each card has a finding (title), a headline
number, a small chart, a plain-language implication, an evidence label and a short method note.
Statistics use only numpy and pandas:

* sign test        (do more products rise than fall?)            cards/products.py
* Welch z-test     (did a type's daily sales change?)              cards/types.py
* linear regression with a standard error (is growth real?)        cards/outlook.py
* permutation test (do weekdays really differ?)                    cards/outlook.py
* bootstrap        (a range for the next 90 days, weekday intervals)
"""
import numpy as np

from .cards import CARDS
from .context import Context
from .helpers import r


def build_insights(df, days, prods, fee_titles, short_name):
    """df: rows with Day (datetime), Product title, Net sales, Net items sold, Category.
    days: full DatetimeIndex. prods: per-product table sorted by net (desc) with category/net/items.
    Returns {'cards': [...], 'mid': int, 'bulk': [day indices], 'abc': {title: 'A'|'B'|'C'|None}, 'fence': number}."""
    ctx = Context(df, days, prods, fee_titles, short_name)
    cards = [card for make in CARDS if (card := make(ctx)) is not None]
    return dict(cards=cards, mid=ctx.mid_i, bulk=[int(i) for i in np.flatnonzero(ctx.is_bulk)],
                abc={t: (v if isinstance(v, str) else None) for t, v in ctx.abc.items()}, fence=r(ctx.fence, 0))


__all__ = ['build_insights']
