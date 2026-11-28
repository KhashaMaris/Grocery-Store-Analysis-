"""Clean almost any sales export (CSV or Excel) into the standard dashboard table.

Output columns: Day, Product title, Net sales, Net items sold, Category
(one row per product per day), plus cleaning_report.md describing every fix.

    uv run --with pandas --with openpyxl python prepare_data.py "Sales export.xlsx" --out cleaned.csv
    # options: --sheet "Sheet1"  --map "Day=Order Date,Net sales=Amount"  --rules my_rules.json
    #          --dayfirst / --monthfirst  --keep-duplicates

What it does automatically
* finds the header row (exports often start with title lines) and matches column names by synonyms
* parses numbers written as "1.234,50", "(12.00)", "USD 1,200" or "15%", and dates in common formats
* drops blank rows, total/subtotal rows and exact duplicate rows (reported, not silent)
* computes net sales from price x quantity, or gross - discounts - returns, when there is no net column
* uses the file's category column if it is mostly filled, otherwise keyword rules (category_rules.json)
* sums to one row per product per day, so every export ends up the same shape
"""
import argparse
import json
import re
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
DEFAULT_RULES = HERE / 'category_rules.json'

SYNONYMS = {
    'Day': ['day', 'date', 'order date', 'sale date', 'sales date', 'transaction date', 'invoice date', 'created at',
            'created', 'datetime', 'timestamp', 'datum', 'order day'],
    'Product title': ['product title', 'product', 'product name', 'item', 'item name', 'description', 'title',
                      'sku name', 'article', 'artikel', 'name', 'lineitem name', 'variant name'],
    'Net sales': ['net sales', 'net revenue', 'net amount', 'net', 'sales', 'revenue', 'total sales', 'amount',
                  'total', 'line total', 'subtotal', 'omzet', 'turnover'],
    'Net items sold': ['net items sold', 'quantity', 'qty', 'units', 'units sold', 'items sold', 'items', 'count',
                       'lineitem quantity', 'aantal'],
    'Category': ['category', 'product type', 'type', 'department', 'group', 'product category', 'categorie',
                 'collection'],
    'Gross sales': ['gross sales', 'gross', 'gross revenue', 'gross amount'],
    'Discounts': ['discounts', 'discount', 'discount amount', 'korting'],
    'Returns': ['returns', 'refunds', 'return amount', 'refund'],
    'Price': ['price', 'unit price', 'lineitem price', 'selling price', 'prijs'],
}
REQUIRED = ['Day', 'Product title']
TOTAL_ROW = re.compile(r'^\s*(grand\s+)?(sub\s*)?total\b|^\s*totaal\b', re.I)


def norm(s):
    return re.sub(r'[^a-z0-9 ]', ' ', str(s).lower()).split() and ' '.join(re.sub(r'[^a-z0-9 ]', ' ', str(s).lower()).split())


def read_any(path, sheet):
    """Read CSV/Excel with no header, so the real header row can be located."""
    if path.suffix.lower() in ('.xlsx', '.xlsm', '.xls'):
        book = pd.read_excel(path, sheet_name=None if sheet is None else sheet, header=None, dtype=object)
        if isinstance(book, dict):  # no sheet given: take the sheet with the most filled cells
            sheet, raw = max(book.items(), key=lambda kv: kv[1].notna().sum().sum())
            return raw, f'sheet "{sheet}" (largest of {len(book)})'
        return book, f'sheet "{sheet}"'
    for enc in ('utf-8-sig', 'cp1252', 'latin-1'):
        try:
            raw = pd.read_csv(path, header=None, dtype=object, sep=None, engine='python', encoding=enc)
            return raw, f'CSV, encoding {enc}'
        except UnicodeDecodeError:
            continue
    sys.exit(f'Could not read {path}')


def find_header(raw):
    """The header is the row (among the first 30) whose cells match the most known column names."""
    known = {norm(w) for words in SYNONYMS.values() for w in words}
    best, best_hits = 0, -1
    for i in range(min(30, len(raw))):
        hits = sum(norm(v) in known for v in raw.iloc[i] if pd.notna(v))
        if hits > best_hits:
            best, best_hits = i, hits
    return best


def map_columns(columns, overrides):
    found, used = {}, set()
    for target, source in overrides.items():
        match = [c for c in columns if norm(c) == norm(source)]
        if not match:
            sys.exit(f'--map: column "{source}" not found. Columns are: {list(columns)}')
        found[target] = match[0]
        used.add(match[0])
    for target, words in SYNONYMS.items():  # exact synonym matches first, in priority order
        if target in found:
            continue
        for w in words:
            match = [c for c in columns if c not in used and norm(c) == norm(w)]
            if match:
                found[target] = match[0]
                used.add(match[0])
                break
    return found


