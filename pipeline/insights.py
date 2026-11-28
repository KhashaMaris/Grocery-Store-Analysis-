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

SEED = 42  # fixed so the page shows the same numbers on every rebuild


def p_two_sided(z):
    """Two-sided p-value from a z score (normal approximation; fine for n of about 30 or more)."""
    return math.erfc(abs(z) / math.sqrt(2))


def evidence(p):
    return 'Strong' if p < 0.01 else 'Moderate' if p < 0.05 else 'Weak' if p < 0.20 else 'Not significant'


def fmt_p(p):
    return '< 0.001' if p < 0.001 else f'{p:.3f}'


def nice(v):
    """Round a positive number to 1, 2, 2.5 or 5 times a power of ten (for bins and band edges)."""
    if v <= 0:
        return 1.0
    e = 10 ** math.floor(math.log10(v))
    return min((m * e for m in (1, 2, 2.5, 5, 10)), key=lambda c: abs(c - v))


def short_num(v):
    return f'{v / 1000:g}k' if v >= 1000 else f'{v:g}'


def r(v, d=2):
    return round(float(v), d)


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
    cum_before = goods['net'].cumsum().shift(fill_value=0) / goods_total
    # products with exactly the same sales get the same class (the class of the first one in the tie),
    # otherwise the A/B or B/C cut would split identical products by sort order alone
    cum_before = cum_before.groupby(goods['net'].round(2)).transform('min')
    abc_goods = pd.Series(np.where(cum_before < 0.8, 'A', np.where(cum_before < 0.95, 'B', 'C')), index=goods.index)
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


# ------------------------------------------------------------------------------------------------
# Page parts injected into the dashboard template
# ------------------------------------------------------------------------------------------------
INSIGHTS_CSS = r'''
:root { --d-pos: #16A34A; --d-neg: #DC2626; --d-weak: #B45309; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { --d-pos: #4ADE80; --d-neg: #F87171; --d-weak: #FBBF24; } }
:root[data-theme="light"] { --d-pos: #16A34A; --d-neg: #DC2626; --d-weak: #B45309; }
:root[data-theme="dark"] { --d-pos: #4ADE80; --d-neg: #F87171; --d-weak: #FBBF24; }
.lead-note { color: var(--d-muted); font-size: 13px; margin: 0 0 12px; }
.igrid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
.icard { background: var(--d-card); border: 1px solid var(--d-border); border-radius: 12px; padding: 16px; display: flex; flex-direction: column; min-width: 0; }
.ihead { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 6px; }
.isec { font-size: 11px; font-weight: 700; letter-spacing: .07em; text-transform: uppercase; color: var(--d-muted); }
.ev { font-size: 11px; font-weight: 600; padding: 2px 9px; border-radius: 999px; white-space: nowrap; cursor: help; }
.ev-strong { background: rgba(22,163,74,.14); color: var(--d-pos); }
.ev-mod { background: var(--d-accent-soft); color: var(--d-accent); }
.ev-weak { background: rgba(245,158,11,.16); color: var(--d-weak); }
.ev-none, .ev-desc { background: var(--d-bar-fee); color: var(--d-muted); }
.icard h3 { font-size: 15px; line-height: 1.35; margin: 0; }
.ival { margin: 6px 0 10px; color: var(--d-muted); font-size: 12.5px; }
.ival b { font-size: 22px; color: var(--d-fg); margin-right: 6px; }
.ichart { margin: 2px 0 12px; min-height: 40px; }
.implies { font-size: 13px; background: var(--d-accent-soft); border-radius: 8px; padding: 9px 11px; margin-top: auto; }
.implies .t, .infer .t, .tk .t { display: block; font-size: 11px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: var(--d-accent); margin-bottom: 2px; }
.icard details { margin-top: 8px; font-size: 12.5px; color: var(--d-muted); }
.icard summary { cursor: pointer; }
.icard details p { margin: 6px 0 0; }
.ilegend { display: flex; flex-wrap: wrap; gap: 12px; font-size: 11.5px; color: var(--d-muted); margin-bottom: 6px; }
.ilegend i { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 5px; vertical-align: -1px; }
.sec-h { font-size: 15px; margin: 4px 0 10px; }
.takeaways { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin-bottom: 16px; }
.tk { background: var(--d-card); border: 1px solid var(--d-border); border-radius: 12px; padding: 14px; display: flex; flex-direction: column; gap: 6px; min-width: 0; }
.tk h3 { font-size: 14px; line-height: 1.35; margin: 0; }
.tk p { font-size: 12.5px; color: var(--d-muted); margin: 0; }
.tk button { align-self: flex-start; margin-top: auto; appearance: none; border: 0; background: none; padding: 0; font: inherit; font-size: 13px; font-weight: 600; color: var(--d-accent); cursor: pointer; }
.infer { margin-top: 12px; border-top: 1px solid var(--d-border); padding-top: 10px; font-size: 13px; }
.infer ul { margin: 4px 0 0; padding-left: 18px; }
.infer li { margin: 4px 0; }
.icard.wide { grid-column: 1 / -1; }
.ctitle { font-size: 12.5px; font-weight: 600; color: var(--d-fg); margin: 2px 0 6px; padding-top: 8px; border-top: 1px solid var(--d-border); }
.tag.cls-A { background: rgba(22,163,74,.14); color: var(--d-pos); }
.tag.cls-B { background: var(--d-accent-soft); color: var(--d-accent); }
.tag.cls-C { background: var(--d-bar-fee); color: var(--d-muted); }
.ifilter { max-width: 100%; overflow-x: auto; }
.ifilter button { white-space: nowrap; }
.stats-wrap { overflow-x: auto; margin: 0 -2px; }
table.stats-t { width: 100%; border-collapse: collapse; font-size: 12.5px; font-variant-numeric: tabular-nums; }
table.stats-t th { font-size: 10.5px; cursor: help; text-align: right; padding: 6px 8px; }
table.stats-t td { text-align: right; padding: 6px 8px; white-space: nowrap; border-bottom: 1px solid var(--d-border); }
table.stats-t th:first-child, table.stats-t td:first-child { text-align: left; position: sticky; left: 0; background: var(--d-card); white-space: normal; min-width: 150px; }
table.stats-t td.hl { color: var(--d-accent); font-weight: 700; }
@media (max-width: 860px) { .igrid, .takeaways { grid-template-columns: minmax(0, 1fr); } }
'''

