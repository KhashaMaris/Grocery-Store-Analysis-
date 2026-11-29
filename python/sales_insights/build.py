"""Build the analysis dashboard: one self-contained HTML page with SVG charts, statistical
insight cards and descriptive statistics.

Input: a cleaned CSV with columns  Day, Product title, Net sales, Net items sold, Category
(`python -m sales_insights prepare` makes one from almost any sales export).

    python -m sales_insights build --data cleaned.csv --out dashboard.html --title "Sales Dashboard" --currency "USD"

The page is assembled from templates/ (dashboard.html, .css, .js and the insight cards' insights.css, .js)
with the data embedded as JSON, so it opens offline with a double-click.
"""
import json
import re
from pathlib import Path

import pandas as pd

from .forecast import KEYS as FORECAST_KEYS
from .forecast import compute_forecast
from .insights import build_insights
from .rules import DEFAULT_RULES, Categoriser

TEMPLATES = Path(__file__).resolve().parent / 'templates'

# Unicode blocks for right-to-left scripts and their presentation forms
RTL = re.compile('[' + chr(0x0590) + '-' + chr(0x08FF) + chr(0xFB1D) + '-' + chr(0xFDFF) + chr(0xFE70) + '-' + chr(0xFEFF) + ']')


def html_escape(t) -> str:
    return str(t).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def display_name(title) -> str:
    """Short display name for a bilingual title: the part before any right-to-left script, without trailing dots."""
    t = RTL.split(str(title))[0]
    t = re.sub(r'\s+', ' ', t).strip(' .-')
    return t or str(title).strip()


def build_payload(data_path: Path, forecast_path: Path | None = None, journal_path: Path | None = None,
                  extra_fee_words=(), rules=DEFAULT_RULES) -> dict:
    """Everything the page needs, as one JSON-ready dict."""
    df = pd.read_csv(data_path)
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
    series = {}
    for (title, day), v in df.groupby(['Product title', 'Day'])['Net sales'].sum().items():
        series.setdefault(title, []).append([day_idx[day], round(float(v), 2)])

    categoriser = Categoriser.from_file(rules)
    fee_titles = {t for t, row in prods.iterrows() if categoriser.is_fee(t, row['category'], extra_fee_words)}
    insights = build_insights(df, days, prods, fee_titles, display_name)
    abc = insights.pop('abc')

    products = [{
        'n': display_name(t), 'f': t, 'c': cat_index[r['category']],
        'v': round(float(r['net']), 2), 'u': int(r['items']),
        'fee': t in fee_titles, 'a': abc.get(t), 'd': series.get(t, []),
    } for t, r in prods.iterrows()]

    forecast = None
    if forecast_path and Path(forecast_path).exists():  # a precomputed backtest, if one was given
        fd = json.loads(Path(forecast_path).read_text(encoding='utf-8'))
        if all(k in fd for k in FORECAST_KEYS):
            forecast = {k: fd[k] for k in FORECAST_KEYS}
    if forecast is None:
        forecast = compute_forecast(df.groupby('Day')['Net sales'].sum().reindex(days, fill_value=0))

    return {
        'total': {'net': round(float(df['Net sales'].sum()), 2), 'items': int(df['Net items sold'].sum()),
                  'rows': int(len(df)), 'products': int(len(prods))},
        'range': [str(days[0].date()), str(days[-1].date())],
        'days': len(days),
        'categories': [{'name': c, 'net': round(float(r['net']), 2), 'items': int(r['items']), 'products': int(r['products'])}
                       for c, r in cats.iterrows()],
        'products': products,
        'forecast': forecast,
        'insights': insights,
        'journal': Path(journal_path).name if journal_path and Path(journal_path).exists() else None,
        'source': Path(data_path).name,
    }


def render_page(payload: dict, title: str, currency: str) -> str:
    """Fill the templates. The data goes in last, so nothing inside it is ever treated as a placeholder."""
    read = lambda name: (TEMPLATES / name).read_text(encoding='utf-8')
    css = read('dashboard.css').replace('/* @insert insights.css */', read('insights.css'))
    js = read('dashboard.js').replace('/* @insert insights.js */', read('insights.js'))
    blob = json.dumps(payload, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    return (read('dashboard.html')
            .replace('__CSS__', css)
            .replace('__JS__', js)
            .replace('__TITLE__', html_escape(title))
            .replace('__UNIT__', json.dumps(currency))
            .replace('__DATA__', blob))


def add_arguments(ap):
    ap.add_argument('--data', default='cleaned.csv', help='cleaned CSV (Day, Product title, Net sales, Net items sold, Category)')
    ap.add_argument('--out', default='dashboard.html', help='HTML file to write')
    ap.add_argument('--forecast', default=None, help='optional precomputed backtest JSON; computed when missing')
    ap.add_argument('--journal', default=None, help='optional tutorial page to link to from the header')
    ap.add_argument('--title', default='Sales Dashboard')
    ap.add_argument('--currency', default='currency', help='unit label shown on charts, e.g. "USD" or "EUR (assumed)"')
    ap.add_argument('--fees', default='', help='extra comma-separated words that mark fee/service lines, on top of the rules file')
    ap.add_argument('--rules', default=str(DEFAULT_RULES), help='product type rules (JSON)')


def run(args):
    extra = [w.strip().lower() for w in args.fees.split(',') if w.strip()]
    payload = build_payload(Path(args.data), args.forecast, args.journal, extra, args.rules)
    out = Path(args.out)
    out.write_text(render_page(payload, args.title, args.currency), encoding='utf-8')
    t = payload['total']
    print(f"Wrote {out.name}: {t['products']} products, net {t['net']:,.2f}, items {t['items']:,}, "
          f"forecast {'yes' if payload['forecast'] else 'not enough days'}")