def to_number(series):
    """'1.234,50' / '1,234.50' / '(12.00)' / 'USD 1,200' / '15%' -> float."""
    s = series.astype(str).str.strip()
    s = s.where(~s.str.lower().isin(['', 'nan', 'none', 'null', '-', '—']), None)
    neg = s.str.match(r'^\(.*\)$', na=False)
    s = s.str.replace(r'[^\d,.\-]', '', regex=True)
    comma_dec = s.str.contains(r',\d{1,2}$', na=False) & ~s.str.contains(r'\.\d{1,2}$', na=False)
    s = s.where(~comma_dec, s.str.replace('.', '', regex=False).str.replace(',', '.', regex=False))
    s = s.where(comma_dec, s.str.replace(',', '', regex=False))
    out = pd.to_numeric(s, errors='coerce')
    return out.where(~neg, -out.abs())


def to_date(series, dayfirst):
    if pd.api.types.is_datetime64_any_dtype(series):
        return pd.to_datetime(series).dt.normalize(), 'already dates'
    def parse(df_):
        return pd.to_datetime(series, errors='coerce', dayfirst=df_, format='mixed')
    if dayfirst is not None:
        return parse(dayfirst).dt.normalize(), 'day first' if dayfirst else 'month first'
    a, b = parse(False), parse(True)  # pick the reading with fewer failures and fewer future dates
    now = pd.Timestamp.now()
    score = lambda d: d.isna().sum() * 10 + (d > now).sum()
    best, how = (a, 'month first') if score(a) <= score(b) else (b, 'day first')
    return best.dt.normalize(), how


