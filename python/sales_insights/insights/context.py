"""Everything the insight cards share, worked out once: daily totals, bulk-order days, the two halves
of the period, categories and ABC classes.

Bulk-order days are found with an outlier fence (Q3 + 3 x IQR on daily totals) and left out of the
trend and comparison tests, because one wholesale order would otherwise swamp the signal.
"""
from dataclasses import dataclass, field
from functools import cached_property

import numpy as np
import pandas as pd

from .abc import abc_classes
from .helpers import SEED


@dataclass
class Context:
    df: pd.DataFrame          # rows: Day (datetime), Product title, Net sales, Net items sold, Category
    days: pd.DatetimeIndex    # every day from first to last
    prods: pd.DataFrame       # one row per product, sorted by net sales (largest first): category, net, items
    fee_titles: set
    short_name: callable      # display name for a product title
    rng: np.random.Generator = field(default_factory=lambda: np.random.default_rng(SEED))

    def __post_init__(self):
        self.df = self.df.assign(fee=self.df['Product title'].isin(self.fee_titles))
        self.n_days = len(self.days)
        self.pid = {t: i for i, t in enumerate(self.prods.index)}
        self.total = float(self.df['Net sales'].sum())
        self.cats = self.df.groupby('Category')['Net sales'].sum().sort_values(ascending=False)
        self.cat_id = {c: i for i, c in enumerate(self.cats.index)}
        self.nonfee = ~self.prods.index.isin(self.fee_titles)

        # bulk-order days and the two halves
        self.daily = self.df.groupby('Day')['Net sales'].sum().reindex(self.days, fill_value=0)
        q1, q3 = np.percentile(self.daily, [25, 75])
        self.fence = q3 + 3 * (q3 - q1)
        self.bulk = self.daily[self.daily > self.fence].index
        self.is_bulk = self.days.isin(self.bulk)
        self.mid_i = self.n_days // 2
        self.mid = self.days[self.mid_i]
        self.h1_n = int(((self.days < self.mid) & ~self.is_bulk).sum())
        self.h2_n = int(((self.days >= self.mid) & ~self.is_bulk).sum())
        self.normal_rows = self.df[~self.df['Day'].isin(self.bulk)]
        self.bulk_list = ', '.join(f'{d:%d %b}' for d in self.bulk)
        self.mid_s = f'{self.mid:%d %b}'

    @cached_property
    def goods(self) -> pd.DataFrame:
        """Real products only: fee and service lines are not stock."""
        return self.prods[self.nonfee].sort_values('net', ascending=False, kind='stable')

    @cached_property
    def abc_goods(self) -> pd.Series:
        return abc_classes(self.goods['net']).reindex(self.goods.index)

    @cached_property
    def abc(self) -> pd.Series:
        """ABC class per product title; NaN for fee lines."""
        return self.abc_goods.reindex(self.prods.index)

    @cached_property
    def regression(self) -> tuple:
        """Straight line through the daily totals without bulk days: (x, y, slope, intercept)."""
        x = np.arange(self.n_days)[~self.is_bulk]
        y = self.daily.values[~self.is_bulk]
        slope, inter = np.polyfit(x, y, 1)
        return x, y, slope, inter

    @cached_property
    def priced(self) -> pd.DataFrame:
        """Non-fee products that sold items, with their average price per item."""
        pr = self.prods[self.nonfee & (self.prods['items'] > 0)].copy()
        pr['price'] = pr['net'] / pr['items']
        return pr