INSIGHTS_JS = r'''
/* ---------- insights ---------- */
state.ifilter = 'all';
const SECTIONS = { products: 'Products', types: 'Types', forecast: 'Forecast', spread: 'Spread', descriptives: 'Descriptives' };
const EV = {
  'Strong': ['ev-strong', 'Strong evidence', 'Very unlikely to be chance (p < 0.01)'],
  'Moderate': ['ev-mod', 'Moderate evidence', 'Unlikely to be chance (p < 0.05)'],
  'Weak': ['ev-weak', 'Weak evidence', 'Suggestive only (p < 0.20)'],
  'Not significant': ['ev-none', 'Not significant', 'Could easily be chance (p ≥ 0.20)'],
  'Descriptive': ['ev-desc', 'Descriptive', 'Describes these 3 months; not a statistical test'],
  'Estimate': ['ev-desc', 'Estimate', 'A simulated range, not a guarantee'],
};
const INS = D.insights;
function niceStep(range, n = 5) {
  const raw = Math.max(range, 1e-9) / n, e = 10 ** Math.floor(Math.log10(raw));
  return [1, 2, 2.5, 5, 10].map(m => m * e).find(c => c >= raw) || 10 * e;
}
const kfmt = v => Math.abs(v) >= 1000 ? +(v / 1000).toFixed(1) + 'k' : +v.toFixed(2) + '';
const CARD = Object.fromEntries(INS.cards.map(c => [c.id, c]));
const sgn = (v, s) => (v > 0 ? '+' : v < 0 ? '−' : '') + s;
const fmtD = (v, kind) => kind === 'pct' ? sgn(v, Math.abs(v * 100).toFixed(0) + '%') : sgn(v, f0(Math.abs(v)));
const share0 = v => (v * 100).toFixed(v < 0.1 && v > 0 ? 1 : 0) + '%';
const hook = d => d.id != null ? ` data-p="${d.id}"` : d.cat != null ? ` data-cat="${d.cat}"` : '';

function chDiverging(ch, W) {
  const rowH = 24, H = ch.items.length * rowH;
  const labW = Math.min(180, Math.round(W * 0.4)), A = W - labW, zero = labW + A / 2, half = A / 2 - 50;
  const max = Math.max(...ch.items.map(d => Math.abs(d.value)), 1e-9);
  let s = `<svg width="${W}" height="${H + 4}" viewBox="0 0 ${W} ${H + 4}" role="img" aria-label="Change by item">`;
  s += `<line x1="${zero}" x2="${zero}" y1="0" y2="${H}" stroke="var(--d-border)"/>`;
  ch.items.forEach((d, i) => {
    const y = i * rowH, w = Math.max(1.5, Math.abs(d.value) / max * half), pos = d.value >= 0;
    const fill = d.dim ? 'var(--d-bar)' : pos ? 'var(--d-pos)' : 'var(--d-neg)';
    const tip = `<b>${esc(d.label)}</b><br>${fmtD(d.value, ch.fmt)}${ch.fmt === 'money' ? ' a month' : ' a day'}${d.dim ? '<br>not significant' : ''}`;
    s += `<g class="row"${hook(d)} data-tip="${esc(tip)}"><rect class="hit" x="0" y="${y}" width="${W}" height="${rowH}" rx="5" fill="transparent"/>
      <text class="lab" x="${labW - 10}" y="${y + rowH / 2}" text-anchor="end" dominant-baseline="central">${esc(clip(d.label, Math.floor(labW / 6.6)))}</text>
      <rect class="bar" x="${pos ? zero : zero - w}" y="${y + 5}" width="${w}" height="${rowH - 10}" rx="2" fill="${fill}" fill-opacity="${d.dim ? 1 : .85}"/>
      <text class="val" x="${pos ? zero + w + 6 : zero - w - 6}" y="${y + rowH / 2}" text-anchor="${pos ? 'start' : 'end'}" dominant-baseline="central">${fmtD(d.value, ch.fmt)}</text></g>`;
  });
  return s + '</svg>';
}

function chScatter(ch, W) {
  const H = 240, L = 40, R = 12, T = 18, B = 28;
  const ys = ch.points.map(p => p.y), lmin = Math.log10(Math.max(1, Math.min(...ys))), lmax = Math.log10(Math.max(...ys));
  const X = v => L + v * (W - L - R), Y = v => T + (H - T - B) * (1 - (Math.log10(Math.max(v, 1)) - lmin) / (lmax - lmin || 1));
  let s = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="How often each product sells against its total sales">`;
  for (let e = Math.ceil(lmin); e <= lmax; e++) { const v = 10 ** e; s += `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--d-border)"/><text class="muted" x="${L - 6}" y="${Y(v)}" text-anchor="end" dominant-baseline="central" font-size="10.5">${v >= 1000 ? v / 1000 + 'k' : v}</text>`; }
  [0, .25, .5, .75, 1].forEach(v => { s += `<text class="muted" x="${X(v)}" y="${H - 8}" text-anchor="middle" font-size="10.5">${v * 100}%</text>`; });
  const [c1, c2] = ch.cuts;
  s += `<rect x="${X(c2)}" y="${T}" width="${X(1) - X(c2)}" height="${H - T - B}" fill="var(--d-accent-soft)"/>`;
  [c1, c2].forEach(c => { s += `<line x1="${X(c)}" x2="${X(c)}" y1="${T}" y2="${H - B}" stroke="var(--d-muted)" stroke-dasharray="3 3" stroke-opacity=".6"/>`; });
  s += `<text class="muted" x="${X(c1) - 4}" y="${T - 6}" text-anchor="end" font-size="10.5">Occasional</text><text class="muted" x="${X(c2) + 4}" y="${T - 6}" font-size="10.5">Everyday</text>`;
  ch.points.forEach(p => {
    const on = p.x >= c2, sel = state.sel === p.id;
    s += `<circle class="row" data-p="${p.id}" cx="${X(p.x).toFixed(1)}" cy="${Y(p.y).toFixed(1)}" r="${sel ? 5.5 : 3.2}" fill="${on || sel ? 'var(--d-accent)' : 'var(--d-muted)'}" fill-opacity="${sel ? 1 : on ? .75 : .35}" data-tip="${esc(`<b>${esc(p.label)}</b><br>sold on ${(p.x * 100).toFixed(0)}% of days · ${f0(p.y)} net`)}"/>`;
  });
  return s + '</svg>';
}

function chPair(ch, W) {
  const rowH = 36, labW = Math.min(170, Math.round(W * 0.36)), barMax = W - labW - 52;
  const max = Math.max(...ch.rows.flatMap(r => [r.a, r.b]), 1e-9);
  let s = `<div class="ilegend"><span><i style="background:var(--d-bar)"></i>${esc(ch.aName)}</span><span><i style="background:var(--d-accent)"></i>${esc(ch.bName)}</span></div>`;
  s += `<svg width="${W}" height="${ch.rows.length * rowH}" viewBox="0 0 ${W} ${ch.rows.length * rowH}" role="img" aria-label="${esc(ch.aName)} against ${esc(ch.bName)}">`;
  ch.rows.forEach((r, i) => {
    const y = i * rowH, wa = Math.max(1.5, r.a / max * barMax), wb = Math.max(1.5, r.b / max * barMax);
    s += `<g class="row"${hook(r)} data-tip="${esc(`<b>${esc(r.label)}</b><br>${esc(ch.aName)}: ${share0(r.a)}<br>${esc(ch.bName)}: ${share0(r.b)}`)}">
      <rect class="hit" x="0" y="${y}" width="${W}" height="${rowH}" rx="5" fill="transparent"/>
      <text class="lab" x="${labW - 10}" y="${y + rowH / 2}" text-anchor="end" dominant-baseline="central">${esc(clip(r.label, Math.floor(labW / 6.6)))}</text>
      <rect x="${labW}" y="${y + 6}" width="${wa}" height="10" rx="2" fill="var(--d-bar)"/>
      <text class="sub" x="${labW + wa + 6}" y="${y + 11}" dominant-baseline="central" font-size="11">${share0(r.a)}</text>
      <rect x="${labW}" y="${y + 19}" width="${wb}" height="10" rx="2" fill="var(--d-accent)"/>
      <text class="val" x="${labW + wb + 6}" y="${y + 24}" dominant-baseline="central" font-size="11">${share0(r.b)}</text></g>`;
  });
  return s + '</svg>';
}

function chBars(ch, W) {
  const rowH = 28, labW = Math.min(180, Math.round(W * 0.4)), barMax = W - labW - 50;
  const max = Math.max(...ch.rows.map(r => r.value), 1e-9), top = ch.rows.reduce((a, r) => r.value > a.value ? r : a);
  let s = `<svg width="${W}" height="${ch.rows.length * rowH}" viewBox="0 0 ${W} ${ch.rows.length * rowH}" role="img" aria-label="Share by type">`;
  ch.rows.forEach((r, i) => {
    const y = i * rowH, w = Math.max(1.5, r.value / max * barMax);
    s += `<g class="row"${hook(r)} data-tip="${esc(`<b>${esc(r.label)}</b><br>${share0(r.value)}`)}"><rect class="hit" x="0" y="${y}" width="${W}" height="${rowH}" rx="5" fill="transparent"/>
      <text class="lab" x="${labW - 10}" y="${y + rowH / 2}" text-anchor="end" dominant-baseline="central">${esc(clip(r.label, Math.floor(labW / 6.6)))}</text>
      <rect x="${labW}" y="${y + 6}" width="${w}" height="${rowH - 12}" rx="2" fill="${r === top ? 'var(--d-accent)' : 'var(--d-bar)'}"/>
      <text class="val" x="${labW + w + 6}" y="${y + rowH / 2}" dominant-baseline="central">${share0(r.value)}</text></g>`;
  });
  return s + '</svg>';
}

function chDotCI(ch, W) {
  const rowH = 26, labW = 44, R = 64, lo = Math.min(...ch.rows.map(r => r.lo)), hi = Math.max(...ch.rows.map(r => r.hi));
  const pad = (hi - lo) * .05, a = Math.max(0, lo - pad), b = hi + pad, X = v => labW + (v - a) / (b - a) * (W - labW - R);
  const best = ch.rows.reduce((m, r) => r.mean > m.mean ? r : m), H = ch.rows.length * rowH + 18;
  let s = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Average sales by weekday with 95% intervals">`;
  const step = niceStep(b - a, 4);
  for (let v = Math.ceil(a / step) * step; v <= b; v += step) s += `<line x1="${X(v)}" x2="${X(v)}" y1="0" y2="${H - 18}" stroke="var(--d-border)"/><text class="muted" x="${X(v)}" y="${H - 4}" text-anchor="middle" font-size="10.5">${f0(v)}</text>`;
  ch.rows.forEach((r, i) => {
    const y = i * rowH + rowH / 2, on = r === best;
    s += `<g data-tip="${esc(`<b>${r.label}</b>: ${f0(r.mean)} on average<br>95% interval ${f0(r.lo)}–${f0(r.hi)} · ${r.n} days`)}">
      <rect x="0" y="${y - rowH / 2}" width="${W}" height="${rowH}" fill="transparent"/>
      <text class="lab" x="0" y="${y}" dominant-baseline="central">${r.label}</text>
      <line x1="${X(r.lo)}" x2="${X(r.hi)}" y1="${y}" y2="${y}" stroke="${on ? 'var(--d-accent)' : 'var(--d-muted)'}" stroke-width="2" stroke-opacity="${on ? 1 : .5}"/>
      <circle cx="${X(r.mean)}" cy="${y}" r="4.5" fill="${on ? 'var(--d-accent)' : 'var(--d-fg)'}"/>
      <text class="val" x="${W}" y="${y}" text-anchor="end" dominant-baseline="central">${f0(r.mean)}</text></g>`;
  });
  return s + '</svg>';
}

function chHist(ch, W) {
  const H = 190, L = 28, R = 8, T = 30, B = 24, x0 = ch.bins[0].x0, x1 = ch.bins.at(-1).x1;
  const X = v => L + (v - x0) / (x1 - x0) * (W - L - R), ymax = Math.max(...ch.bins.map(b => b.n));
  const Y = v => T + (H - T - B) * (1 - v / ymax);
  let s = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Distribution of daily sales">`;
  for (let v = 0; v <= ymax; v += Math.max(1, Math.ceil(ymax / 4))) s += `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--d-border)"/><text class="muted" x="${L - 5}" y="${Y(v)}" text-anchor="end" dominant-baseline="central" font-size="10">${v}</text>`;
  ch.bins.forEach(b => {
    if (!b.n) return;
    s += `<rect x="${X(b.x0) + .5}" y="${Y(b.n)}" width="${Math.max(1, X(b.x1) - X(b.x0) - 1)}" height="${Y(0) - Y(b.n)}" fill="${b.flag ? 'var(--d-orange)' : 'var(--d-bar)'}" data-tip="${esc(`${f0(b.x0)}–${f0(b.x1)}: ${b.n} day${b.n > 1 ? 's' : ''}${b.flag ? ' (bulk orders)' : ''}`)}"/>`;
  });
  ch.markers.forEach((m, i) => {
    s += `<line x1="${X(m.v)}" x2="${X(m.v)}" y1="${T - 4}" y2="${H - B}" stroke="${i ? 'var(--d-muted)' : 'var(--d-accent)'}" stroke-width="1.5" stroke-dasharray="${i ? '4 3' : ''}"/>
      <text x="${X(m.v) + (i ? 4 : -4)}" y="${T - 10 - i * 0}" text-anchor="${i ? 'start' : 'end'}" font-size="11" style="fill:${i ? 'var(--d-muted)' : 'var(--d-accent)'}">${m.label} ${f0(m.v)}</text>`;
  });
  const stepT = niceStep(x1 - x0, 4);
  for (let v = Math.ceil(x0 / stepT) * stepT; v <= x1; v += stepT) s += `<text class="muted" x="${X(v)}" y="${H - 6}" text-anchor="middle" font-size="10.5">${kfmt(v)}</text>`;
  return s + '</svg>';
}

function chTrend(ch, W) {
  const H = 220, L = 36, R = 10, T = 16, B = 24, n = ch.points.length;
  const reg = ch.points.filter(p => !p.bulk), ymax = Math.max(...reg.map(p => p.y)) * 1.12, ymin = Math.min(0, ...reg.map(p => p.y));
  const X = i => L + i / (n - 1) * (W - L - R), Y = v => T + (H - T - B) * (1 - (Math.min(v, ymax) - ymin) / (ymax - ymin));
  let s = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Daily sales with the fitted trend line">`;
  const step = niceStep(ymax, 4);
  for (let v = 0; v <= ymax; v += step) s += `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--d-border)"/><text class="muted" x="${L - 5}" y="${Y(v)}" text-anchor="end" dominant-baseline="central" font-size="10.5">${kfmt(v)}</text>`;
  for (let i = 0; i < n; i += 21) s += `<text class="muted" x="${X(i)}" y="${H - 6}" text-anchor="middle" font-size="10.5">${dlabel(dayISO(i))}</text>`;
  ch.points.forEach(p => {
    const tip = esc(`${dlabel(dayISO(p.x))}: ${f0(p.y)}${p.bulk ? ' (bulk order, left out)' : ''}`);
    s += p.bulk
      ? `<path d="M${X(p.x)},${T - 2} l-5,9 h10 z" fill="none" stroke="var(--d-orange)" stroke-width="1.5" data-tip="${tip}"/>`
      : `<circle cx="${X(p.x).toFixed(1)}" cy="${Y(p.y).toFixed(1)}" r="2.6" fill="var(--d-muted)" fill-opacity=".55" data-tip="${tip}"/>`;
  });
  s += `<line x1="${X(ch.line.x0)}" x2="${X(ch.line.x1)}" y1="${Y(ch.line.y0)}" y2="${Y(ch.line.y1)}" stroke="var(--d-accent)" stroke-width="2.5"/>`;
  return s + '</svg>';
}

function chRange(ch, W) {
  const H = 132, L = 10, R = 10, vals = [ch.p5, ch.p95, ...ch.markers.map(m => m.v)];
  const a = Math.min(...vals) * .96, b = Math.max(...vals) * 1.03, X = v => L + (v - a) / (b - a) * (W - L - R), y = 46;
  let s = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Range of likely 90-day totals">`;
  s += `<rect x="${X(ch.p5)}" y="${y - 10}" width="${X(ch.p95) - X(ch.p5)}" height="20" rx="4" fill="var(--d-accent)" fill-opacity=".15" data-tip="${esc(`90% of simulations: ${f0(ch.p5)}–${f0(ch.p95)}`)}"/>`;
  s += `<rect x="${X(ch.lo)}" y="${y - 10}" width="${X(ch.hi) - X(ch.lo)}" height="20" rx="4" fill="var(--d-accent)" fill-opacity=".4" data-tip="${esc(`80% of simulations: ${f0(ch.lo)}–${f0(ch.hi)}`)}"/>`;
  s += `<circle cx="${X(ch.mid)}" cy="${y}" r="6" fill="var(--d-accent)" stroke="var(--d-card)" stroke-width="2"/>`;
  s += `<text x="${X(ch.mid)}" y="${y - 18}" text-anchor="middle" font-size="12" font-weight="700">${f0(ch.mid)}</text>`;
  s += `<text class="muted" x="${X(ch.lo)}" y="${y + 26}" text-anchor="middle" font-size="10.5">${f0(ch.lo)}</text><text class="muted" x="${X(ch.hi)}" y="${y + 26}" text-anchor="middle" font-size="10.5">${f0(ch.hi)}</text>`;
  // reference markers: a tick across the band each, named in a legend under the chart (labels never collide)
  const dashes = ['', '4 3', '1 3'];
  ch.markers.forEach((m, i) => {
    s += `<line x1="${X(m.v)}" x2="${X(m.v)}" y1="${y - 15}" y2="${y + 15}" stroke="var(--d-fg)" stroke-width="1.6" stroke-dasharray="${dashes[i % 3]}" data-tip="${esc(`${m.label}: ${f0(m.v)}`)}"/>`;
  });
  const legend = ch.markers.map((m, i) => `<span><svg width="14" height="12" style="display:inline;vertical-align:-1px;margin-right:5px"><line x1="7" x2="7" y1="0" y2="12" stroke="var(--d-fg)" stroke-width="1.6" stroke-dasharray="${dashes[i % 3]}"/></svg>${esc(m.label)}: ${f0(m.v)}</span>`).join('');
  return s.replace(`height="${H}" viewBox="0 0 ${W} ${H}"`, `height="84" viewBox="0 0 ${W} 84"`) + `</svg><div class="ilegend" style="margin-top:4px">${legend}</div>`;
}

const STAT_COLS = [
  ['n', 'n', 'Number of values'],
  ['mean', 'Mean', 'Average: the total divided by n'],
  ['sd', 'SD', 'Standard deviation: the typical distance of a value from the mean'],
  ['min', 'Min', 'Smallest value'],
  ['q1', 'Q1', 'First quartile: a quarter of values are below this'],
  ['median', 'Median', 'The middle value: half are below, half above'],
  ['q3', 'Q3', 'Third quartile: three quarters of values are below this'],
  ['max', 'Max', 'Largest value'],
  ['cv', 'CV', 'Coefficient of variation = SD ÷ mean. Above 1 means very variable'],
  ['skew', 'Skew', 'Skewness: 0 = symmetric, above 0 = long right tail (mean above median), above 1 = strongly skewed'],
  ['kurt', 'Kurtosis', 'Excess kurtosis: 0 = like a bell curve, above 0 = more extreme values than a bell curve'],
  ['ci', '95% CI of mean', 'Range that likely contains the true long-run mean: mean ± 1.96 × SD ÷ √n'],
];
const numD = (v, d) => v == null ? '–' : v.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
function statsTable(rows) {
  const cell = (row, k) => {
    const d = row.dec || 0;
    if (k === 'n') return row.n.toLocaleString('en-US');
    if (k === 'ci') return `${numD(row.lo, d)} – ${numD(row.hi, d)}`;
    if (k === 'cv' || k === 'skew' || k === 'kurt') return numD(row[k], 2);
    return numD(row[k], d);
  };
  const hl = (row, k) => (k === 'skew' && row.skew > 1) || (k === 'cv' && row.cv > 1) || (k === 'kurt' && row.kurt > 3);
  return `<div class="stats-wrap"><table class="stats-t"><thead><tr><th title="What is measured">Measure</th>${STAT_COLS.map(([, h, t]) => `<th title="${esc(t)}">${h}</th>`).join('')}</tr></thead><tbody>` +
    rows.map(row => `<tr${hook(row)}${row.cat != null ? ' class="row" style="cursor:pointer"' : ''}><td>${esc(row.label)}</td>${STAT_COLS.map(([k]) => `<td class="${hl(row, k) ? 'hl' : ''}">${cell(row, k)}</td>`).join('')}</tr>`).join('') +
    '</tbody></table></div>';
}
const chStats = ch => statsTable(ch.rows) + `<div class="spark-cap">Blue figures flag strong skew (above 1), high variability (CV above 1) or heavy tails (kurtosis above 3).</div>`;

function chBox(ch, W) {
  const rowH = 34, labW = Math.min(180, Math.round(W * 0.34)), R = 16, H = ch.rows.length * rowH + 22;
  // axis stops a little past the longest whisker; days beyond it are counted at the right edge
  const lo = Math.min(0, ...ch.rows.flatMap(r => [r.lo, ...r.out])), hi = Math.max(...ch.rows.map(r => r.hi)) * 1.3;
  const X = v => labW + (v - lo) / (hi - lo || 1) * (W - labW - R);
  const step = niceStep(hi - lo, 5);
  let s = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Box plots of daily sales by type">`;
  for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) s += `<line x1="${X(v)}" x2="${X(v)}" y1="0" y2="${H - 22}" stroke="var(--d-border)"/><text class="muted" x="${X(v)}" y="${H - 6}" text-anchor="middle" font-size="10.5">${kfmt(v)}</text>`;
  ch.rows.forEach((r, i) => {
    const y = i * rowH + rowH / 2;
    const tip = `<b>${esc(r.label)}</b> · daily net sales<br>median ${f0(r.med)} · mean ${f0(r.mean)}<br>middle half ${f0(r.q1)}–${f0(r.q3)}<br>whiskers ${f0(r.lo)}–${f0(r.hi)} · ${r.out.length} unusual day${r.out.length === 1 ? '' : 's'}`;
    s += `<g class="row"${hook(r)} data-tip="${esc(tip)}"><rect class="hit" x="0" y="${y - rowH / 2}" width="${W}" height="${rowH}" rx="5" fill="transparent"/>
      <text class="lab" x="${labW - 10}" y="${y}" text-anchor="end" dominant-baseline="central">${esc(clip(r.label, Math.floor(labW / 6.6)))}</text>
      <line x1="${X(r.lo)}" x2="${X(r.hi)}" y1="${y}" y2="${y}" stroke="var(--d-muted)"/>
      <rect x="${X(r.q1)}" y="${y - 9}" width="${Math.max(1.5, X(r.q3) - X(r.q1))}" height="18" rx="2" fill="var(--d-bar)"/>
      <line x1="${X(r.med)}" x2="${X(r.med)}" y1="${y - 9}" y2="${y + 9}" stroke="var(--d-accent)" stroke-width="2.5"/>
      <path d="M${X(r.mean)},${y - 5} l4,5 l-4,5 l-4,-5 z" fill="var(--d-fg)"/>
      ${r.out.filter(v => v <= hi).map(v => `<circle cx="${X(v).toFixed(1)}" cy="${y}" r="2.6" fill="var(--d-orange)" fill-opacity=".8"/>`).join('')}
      ${(n => n ? `<path d="M${W - R + 2},${y - 5} l7,5 l-7,5 z" fill="var(--d-orange)"/><text class="muted" x="${W - R - 2}" y="${y - 9}" text-anchor="end" font-size="10">+${n} off scale</text>` : '')(r.out.filter(v => v > hi).length)}</g>`;
  });
  return s + '</svg>' + `<div class="ilegend" style="margin-top:6px"><span><i style="background:var(--d-bar)"></i>Middle half of days (Q1–Q3)</span><span><i style="background:var(--d-accent);width:3px"></i>Median</span><span>◆ Mean</span><span><i style="background:var(--d-orange);border-radius:50%"></i>Unusual day</span></div>` +
    `<div style="margin-top:12px">${statsTable(ch.table)}</div>`;
}

const CHARTS = { diverging: chDiverging, scatter: chScatter, pair: chPair, bars: chBars, dotci: chDotCI, hist: chHist, trend: chTrend, range: chRange, stats: chStats, box: chBox };

function cardHTML(c) {
  const [cls, label, tipText] = EV[c.evidence];
  return `<article class="icard${c.wide ? ' wide' : ''}" data-sec="${c.section}">
    <div class="ihead"><span class="isec">${SECTIONS[c.section]}</span><span class="ev ${cls}" title="${esc(tipText)}">${label}</span></div>
    <h3>${esc(c.title)}</h3>
    <div class="ival"><b>${esc(c.value)}</b>${esc(c.valueLabel)}</div>
    ${c.chartTitle ? `<div class="ctitle">${esc(c.chartTitle)}</div>` : ''}
    <div class="ichart" data-card="${c.id}"></div>
    <div class="implies"><span class="t">What it implies</span>${esc(c.implies)}</div>
    <details><summary>How this was worked out</summary><p>${esc(c.method)}</p></details>
  </article>`;
}

function insightsTab() {
  const f = $('#ifilter');
  f.innerHTML = [['all', 'All'], ...Object.entries(SECTIONS)].map(([k, v]) =>
    `<button data-f="${k}" aria-pressed="${state.ifilter === k}">${v}</button>`).join('');
  f.querySelectorAll('button').forEach(b => b.addEventListener('click', () => { state.ifilter = b.dataset.f; insightsTab(); }));
  const grid = $('#igrid');
  grid.innerHTML = INS.cards.filter(c => state.ifilter === 'all' || c.section === state.ifilter).map(cardHTML).join('');
  grid.querySelectorAll('.ichart').forEach(el => {
    const c = CARD[el.dataset.card];
    el.innerHTML = withAxes(CHARTS[c.chart.type](c.chart, Math.max(260, el.clientWidth)), ...(c.axes || ['', '']));
  });
  grid.querySelectorAll('[data-p]').forEach(g => g.addEventListener('click', () => select(+g.dataset.p, false)));
  grid.querySelectorAll('[data-cat]').forEach(g => g.addEventListener('click', () => { state.cat = +g.dataset.cat; state.tall = false; setTab('products'); }));
}

function takeaways() {
  const ids = ['growth', 'momentum', 'daily-spread'];
  $('#takeaways').innerHTML = `<h2 class="sec-h">What the data implies</h2><div class="takeaways">` +
    ids.map(id => CARD[id]).filter(Boolean).map(c => `<div class="tk"><span class="isec">${SECTIONS[c.section]} · ${EV[c.evidence][1]}</span>
      <h3>${esc(c.title)}</h3><p>${esc(c.implies)}</p><button data-go="${c.section}">See all ${INS.cards.length} insights →</button></div>`).join('') + '</div>';
  $('#takeaways').querySelectorAll('[data-go]').forEach(b => b.addEventListener('click', () => { state.ifilter = 'all'; setTab('insights'); }));
}

function inferenceHTML(p, vals) {
  const bulk = new Set(INS.bulk), midLabel = dlabel(dayISO(INS.mid));
  const sold = vals.filter(v => v !== 0).length, share = sold / D.days;
  let h1 = 0, h2 = 0, n1 = 0, n2 = 0, bulkNet = 0;
  vals.forEach((v, i) => { if (bulk.has(i)) { bulkNet += v; return; } if (i < INS.mid) { h1 += v; n1++; } else { h2 += v; n2++; } });
  const r1 = h1 / n1, r2 = h2 / n2, out = [];
  if (p.fee) {
    out.push('A fee or service line, not a product customers choose: leave it out of product decisions.');
    out.push(`Charged on ${sold} of ${D.days} days, ${f0(p.v)} in total (${(p.v / TOTAL * 100).toFixed(1)}% of net sales).`);
    return `<div class="infer"><span class="t">What this suggests</span><ul>${out.map(l => `<li>${esc(l)}</li>`).join('')}</ul></div>`;
  }
  out.push(share >= .5 ? `Sold on ${sold} of ${D.days} days: an everyday staple. Running out would cost sales almost every day.`
    : share < .15 ? `Sold on only ${sold} of ${D.days} days: an occasional buy. Stock it lightly or to order.`
    : `Sold on ${sold} of ${D.days} days: a regular seller.`);
  if (sold < 6) out.push('Too few sales to judge a trend yet.');
  else if (r1 <= 0 && r2 > 0) out.push(`Only started selling after ${midLabel}: a new or returning item to watch.`);
  else if (r1 > 0) {
    const ch = r2 / r1 - 1, pc = Math.abs(ch * 100).toFixed(0);
    out.push(Math.abs(ch) < .15 ? `Steady: daily sales changed ${ch >= 0 ? '+' : '−'}${pc}% after ${midLabel}.`
      : ch > 0 ? `Rising: daily sales up ${pc}% after ${midLabel} (bulk days left out). Make sure stock keeps up.`
      : `Falling: daily sales down ${pc}% after ${midLabel} (bulk days left out). Check price, placement or supply.`);
  }
  out.push(p.a === 'A' ? 'Class A: one of the products that make 80% of revenue. Review it weekly.'
    : p.a === 'B' ? 'Class B: in the middle of the range (the next 15% of revenue).'
    : 'Class C: in the long tail that makes the last 5% of revenue.');
  const bs = p.v > 0 ? bulkNet / p.v : 0;
  if (bs >= .3) out.push(`${(bs * 100).toFixed(0)}% of its sales came on bulk-order days, so it depends on wholesale-sized orders.`);
  return `<div class="infer"><span class="t">What this suggests</span><ul>${out.map(l => `<li>${esc(l)}</li>`).join('')}</ul>
    <div class="spark-cap">Rules of thumb on 3 months of data, not a statistical test.</div></div>`;
}
'''
