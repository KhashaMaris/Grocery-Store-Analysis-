"""Clean almost any sales export (CSV or Excel) into the standard dashboard table.

Output columns: Day, Product title, Net sales, Net items sold, Category
(one row per product per day), plus cleaning_report.md describing every fix.

    python -m sales_insights prepare "Sales export.xlsx" --out cleaned.csv
    # options: --sheet "Sheet1"  --map "Day=Order Date,Net sales=Amount"  --rules my_rules.json
    #          --dayfirst / --monthfirst  --drop-duplicates

What it does automatically
* finds the header row (exports often start with title lines) and matches column names by synonyms
* parses numbers written as "1.234,50", "(12.00)", "USD 1,200" or "15%", and dates in common formats
* drops blank rows and total/subtotal rows, and reports exact duplicate rows (kept unless --drop-duplicates,
  the same as the browser dashboard, because exports often list identical sales separately)
* computes net sales from price x quantity, or gross - discounts - returns, when there is no net column
* uses the file's category column if it is mostly filled, otherwise the shared keyword rules
  (shared/category_rules.json, the same rules the browser dashboard uses)
* sums to one row per product per day, so every export ends up the same shape
"""
import re
from pathlib import Path

import pandas as pd

from .numbers import to_number
from .rules import Categoriser


class PrepareError(ValueError):
    """The export could not be read or understood. The message says what to change."""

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
    raise PrepareError(f'Could not read {path}: it is not a CSV in a known text encoding.')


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
            raise PrepareError(f'--map: column "{source}" not found. Columns are: {list(columns)}')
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


def add_arguments(ap):
    ap.add_argument('file', help='sales export (.csv, .xlsx or .xls)')
    ap.add_argument('--out', default='cleaned.csv')
    ap.add_argument('--report', default=None, help='default: cleaning_report.md next to --out')
    ap.add_argument('--sheet', default=None)
    ap.add_argument('--map', dest='mapping', default='', help='force a mapping, e.g. "Day=Order Date,Net sales=Amount"')
    ap.add_argument('--rules', default=None,
                    help='product type rules (JSON, same format as shared/category_rules.json)')
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--dayfirst', action='store_const', const=True, dest='dayfirst')
    g.add_argument('--monthfirst', action='store_const', const=False, dest='dayfirst')
    ap.add_argument('--drop-duplicates', action='store_true',
                    help='remove rows that are exact copies of another row (kept by default, like the browser dashboard)')


def run(args):
    _, log, out_path, report = prepare(args.file, args.out, args.report, args.sheet, args.mapping,
                                       args.rules, args.dayfirst, args.drop_duplicates)
    print('\n'.join(log))
    print(f'Wrote {out_path} and {report}')


def prepare(file, out_file='cleaned.csv', report=None, sheet=None, mapping='', rules=None,
            dayfirst=None, drop_duplicates=False):
    """Clean one export. Writes the cleaned CSV and cleaning_report.md, and returns
    (cleaned DataFrame, report lines, output path, report path)."""
    categoriser = Categoriser.from_file(rules)
    path = Path(file)
    log = []
    raw, how = read_any(path, sheet)
    h = find_header(raw)
    df = raw.iloc[h + 1:].copy()
    df.columns = [str(c).strip() if pd.notna(c) else f'col{i}' for i, c in enumerate(raw.iloc[h])]
    log.append(f'Read {path.name} ({how}); header found on row {h + 1}; {len(df):,} data rows.')

    overrides = dict(kv.split('=', 1) for kv in mapping.split(',') if '=' in kv)
    cols = map_columns(df.columns, {k.strip(): v.strip() for k, v in overrides.items()})
    missing = [c for c in REQUIRED if c not in cols]
    if missing:
        raise PrepareError(f'Could not find {missing}. Columns are: {list(df.columns)}. Use --map to point at them.')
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
        raise PrepareError('Could not find a sales amount (net sales, gross sales, or price + quantity). Use --map.')
    if 'Net items sold' in nums:
        out['Net items sold'] = nums['Net items sold']
    else:
        out['Net items sold'] = 1
        log.append('No quantity column: each row counted as 1 item.')

    out['Day'], how_d = to_date(df[cols['Day']], dayfirst)
    log.append(f'Dates parsed ({how_d}).')

    n0 = len(out)
    bad_day = out['Day'].isna()
    # summary rows: the product cell (or, when it is empty, the date cell) is exactly a total label
    totals = (out['Product title'].map(categoriser.is_total_label)
              | (out['Product title'].isna() & df[cols['Day']].map(categoriser.is_total_label))).astype(bool)
    bad_num = out['Net sales'].isna()
    no_name = out['Product title'].isna() & ~bad_day & ~bad_num
    if no_name.sum():  # real sales without a name: keep the money, label the product
        log.append(f'Kept {int(no_name.sum()):,} rows with no product name as "Unknown product" '
                   f'({out.loc[no_name, "Net sales"].sum():,.2f} in sales).')
        out.loc[no_name, 'Product title'] = 'Unknown product'
    drop = bad_day | totals | bad_num | out['Product title'].isna()
    # each dropped row is counted once: summary rows first, as they usually have no date either
    for label, m in [('total/subtotal rows', totals), ('no readable date', bad_day & ~totals),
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
        out['Category'] = out['Product title'].map(categoriser.type_of)
        log.append(f'Category column missing or mostly empty: assigned with keyword rules ({Path(rules).name if rules else 'category_rules.json'}).')

    dup = out.duplicated()
    if dup.sum():
        if drop_duplicates:
            out = out[~dup]
            log.append(f'Dropped {int(dup.sum()):,} exact duplicate rows (--drop-duplicates).')
        else:
            log.append(f'Kept {int(dup.sum()):,} rows that are exact copies of another row, since exports often list '
                       f'identical sales separately (use --drop-duplicates to remove them).')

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

    out_path = Path(out_file)
    clean.to_csv(out_path, index=False, encoding='utf-8')
    report_path = Path(report) if report else out_path.with_name('cleaning_report.md')
    report_path.write_text('# Cleaning report\n\n' + '\n'.join(f'- {line}' for line in log) + '\n', encoding='utf-8')
    return clean, log, out_path, report_path
