"""Build an interactive sales dashboard: one self-contained HTML page with SVG charts,
statistical inference cards and descriptive statistics.

Input: a cleaned CSV with columns  Day, Product title, Net sales, Net items sold, Category
(prepare_data.py makes one from almost any sales export). Optional forecast_data.json with the
backtest; if it is missing, the backtest is computed here.

    uv run --with pandas python build_dashboard.py --data cleaned.csv --out dashboard.html --title "Sales Dashboard" --currency "USD (assumed)" --fees "delivery charge,top-up"
"""
import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from insights import INSIGHTS_CSS, INSIGHTS_JS, build_insights

HERE = Path(__file__).resolve().parent
SALES = Path('cleaned.csv')
FORECAST = Path('forecast_data.json')
JOURNAL = Path('tutorial.html')
OUT = Path('dashboard.html')

# Lines that are fees or services, not merchandise
FEE_CATEGORY = 'Services & fees'
FEE_PATTERNS = ['delivery charge', 'delivery fee', 'service charge', 'top-up']


def html_escape(t):
    return str(t).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


RTL = re.compile('[' + chr(0x0590) + '-' + chr(0x08FF) + chr(0xFB1D) + '-' + chr(0xFDFF) + chr(0xFE70) + '-' + chr(0xFEFF) + ']')  # right-to-left script blocks


def latin_name(title):
    """Short display name for a bilingual title: keep the part before any right-to-left script, trim trailing dots."""
    t = RTL.split(str(title))[0]
    t = re.sub(r'\s+', ' ', t).strip(' .-')
    return t or str(title).strip()


def is_fee(title, category):
    s = str(title).lower()
    return category == FEE_CATEGORY or any(p in s for p in FEE_PATTERNS)


def compute_forecast(daily):
    """Backtest naive, 30-day moving average and trend baselines (needs at least 45 days)."""
    if len(daily) < 45:
        return None
    vals = daily.values
    x = np.arange(len(vals))
    naive, ma, trend = [], [], []
    for i in range(30, len(vals)):
        naive.append(vals[i - 1])
        ma.append(vals[i - 30:i].mean())
        a, b = np.polyfit(x[:i], vals[:i], 1)
        trend.append(a * i + b)
    act = vals[30:]
    mae = lambda pred: float(np.mean(np.abs(act - np.array(pred))))
    a, b = np.polyfit(x, vals, 1)
    last30 = float(vals[-30:].mean())
    return {'dates': [str(d.date()) for d in daily.index[30:]], 'actuals': [float(v) for v in act],
            'ma_preds': [float(v) for v in ma], 'trend_preds': [float(v) for v in trend],
            'naive_mae': mae(naive), 'ma_mae': mae(ma), 'trend_mae': mae(trend),
            'naive_90d_total': last30 * 90, 'last30_mean': last30,
            'trend_90d_total': float(sum(a * (len(vals) + k) + b for k in range(90)))}


def build_payload():
    if not SALES.exists():
        sys.exit(f'Missing {SALES.name}: run categorize.py first.')
    df = pd.read_csv(SALES)
    df['Product title'] = df['Product title'].fillna('Unknown').astype(str)
    df['Day'] = pd.to_datetime(df['Day'])
    days = pd.date_range(df['Day'].min(), df['Day'].max(), freq='D')
    day_idx = {d: i for i, d in enumerate(days)}

    cats = (df.groupby('Category')
              .agg(net=('Net sales', 'sum'), items=('Net items sold', 'sum'), products=('Product title', 'nunique'))
              .sort_values('net', ascending=False))
    cat_index = {c: i for i, c in enumerate(cats.index)}

    prods = (df.groupby('Product title')
               .agg(category=('Category', 'first'), net=('Net sales', 'sum'), items=('Net items sold', 'sum'))
               .sort_values('net', ascending=False))
    daily = df.groupby(['Product title', 'Day'])['Net sales'].sum()
    series = {}
    for (title, day), v in daily.items():
        series.setdefault(title, []).append([day_idx[day], round(float(v), 2)])

    fee_titles = {t for t, row in prods.iterrows() if is_fee(t, row['category'])}
    ins = build_insights(df, days, prods, fee_titles, latin_name)
    abc = ins.pop('abc')

    products = [{
        'n': latin_name(t), 'f': t, 'c': cat_index[r['category']],
        'v': round(float(r['net']), 2), 'u': int(r['items']),
        'fee': t in fee_titles, 'a': abc.get(t), 'd': series.get(t, []),
    } for t, r in prods.iterrows()]

    forecast = None
    if not FORECAST.exists():
        forecast = compute_forecast(df.groupby('Day')['Net sales'].sum().reindex(days, fill_value=0))
    if FORECAST.exists():
        fd = json.loads(FORECAST.read_text(encoding='utf-8'))
        keys = ['dates', 'actuals', 'ma_preds', 'trend_preds', 'ma_mae', 'trend_mae', 'naive_mae',
                'naive_90d_total', 'trend_90d_total', 'last30_mean']
        if all(k in fd for k in keys):
            forecast = {k: fd[k] for k in keys}

    return {
        'total': {'net': round(float(df['Net sales'].sum()), 2), 'items': int(df['Net items sold'].sum()),
                  'rows': int(len(df)), 'products': int(len(prods))},
        'range': [str(days[0].date()), str(days[-1].date())],
        'days': len(days),
        'categories': [{'name': c, 'net': round(float(r['net']), 2), 'items': int(r['items']), 'products': int(r['products'])}
                       for c, r in cats.iterrows()],
        'products': products,
        'forecast': forecast,
        'insights': ins,
        'journal': JOURNAL.name if JOURNAL.exists() else None,
        'source': SALES.name,
    }


