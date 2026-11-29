"""Product cards: steady sellers rising or falling, everyday vs occasional products, ABC classes."""
import math

import numpy as np
import pandas as pd

from ..helpers import evidence, fmt_p, nice, p_two_sided, r


def movers(ctx):
    """Sign test: do more steady sellers rise than fall between the two halves?"""
    reg = ctx.normal_rows[~ctx.normal_rows['fee']]
    pv = (reg.assign(h=np.where(reg['Day'] < ctx.mid, 'h1', 'h2'))
             .pivot_table(index='Product title', columns='h', values='Net sales', aggfunc='sum', fill_value=0)
             .reindex(columns=['h1', 'h2'], fill_value=0))
    min_sales = nice(max(10.0, 0.0013 * ctx.total))  # 'enough sales to judge': about 0.13% of all sales
    pv = pv[(pv['h1'] + pv['h2']) >= min_sales]
    pv['chg'] = (pv['h2'] / ctx.h2_n - pv['h1'] / ctx.h1_n) * 30  # change in sales per 30 days
    if len(pv) < 8:  # a sign test on fewer products says little
        return None
    up, down = int((pv['chg'] > 0).sum()), int((pv['chg'] < 0).sum())
    n = up + down
    z = (up - n / 2) / math.sqrt(n / 4)
    p = p_two_sided(z)
    top = pd.concat([pv['chg'].nlargest(5), pv['chg'].nsmallest(5).sort_values(ascending=False)])
    top_up, top_dn = pv['chg'].idxmax(), pv['chg'].idxmin()
    growing = up >= down
    name = ctx.short_name
    return dict(
        id='movers', section='products',
        title=(f'{up} of {n} steady sellers are selling faster since {ctx.mid_s}' if growing
               else f'{down} of {n} steady sellers are selling slower since {ctx.mid_s}'),
        value=f'{max(up, down) / n:.0%}', valueLabel='of steady sellers ' + ('grew' if growing else 'shrank'),
        implies=(('Growth is broad-based, not carried by a handful of items. ' if growing and p < 0.05 else
                  'Risers and fallers are close to balanced, so overall growth comes from a few strong items. ')
                 + f'Biggest riser: {name(top_up)} (+{pv.at[top_up, "chg"]:,.0f} a month), so make sure stock keeps up. '
                 + f'Biggest faller: {name(top_dn)} ({pv.at[top_dn, "chg"]:,.0f} a month), so check price, placement or supply.'),
        evidence=evidence(p),
        method=(f'Average daily sales before and after {ctx.mid_s} for {n} non-fee products with at least {min_sales:,.0f} in sales, '
                f'leaving out the bulk-order days ({ctx.bulk_list}). Bars show the change per 30 days. Sign test: if rising '
                f'and falling were equally likely, {up} risers out of {n} gives z = {z:.2f}, p = {fmt_p(p)}.'),
        chart=dict(type='diverging', fmt='money', items=[
            dict(label=name(t), value=r(v, 1), id=ctx.pid[t]) for t, v in top.items()]),
        chartTitle=f'Change in sales per 30 days, before vs after {ctx.mid_s}: top 5 risers and fallers',
        axes=('Product', 'Change in net sales per 30 days ({unit}) →'),
    )


def staples(ctx):
    """Everyday products (sold on half the days or more) against occasional ones."""
    prods, total = ctx.prods, ctx.total
    sold_days = ctx.df[ctx.df['Net sales'] != 0].groupby('Product title')['Day'].nunique()
    freq = sold_days.reindex(prods.index).fillna(0) / ctx.n_days
    every = prods[(freq >= 0.5) & ctx.nonfee]
    occas = prods[(freq < 0.15) & ctx.nonfee]
    sc = prods[(prods['net'] >= 100) & ctx.nonfee]
    return dict(
        id='staples', section='products',
        title=f'{len(every)} everyday products bring in {every["net"].sum() / total:.0%} of sales',
        value=f'{len(every)}', valueLabel=f'products sold on at least half of all {ctx.n_days} days',
        implies=(f'These are the items customers expect every visit: an empty shelf costs sales almost every day, so '
                 f'give them reorder points. At the other end, {len(occas)} products sold on fewer than 15% of days '
                 f'yet together bring in {occas["net"].sum() / total:.0%} of sales: each is rare, but the wide range is what '
                 f'customers come for, so keep the range and stock each item lightly or to order.'),
        evidence='Descriptive',
        method=(f'For each product: the share of the {ctx.n_days} days with any sale (x axis) against total net sales '
                f'(y axis, log scale). The chart shows the {len(sc)} non-fee products with at least 100 in sales. '
                f'Everyday means sold on 50% or more of days; occasional means under 15%.'),
        chart=dict(type='scatter', cuts=[0.15, 0.5], points=[
            dict(x=r(freq[t], 3), y=r(row['net']), id=ctx.pid[t], label=ctx.short_name(t)) for t, row in sc.iterrows()]),
        chartTitle=f'Each product: share of the {ctx.n_days} days with a sale vs total net sales',
        axes=('↑ Total net sales per product ({unit}, log scale)', 'Share of days with at least one sale →'),
    )


def abc_summary(ctx):
    """ABC classes over real products: A = first 80% of revenue, B = next 15%, C = last 5%."""
    goods, classes = ctx.goods, ctx.abc_goods
    goods_total = float(goods['net'].sum())
    rows = []
    for k in 'ABC':
        sel = goods[classes == k]
        rows.append(dict(label=f'Class {k}', a=r(len(sel) / len(goods), 4), b=r(sel['net'].sum() / goods_total, 4), n=int(len(sel))))
    n_a, n_c = rows[0]['n'], rows[2]['n']
    return dict(
        id='abc', section='products',
        title=f'{n_a} products ({rows[0]["a"]:.0%} of the range) bring in {rows[0]["b"]:.0%} of product sales',
        value=f'{n_a}', valueLabel='class A products',
        implies=(f'Focus stock checks, pricing and promotions on the A list. The {n_c} class C products '
                 f'({rows[2]["a"]:.0%} of the range) bring in only {rows[2]["b"]:.0%} of revenue: '
                 f'candidates to trim, bundle or order less often.'),
        evidence='Descriptive',
        method=('ABC analysis: rank products by net sales and add them up. A = the products that make the first 80% of '
                'revenue, B = the next 15%, C = the last 5%. Fee and service lines are left out, because they are not stock. '
                'Products with exactly the same sales share a class. Grey bars show the share of products, blue the share of revenue.'),
        chart=dict(type='pair', aName='Share of products', bName='Share of revenue', rows=rows),
        chartTitle='Share of products vs share of revenue, by ABC class',
        axes=('ABC class', 'Share of products (grey) and of revenue (blue) →'),
    )
