"""Forecast cards: underlying growth, the next 90 days, busiest weekday."""
import math

import numpy as np
import pandas as pd

from ..helpers import evidence, fmt_p, p_two_sided, r

WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']


def growth(ctx):
    """Linear regression on daily totals (bulk days left out), with a standard error for the slope."""
    x, y, slope, inter = ctx.regression
    res = y - (slope * x + inter)
    se = math.sqrt((res ** 2).sum() / (len(y) - 2) / ((x - x.mean()) ** 2).sum())
    t = slope / se
    p = p_two_sided(t)
    monthly = slope * 30 / y.mean()
    lo_g, hi_g = (slope - 1.96 * se) * 30 / y.mean(), (slope + 1.96 * se) * 30 / y.mean()
    n_days = ctx.n_days
    return dict(
        id='growth', section='forecast',
        title=(f'Underlying sales grow about {monthly:.0%} a month' if slope > 0 else f'Underlying sales shrink about {-monthly:.0%} a month'),
        value=f'{slope:+,.1f}', valueLabel='per day, each day (bulk days left out)',
        implies=((f'The rise is unlikely to be luck: plan stock and cash for roughly {monthly:.0%} more each month, '
                  f'somewhere between {lo_g:.0%} and {hi_g:.0%}. ' if p < 0.05 else
                  'The trend is not clear enough to plan on yet; treat sales as flat until more months come in. ')
                 + 'Three months is short, so recheck once the next month of data arrives.'),
        evidence=evidence(p),
        method=(f'Straight line through {len(y)} daily totals, leaving out the bulk-order days (shown as triangles). '
                f'Slope {slope:+.2f} a day, standard error {se:.2f}, t = {t:.2f}, p = {fmt_p(p)}. '
                f'The 95% range for monthly growth is {lo_g:.1%} to {hi_g:.1%} of an average day.'),
        chart=dict(type='trend',
                   points=[dict(x=int(i), y=r(v), bulk=bool(ctx.is_bulk[i])) for i, v in enumerate(ctx.daily.values)],
                   line=dict(x0=0, y0=r(inter), x1=n_days - 1, y1=r(slope * (n_days - 1) + inter))),
        chartTitle='Daily net sales with the fitted trend line (bulk days marked as triangles, left out)',
        axes=('↑ Net sales per day ({unit})', 'Date →'),
    )


def next_90_days(ctx):
    """Bootstrap: 10,000 possible 90-day periods drawn from the last 30 days."""
    _, _, slope, inter = ctx.regression
    last30 = ctx.daily.values[-30:]
    sims = ctx.rng.choice(last30, size=(10000, 90), replace=True).sum(axis=1)
    p5, p10, p50, p90, p95 = np.percentile(sims, [5, 10, 50, 90, 95])
    naive = last30.mean() * 90
    future = np.arange(ctx.n_days, ctx.n_days + 90)
    trend_proj = float((slope * future + inter).sum())
    k_bulk = int(ctx.is_bulk[-30:].sum())
    return dict(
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
        chartTitle='Simulated total net sales for the next 90 days',
        axes=('', 'Total net sales over the next 90 days ({unit}) →'),
    )


def weekday(ctx):
    """Permutation test on weekday differences, with bootstrap intervals per weekday."""
    days, is_bulk = ctx.days, ctx.is_bulk
    counts = pd.Series(days[~is_bulk].day_name()).value_counts()
    if not all(counts.get(d, 0) >= 3 for d in WEEKDAYS):
        return None
    wk = pd.Series(ctx.daily.values[~is_bulk], index=days[~is_bulk])
    names = np.asarray(wk.index.day_name())
    groups = {d: wk[names == d].values for d in WEEKDAYS}
    grand = wk.mean()

    def between(vals, labels):
        return sum((labels == d).sum() * (vals[labels == d].mean() - grand) ** 2 for d in WEEKDAYS)

    observed = between(wk.values, names)
    perm = np.array([between(wk.values, ctx.rng.permutation(names)) for _ in range(2000)])
    p = (np.sum(perm >= observed) + 1) / (len(perm) + 1)
    rows = []
    for d in WEEKDAYS:
        g = groups[d]
        boots = ctx.rng.choice(g, size=(4000, len(g)), replace=True).mean(axis=1)
        lo, hi = np.percentile(boots, [2.5, 97.5])
        rows.append(dict(label=d[:3], mean=r(g.mean()), lo=r(lo), hi=r(hi), n=int(len(g))))
    best, worst = max(rows, key=lambda w: w['mean']), min(rows, key=lambda w: w['mean'])
    full = dict(zip([d[:3] for d in WEEKDAYS], WEEKDAYS))
    return dict(
        id='weekday', section='forecast',
        title=f'{full[best["label"]]} is the busiest day: {best["mean"] / worst["mean"]:.1f}× {full[worst["label"]]}',
        value=f'{best["mean"]:,.0f}', valueLabel=f'average on a {full[best["label"]]} vs {worst["mean"]:,.0f} on a {full[worst["label"]]}',
        implies=(('Weekdays really differ. ' if p < 0.05 else 'The weekday differences could still be chance, so test before acting. ')
                 + f'Restock and staff up before {full[best["label"]]}; use {full[worst["label"]]} for deliveries, '
                 f'stock counts or a promotion to lift a slow day.'),
        evidence=evidence(p),
        method=(f'Average daily sales by weekday, leaving out bulk-order days (about {rows[0]["n"]} of each weekday). '
                f'Whiskers are 95% bootstrap intervals. Permutation test: shuffling the weekday labels 2,000 times gave '
                f'a spread as large as the real one in {p:.1%} of shuffles (p = {fmt_p(p)}).'),
        chart=dict(type='dotci', rows=rows),
        chartTitle='Average daily net sales by weekday, with 95% intervals',
        axes=('Weekday', 'Average net sales per day ({unit}) →'),
    )