TEMPLATE = r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<script>try { var t = localStorage.getItem('ta-theme'); if (t) document.documentElement.dataset.theme = t; } catch (e) {}</script>
<style>
:root {
  --d-bg: var(--background, #F8FAFC);
  --d-fg: var(--foreground, #111827);
  --d-muted: var(--muted-foreground, #6B7280);
  --d-card: var(--card, #FFFFFF);
  --d-border: var(--border, #E5E7EB);
  --d-accent: #2563EB;
  --d-accent-soft: rgba(37, 99, 235, .10);
  --d-bar: #CBD5E1;
  --d-bar-fee: #E8ECF1;
  --d-orange: #F59E0B;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --d-bg: var(--background, #0B1120);
    --d-fg: var(--foreground, #E5E7EB);
    --d-muted: var(--muted-foreground, #94A3B8);
    --d-card: var(--card, #111A2E);
    --d-border: var(--border, #1F2A44);
    --d-accent: #3B82F6;
    --d-accent-soft: rgba(59, 130, 246, .16);
    --d-bar: #475569;
    --d-bar-fee: #2B3648;
  }
}
/* explicit choice from the toggle: fixed colours */
:root[data-theme="light"] {
    --d-bg: #F8FAFC; --d-fg: #111827; --d-muted: #6B7280; --d-card: #FFFFFF; --d-border: #E5E7EB;
    --d-accent: #2563EB; --d-accent-soft: rgba(37, 99, 235, .10); --d-bar: #CBD5E1; --d-bar-fee: #E8ECF1;
}
:root[data-theme="dark"] {
    --d-bg: #0B1120; --d-fg: #E5E7EB; --d-muted: #94A3B8; --d-card: #111A2E; --d-border: #1F2A44;
    --d-accent: #3B82F6; --d-accent-soft: rgba(59, 130, 246, .16); --d-bar: #475569; --d-bar-fee: #2B3648;
}
.top { display: flex; justify-content: space-between; align-items: center; gap: 12px; }
.theme-btn { appearance: none; border: 1px solid var(--d-border); background: var(--d-card); color: var(--d-fg); font: inherit;
  font-size: 13px; font-weight: 600; padding: 6px 12px; border-radius: 999px; cursor: pointer; white-space: nowrap; }
.theme-btn:hover { border-color: var(--d-accent); }
.theme-btn:focus-visible { outline: 2px solid var(--d-accent); outline-offset: 2px; }
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body { margin: 0; background: var(--d-bg); color: var(--d-fg);
  font: 14px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
.wrap { max-width: 1100px; margin: 0 auto; padding: 24px 16px 48px; }
header h1 { font-size: 22px; margin: 0; letter-spacing: -.01em; }
.meta { color: var(--d-muted); font-size: 12.5px; margin-top: 2px; }
.tabs { display: flex; gap: 4px; margin: 18px 0 16px; border-bottom: 1px solid var(--d-border); overflow-x: auto; }
.tab { appearance: none; background: none; border: 0; border-bottom: 2px solid transparent; color: var(--d-muted);
  font: inherit; font-weight: 600; padding: 8px 12px; cursor: pointer; white-space: nowrap; }
.tab[aria-selected="true"] { color: var(--d-fg); border-bottom-color: var(--d-accent); }
.note { font-size: 12.5px; color: var(--d-muted); margin: -8px 0 14px; }
.kpis { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-bottom: 16px; }
.kpi { background: var(--d-card); border: 1px solid var(--d-border); border-radius: 12px; padding: 12px 14px; min-width: 0; }
.kpi .k { font-size: 11px; color: var(--d-muted); text-transform: uppercase; letter-spacing: .06em; }
.kpi .v { font-size: 20px; font-weight: 700; margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.kpi .s { font-size: 12px; color: var(--d-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.card { background: var(--d-card); border: 1px solid var(--d-border); border-radius: 12px; padding: 16px; margin-bottom: 16px; min-width: 0; }
.card h2 { font-size: 15px; margin: 0; }
.card .sub { font-size: 12px; color: var(--d-muted); margin: 2px 0 12px; }
.insight { font-size: 13px; color: var(--d-muted); margin: 10px 0 0; }
.panel[hidden] { display: none; }
.split { display: grid; grid-template-columns: minmax(0, 1fr) 300px; gap: 16px; align-items: start; }
.controls { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 12px; }
.search { position: relative; flex: 1 1 220px; min-width: 0; }
.search input { width: 100%; font: inherit; padding: 8px 10px; border-radius: 8px; border: 1px solid var(--d-border);
  background: var(--d-bg); color: var(--d-fg); }
.search input:focus, select:focus, .seg button:focus-visible, .row:focus { outline: 2px solid var(--d-accent); outline-offset: 1px; }
.suggest { position: absolute; z-index: 5; left: 0; right: 0; top: calc(100% + 4px); margin: 0; padding: 4px; list-style: none;
  background: var(--d-card); border: 1px solid var(--d-border); border-radius: 8px; box-shadow: 0 8px 24px rgba(0,0,0,.12); }
.suggest li { padding: 6px 8px; border-radius: 6px; cursor: pointer; display: flex; justify-content: space-between; gap: 8px; }
.suggest li span:last-child { color: var(--d-muted); font-size: 12px; white-space: nowrap; }
.suggest li[aria-selected="true"], .suggest li:hover { background: var(--d-accent-soft); }
.seg { display: inline-flex; border: 1px solid var(--d-border); border-radius: 8px; overflow: hidden; }
.seg button { appearance: none; border: 0; background: none; color: var(--d-muted); font: inherit; font-size: 13px; padding: 6px 10px; cursor: pointer; }
.seg button[aria-pressed="true"] { background: var(--d-accent-soft); color: var(--d-fg); font-weight: 600; }
.toggle { font-size: 13px; color: var(--d-muted); display: inline-flex; gap: 6px; align-items: center; cursor: pointer; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; min-height: 0; }
.chip { appearance: none; font: inherit; font-size: 12px; border: 1px solid var(--d-border); background: var(--d-accent-soft);
  color: var(--d-fg); border-radius: 999px; padding: 3px 10px; cursor: pointer; }
.chip.clear { background: none; color: var(--d-muted); }
svg { display: block; overflow: visible; }
svg text { fill: var(--d-fg); font-size: 12px; }
svg .lab { fill: var(--d-fg); }
svg .val { font-weight: 600; }
svg .sub, svg .muted { fill: var(--d-muted); font-weight: 400; }
.row { cursor: pointer; }
.row.dim rect.bar, .row.dim text { opacity: .5; }
.row:hover rect.hit { fill: var(--d-accent-soft); }
.detail .empty { color: var(--d-muted); font-size: 13px; }
.detail h3 { font-size: 16px; margin: 0; }
.detail .full { color: var(--d-muted); font-size: 12.5px; margin: 2px 0 8px; }
.tag { display: inline-block; font-size: 11px; padding: 2px 8px; border-radius: 999px; background: var(--d-accent-soft); }
.tag.fee { background: var(--d-bar-fee); color: var(--d-muted); }
.stats { display: grid; grid-template-columns: 1fr 1fr; gap: 10px 14px; margin: 12px 0; }
.stats .k { font-size: 11px; color: var(--d-muted); text-transform: uppercase; letter-spacing: .05em; }
.stats .v { font-weight: 700; }
.spark-cap { font-size: 12px; color: var(--d-muted); margin-top: 4px; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th { text-align: left; font-size: 11px; text-transform: uppercase; letter-spacing: .05em; color: var(--d-muted); font-weight: 600;
  padding: 6px 8px; border-bottom: 1px solid var(--d-border); white-space: nowrap; }
th button { appearance: none; background: none; border: 0; padding: 0; font: inherit; color: inherit; cursor: pointer; text-transform: inherit; letter-spacing: inherit; }
th.num, td.num { text-align: right; }
td { padding: 7px 8px; border-bottom: 1px solid var(--d-border); }
tbody tr { cursor: pointer; }
tbody tr:hover { background: var(--d-accent-soft); }
tbody tr.on { background: var(--d-accent-soft); box-shadow: inset 3px 0 0 var(--d-accent); }
td .nm { display: block; max-width: 420px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.more { appearance: none; border: 1px solid var(--d-border); background: none; color: var(--d-fg); font: inherit; font-size: 13px;
  border-radius: 8px; padding: 6px 12px; margin-top: 10px; cursor: pointer; }
select { font: inherit; font-size: 13px; padding: 6px 8px; border-radius: 8px; border: 1px solid var(--d-border); background: var(--d-bg); color: var(--d-fg); }
.legend { display: flex; flex-wrap: wrap; gap: 14px; font-size: 12px; color: var(--d-muted); margin-bottom: 8px; }
.legend i { display: inline-block; width: 16px; height: 3px; border-radius: 2px; vertical-align: middle; margin-right: 6px; }
.link { color: var(--d-accent); font-weight: 600; text-decoration: none; }
#tip { position: fixed; z-index: 20; pointer-events: none; background: #111827; color: #F9FAFB; font-size: 12px; line-height: 1.4;
  padding: 6px 9px; border-radius: 6px; max-width: 320px; box-shadow: 0 6px 18px rgba(0,0,0,.2); }
.table-wrap { overflow-x: auto; }
.ax-y { font-size: 11px; font-weight: 600; color: var(--d-muted); margin: 0 0 4px; }
.ax-x { font-size: 11px; font-weight: 600; color: var(--d-muted); text-align: right; margin: 4px 0 0; }
__INSIGHTS_CSS__
@media (max-width: 860px) {
  .split { grid-template-columns: minmax(0, 1fr); }
  .kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 520px) {
  .wrap { padding: 16px 16px 40px; }
  .hide-sm { display: none; }
  td .nm { max-width: 170px; }
}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="top"><h1>__TITLE__</h1><button type="button" class="theme-btn" id="theme-toggle">☾ Dark mode</button></div>
    <div class="meta" id="meta"></div>
    <div class="meta" id="tut-link"></div>
    <nav class="tabs" role="tablist" aria-label="Sections">
      <button class="tab" role="tab" id="tab-overview" data-tab="overview">Overview</button>
      <button class="tab" role="tab" id="tab-insights" data-tab="insights">Insights</button>
      <button class="tab" role="tab" id="tab-products" data-tab="products">Products</button>
      <button class="tab" role="tab" id="tab-forecast" data-tab="forecast">Forecast</button>
    </nav>
    <div class="note" id="fc-note" hidden></div>
  </header>

  <section class="kpis" id="kpis" aria-label="Key figures"></section>

  <section class="panel" id="panel-overview" role="tabpanel" aria-labelledby="tab-overview">
    <div class="card">
      <h2 id="cat-title"></h2>
      <div class="sub" id="cat-sub"></div>
      <div id="cat-chart-overview"></div>
      <p class="insight" id="insight"></p>
    </div>
    <div id="takeaways"></div>
  </section>

  <section class="panel" id="panel-insights" role="tabpanel" aria-labelledby="tab-insights">
    <p class="lead-note">What the numbers imply, and how sure we can be. Each badge shows the strength of the evidence; open "How this was worked out" under a card for the method. Click a product or type in a chart to explore it.</p>
    <div class="seg ifilter" role="group" aria-label="Insight type" id="ifilter" style="margin-bottom:12px"></div>
    <div class="igrid" id="igrid"></div>
  </section>

  <section class="panel" id="panel-products" role="tabpanel" aria-labelledby="tab-products">
    <div class="chips" id="chips"></div>
    <div class="split">
      <div>
        <div class="card">
          <h2>By category</h2>
          <div class="sub">Click a category to filter the products below</div>
          <div id="cat-chart-products"></div>
        </div>
        <div class="card">
          <div class="controls">
            <div class="search">
              <input id="q" type="search" placeholder="Search products…" autocomplete="off" role="combobox"
                aria-expanded="false" aria-controls="suggest" aria-label="Search products">
              <ul class="suggest" id="suggest" role="listbox" hidden></ul>
            </div>
            <div class="seg" role="group" aria-label="How many products">
              <button data-n="10">Top 10</button><button data-n="20">20</button><button data-n="50">50</button>
            </div>
            <label class="toggle"><input type="checkbox" id="hide-fees"> Hide fees</label>
          </div>
          <h2 id="prod-title"></h2>
          <div class="sub" id="prod-sub"></div>
          <div id="prod-chart"></div>
        </div>
      </div>
      <aside class="card detail" id="detail" aria-live="polite"></aside>
    </div>
    <div class="card">
      <div class="controls" style="justify-content:space-between">
        <h2 style="margin:0">All products by category and class</h2>
        <div style="display:flex;gap:8px;flex-wrap:wrap"><select id="tbl-cat" aria-label="Filter table by category"></select><select id="tbl-class" aria-label="Filter table by ABC class"><option value="all">All classes</option><option value="A">Class A</option><option value="B">Class B</option><option value="C">Class C</option></select></div>
      </div>
      <div class="table-wrap"><table id="tbl"></table></div>
      <button class="more" id="tbl-more"></button>
    </div>
  </section>

  <section class="panel" id="panel-forecast" role="tabpanel" aria-labelledby="tab-forecast">
    <div class="kpis" id="fc-kpis"></div>
    <div class="card">
      <h2 id="fc-title"></h2>
      <div class="sub" id="fc-sub"></div>
      <div class="legend">
        <span><i style="background:var(--d-bar)"></i>Actual daily net sales</span>
        <span><i style="background:var(--d-accent)"></i>30-day moving average</span>
        <span><i style="background:var(--d-orange)"></i>Trend fit</span>
      </div>
      <div id="fc-chart"></div>
      <p class="insight" id="fc-link"></p>
    </div>
  </section>
</div>
<div id="tip" hidden></div>

<script>
const D = __DATA__;
const $ = s => document.querySelector(s);
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const f0 = v => Math.round(v).toLocaleString('en-US');
const f2 = v => v.toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2});
const pct = (v, d = 1) => (v * 100).toFixed(d) + '%';
const clip = (s, k) => s.length > k ? s.slice(0, Math.max(1, k - 1)) + '…' : s;
const MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const dlabel = iso => { const [y, m, d] = iso.split('-'); return `${+d} ${MONTHS[+m - 1]}`; };
const dayISO = i => { const t = new Date(D.range[0] + 'T00:00:00Z'); t.setUTCDate(t.getUTCDate() + i); return t.toISOString().slice(0, 10); };
const RANGE = `${dlabel(D.range[0])} – ${dlabel(D.range[1])} ${D.range[1].slice(0, 4)}`;
const UNIT = __UNIT__;

const P = D.products, C = D.categories, TOTAL = D.total.net;
/* axis titles: y above the chart (left), x below it (right); added right after the chart's <svg> */
function withAxes(html, y, x) {
  const u = t => (t || '').replace('{unit}', UNIT.replace(/\s*\(assumed\)/i, ''));   // '(USD)', not '(USD (assumed))'
  const yl = y ? `<div class="ax-y">${esc(u(y))}</div>` : '';
  const xl = x ? `<div class="ax-x">${esc(u(x))}</div>` : '';
  const i = html.indexOf('</svg>');
  return yl + (i < 0 ? html + xl : html.slice(0, i + 6) + xl + html.slice(i + 6));
}
P.forEach((p, i) => { p.id = i; p.lc = p.n.toLowerCase(); });
const state = { tab: 'overview', sel: null, cat: null, n: 10, hideFees: false, sort: 'v', dir: -1, tcat: 'all', tclass: 'all', tall: false };

/* ---------- tooltip ---------- */
const tip = $('#tip');
function showTip(html, x, y) {
  tip.innerHTML = html; tip.hidden = false;
  const r = tip.getBoundingClientRect();
  tip.style.left = Math.min(x + 14, innerWidth - r.width - 8) + 'px';
  tip.style.top = Math.max(8, y - r.height - 10) + 'px';
}
const hideTip = () => { tip.hidden = true; };
document.addEventListener('mousemove', e => {
  const t = e.target.closest && e.target.closest('[data-tip]');
  if (t) showTip(t.getAttribute('data-tip'), e.clientX, e.clientY);
  else if (!e.target.closest || !e.target.closest('#fc-chart')) hideTip();
});

/* ---------- header + KPIs ---------- */
if (D.journal) $('#tut-link').innerHTML = `New to pandas? <a class="link" href="${encodeURI(D.journal)}">Rebuild this dashboard yourself, step by step →</a>`;
$('#meta').textContent = `${RANGE} · ${D.days} days · ${D.total.rows.toLocaleString('en-US')} rows · source: ${D.source} · amounts in ${UNIT}`;
function kpi(k, v, s, tipText) {
  return `<div class="kpi"${tipText ? ` title="${esc(tipText)}"` : ''}><div class="k">${k}</div><div class="v">${v}</div><div class="s">${s || '&nbsp;'}</div></div>`;
}
const topProduct = P.find(p => !p.fee) || P[0];
$('#kpis').innerHTML =
  kpi('Net sales', f2(TOTAL), UNIT) +
  kpi('Items sold', D.total.items.toLocaleString('en-US'), `${D.total.products.toLocaleString('en-US')} products`) +
  kpi('Largest category', esc(C[0].name), `${pct(C[0].net / TOTAL)} of net sales`, C[0].name) +
  kpi('Top product', esc(topProduct.n), `${f0(topProduct.v)} net`, topProduct.f);

/* ---------- tabs ---------- */
const hasFc = !!D.forecast;
if (!hasFc) {
  $('#tab-forecast').hidden = true;
  const n = $('#fc-note'); n.hidden = false;
  n.textContent = 'Forecast tab hidden: fewer than 45 days of data, which is too few to backtest a forecast.';
}
function setTab(t) {
  if (t === 'forecast' && !hasFc) t = 'overview';
  state.tab = t;
  document.querySelectorAll('.tab').forEach(b => b.setAttribute('aria-selected', String(b.dataset.tab === t)));
  ['overview', 'insights', 'products', 'forecast'].forEach(id => { $('#panel-' + id).hidden = id !== t; });
  try { localStorage.setItem('ta-tab', t); } catch (e) {}
  renderAll();
}
document.querySelectorAll('.tab').forEach(b => b.addEventListener('click', () => setTab(b.dataset.tab)));

/* ---------- category chart (used on Overview and Products) ---------- */
function catChart(el) {
  const W = Math.max(280, el.clientWidth), rowH = 32;
  const labW = Math.min(200, Math.round(W * 0.38)), valW = 118, barMax = Math.max(30, W - labW - valW);
  const selCat = state.sel != null ? P[state.sel].c : null;
  const focus = state.cat != null ? state.cat : selCat;
  let s = `<svg width="${W}" height="${C.length * rowH}" viewBox="0 0 ${W} ${C.length * rowH}" role="img" aria-label="Net sales by category">`;
  C.forEach((c, i) => {
    const y = i * rowH, w = Math.max(2, c.net / C[0].net * barMax);
    const on = focus === i || (focus == null && i === 0);
    const dim = focus != null && focus !== i;
    const t = `<b>${esc(c.name)}</b><br>${f2(c.net)} net · ${pct(c.net / TOTAL)}<br>${c.items.toLocaleString('en-US')} items · ${c.products} products`;
    s += `<g class="row${dim ? ' dim' : ''}" data-cat="${i}" tabindex="0" role="button" aria-label="${esc(c.name)}, ${f0(c.net)} net" data-tip="${esc(t)}">
      <rect class="hit" x="0" y="${y}" width="${W}" height="${rowH}" rx="6" fill="transparent"/>
      <text class="lab" x="${labW - 10}" y="${y + rowH / 2}" text-anchor="end" dominant-baseline="central">${esc(clip(c.name, Math.floor(labW / 6.8)))}</text>
      <rect class="bar" x="${labW}" y="${y + 7}" width="${w}" height="${rowH - 14}" rx="3" fill="${on ? 'var(--d-accent)' : 'var(--d-bar)'}"/>
      <text class="val" x="${labW + w + 8}" y="${y + rowH / 2}" dominant-baseline="central">${f0(c.net)}<tspan class="sub" dx="6">${pct(c.net / TOTAL)}</tspan></text></g>`;
  });
  el.innerHTML = withAxes(s + '</svg>', 'Product type', 'Net sales ({unit}) and share of all sales →');
  el.querySelectorAll('[data-cat]').forEach(g => {
    const go = () => { const i = +g.dataset.cat; state.cat = state.cat === i ? null : i; state.tall = false; if (state.tab !== 'products') setTab('products'); else renderAll(); };
    g.addEventListener('click', go);
    g.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } });
  });
}

/* ---------- product chart ---------- */
function visible() {
  const list = P.filter(p => (state.cat == null || p.c === state.cat) && !(state.hideFees && p.fee));
  const top = list.slice(0, state.n);
  const extra = state.sel != null && !top.includes(P[state.sel]) ? P[state.sel] : null;
  return { list, top, extra };
}
function prodChart(el) {
  const { list, top, extra } = visible();
  const W = Math.max(280, el.clientWidth), rowH = 26, gap = extra ? 34 : 0;
  const labW = Math.min(270, Math.round(W * 0.44)), valW = 96, barMax = Math.max(30, W - labW - valW);
  const max = Math.max(...top.map(p => p.v), extra ? extra.v : 0, 1);
  const H = top.length * rowH + gap + (extra ? rowH : 0);
  const sum = top.reduce((a, p) => a + p.v, 0), base = list.reduce((a, p) => a + p.v, 0);
  const scope = state.cat != null ? C[state.cat].name : null;
  $('#prod-title').textContent = top.length
    ? `Top ${top.length} ${scope ? 'in ' + scope : 'products'} bring in ${pct(sum / (base || 1), 0)} of ${scope ? 'the category' : 'net sales'}`
    : 'No products match these filters';
  $('#prod-sub').textContent = `Net sales, ${UNIT} · ${RANGE} · click a bar for details`;
  const row = (p, y, rank) => {
    const sel = state.sel === p.id, dim = state.sel != null && !sel;
    const w = Math.max(2, p.v / max * barMax);
    const fill = sel ? 'var(--d-accent)' : p.fee ? 'var(--d-bar-fee)' : 'var(--d-bar)';
    const t = `<b>${esc(p.n)}</b>${p.fee ? ' · fee' : ''}<br><span dir="auto">${esc(p.f)}</span><br>${f2(p.v)} net · ${p.u.toLocaleString('en-US')} units · rank #${p.id + 1}${p.a ? ' · Class ' + p.a : ''}`;
    return `<g class="row${dim ? ' dim' : ''}" data-p="${p.id}" tabindex="0" role="button" aria-pressed="${sel}" aria-label="${esc(p.n)}, ${f0(p.v)} net" data-tip="${esc(t)}">
      <rect class="hit" x="0" y="${y}" width="${W}" height="${rowH}" rx="5" fill="transparent"/>
      <text class="lab" x="${labW - 10}" y="${y + rowH / 2}" text-anchor="end" dominant-baseline="central"${sel ? ' font-weight="700"' : ''}>${esc(clip(p.n, Math.floor(labW / 6.6)))}</text>
      <rect class="bar" x="${labW}" y="${y + 5}" width="${w}" height="${rowH - 10}" rx="3" fill="${fill}"/>
      <text class="val" x="${labW + w + 8}" y="${y + rowH / 2}" dominant-baseline="central">${f0(p.v)}<tspan class="sub" dx="6">${p.fee ? 'fee' : 'Class ' + p.a}</tspan></text></g>`;
  };
  let s = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Top products by net sales">`;
  top.forEach((p, i) => { s += row(p, i * rowH, i + 1); });
  if (extra) {
    const y = top.length * rowH + 10;
    s += `<line x1="0" x2="${W}" y1="${y}" y2="${y}" stroke="var(--d-border)" stroke-dasharray="4 4"/>
      <text class="muted" x="0" y="${y + 15}" font-size="11">Selected · rank #${extra.id + 1} overall${state.cat != null && extra.c !== state.cat ? ' · outside this category' : ''}</text>`;
    s += row(extra, top.length * rowH + gap);
  }
  el.innerHTML = withAxes(s + '</svg>', 'Product (ranked by net sales)', 'Net sales over the whole period ({unit}) →');
  el.querySelectorAll('[data-p]').forEach(g => {
    const go = () => select(+g.dataset.p, true);
    g.addEventListener('click', go);
    g.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } });
  });
}

/* ---------- detail card + sparkline ---------- */
function detail() {
  const el = $('#detail');
  if (state.sel == null) {
    el.innerHTML = `<h2>Product details</h2><p class="empty">Search for a product, or click a bar or a table row, to see its details here.</p>`;
    return;
  }
  const p = P[state.sel];
  const vals = new Array(D.days).fill(0);
  p.d.forEach(([i, v]) => { vals[i] += v; });
  const W = Math.max(220, el.clientWidth - 32), H = 64;
  const mx = Math.max(...vals, 1), mn = Math.min(0, ...vals);
  const x = i => i / (D.days - 1) * W, y = v => H - 4 - (v - mn) / (mx - mn || 1) * (H - 10);
  const pts = vals.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(' ');
  const pk = vals.indexOf(Math.max(...vals));
  const spark = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Daily net sales for ${esc(p.n)}">
    <line x1="0" x2="${W}" y1="${y(0)}" y2="${y(0)}" stroke="var(--d-border)"/>
    <polyline points="${pts}" fill="none" stroke="var(--d-accent)" stroke-width="1.5" stroke-linejoin="round"/>
    <circle cx="${x(pk)}" cy="${y(vals[pk])}" r="3" fill="var(--d-accent)"/></svg>`;
  const daysSold = vals.filter(v => v !== 0).length;
  el.innerHTML = `<h3>${esc(p.n)}</h3>
    <div class="full" dir="auto">${esc(p.f)}</div>
    <span class="tag">${esc(C[p.c].name)}</span>${p.fee ? ' <span class="tag fee">fee / service: no ABC class</span>' : ` <span class="tag cls-${p.a}">Class ${p.a}</span>`}
    <div class="stats">
      <div><div class="k">Net sales</div><div class="v">${f2(p.v)}</div></div>
      <div><div class="k">Units</div><div class="v">${p.u.toLocaleString('en-US')}</div></div>
      <div><div class="k">Share of total</div><div class="v">${pct(p.v / TOTAL, 2)}</div></div>
      <div><div class="k">Rank</div><div class="v">#${p.id + 1} of ${P.length.toLocaleString('en-US')}</div></div>
      <div><div class="k">Avg price</div><div class="v">${p.u ? f2(p.v / p.u) : '–'}</div></div>
      <div><div class="k">Days sold</div><div class="v">${daysSold} of ${D.days}</div></div>
    </div>
    ${withAxes(spark, '↑ Net sales per day', 'Date, ' + RANGE + ' →')}
    <div class="spark-cap">Daily net sales · peak ${f0(vals[pk])} on ${dlabel(dayISO(pk))}</div>${inferenceHTML(p, vals)}`;
}

/* ---------- chips ---------- */
function chips() {
  const out = [];
  if (state.cat != null) out.push(`<button class="chip" data-x="cat">Category: ${esc(C[state.cat].name)} ×</button>`);
  if (state.sel != null) out.push(`<button class="chip" data-x="sel">Product: ${esc(clip(P[state.sel].n, 34))} ×</button>`);
  if (out.length) out.push(`<button class="chip clear" data-x="all">Clear all (Esc)</button>`);
  const el = $('#chips'); el.innerHTML = out.join('');
  el.querySelectorAll('[data-x]').forEach(b => b.addEventListener('click', () => {
    const x = b.dataset.x;
    if (x === 'cat' || x === 'all') state.cat = null;
    if (x === 'sel' || x === 'all') state.sel = null;
    renderAll();
  }));
}

/* ---------- table ---------- */
const tc = $('#tbl-cat');
tc.innerHTML = `<option value="all">All categories</option>` + C.map((c, i) => `<option value="${i}">${esc(c.name)}</option>`).join('');
tc.addEventListener('change', () => { state.tcat = tc.value; state.tall = false; table(); });
$('#tbl-class').addEventListener('change', e => { state.tclass = e.target.value; state.tall = false; table(); });
const clsTag = p => p.a ? `<span class="tag cls-${p.a}" title="ABC class ${p.a}">${p.a}</span>` : '<span class="tag fee">fee</span>';
function table() {
  let rows = P.filter(p => (state.tcat === 'all' || p.c === +state.tcat) && (state.tclass === 'all' || p.a === state.tclass) && !(state.hideFees && p.fee));
  const k = state.sort, dir = state.dir;
  rows = rows.slice().sort((a, b) => k === 'n' ? dir * a.n.localeCompare(b.n) : k === 'c' ? dir * C[a.c].name.localeCompare(C[b.c].name) || b.v - a.v : k === 'a' ? dir * (a.a || 'Z').localeCompare(b.a || 'Z') || b.v - a.v : dir * (a[k] - b[k]));
  const shown = state.tall ? rows : rows.slice(0, 15);
  const base = state.tcat === 'all' ? TOTAL : C[+state.tcat].net;
  const th = (key, label, cls = '') => `<th class="${cls}" aria-sort="${state.sort === key ? (state.dir > 0 ? 'ascending' : 'descending') : 'none'}"><button data-k="${key}">${label}${state.sort === key ? (state.dir > 0 ? ' ▲' : ' ▼') : ''}</button></th>`;
  $('#tbl').innerHTML = `<thead><tr>${th('n', 'Product')}${th('a', 'Class')}${th('c', 'Category', 'hide-sm')}${th('v', 'Net sales', 'num')}${th('u', 'Units', 'num hide-sm')}<th class="num">Share</th></tr></thead><tbody>` +
    shown.map(p => `<tr data-p="${p.id}" class="${state.sel === p.id ? 'on' : ''}" title="${esc(p.f)}">
      <td><span class="nm">${esc(p.n)}</span></td><td>${clsTag(p)}</td>
      <td class="hide-sm">${esc(C[p.c].name)}</td><td class="num">${f2(p.v)}</td>
      <td class="num hide-sm">${p.u.toLocaleString('en-US')}</td><td class="num">${pct(p.v / base)}</td></tr>`).join('') + '</tbody>';
  $('#tbl').querySelectorAll('th button').forEach(b => b.addEventListener('click', () => {
    const key = b.dataset.k;
    if (state.sort === key) state.dir = -state.dir; else { state.sort = key; state.dir = key === 'n' || key === 'c' ? 1 : -1; }
    table();
  }));
  $('#tbl').querySelectorAll('tbody tr').forEach(tr => tr.addEventListener('click', () => select(+tr.dataset.p, true)));
  const more = $('#tbl-more');
  more.hidden = rows.length <= 15;
  more.textContent = state.tall ? 'Show top 15' : `Show all ${rows.length.toLocaleString('en-US')}`;
}
$('#tbl-more').addEventListener('click', () => { state.tall = !state.tall; table(); });

/* ---------- search ---------- */
const q = $('#q'), sug = $('#suggest');
let matches = [], active = -1;
function openSuggest() {
  const t = q.value.trim().toLowerCase();
  if (!t) { closeSuggest(); return; }
  const starts = [], has = [];
  for (const p of P) { if (p.lc.startsWith(t)) starts.push(p); else if (p.lc.includes(t)) has.push(p); if (starts.length >= 8) break; }
  matches = starts.concat(has).slice(0, 8); active = matches.length ? 0 : -1;
  sug.innerHTML = matches.length
    ? matches.map((p, i) => `<li role="option" id="opt-${i}" data-p="${p.id}" aria-selected="${i === active}"><span>${esc(clip(p.n, 48))}</span><span>${f0(p.v)}</span></li>`).join('')
    : `<li aria-disabled="true"><span>No products match “${esc(q.value)}”</span></li>`;
  sug.hidden = false; q.setAttribute('aria-expanded', 'true');
  sug.querySelectorAll('li[data-p]').forEach(li => li.addEventListener('mousedown', e => { e.preventDefault(); pick(+li.dataset.p); }));
}
function closeSuggest() { sug.hidden = true; q.setAttribute('aria-expanded', 'false'); matches = []; active = -1; }
function pick(id) { q.value = ''; closeSuggest(); select(id, false); }
q.addEventListener('input', openSuggest);
q.addEventListener('blur', () => setTimeout(closeSuggest, 100));
q.addEventListener('keydown', e => {
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    if (!matches.length) return; e.preventDefault();
    active = (active + (e.key === 'ArrowDown' ? 1 : -1) + matches.length) % matches.length;
    sug.querySelectorAll('li').forEach((li, i) => li.setAttribute('aria-selected', String(i === active)));
    q.setAttribute('aria-activedescendant', 'opt-' + active);
  } else if (e.key === 'Enter' && active >= 0) { e.preventDefault(); pick(matches[active].id); }
});

/* ---------- controls ---------- */
document.querySelectorAll('.seg button').forEach(b => b.addEventListener('click', () => { state.n = +b.dataset.n; renderAll(); }));
$('#hide-fees').addEventListener('change', e => { state.hideFees = e.target.checked; renderAll(); });
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') { if (!sug.hidden) { closeSuggest(); return; } state.sel = null; state.cat = null; renderAll(); }
});
function select(id, toggle) {
  state.sel = toggle && state.sel === id ? null : id;
  if (state.tab !== 'products') setTab('products'); else renderAll();
}

/* ---------- forecast ---------- */
function forecast() {
  if (!hasFc) return;
  const F = D.forecast, n = F.dates.length;
  const better = F.ma_mae <= F.trend_mae ? 'moving average' : 'trend fit';
  $('#fc-title').textContent = `The ${better} is the better baseline: it misses by ${f0(Math.min(F.ma_mae, F.trend_mae))} a day on average`;
  $('#fc-sub').textContent = `Backtest of daily net sales, ${dlabel(F.dates[0])} – ${dlabel(F.dates[n - 1])} · ${UNIT} · the average day is ${f0(D.total.net / D.days)}`;
  $('#fc-kpis').innerHTML =
    kpi('Moving-avg error', f0(F.ma_mae), 'mean absolute error / day') +
    kpi('Trend-fit error', f0(F.trend_mae), 'mean absolute error / day') +
    kpi('Next 90 days · naive', f0(F.naive_90d_total), `${f0(F.last30_mean)} a day`) +
    kpi('Next 90 days · trend', f0(F.trend_90d_total), `${(d => (d >= 0 ? '+' : '−') + Math.abs(d).toFixed(0))((F.trend_90d_total / F.naive_90d_total - 1) * 100)}% vs naive`);
  $('#fc-link').innerHTML = D.journal
    ? `Learn to rebuild every number on this dashboard with pandas and matplotlib: <a class="link" href="${encodeURI(D.journal)}">open the step-by-step tutorial →</a>`
    : '';
  const el = $('#fc-chart');
  const W = Math.max(280, el.clientWidth), H = W < 500 ? 220 : 280, L = 40, B = 24, T = 8;
  const all = F.actuals.concat(F.ma_preds, F.trend_preds);
  const ymax = Math.max(...all) * 1.08, ymin = Math.min(0, ...all);
  const x = i => L + i / (n - 1) * (W - L - 8), y = v => T + (H - T - B) * (1 - (v - ymin) / (ymax - ymin));
  const step = niceStep(ymax, 4);
  let s = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Actual daily net sales against the two baselines">`;
  for (let v = 0; v <= ymax; v += step) s += `<line x1="${L}" x2="${W - 8}" y1="${y(v)}" y2="${y(v)}" stroke="var(--d-border)"/><text class="muted" x="${L - 6}" y="${y(v)}" text-anchor="end" dominant-baseline="central" font-size="11">${kfmt(v)}</text>`;
  const every = W < 500 ? 21 : 14;
  for (let i = 0; i < n; i += every) s += `<text class="muted" x="${x(i)}" y="${H - 6}" text-anchor="middle" font-size="11">${dlabel(F.dates[i])}</text>`;
  const line = (arr, stroke, w, dash) => `<polyline points="${arr.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(' ')}" fill="none" stroke="${stroke}" stroke-width="${w}" stroke-linejoin="round"${dash ? ` stroke-dasharray="${dash}"` : ''}/>`;
  s += line(F.actuals, 'var(--d-bar)', 1.3) + line(F.trend_preds, 'var(--d-orange)', 2, '5 4') + line(F.ma_preds, 'var(--d-accent)', 2.2);
  F.actuals.map((v, i) => [v, i]).filter(([v]) => D.insights && v > D.insights.fence).sort((a, b) => b[0] - a[0]).slice(0, 2).forEach(([v, i]) => {  // label only real bulk-order days
    const right = x(i) < W - 120;
    s += `<text class="muted" x="${x(i) + (right ? 6 : -6)}" y="${y(v) + 4}" text-anchor="${right ? 'start' : 'end'}" font-size="11">Bulk order · ${dlabel(F.dates[i])} · ${f0(v)}</text>`;
  });
  s += `<line id="fc-guide" x1="0" x2="0" y1="${T}" y2="${H - B}" stroke="var(--d-muted)" stroke-dasharray="3 3" visibility="hidden"/>
    <rect id="fc-hit" x="${L}" y="${T}" width="${W - L - 8}" height="${H - T - B}" fill="transparent"/></svg>`;
  el.innerHTML = withAxes(s, '↑ Net sales per day ({unit})', 'Date →');
  const hit = el.querySelector('#fc-hit'), guide = el.querySelector('#fc-guide');
  hit.addEventListener('mousemove', e => {
    const r = hit.getBoundingClientRect();
    const i = Math.max(0, Math.min(n - 1, Math.round((e.clientX - r.left) / r.width * (n - 1))));
    guide.setAttribute('x1', x(i)); guide.setAttribute('x2', x(i)); guide.setAttribute('visibility', 'visible');
    showTip(`<b>${dlabel(F.dates[i])}</b><br>Actual ${f0(F.actuals[i])}<br>Moving avg ${f0(F.ma_preds[i])}<br>Trend ${f0(F.trend_preds[i])}`, e.clientX, e.clientY);
  });
  hit.addEventListener('mouseleave', () => { guide.setAttribute('visibility', 'hidden'); hideTip(); });
}

__INSIGHTS_JS__

/* ---------- light / dark toggle ---------- */
const themeBtn = $('#theme-toggle');
const isDark = () => (document.documentElement.dataset.theme
  || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')) === 'dark';
function paintThemeBtn() {
  const d = isDark();
  themeBtn.textContent = d ? '☀ Light mode' : '☾ Dark mode';
  themeBtn.setAttribute('aria-label', d ? 'Switch to light mode' : 'Switch to dark mode');
}
themeBtn.addEventListener('click', () => {
  const t = isDark() ? 'light' : 'dark';
  document.documentElement.dataset.theme = t;   // an explicit choice uses fixed colours, overriding the system/Hermes theme
  try { localStorage.setItem('ta-theme', t); } catch (e) {}
  paintThemeBtn();
});
paintThemeBtn();

/* ---------- render ---------- */
function renderAll() {
  hideTip();
  document.querySelectorAll('.seg button').forEach(b => b.setAttribute('aria-pressed', String(+b.dataset.n === state.n)));
  if (state.tab === 'overview') {
    $('#cat-title').textContent = `${C[0].name} brings in ${pct(C[0].net / TOTAL, 0)} of net sales`;
    $('#cat-sub').textContent = `Net sales by category, ${UNIT} · ${RANGE} · click a category to explore its products`;
    catChart($('#cat-chart-overview'));
    const top10 = P.slice(0, 10).reduce((a, p) => a + p.v, 0);
    const goods = P.filter(p => !p.fee), n80 = goods.filter(p => p.a === 'A').length;  // same rule as the ABC card: class A, fees left out
    $('#insight').textContent = `${C[0].name} and ${C[1].name} together make ${pct((C[0].net + C[1].net) / TOTAL, 0)} of sales. ` +
      `The top 10 products bring in only ${pct(top10 / TOTAL, 0)}; it takes ${n80.toLocaleString('en-US')} of ${goods.length.toLocaleString('en-US')} products (fees left out) to reach 80% of product sales.`;
    takeaways();
  } else if (state.tab === 'insights') {
    insightsTab();
  } else if (state.tab === 'products') {
    chips(); catChart($('#cat-chart-products')); prodChart($('#prod-chart')); detail(); table();
  } else forecast();
}
let rt; addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(renderAll, 120); });
let saved = 'overview'; try { saved = localStorage.getItem('ta-tab') || 'overview'; } catch (e) {}
setTab(saved);
</script>
</body>
</html>
'''


def main():
    global SALES, FORECAST, JOURNAL, OUT, FEE_PATTERNS
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data', default=str(SALES), help='cleaned CSV (Day, Product title, Net sales, Net items sold, Category)')
    ap.add_argument('--out', default=str(OUT), help='HTML file to write')
    ap.add_argument('--forecast', default=str(FORECAST), help='optional forecast_data.json; computed if missing')
    ap.add_argument('--journal', default=str(JOURNAL), help='optional tutorial page to link to')
    ap.add_argument('--title', default='Sales Dashboard')
    ap.add_argument('--currency', default='currency', help='unit label shown on charts, e.g. "USD" or "EUR (assumed)"')
    ap.add_argument('--fees', default=','.join(FEE_PATTERNS), help='comma-separated words that mark fee/service lines')
    args = ap.parse_args()
    SALES, OUT, FORECAST, JOURNAL = Path(args.data), Path(args.out), Path(args.forecast), Path(args.journal)
    FEE_PATTERNS = [w.strip().lower() for w in args.fees.split(',') if w.strip()]
    data = build_payload()
    blob = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    page = (TEMPLATE.replace('__INSIGHTS_CSS__', INSIGHTS_CSS).replace('__INSIGHTS_JS__', INSIGHTS_JS)
            .replace('__TITLE__', html_escape(args.title)).replace('__UNIT__', json.dumps(args.currency)))
    OUT.write_text(page.replace('__DATA__', blob), encoding='utf-8')
    t = data['total']
    print(f"wrote {OUT.name}: {t['products']} products, net {t['net']:,.2f}, items {t['items']:,}, "
          f"forecast {'yes' if data['forecast'] else 'missing'}")


if __name__ == '__main__':
    main()
