"""Spread cards: how daily sales, product totals and item prices are distributed."""
import math

import numpy as np

from ..helpers import nice, r, short_num


def daily_spread(ctx):
    """Histogram of daily totals, with the median and mean marked."""
    daily, fence = ctx.daily, ctx.fence
    width = nice((daily.max() - min(0, daily.min())) / 25)  # about 25 bins whatever the scale
    edges = np.arange(math.floor(daily.min() / width) * width, daily.max() + width, width)
    counts, _ = np.histogram(daily.values, bins=edges)
    med, mean = float(daily.median()), float(daily.mean())
    return dict(
        id='daily-spread', section='spread',
        title=f'A typical day brings {med:,.0f}; the average ({mean:,.0f}) is pulled up by {len(ctx.bulk)} bulk days',
        value=f'{med:,.0f}', valueLabel='median day',
        implies=(f'Set daily targets and staffing on the median, not the average: on {np.mean(daily.values < mean):.0%} '
                 f'of days, sales stay below the average. Half of all days fall between {daily.quantile(.25):,.0f} and '
                 f'{daily.quantile(.75):,.0f}.'),
        evidence='Descriptive',
        method=(f'Histogram of the {ctx.n_days} daily totals in bins of {width:,g}. Orange bars hold bulk-order days '
                f'(above {fence:,.0f}). Median = middle day; mean = total ÷ days.'),
        chart=dict(type='hist', bins=[dict(x0=r(edges[i], 0), x1=r(edges[i + 1], 0), n=int(c), flag=bool(edges[i] >= fence))
                                      for i, c in enumerate(counts)],
                   markers=[dict(v=r(med, 0), label='Median'), dict(v=r(mean, 0), label='Mean')]),
        chartTitle=f'Number of days by daily net sales (bins of {width:,g})',
        axes=('↑ Number of days', 'Net sales on the day ({unit}) →'),
    )


def product_spread(ctx):
    """Products grouped into sales bands, with the Gini coefficient for inequality."""
    prods, total = ctx.prods, ctx.total
    net = prods['net'].clip(lower=0).sort_values().values
    gini = 1 - 2 * np.sum(np.cumsum(net) / net.sum()) / len(net) + 1 / len(net)
    e = [nice(total * f) for f in (0.0001, 0.0004, 0.001, 0.002, 0.004)]   # band edges scale with the business
    bands = ([(-np.inf, e[0], f'Under {short_num(e[0])}')]
             + [(e[i], e[i + 1], f'{short_num(e[i])}–{short_num(e[i + 1])}') for i in range(4)]
             + [(e[4], np.inf, f'{short_num(e[4])} and up')])
    rows = []
    for lo, hi, label in bands:
        sel = prods[(prods['net'] >= lo) & (prods['net'] < hi)]
        rows.append(dict(label=label, a=r(len(sel) / len(prods), 4), b=r(sel['net'].sum() / total, 4)))
    median = float(prods['net'].median())
    return dict(
        id='product-spread', section='spread',
        title=f'Half of all products sold less than {median:,.0f} in {ctx.n_days} days',
        value=f'{gini:.2f}', valueLabel='Gini coefficient (0 = equal, 1 = one product takes all)',
        implies=(f'Revenue is very uneven: {rows[0]["a"]:.0%} of products made under {short_num(e[0])} each, together {rows[0]["b"]:.1%} '
                 f'of sales. Each slow item still ties up cash and shelf space, so review the tail against the class C list.'),
        evidence='Descriptive',
        method=('Products grouped by their total net sales over the period. Grey = share of products in each band; '
                'blue = share of revenue. Gini measures inequality across all products.'),
        chart=dict(type='pair', aName='Share of products', bName='Share of revenue', rows=rows),
        chartTitle='Share of products vs share of revenue, by product sales band',
        axes=('Product sales band ({unit}, whole period)', 'Share of products (grey) and of revenue (blue) →'),
    )


PRICE_BANDS = [(-np.inf, 5, 'Under 5'), (5, 10, '5–10'), (10, 20, '10–20'), (20, 50, '20–50'), (50, np.inf, '50 and up')]


def price_spread(ctx):
    """Items sold and revenue by price band."""
    pr = ctx.priced
    rows = []
    for lo, hi, label in PRICE_BANDS:
        sel = pr[(pr['price'] >= lo) & (pr['price'] < hi)]
        rows.append(dict(label=label, a=r(sel['items'].sum() / pr['items'].sum(), 4), b=r(sel['net'].sum() / pr['net'].sum(), 4)))
    top_band = max(rows, key=lambda q: q['b'])
    med_price = float(np.median(np.repeat(pr['price'].values, pr['items'].clip(lower=0).astype(int).values)))
    return dict(
        id='price-spread', section='spread',
        title=f'Items priced {top_band["label"]} bring in the most revenue ({top_band["b"]:.0%})',
        value=f'{med_price:,.2f}', valueLabel='median price of an item sold',
        implies=(f'This price band carries the business: price changes and stock-outs there move revenue most. '
                 f'Cheap items (under 5) are {rows[0]["a"]:.0%} of items sold but {rows[0]["b"]:.0%} of revenue; '
                 f'they build baskets more than they earn.'),
        evidence='Descriptive',
        method=('Average price per item for each non-fee product (net sales ÷ items sold), grouped into price bands. '
                'Grey = share of items sold; blue = share of revenue.'),
        chart=dict(type='pair', aName='Share of items sold', bName='Share of revenue', rows=rows),
        chartTitle='Share of items sold vs share of revenue, by price per item',
        axes=('Price per item ({unit})', 'Share of items sold (grey) and of revenue (blue) →'),
    )
