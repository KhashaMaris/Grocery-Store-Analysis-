"""Statistical insights for the Type Analysis dashboard.

build_insights() turns the sales rows into a list of insight cards. Each card has a finding
(title), a headline number, a small chart, a plain-language implication, an evidence label and
a short method note. Statistics use only numpy and the standard library, so nothing extra needs
installing:

* sign test       (do more products rise than fall?)
* Welch z-test    (did a category's daily sales change between the two halves?)
* linear regression with a standard error (is underlying growth real?)
* permutation test (do weekdays really differ?)
* bootstrap       (a range for the next 90 days, and weekday confidence intervals)

Bulk-order days are found with an outlier fence (Q3 + 3 x IQR on daily totals) and left out of
the trend and comparison tests, because one wholesale order would otherwise swamp the signal.
"""
import math

import numpy as np
import pandas as pd

from .abc import abc_classes
from .helpers import SEED, evidence, fmt_p, nice, p_two_sided, r, short_num


def build_insights(df, days, prods, fee_titles, short_name):
    """df: rows with Day (datetime), Product title, Net sales, Net items sold, Category.
    days: full DatetimeIndex. prods: per-product table sorted by net (desc) with category/net/items.
    Returns {'cards': [...], 'mid': int, 'bulk': [day indices], 'abc': {title: 'A'|'B'|'C'}}."""
    rng = np.random.default_rng(SEED)
    n_days = len(days)
    pid = {t: i for i, t in enumerate(prods.index)}
    total = float(df['Net sales'].sum())
    df = df.assign(fee=df['Product title'].isin(fee_titles))
    cats = df.groupby('Category')['Net sales'].sum().sort_values(ascending=False)
    cat_id = {c: i for i, c in enumerate(cats.index)}

    # --- bulk-order days and the two halves --------------------------------------------------
    daily = df.groupby('Day')['Net sales'].sum().reindex(days, fill_value=0)
    q1, q3 = np.percentile(daily, [25, 75])
    fence = q3 + 3 * (q3 - q1)
    bulk = daily[daily > fence].index
    is_bulk = days.isin(bulk)
    mid_i = n_days // 2
    mid = days[mid_i]
    h1_n = int(((days < mid) & ~is_bulk).sum())
    h2_n = int(((days >= mid) & ~is_bulk).sum())
    normal_rows = df[~df['Day'].isin(bulk)]
    bulk_list = ', '.join(f'{d:%d %b}' for d in bulk)
    mid_s = f'{mid:%d %b}'
    cards = []

    # ======================= PRODUCTS ===========================================================
    reg = normal_rows[~normal_rows['fee']]
    pv = (reg.assign(h=np.where(reg['Day'] < mid, 'h1', 'h2'))
             .pivot_table(index='Product title', columns='h', values='Net sales', aggfunc='sum', fill_value=0)
             .reindex(columns=['h1', 'h2'], fill_value=0))
    min_sales = nice(max(10.0, 0.0013 * total))  # 'enough sales to judge': about 0.13% of all sales
    pv = pv[(pv['h1'] + pv['h2']) >= min_sales]
    pv['chg'] = (pv['h2'] / h2_n - pv['h1'] / h1_n) * 30  # change in sales per 30 days
    if len(pv) >= 8:  # a sign test on fewer products says little
        up, down = int((pv['chg'] > 0).sum()), int((pv['chg'] < 0).sum())
        n = up + down
        z = (up - n / 2) / math.sqrt(n / 4)
        p = p_two_sided(z)
        movers = pd.concat([pv['chg'].nlargest(5), pv['chg'].nsmallest(5).sort_values(ascending=False)])
        top_up, top_dn = pv['chg'].idxmax(), pv['chg'].idxmin()
        growing = up >= down
        cards.append(dict(
            id='movers', section='products',
            title=(f'{up} of {n} steady sellers are selling faster since {mid_s}' if growing
                   else f'{down} of {n} steady sellers are selling slower since {mid_s}'),
            value=f'{max(up, down) / n:.0%}', valueLabel='of steady sellers ' + ('grew' if growing else 'shrank'),
            implies=(('Growth is broad-based, not carried by a handful of items. ' if growing and p < 0.05 else
                      'Risers and fallers are close to balanced, so overall growth comes from a few strong items. ')
                     + f'Biggest riser: {short_name(top_up)} (+{pv.at[top_up, "chg"]:,.0f} a month), so make sure stock keeps up. '
                     + f'Biggest faller: {short_name(top_dn)} ({pv.at[top_dn, "chg"]:,.0f} a month), so check price, placement or supply.'),
            evidence=evidence(p),
            method=(f'Average daily sales before and after {mid_s} for {n} non-fee products with at least {min_sales:,.0f} in sales, '
                    f'leaving out the bulk-order days ({bulk_list}). Bars show the change per 30 days. Sign test: if rising '
                    f'and falling were equally likely, {up} risers out of {n} gives z = {z:.2f}, p = {fmt_p(p)}.'),
            chart=dict(type='diverging', fmt='money', items=[
                dict(label=short_name(t), value=r(v, 1), id=pid[t]) for t, v in movers.items()]),
        ))

    sold_days = df[df['Net sales'] != 0].groupby('Product title')['Day'].nunique()
    freq = (sold_days.reindex(prods.index).fillna(0) / n_days)
    nonfee = ~prods.index.isin(fee_titles)
    every = prods[(freq >= 0.5) & nonfee]
    occas = prods[(freq < 0.15) & nonfee]
    sc = prods[(prods['net'] >= 100) & nonfee]
    cards.append(dict(
        id='staples', section='products',
        title=f'{len(every)} everyday products bring in {every["net"].sum() / total:.0%} of sales',
        value=f'{len(every)}', valueLabel=f'products sold on at least half of all {n_days} days',
        implies=(f'These are the items customers expect every visit: an empty shelf costs sales almost every day, so '
                 f'give them reorder points. At the other end, {len(occas)} products sold on fewer than 15% of days '
                 f'yet together bring in {occas["net"].sum() / total:.0%} of sales: each is rare, but the wide range is what '
                 f'customers come for, so keep the range and stock each item lightly or to order.'),
        evidence='Descriptive',
        method=(f'For each product: the share of the {n_days} days with any sale (x axis) against total net sales '
                f'(y axis, log scale). The chart shows the {len(sc)} non-fee products with at least 100 in sales. '
                f'Everyday means sold on 50% or more of days; occasional means under 15%.'),
        chart=dict(type='scatter', cuts=[0.15, 0.5], points=[
            dict(x=r(freq[t], 3), y=r(row['net']), id=pid[t], label=short_name(t)) for t, row in sc.iterrows()]),
    ))

    # ABC classes over real products only: fee and service lines are not stock, so they get no class.
    goods = prods[nonfee].sort_values('net', ascending=False, kind='stable')
    goods_total = float(goods['net'].sum())
    abc_goods = abc_classes(goods['net']).reindex(goods.index)
    abc = abc_goods.reindex(prods.index)  # NaN for fee lines
    rows = []
    for k in 'ABC':
        sel = goods[abc_goods == k]
        rows.append(dict(label=f'Class {k}', a=r(len(sel) / len(goods), 4), b=r(sel['net'].sum() / goods_total, 4), n=int(len(sel))))
    nA, nC = rows[0]['n'], rows[2]['n']
    cards.append(dict(
        id='abc', section='products',
        title=f'{nA} products ({rows[0]["a"]:.0%} of the range) bring in {rows[0]["b"]:.0%} of product sales',
        value=f'{nA}', valueLabel='class A products',
        implies=(f'Focus stock checks, pricing and promotions on the A list. The {nC} class C products '
                 f'({rows[2]["a"]:.0%} of the range) bring in only {rows[2]["b"]:.0%} of revenue: '
                 f'candidates to trim, bundle or order less often.'),
        evidence='Descriptive',
        method=('ABC analysis: rank products by net sales and add them up. A = the products that make the first 80% of '
                'revenue, B = the next 15%, C = the last 5%. Fee and service lines are left out, because they are not stock. '
                'Products with exactly the same sales share a class. Grey bars show the share of products, blue the share of revenue.'),
        chart=dict(type='pair', aName='Share of products', bName='Share of revenue', rows=rows),
    ))

    # ======================= TYPES (categories) =================================================
    cd = (normal_rows.groupby(['Day', 'Category'])['Net sales'].sum().unstack()
          .reindex(days[~is_bulk]).fillna(0))
    mom = []
    for c in cats.index:
        s = cd[c] if c in cd else pd.Series(0.0, index=cd.index)
        a, b = s[s.index < mid], s[s.index >= mid]
        se = math.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
        zc = (b.mean() - a.mean()) / se if se > 0 else 0.0
        mom.append(dict(cat=c, m1=a.mean(), m2=b.mean(), pct=(b.mean() / a.mean() - 1) if a.mean() > 0 else 0.0,
                        z=zc, p=p_two_sided(zc)))
    big = [m for m in mom if m['m1'] > 0 and cats[m['cat']] >= 0.02 * total] or [m for m in mom if m['m1'] > 0]
    if big and h1_n >= 5 and h2_n >= 5:
        best = max(big, key=lambda m: m['pct'])
        sig = [m['cat'] for m in mom if m['p'] < 0.05]
        cards.append(dict(
            id='momentum', section='types',
            title=f'{best["cat"]} grew fastest: {best["pct"]:+.0%} a day since {mid_s}',
            value=f'{best["pct"]:+.0%}', valueLabel=f'{best["m1"]:,.0f} → {best["m2"]:,.0f} a day',
            implies=((f'{len(sig)} of {len(mom)} types changed by more than chance would explain ({", ".join(sig)}). ' if sig
                      else 'No type changed by more than chance would explain, so read the bars as hints, not proof. ')
                     + f'Give the fastest-growing type more shelf space and stock depth; investigate any type that shrank.'),
            evidence=evidence(best['p']),
            method=(f'Average daily sales per type before and after {mid_s}, leaving out bulk-order days ({h1_n} and {h2_n} days). '
                    f'Welch z-test on the difference; pale bars are not significant at the 5% level. '
                    + '; '.join(f'{m["cat"]}: z = {m["z"]:.2f}, p = {fmt_p(m["p"])}' for m in mom) + '.'),
            chart=dict(type='diverging', fmt='pct', items=[
                dict(label=m['cat'], value=r(m['pct'], 4), cat=cat_id[m['cat']], dim=bool(m['p'] >= 0.05))
                for m in sorted(mom, key=lambda m: -m['pct'])]),
        ))

    units = df.groupby('Category')['Net items sold'].sum()
    mix = []
    for c in cats.index:
        mix.append(dict(label=c, a=r(units[c] / units.sum(), 4), b=r(cats[c] / total, 4), cat=cat_id[c],
                        price=r(cats[c] / units[c]) if units[c] else 0.0))
    # leave out types that are mostly fees: top-ups and delivery charges are not 'cheap products'
    fee_share = df[df['fee']].groupby('Category')['Net sales'].sum().reindex(cats.index).fillna(0) / cats
    goods = [m for m in mix if fee_share[m['label']] < 0.5] or mix
    hi_val = max(goods, key=lambda m: m['b'] - m['a'])
    lo_val = min(goods, key=lambda m: m['b'] - m['a'])
    cards.append(dict(
        id='mix', section='types',
        title=f'{hi_val["label"]} earns {hi_val["b"]:.0%} of revenue from {hi_val["a"]:.0%} of items sold',
        value=f'{hi_val["price"]:,.2f}', valueLabel=f'average price per item in {hi_val["label"]}',
        implies=(f'{hi_val["label"]} is the value driver: each item sold is worth more, so margin and availability there '
                 f'pay off most. {lo_val["label"]} is the opposite ({lo_val["a"]:.0%} of items, {lo_val["b"]:.0%} of revenue, '
                 f'{lo_val["price"]:,.2f} per item): cheap traffic builders that bring people in, well placed for bundles.'),
        evidence='Descriptive',
        method=('Share of all items sold (grey) against share of net sales (blue) per type. When the blue bar is longer, '
                'items in that type sell at above-average prices. Average price = net sales ÷ items sold.'),
        chart=dict(type='pair', aName='Share of items sold', bName='Share of revenue', rows=mix),
    ))

    if len(bulk) > 0:
        bulk_net = df[df['Day'].isin(bulk)].groupby('Category')['Net sales'].sum().reindex(cats.index).fillna(0)
        dep = (bulk_net / cats).fillna(0)
        top_dep = dep.idxmax()
        bulk_share = bulk_net.sum() / total
        cards.append(dict(
            id='bulk', section='types',
            title=f'{len(bulk)} bulk-order days brought {bulk_share:.0%} of all sales; {top_dep} relies on them most',
            value=f'{bulk_share:.0%}', valueLabel=f'of sales came on {len(bulk)} of {n_days} days',
            implies=(f'A few wholesale-sized orders matter a lot, above all for {top_dep} ({dep[top_dep]:.0%} of its sales). '
                     f'Find out who places them, keep them happy, and track them apart from walk-in demand: they make '
                     f'monthly totals jump in a way regular trade does not.'),
            evidence='Descriptive',
            method=(f'Bulk-order days are days whose total is far above normal: more than Q3 + 3 × IQR = {fence:,.0f}. '
                    f'That flags {bulk_list}. Bars show the share of each type\'s sales that fell on those days.'),
            chart=dict(type='bars', rows=[dict(label=c, value=r(dep[c], 4), cat=cat_id[c]) for c in cats.index]),
        ))

    # ======================= FORECAST ===========================================================
    x = np.arange(n_days)[~is_bulk]
    y = daily.values[~is_bulk]
    slope, inter = np.polyfit(x, y, 1)
    res = y - (slope * x + inter)
    se = math.sqrt((res ** 2).sum() / (len(y) - 2) / ((x - x.mean()) ** 2).sum())
    t = slope / se
    p = p_two_sided(t)
    growth = slope * 30 / y.mean()
    lo_g, hi_g = (slope - 1.96 * se) * 30 / y.mean(), (slope + 1.96 * se) * 30 / y.mean()
    cards.append(dict(
        id='growth', section='forecast',
        title=(f'Underlying sales grow about {growth:.0%} a month' if slope > 0 else f'Underlying sales shrink about {-growth:.0%} a month'),
        value=f'{slope:+,.1f}', valueLabel='per day, each day (bulk days left out)',
        implies=((f'The rise is unlikely to be luck: plan stock and cash for roughly {growth:.0%} more each month, '
                  f'somewhere between {lo_g:.0%} and {hi_g:.0%}. ' if p < 0.05 else
                  'The trend is not clear enough to plan on yet; treat sales as flat until more months come in. ')
                 + 'Three months is short, so recheck once the next month of data arrives.'),
        evidence=evidence(p),
        method=(f'Straight line through {len(y)} daily totals, leaving out the bulk-order days (shown as triangles). '
                f'Slope {slope:+.2f} a day, standard error {se:.2f}, t = {t:.2f}, p = {fmt_p(p)}. '
                f'The 95% range for monthly growth is {lo_g:.1%} to {hi_g:.1%} of an average day.'),
        chart=dict(type='trend',
                   points=[dict(x=int(i), y=r(v), bulk=bool(is_bulk[i])) for i, v in enumerate(daily.values)],
                   line=dict(x0=0, y0=r(inter), x1=n_days - 1, y1=r(slope * (n_days - 1) + inter))),
    ))

    last30 = daily.values[-30:]
    sims = rng.choice(last30, size=(10000, 90), replace=True).sum(axis=1)
    p5, p10, p50, p90, p95 = np.percentile(sims, [5, 10, 50, 90, 95])
    naive = last30.mean() * 90
    fut = np.arange(n_days, n_days + 90)
    trend_proj = float((slope * fut + inter).sum())
    k_bulk = int(is_bulk[-30:].sum())
    cards.append(dict(
        id='outlook', section='forecast',
        title=f'Next 90 days: about {p50:,.0f}, likely between {p10:,.0f} and {p90:,.0f}',
        value=f'{p50:,.0f}', valueLabel='middle estimate for the next 90 days',
        implies=(f'Plan stock and cash around the cautious end ({p10:,.0f}). The upper end assumes bulk orders keep '
                 f'arriving at the recent rate ({k_bulk} in the last 30 days); without them, the regular-trade trend points '
                 f'to about {trend_proj:,.0f}.'),
        evidence='Estimate',
        method=(f'Bootstrap: build 10,000 possible 90-day periods by drawing days at random from the last 30, then read '
                f'the spread of the totals. Dark band = 80% of outcomes ({p10:,.0f} to {p90:,.0f}); light band = 90% '
                f'({p5:,.0f} to {p95:,.0f}). Markers: last-30-day average × 90 = {naive:,.0f}; the regular-trade trend '
                f'line extended 90 days = {trend_proj:,.0f}.'),
        chart=dict(type='range', p5=r(p5, 0), lo=r(p10, 0), mid=r(p50, 0), hi=r(p90, 0), p95=r(p95, 0),
                   markers=[dict(v=r(naive, 0), label='Last 30 days × 90'),
                            dict(v=r(trend_proj, 0), label='Trend, no bulk days')]),
    ))

    order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    wk_counts = pd.Series(days[~is_bulk].day_name()).value_counts()
    if all(wk_counts.get(d, 0) >= 3 for d in order):
        wk = pd.Series(daily.values[~is_bulk], index=days[~is_bulk])
        names = wk.index.day_name()
        groups = {d: wk[names == d].values for d in order}
        grand = wk.mean()

        def between(vals, labels):
            return sum((labels == d).sum() * (vals[labels == d].mean() - grand) ** 2 for d in order)

        obs = between(wk.values, np.asarray(names))
        lab = np.asarray(names)
        perm = np.array([between(wk.values, rng.permutation(lab)) for _ in range(2000)])
        p = (np.sum(perm >= obs) + 1) / (len(perm) + 1)
        wrows = []
        for d in order:
            g = groups[d]
            boots = rng.choice(g, size=(4000, len(g)), replace=True).mean(axis=1)
            lo, hi = np.percentile(boots, [2.5, 97.5])
            wrows.append(dict(label=d[:3], mean=r(g.mean()), lo=r(lo), hi=r(hi), n=int(len(g))))
        bw, ww = max(wrows, key=lambda w: w['mean']), min(wrows, key=lambda w: w['mean'])
        full = dict(zip([d[:3] for d in order], order))
        cards.append(dict(
            id='weekday', section='forecast',
            title=f'{full[bw["label"]]} is the busiest day: {bw["mean"] / ww["mean"]:.1f}× {full[ww["label"]]}',
            value=f'{bw["mean"]:,.0f}', valueLabel=f'average on a {full[bw["label"]]} vs {ww["mean"]:,.0f} on a {full[ww["label"]]}',
            implies=((f'Weekdays really differ. ' if p < 0.05 else 'The weekday differences could still be chance, so test before acting. ')
                     + f'Restock and staff up before {full[bw["label"]]}; use {full[ww["label"]]} for deliveries, '
                     f'stock counts or a promotion to lift a slow day.'),
            evidence=evidence(p),
            method=(f'Average daily sales by weekday, leaving out bulk-order days (about {wrows[0]["n"]} of each weekday). '
                    f'Whiskers are 95% bootstrap intervals. Permutation test: shuffling the weekday labels 2,000 times gave '
                    f'a spread as large as the real one in {p:.1%} of shuffles (p = {fmt_p(p)}).'),
            chart=dict(type='dotci', rows=wrows),
        ))

    # ======================= SPREAD =============================================================
    width = nice((daily.max() - min(0, daily.min())) / 25)  # about 25 bins whatever the scale
    edges = np.arange(math.floor(daily.min() / width) * width, daily.max() + width, width)
    counts, _ = np.histogram(daily.values, bins=edges)
    med, mean = float(daily.median()), float(daily.mean())
    cards.append(dict(
        id='daily-spread', section='spread',
        title=f'A typical day brings {med:,.0f}; the average ({mean:,.0f}) is pulled up by {len(bulk)} bulk days',
        value=f'{med:,.0f}', valueLabel='median day',
        implies=(f'Set daily targets and staffing on the median, not the average: on {np.mean(daily.values < mean):.0%} '
                 f'of days, sales stay below the average. Half of all days fall between {daily.quantile(.25):,.0f} and '
                 f'{daily.quantile(.75):,.0f}.'),
        evidence='Descriptive',
        method=(f'Histogram of the {n_days} daily totals in bins of {width:,g}. Orange bars hold bulk-order days '
                f'(above {fence:,.0f}). Median = middle day; mean = total ÷ days.'),
        chart=dict(type='hist', bins=[dict(x0=r(edges[i], 0), x1=r(edges[i + 1], 0), n=int(c), flag=bool(edges[i] >= fence))
                                      for i, c in enumerate(counts)],
                   markers=[dict(v=r(med, 0), label='Median'), dict(v=r(mean, 0), label='Mean')]),
    ))

    net = prods['net'].clip(lower=0).sort_values().values
    gini = 1 - 2 * np.sum(np.cumsum(net) / net.sum()) / len(net) + 1 / len(net)
    e = [nice(total * f) for f in (0.0001, 0.0004, 0.001, 0.002, 0.004)]   # band edges scale with the business
    bands = ([(-np.inf, e[0], f'Under {short_num(e[0])}')]
             + [(e[i], e[i + 1], f'{short_num(e[i])}–{short_num(e[i + 1])}') for i in range(4)]
             + [(e[4], np.inf, f'{short_num(e[4])} and up')])
    prow = []
    for lo, hi, label in bands:
        sel = prods[(prods['net'] >= lo) & (prods['net'] < hi)]
        prow.append(dict(label=label, a=r(len(sel) / len(prods), 4), b=r(sel['net'].sum() / total, 4)))
    medp = float(prods['net'].median())
    cards.append(dict(
        id='product-spread', section='spread',
        title=f'Half of all products sold less than {medp:,.0f} in {n_days} days',
        value=f'{gini:.2f}', valueLabel='Gini coefficient (0 = equal, 1 = one product takes all)',
        implies=(f'Revenue is very uneven: {prow[0]["a"]:.0%} of products made under {short_num(e[0])} each, together {prow[0]["b"]:.1%} '
                 f'of sales. Each slow item still ties up cash and shelf space, so review the tail against the class C list.'),
        evidence='Descriptive',
        method=('Products grouped by their total net sales over the period. Grey = share of products in each band; '
                'blue = share of revenue. Gini measures inequality across all products.'),
        chart=dict(type='pair', aName='Share of products', bName='Share of revenue', rows=prow),
    ))

    pr = prods[nonfee & (prods['items'] > 0)].copy()
    pr['price'] = pr['net'] / pr['items']
    pbands = [(-np.inf, 5, 'Under 5'), (5, 10, '5–10'), (10, 20, '10–20'), (20, 50, '20–50'), (50, np.inf, '50 and up')]
    rrow = []
    for lo, hi, label in pbands:
        sel = pr[(pr['price'] >= lo) & (pr['price'] < hi)]
        rrow.append(dict(label=label, a=r(sel['items'].sum() / pr['items'].sum(), 4), b=r(sel['net'].sum() / pr['net'].sum(), 4)))
    top_band = max(rrow, key=lambda q: q['b'])
    med_price = float(np.median(np.repeat(pr['price'].values, pr['items'].clip(lower=0).astype(int).values)))
    cards.append(dict(
        id='price-spread', section='spread',
        title=f'Items priced {top_band["label"]} bring in the most revenue ({top_band["b"]:.0%})',
        value=f'{med_price:,.2f}', valueLabel='median price of an item sold',
        implies=(f'This price band carries the business: price changes and stock-outs there move revenue most. '
                 f'Cheap items (under 5) are {rrow[0]["a"]:.0%} of items sold but {rrow[0]["b"]:.0%} of revenue; '
                 f'they build baskets more than they earn.'),
        evidence='Descriptive',
        method=('Average price per item for each non-fee product (net sales ÷ items sold), grouped into price bands. '
                'Grey = share of items sold; blue = share of revenue.'),
        chart=dict(type='pair', aName='Share of items sold', bName='Share of revenue', rows=rrow),
    ))

    # ======================= DESCRIPTIVES =======================================================
    def describe(values, dec=0):
        s = pd.Series(values, dtype=float).dropna()
        n, mean, sd = len(s), s.mean(), s.std()
        q1_, med_, q3_ = s.quantile([0.25, 0.5, 0.75])
        se_ = sd / math.sqrt(n)
        return dict(n=int(n), mean=r(mean), sd=r(sd), min=r(s.min()), q1=r(q1_), median=r(med_), q3=r(q3_),
                    max=r(s.max()), cv=r(sd / mean, 3) if mean else None, skew=r(s.skew(), 2), kurt=r(s.kurt(), 2),
                    lo=r(mean - 1.96 * se_), hi=r(mean + 1.96 * se_), dec=dec)

    def reading(d):
        """Plain-language reading of shape and variability."""
        shape = ('strongly right-skewed' if d['skew'] > 1 else 'moderately right-skewed' if d['skew'] > 0.5 else
                 'left-skewed' if d['skew'] < -0.5 else 'roughly symmetric')
        var = ('very variable' if (d['cv'] or 0) > 1 else 'quite variable' if (d['cv'] or 0) > 0.5 else 'fairly stable')
        tail = ', with heavy tails' if d['kurt'] > 3 else ''
        return f'{shape} and {var}{tail}'

    daily_items = df.groupby('Day')['Net items sold'].sum().reindex(days, fill_value=0)
    measures = [
        ('Net sales per day', daily, 0),
        ('Net sales per day, bulk days left out', daily[~is_bulk], 0),
        ('Items sold per day', daily_items, 0),
        ('Net sales per product (whole period)', prods['net'], 0),
        ('Price per item (non-fee products)', pr['price'], 2),
    ]
    mrows = [dict(label=label, **describe(v, dec)) for label, v, dec in measures]
    d_all, d_reg, _, d_prod, d_price = mrows
    cards.append(dict(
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
        chart=dict(type='stats', rows=mrows),
    ))

    cd_all = (df.groupby(['Day', 'Category'])['Net sales'].sum().unstack()
                .reindex(days).fillna(0).reindex(columns=cats.index, fill_value=0))
    box, crows = [], []
    for c in cats.index:
        v = cd_all[c]
        q1_, med_, q3_ = v.quantile([0.25, 0.5, 0.75])
        iqr_ = q3_ - q1_
        inside = v[(v >= q1_ - 1.5 * iqr_) & (v <= q3_ + 1.5 * iqr_)]
        out = v[(v < q1_ - 1.5 * iqr_) | (v > q3_ + 1.5 * iqr_)]
        box.append(dict(label=c, cat=cat_id[c], lo=r(inside.min()), q1=r(q1_), med=r(med_), q3=r(q3_),
                        hi=r(inside.max()), mean=r(v.mean()), out=[r(x, 0) for x in out.values]))
        crows.append(dict(label=c, cat=cat_id[c], **describe(v)))
    big_c = [row for row in crows if row['mean'] > 0 and cats[row['label']] >= 0.02 * total] or [row for row in crows if row['mean'] > 0]
    wild, calm = max(big_c, key=lambda row: row['cv']), min(big_c, key=lambda row: row['cv'])
    cards.append(dict(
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
        chart=dict(type='box', rows=box, table=crows),
    ))

    chart_titles = {   # one line above each chart saying exactly what is plotted
        'movers': f'Change in sales per 30 days, before vs after {mid_s}: top 5 risers and fallers',
        'staples': f'Each product: share of the {n_days} days with a sale vs total net sales',
        'abc': 'Share of products vs share of revenue, by ABC class',
        'momentum': f'Change in average daily sales by type, before vs after {mid_s}',
        'mix': 'Share of items sold vs share of revenue, by type',
        'bulk': "Share of each type's sales that came on bulk-order days",
        'growth': 'Daily net sales with the fitted trend line (bulk days marked as triangles, left out)',
        'outlook': 'Simulated total net sales for the next 90 days',
        'weekday': 'Average daily net sales by weekday, with 95% intervals',
        'daily-spread': f'Number of days by daily net sales (bins of {width:,g})',
        'product-spread': 'Share of products vs share of revenue, by product sales band',
        'price-spread': 'Share of items sold vs share of revenue, by price per item',
        'summary-stats': 'Descriptive statistics by measure',
        'type-spread': 'Daily net sales by type: box plots and statistics',
    }
    axes = {   # (y axis, x axis) titles; {unit} becomes the currency label on the page
        'movers': ('Product', 'Change in net sales per 30 days ({unit}) →'),
        'staples': ('↑ Total net sales per product ({unit}, log scale)', 'Share of days with at least one sale →'),
        'abc': ('ABC class', 'Share of products (grey) and of revenue (blue) →'),
        'momentum': ('Product type', 'Change in average sales per day, second half vs first half (%) →'),
        'mix': ('Product type', 'Share of items sold (grey) and of revenue (blue) →'),
        'bulk': ('Product type', "Share of the type's sales made on bulk-order days →"),
        'growth': ('↑ Net sales per day ({unit})', 'Date →'),
        'outlook': ('', 'Total net sales over the next 90 days ({unit}) →'),
        'weekday': ('Weekday', 'Average net sales per day ({unit}) →'),
        'daily-spread': ('↑ Number of days', 'Net sales on the day ({unit}) →'),
        'product-spread': ('Product sales band ({unit}, whole period)', 'Share of products (grey) and of revenue (blue) →'),
        'price-spread': ('Price per item ({unit})', 'Share of items sold (grey) and of revenue (blue) →'),
        'type-spread': ('Product type', 'Net sales per day ({unit}) →'),
    }
    for c in cards:
        c['chartTitle'] = chart_titles.get(c['id'], '')
        c['axes'] = axes.get(c['id'], ('', ''))

    return dict(cards=cards, mid=mid_i, bulk=[int(i) for i in np.flatnonzero(is_bulk)],
                abc={t: (v if isinstance(v, str) else None) for t, v in abc.items()}, fence=r(fence, 0))