def categorise(titles, rules_path):
    rules = json.loads(Path(rules_path).read_text(encoding='utf-8'))
    # "word-start" (default): a keyword must begin a word, so "cola" does not match inside "chocolate";
    # "substring": match anywhere (the older, looser behaviour)
    loose = rules.get('match', 'word-start') == 'substring'
    compiled = [(cat, [re.compile(('' if loose else r'(?<![a-z0-9])') + re.escape(w.lower())) for w in words])
                for cat, words in rules['rules']]
    def pick(t):
        s = str(t).lower()
        for cat, pats in compiled:
            if any(pt.search(s) for pt in pats):
                return cat
        return rules.get('default', 'Other')
    return titles.map(pick)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('file')
    ap.add_argument('--out', default='cleaned.csv')
    ap.add_argument('--report', default=None, help='default: cleaning_report.md next to --out')
    ap.add_argument('--sheet', default=None)
    ap.add_argument('--map', default='', help='force a mapping, e.g. "Day=Order Date,Net sales=Amount"')
    ap.add_argument('--rules', default=str(DEFAULT_RULES), help='category keyword rules (JSON)')
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--dayfirst', action='store_const', const=True, dest='dayfirst')
    g.add_argument('--monthfirst', action='store_const', const=False, dest='dayfirst')
    ap.add_argument('--keep-duplicates', action='store_true')
    args = ap.parse_args()

    path = Path(args.file)
    log = []
    raw, how = read_any(path, args.sheet)
    h = find_header(raw)
    df = raw.iloc[h + 1:].copy()
    df.columns = [str(c).strip() if pd.notna(c) else f'col{i}' for i, c in enumerate(raw.iloc[h])]
    log.append(f'Read {path.name} ({how}); header found on row {h + 1}; {len(df):,} data rows.')

    overrides = dict(kv.split('=', 1) for kv in args.map.split(',') if '=' in kv)
    cols = map_columns(df.columns, {k.strip(): v.strip() for k, v in overrides.items()})
    missing = [c for c in REQUIRED if c not in cols]
    if missing:
        sys.exit(f'Could not find {missing}. Columns are: {list(df.columns)}. Use --map to point at them.')
    log.append('Column mapping: ' + '; '.join(f'{k} ← "{v}"' for k, v in cols.items()) + '.')

    out = pd.DataFrame({'Day': df[cols['Day']], 'Product title': df[cols['Product title']]})
    out['Product title'] = out['Product title'].astype(str).str.replace(r'\s+', ' ', regex=True).str.strip()
    out.loc[out['Product title'].str.lower().isin(['', 'nan', 'none']), 'Product title'] = None

    nums = {k: to_number(df[cols[k]]) for k in ('Net sales', 'Net items sold', 'Gross sales', 'Discounts', 'Returns', 'Price') if k in cols}
    if 'Net sales' in nums:
        out['Net sales'] = nums['Net sales']
    elif 'Gross sales' in nums:
        # discounts and returns may be exported as positive or negative numbers: subtract their size
        zero = pd.Series(0.0, index=df.index)
        out['Net sales'] = (nums['Gross sales'] - nums.get('Discounts', zero).abs().fillna(0)
                            - nums.get('Returns', zero).abs().fillna(0))
        log.append('No net sales column: net = gross − discounts − returns.')
    elif 'Price' in nums and 'Net items sold' in nums:
        out['Net sales'] = nums['Price'] * nums['Net items sold']
        log.append('No sales column: net = price × quantity.')
    else:
        sys.exit('Could not find a sales amount (net sales, gross sales, or price + quantity). Use --map.')
    if 'Net items sold' in nums:
        out['Net items sold'] = nums['Net items sold']
    else:
        out['Net items sold'] = 1
        log.append('No quantity column: each row counted as 1 item.')

    out['Day'], how_d = to_date(df[cols['Day']], args.dayfirst)
    log.append(f'Dates parsed ({how_d}).')

    n0 = len(out)
    bad_day = out['Day'].isna()
    totals = out['Product title'].fillna('').str.match(TOTAL_ROW)
    bad_num = out['Net sales'].isna()
    no_name = out['Product title'].isna() & ~bad_day & ~bad_num
    if no_name.sum():  # real sales without a name: keep the money, label the product
        log.append(f'Kept {int(no_name.sum()):,} rows with no product name as "Unknown product" '
                   f'({out.loc[no_name, "Net sales"].sum():,.2f} in sales).')
        out.loc[no_name, 'Product title'] = 'Unknown product'
    drop = bad_day | totals | bad_num | out['Product title'].isna()
    for label, m in [('no readable date', bad_day), ('total/subtotal rows', totals & ~bad_day),
                     ('no readable amount', bad_num & ~bad_day & ~totals)]:
        if m.sum():
            log.append(f'Dropped {int(m.sum()):,} {label}.' if label.startswith('total') else f'Dropped {int(m.sum()):,} rows with {label}.')
    out = out[~drop].copy()
    out['Net items sold'] = out['Net items sold'].fillna(0)

    if 'Category' in cols:
        cat = df.loc[out.index, cols['Category']].astype(str).str.strip()
        cat = cat.where(~cat.str.lower().isin(['', 'nan', 'none']), None)
    else:
        cat = pd.Series(None, index=out.index, dtype=object)
    if cat.notna().mean() >= 0.5:
        out['Category'] = cat.fillna('Uncategorised')
        log.append(f'Category taken from "{cols["Category"]}" ({cat.isna().sum():,} blanks set to Uncategorised).')
    else:
        out['Category'] = categorise(out['Product title'], args.rules)
        log.append(f'Category column missing or mostly empty: assigned with keyword rules ({Path(args.rules).name}).')

    if not args.keep_duplicates:
        dup = out.duplicated()
        if dup.sum():
            log.append(f'Dropped {int(dup.sum()):,} exact duplicate rows (use --keep-duplicates if they are genuine repeat sales).')
        out = out[~dup]

    clean = (out.groupby(['Day', 'Product title'], as_index=False)
                .agg(**{'Net sales': ('Net sales', 'sum'), 'Net items sold': ('Net items sold', 'sum'),
                        'Category': ('Category', 'first')})
                .sort_values(['Day', 'Net sales'], ascending=[True, False]))
    clean['Net sales'] = clean['Net sales'].round(2)
    clean['Day'] = clean['Day'].dt.strftime('%Y-%m-%d')
    days = pd.to_datetime(clean['Day'])
    full = pd.date_range(days.min(), days.max(), freq='D')
    gaps = len(full) - days.nunique()

    log.append(f'Result: {len(clean):,} product-day rows from {n0:,} input rows; {clean["Product title"].nunique():,} products; '
               f'{days.min():%Y-%m-%d} to {days.max():%Y-%m-%d} ({len(full)} days, {gaps} with no sales).')
    log.append(f'Totals: net sales {clean["Net sales"].sum():,.2f}; items {clean["Net items sold"].sum():,.0f}.')
    if len(full) < 45:
        log.append('Note: under 45 days of data, so the dashboard will hide the forecast tab.')
    neg = (clean['Net sales'] < 0).sum()
    if neg:
        log.append(f'Note: {neg:,} product-days have negative net sales (returns larger than sales); kept as they are.')

    out_path = Path(args.out)
    clean.to_csv(out_path, index=False, encoding='utf-8')
    report = Path(args.report) if args.report else out_path.with_name('cleaning_report.md')
    report.write_text('# Cleaning report\n\n' + '\n'.join(f'- {line}' for line in log) + '\n', encoding='utf-8')
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    print('\n'.join(log))
    print(f'Wrote {out_path} and {report}')


if __name__ == '__main__':
    main()
