"""Product type cards: fastest-growing type, value vs volume types, bulk-order dependence."""
import math

import pandas as pd

from ..helpers import evidence, fmt_p, p_two_sided, r


def momentum(ctx):
    """Welch z-test per type: did average daily sales change between the two halves?"""
    cats = ctx.cats
    cd = (ctx.normal_rows.groupby(['Day', 'Category'])['Net sales'].sum().unstack()
          .reindex(ctx.days[~ctx.is_bulk]).fillna(0))
    mom = []
    for c in cats.index:
        s = cd[c] if c in cd else pd.Series(0.0, index=cd.index)
        a, b = s[s.index < ctx.mid], s[s.index >= ctx.mid]
        se = math.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
        zc = (b.mean() - a.mean()) / se if se > 0 else 0.0
        mom.append(dict(cat=c, m1=a.mean(), m2=b.mean(), pct=(b.mean() / a.mean() - 1) if a.mean() > 0 else 0.0,
                        z=zc, p=p_two_sided(zc)))
    big = [m for m in mom if m['m1'] > 0 and cats[m['cat']] >= 0.02 * ctx.total] or [m for m in mom if m['m1'] > 0]
    if not big or ctx.h1_n < 5 or ctx.h2_n < 5:
        return None
    best = max(big, key=lambda m: m['pct'])
    sig = [m['cat'] for m in mom if m['p'] < 0.05]
    return dict(
        id='momentum', section='types',
        title=f'{best["cat"]} grew fastest: {best["pct"]:+.0%} a day since {ctx.mid_s}',
        value=f'{best["pct"]:+.0%}', valueLabel=f'{best["m1"]:,.0f} → {best["m2"]:,.0f} a day',
        implies=((f'{len(sig)} of {len(mom)} types changed by more than chance would explain ({", ".join(sig)}). ' if sig
                  else 'No type changed by more than chance would explain, so read the bars as hints, not proof. ')
                 + 'Give the fastest-growing type more shelf space and stock depth; investigate any type that shrank.'),
        evidence=evidence(best['p']),
        method=(f'Average daily sales per type before and after {ctx.mid_s}, leaving out bulk-order days ({ctx.h1_n} and {ctx.h2_n} days). '
                f'Welch z-test on the difference; pale bars are not significant at the 5% level. '
                + '; '.join(f'{m["cat"]}: z = {m["z"]:.2f}, p = {fmt_p(m["p"])}' for m in mom) + '.'),
        chart=dict(type='diverging', fmt='pct', items=[
            dict(label=m['cat'], value=r(m['pct'], 4), cat=ctx.cat_id[m['cat']], dim=bool(m['p'] >= 0.05))
            for m in sorted(mom, key=lambda m: -m['pct'])]),
        chartTitle=f'Change in average daily sales by type, before vs after {ctx.mid_s}',
        axes=('Product type', 'Change in average sales per day, second half vs first half (%) →'),
    )


def mix(ctx):
    """Share of items sold against share of revenue per type: which types carry value, which carry volume."""
    df, cats = ctx.df, ctx.cats
    units = df.groupby('Category')['Net items sold'].sum()
    rows = [dict(label=c, a=r(units[c] / units.sum(), 4), b=r(cats[c] / ctx.total, 4), cat=ctx.cat_id[c],
                 price=r(cats[c] / units[c]) if units[c] else 0.0) for c in cats.index]
    # leave out types that are mostly fees: top-ups and delivery charges are not 'cheap products'
    fee_share = df[df['fee']].groupby('Category')['Net sales'].sum().reindex(cats.index).fillna(0) / cats
    goods = [m for m in rows if fee_share[m['label']] < 0.5] or rows
    hi_val = max(goods, key=lambda m: m['b'] - m['a'])
    lo_val = min(goods, key=lambda m: m['b'] - m['a'])
    return dict(
        id='mix', section='types',
        title=f'{hi_val["label"]} earns {hi_val["b"]:.0%} of revenue from {hi_val["a"]:.0%} of items sold',
        value=f'{hi_val["price"]:,.2f}', valueLabel=f'average price per item in {hi_val["label"]}',
        implies=(f'{hi_val["label"]} is the value driver: each item sold is worth more, so margin and availability there '
                 f'pay off most. {lo_val["label"]} is the opposite ({lo_val["a"]:.0%} of items, {lo_val["b"]:.0%} of revenue, '
                 f'{lo_val["price"]:,.2f} per item): cheap traffic builders that bring people in, well placed for bundles.'),
        evidence='Descriptive',
        method=('Share of all items sold (grey) against share of net sales (blue) per type. When the blue bar is longer, '
                'items in that type sell at above-average prices. Average price = net sales ÷ items sold.'),
        chart=dict(type='pair', aName='Share of items sold', bName='Share of revenue', rows=rows),
        chartTitle='Share of items sold vs share of revenue, by type',
        axes=('Product type', 'Share of items sold (grey) and of revenue (blue) →'),
    )


def bulk_dependence(ctx):
    """How much of each type's sales came on bulk-order days."""
    if len(ctx.bulk) == 0:
        return None
    cats = ctx.cats
    bulk_net = ctx.df[ctx.df['Day'].isin(ctx.bulk)].groupby('Category')['Net sales'].sum().reindex(cats.index).fillna(0)
    dep = (bulk_net / cats).fillna(0)
    top_dep = dep.idxmax()
    bulk_share = bulk_net.sum() / ctx.total
    return dict(
        id='bulk', section='types',
        title=f'{len(ctx.bulk)} bulk-order days brought {bulk_share:.0%} of all sales; {top_dep} relies on them most',
        value=f'{bulk_share:.0%}', valueLabel=f'of sales came on {len(ctx.bulk)} of {ctx.n_days} days',
        implies=(f'A few wholesale-sized orders matter a lot, above all for {top_dep} ({dep[top_dep]:.0%} of its sales). '
                 f'Find out who places them, keep them happy, and track them apart from walk-in demand: they make '
                 f'monthly totals jump in a way regular trade does not.'),
        evidence='Descriptive',
        method=(f'Bulk-order days are days whose total is far above normal: more than Q3 + 3 × IQR = {ctx.fence:,.0f}. '
                f'That flags {ctx.bulk_list}. Bars show the share of each type\'s sales that fell on those days.'),
        chart=dict(type='bars', rows=[dict(label=c, value=r(dep[c], 4), cat=ctx.cat_id[c]) for c in cats.index]),
        chartTitle="Share of each type's sales that came on bulk-order days",
        axes=('Product type', "Share of the type's sales made on bulk-order days →"),
    )
