# Grocery Store Analysis

A sales dashboard you open in a browser. Pick a sales export (CSV or Excel) and the page cleans it and draws the charts. Everything happens in your browser, so the sales data never leaves your computer.

The repository holds two dashboards:

| | What it is |
|---|---|
| [`import-dashboard/`](import-dashboard/index.html) | Load your own file. It cleans the data and draws charts, with a guide for each one. |
| [`demo-dashboard/`](demo-dashboard/index.html) | The full analysis dashboard: Overview, Insights, Products and Forecast tabs, statistical tests, written takeaways and a 90-day forecast. It is built from **invented replica data**, not a real shop. |

## Demo dashboard

[`demo-dashboard/index.html`](demo-dashboard/index.html) shows the first, full version of the analysis. The real store's data stays private, so it runs on replica data instead.

[`make_replica_data.py`](demo-dashboard/make_replica_data.py) generates [`replica-sales.csv`](demo-dashboard/replica-sales.csv) from a fixed random seed. It has the same columns as a Shopify "Sales by product" export, but every product, price and amount is invented:

- 158 products over 104 days in 2025, priced in USD
- a long tail of slow sellers and busier weekends
- a few bulk-order days, with discounts and occasional returns
- delivery and gift-card fee lines

Its written insights, such as "Underlying sales grow about 5% a month", describe the invented data, not a real store.

### Rebuild it, or build one for your own data

[`pipeline/`](pipeline) holds the Python scripts that make this dashboard. You need [uv](https://docs.astral.sh/uv/), or Python with `pandas` and `openpyxl` installed.

```bash
uv run --with pandas --with numpy python demo-dashboard/make_replica_data.py
uv run --with pandas --with openpyxl python pipeline/prepare_data.py demo-dashboard/replica-sales.csv --out cleaned.csv
uv run --with pandas python pipeline/build_dashboard.py --data cleaned.csv --out demo-dashboard/index.html \
    --title "Demo Sales Dashboard" --currency "USD" --fees "delivery charge,top-up"
```

- **Your own export:** use it in place of `replica-sales.csv`. `prepare_data.py` writes `cleaning_report.md`, which lists everything it changed.
- **Product types:** they come from [`category_rules.json`](pipeline/category_rules.json), a set of general English grocery keywords. Copy it, add the words your own product names use, and pass the copy with `--rules`.
- **The statistics:** [`pipeline/statistics.md`](pipeline/statistics.md) explains each test.
- **Keep your data out of Git:** don't commit `cleaned.csv` or a dashboard built from real data. `.gitignore` already ignores them unless you save them in a whitelisted folder.

## Use the import dashboard

Open [`import-dashboard/index.html`](import-dashboard/index.html) in Chrome, Edge, Firefox or Safari. Then either:

- click **Choose file…** and pick your export (or drop the file on the page), or
- click **Try with made-up data** to see it with random numbers.

CSV files work offline. The first time you open an Excel file, the page downloads the Excel reader ([SheetJS](https://sheetjs.com/), from cdnjs). Only the library is fetched. Your file is not sent anywhere.

## What it does to your file

1. **Finds the header row.** Title lines above the header are skipped.
2. **Matches the columns** for date, product, net sales, items sold and (optionally) product type, gross sales, discounts and returns. You can correct a wrong match under *Columns*, and the page remembers your choice for files with the same headers.
3. **Cleans the rows.** It:
   - drops empty rows and total/subtotal rows, plus rows with no readable date or amount
   - reads amounts written with currency signs, thousands separators or brackets
   - reads dates as year-month-day, day/month/year or month/day/year (detected from the column, or set by hand)
4. **Sorts products into types.** If the file has no product-type column, the type is guessed from general English keywords in the product name. You can add your own keywords, in any language, under *Columns*; they are saved only in your browser.
5. **Marks fee and service lines** such as delivery charges. You can add your own keywords; they are saved only in your browser.
6. **Puts products into ABC classes**: A brings in the first 80% of revenue, B the next 15%, C the last 5%. Fee lines are left out, and products with equal sales share a class.

**Download cleaned CSV** saves the cleaned rows with their type, fee flag and ABC class added.

## Charts and tables

- headline numbers
- net sales per day, with a 7-day average and the trend
- net sales by product type
- average net sales by weekday, with 95% intervals
- top 15 products
- ABC classes
- histogram of daily net sales
- box plots of daily net sales by type
- descriptive statistics
- a searchable, sortable product table

Every analysis has a **How to use this** guide, which you can open one at a time or all at once with **Open all guides**. Each guide has:

- **From this file:** the key figures from your file, such as the busiest weekday or the share of sales from class A.
- **How to read it**, **How to use it** and **Strategies to try:** general retail advice, the same for every file.

The page writes no conclusions about your data. Deciding what the figures mean for your store is up to you.

## Keeping data out of the repository

`.gitignore` works as a whitelist: Git ignores everything except this README, `.gitignore` and `import-dashboard/`. Inside that folder, any `.csv`, `.xlsx`, `.json`, `.png` or `.zip` is ignored too, so a sales file saved there by mistake won't be committed. `import-dashboard/index.html` contains no sales data.

## License

[PolyForm Noncommercial License 1.0.0](LICENSE). You may use, change and share this project for personal and other noncommercial purposes. Commercial use, including selling it, using it in a business or building a paid product or service on it, is not allowed without written permission from the author.
