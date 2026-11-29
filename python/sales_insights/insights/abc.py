"""ABC analysis. Same rules as web/src/analysis/abc.js, checked by both test suites."""
import numpy as np
import pandas as pd


def abc_classes(net: pd.Series) -> pd.Series:
    """Class per product from its net sales (fee and service lines already left out).

    A = products bringing in the first 80% of revenue, B = the next 15%, C = the last 5%,
    by each product's share of revenue *before* it in the ranking. Products with exactly the same
    sales (to the cent) share the class of the first of them, so a cut never splits identical
    products by sort order alone."""
    goods = net.sort_values(ascending=False, kind='stable')
    total = float(goods.sum())
    before = goods.cumsum().shift(fill_value=0) / total if total else goods * 0
    before = before.groupby(goods.round(2)).transform('min')
    return pd.Series(np.where(before < 0.8, 'A', np.where(before < 0.95, 'B', 'C')), index=goods.index)
