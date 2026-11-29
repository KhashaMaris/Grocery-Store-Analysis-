# Grocery Store Analysis

Two sales dashboards that run entirely on your own computer:

| | What it is | Open |
|---|---|---|
| **Import dashboard** | Pick a sales export (CSV or Excel). The page cleans it in your browser and charts it, with a guide for each chart. Nothing is uploaded. | [`dist/sales-import-dashboard.html`](dist/sales-import-dashboard.html) |
| **Analysis dashboard** | The full analysis: Overview, Insights, Products and Forecast tabs, statistical tests, written takeaways and a 90-day forecast. This demo is built from **invented replica data**, not a real shop. | [`demo/dashboard.html`](demo/dashboard.html) |

Both are single HTML files that open offline with a double-click.

## Project layout

```
shared/          rules and test cases used by BOTH the browser and Python code
  category_rules.json   product types, fee lines and total-row labels
  test-cases.json       expected results, checked by both test suites
web/             import dashboard source (built into dist/)
  index.html            page markup
  styles/               tokens.css (light/dark colours), layout.css, charts.css, guides.css
  src/
    io/                 reading CSV and Excel files
    cleaning/           columns, numbers, dates, product types, the cleaning pass, CSV export
    analysis/           statistics, ABC classes, the per-file analysis
    charts/             SVG bar, trend, histogram and box-plot charts, tooltip
    ui/                 dashboard, product table, Columns panel, cleaning report, guides, theme
    content/guides.js   the "How to use this" text
    main.js             wiring and page state
dist/            the built single-file import dashboard (generated, do not edit)
python/sales_insights/  Python package that builds the analysis dashboard
  prepare.py            clean an export into cleaned.csv + cleaning_report.md
  build.py              build the dashboard page from cleaned.csv
  rules.py, numbers.py  the shared rules and number parsing
  forecast.py           forecast backtest
  insights/             statistical insight cards and ABC classes
  templates/            the dashboard's HTML, CSS and JavaScript
  cli.py                python -m sales_insights {prepare,build}
demo/            invented replica data, its generator, and the demo dashboard built from it
tests/           web/ (Node test runner) and python/ (pytest)
docs/            statistics.md: how each test and estimate works
scripts/         build-web.mjs: bundles web/ into dist/
```

## Import dashboard

Open `dist/sales-import-dashboard.html` in Chrome, Edge, Firefox or Safari. Then either click **Choose file…** and pick your export (or drop it on the page), or click **Try with made-up data**.

CSV files work offline. The first time you open an Excel file, the page downloads the Excel reader ([SheetJS](https://sheetjs.com/), from cdnjs). Only the library is fetched; your file is not sent anywhere.

**What it does to your file**

1. **Finds the header row**, skipping title lines above it.
2. **Matches the columns** for date, product, net sales, items sold and (optionally) product type, gross sales, discounts and returns. You can correct a match under *Columns*; the page remembers it for files with the same headers.
3. **Cleans the rows.** It:
   - drops empty rows, rows with no readable date or amount, and summary rows. A summary row is one whose cell is exactly a label like "Total" or "Grand total", so a product named "Total Wash" is kept.
   - reads amounts written with currency signs, thousands separators or brackets
   - reads dates as year-month-day, day/month/year or month/day/year, detected from the column or set by hand
4. **Sorts products into types** with the keyword rules in `shared/category_rules.json`. Keywords match whole words (and plurals), so "bun" does not catch "bunch". You can add your own keywords, in any language, under *Columns*; they are saved only in your browser.
5. **Marks fee and service lines**, such as delivery charges. You can add your own words; they are saved only in your browser.
6. **Puts products into ABC classes**: A brings in the first 80% of revenue, B the next 15%, C the last 5%. Fee lines are left out, and products with equal sales share a class.

**Charts:**
- daily net sales with a 7-day average and trend
- sales by type
- weekday averages with 95% intervals
- top 15 products
- ABC classes
- a histogram of daily sales
- box plots by type
- descriptive statistics
- a searchable product table

Each chart has a **How to use this** guide with figures from your file and general retail strategies. The page writes no conclusions about your data. **Download cleaned CSV** saves the cleaned rows with type, fee flag and ABC class.

**Develop it** (needs Node 20 or later):

```bash
npm install
npm run build     # web/ + shared/ -> dist/sales-import-dashboard.html
npm run watch     # rebuild on every change
npm test          # tests/web
```

## Analysis dashboard (Python)

Needs [uv](https://docs.astral.sh/uv/), or Python 3.10+ with the dependencies from `pyproject.toml`.

```bash
uv run python demo/make_replica_data.py                       # invented data -> demo/replica-sales.csv
uv run python -m sales_insights prepare demo/replica-sales.csv --out cleaned.csv
uv run python -m sales_insights build --data cleaned.csv --out demo/dashboard.html --title "Demo Sales Dashboard" --currency USD
uv run --extra dev pytest                                     # tests/python
```

- **Your own export:** use it in place of `replica-sales.csv`. `prepare` writes `cleaning_report.md`, which lists every change it made. Rows that are exact copies of another row are kept, as in the browser dashboard; add `--drop-duplicates` to remove them.
- **Install it as a command:** `pip install .` adds `sales-insights prepare|build`, with the shared rules included.
- **Your own product types:** copy `shared/category_rules.json`, add the words your own product names use, and pass the copy with `--rules`. `build --fees "word,word"` adds extra fee words.
- **The statistics:** [`docs/statistics.md`](docs/statistics.md) explains each test.

**The replica data:** `demo/make_replica_data.py` generates it from a fixed random seed, with the same columns as a Shopify "Sales by product" export:
- 80 invented products over 91 days in 2025, in USD
- a long tail of slow sellers and busier weekends
- a few bulk-order days, discounts and returns
- delivery and gift-card fee lines

The demo's written insights describe this invented data, not a real store.

## One set of rules, checked twice

The browser and the Python code each clean data. To keep them in step:
- **Shared files:** both read the same `shared/category_rules.json`.
- **Same expected results:** both test suites check `shared/test-cases.json`. It covers product types, fee lines, summary rows, number formats and ABC classes.
- **CI:** runs both suites and fails if `dist/` is out of date with `web/`.

## Keeping data out of the repository

`.gitignore` works as a whitelist: only the project folders and files listed in it can be committed. Inside them, any `.csv`, `.xlsx`, `.zip` or `.json` file is ignored, except the invented demo data and the shared rules. A sales file saved in the project by mistake won't be committed. Don't commit `cleaned.csv`, or a dashboard built from real data.

## License

[PolyForm Noncommercial License 1.0.0](LICENSE). You may use, change and share this project for personal and other noncommercial purposes. Commercial use, including selling it, using it in a business or building a paid product or service on it, is not allowed without written permission from the author.
