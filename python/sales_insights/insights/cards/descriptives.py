"""Descriptive statistics cards: summary statistics by measure, and spread by product type."""
import math

import pandas as pd

from ..helpers import r


def describe(values, dec=0):
    s = pd.Series(values, dtype=float).dropna()
    n, mean, sd = len(s), s.mean(), s.std()
    q1, med, q3 = s.quantile([0.25, 0.5, 0.75])
    se = sd / math.sqrt(n)
    return dict(n=int(n), mean=r(mean), sd=r(sd), min=r(s.min()), q1=r(q1), median=r(med), q3=r(q3),
                max=r(s.max()), cv=r(sd / mean, 3) if mean else None, skew=r(s.skew(), 2), kurt=r(s.kurt(), 2),
                lo=r(mean - 1.96 * se), hi=r(mean + 1.96 * se), dec=dec)


def reading(d):
    """Plain-language reading of shape and variability."""
    shape = ('strongly right-skewed' if d['skew'] > 1 else 'moderately right-skewed' if d['skew'] > 0.5 else
             'left-skewed' if d['skew'] < -0.5 else 'roughly symmetric')
    var = ('very variable' if (d['cv'] or 0) > 1 else 'quite variable' if (d['cv'] or 0) > 0.5 else 'fairly stable')
    tail = ', with heavy tails' if d['kurt'] > 3 else ''
    return f'{shape} and {var}{tail}'


def summary_stats(ctx):
    daily_items = ctx.df.groupby('Day')['Net items sold'].sum().reindex(ctx.days, fill_value=0)
    measures = [
        ('Net sales per day', ctx.daily, 0),
        ('Net sales per day, bulk days left out', ctx.daily[~ctx.is_bulk], 0),
        ('Items sold per day', daily_items, 0),
        ('Net sales per product (whole period)', ctx.prods['net'], 0),
        ('Price per item (non-fee products)', ctx.priced['price'], 2),
    ]
    rows = [dict(label=label, **describe(v, dec)) for label, v, dec in measures]
    d_all, d_reg, _, d_prod, d_price = rows
    return dict(
        id='summary-stats', section='descriptives', wide=True,
        title=(f'Daily sales are {reading(d_all).split(" and ")[0]} (skew {d_all["skew"]:.1f}): plan on the median '
               f'({d_all["median"]:,.0f}), not the mean ({d_all["mean"]:,.0f})'),
        value=f'{d_all["cv"]:.2f}', valueLabel='coefficient of variation of daily sales (SD ÷ mean)',
        implies=(f'Daily sales are {reading(d_all)}. Without the bulk days they become {reading(d_reg)} '
                 f'(skew {d_reg["skew"]:.1f}), so the bulk orders cause most of the lopsidedness. Product totals are '
                 f'{reading(d_prod)} (skew {d_prod["skew"]:.1f}): a few products earn far more than the typical one, '
                 f'so averages per product mislead and medians or ABC classes work better. Item prices are '
                 f'{reading(d_price)}; half of all products are priced between {d_price["q1"]:,.2f} and {d_price["q3"]:,.2f}.'),
        evidence='Descriptive',
        method=('n = count. Mean = average. SD = standard deviation, the typical distance from the mean. Q1, median and Q3 '
                'cut the sorted values into quarters. CV = SD ÷ mean, for comparing variability across different scales. '
                'Skew > 0 means a long right tail (the mean is pulled above the median). Kurtosis (excess) > 0 means '
                'more extreme values than a bell curve. 95% CI of mean = mean ± 1.96 × SD ÷ √n. Hover a column header '
                'for its definition.'),
        chart=dict(type='stats', rows=rows),
        chartTitle='Descriptive statistics by measure',
        axes=('', ''),
    )


def type_spread(ctx):
    """Box plots (Tukey whiskers) and a statistics table of each type's daily sales."""
    cats, cat_id = ctx.cats, ctx.cat_id
    by_day = (ctx.df.groupby(['Day', 'Category'])['Net sales'].sum().unstack()
                .reindex(ctx.days).fillna(0).reindex(columns=cats.index, fill_value=0))
    box, table = [], []
    for c in cats.index:
        v = by_day[c]
        q1, med, q3 = v.quantile([0.25, 0.5, 0.75])
        iqr = q3 - q1
        inside = v[(v >= q1 - 1.5 * iqr) & (v <= q3 + 1.5 * iqr)]
        out = v[(v < q1 - 1.5 * iqr) | (v > q3 + 1.5 * iqr)]
        box.append(dict(label=c, cat=cat_id[c], lo=r(inside.min()), q1=r(q1), med=r(med), q3=r(q3),
                        hi=r(inside.max()), mean=r(v.mean()), out=[r(x, 0) for x in out.values]))
        table.append(dict(label=c, cat=cat_id[c], **describe(v)))
    big = [row for row in table if row['mean'] > 0 and cats[row['label']] >= 0.02 * ctx.total] or [row for row in table if row['mean'] > 0]
    wild, calm = max(big, key=lambda row: row['cv']), min(big, key=lambda row: row['cv'])
    return dict(
        id='type-spread', section='descriptives', wide=True,
        title=f'{wild["label"]} is the least predictable type day to day (CV {wild["cv"]:.2f}); {calm["label"]} the steadiest ({calm["cv"]:.2f})',
        value=f'{wild["cv"]:.2f}', valueLabel=f'CV of daily sales for {wild["label"]}',
        implies=(f'Where daily sales swing a lot ({wild["label"]}), keep more safety stock or reorder more often. Where '
                 f'they are steady ({calm["label"]}), a fixed weekly order works. Dots beyond the whiskers are unusual '
                 f'days, often the bulk orders. Check that they are real and not data errors before you plan around them.'),
        evidence='Descriptive',
        method=('Box plots of each type\'s daily net sales over all days (days with no sales count as 0). The box runs from '
                'Q1 to Q3 (the middle half of days), the line is the median and the diamond is the mean. Whiskers reach the '
                'furthest day within 1.5 × IQR of the box; dots are days beyond that (Tukey\'s rule). '
                'The table gives every statistic per type.'),
        chart=dict(type='box', rows=box, table=table),
        chartTitle='Daily net sales by type: box plots and statistics',
        axes=('Product type', 'Net sales per day ({unit}) →'),
    )
