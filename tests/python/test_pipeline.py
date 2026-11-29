"""End to end: a small messy export through prepare() and the dashboard builder."""
import json
from pathlib import Path

import pandas as pd
import pytest

from sales_insights.build import build_payload, render_page
from sales_insights.prepare import prepare

EXPORT = '''Sales by product,,,
Exported for testing,,,
Day,Product title,Net items sold,Net sales
2025-03-01,Total Wash detergent,2,"1,000.50"
2025-03-01,Spinach bunch,3,USD 12.00
2025-03-01,Delivery charge,1,5
2025-03-02,Total Wash detergent,1,500
2025-03-02,Watermelon slice,4,(2.00)
2025-03-02,,1,7.25
,Total,,"1,523.25"
2025-03-03,Bird feed 2 kg,1,9.50
Grand total,,,1532.75
'''


@pytest.fixture()
def cleaned(tmp_path):
    src = tmp_path / 'export.csv'
    src.write_text(EXPORT, encoding='utf-8')
    df, log, out, report = prepare(src, tmp_path / 'cleaned.csv')
    return df, log, out, report


def test_keeps_products_named_total_and_drops_summary_rows(cleaned):
    df, log, _, _ = cleaned
    titles = set(df['Product title'])
    assert 'Total Wash detergent' in titles
    assert 'Total' not in titles
    assert df.loc[df['Product title'] == 'Total Wash detergent', 'Net sales'].sum() == pytest.approx(1500.50)
    assert any('total/subtotal' in line for line in log)


def test_totals_and_parsing(cleaned):
    df, _, _, _ = cleaned
    # 1000.50 + 12 + 5 + 500 - 2 + 7.25 + 9.50
    assert df['Net sales'].sum() == pytest.approx(1532.25)
    assert 'Unknown product' in set(df['Product title'])


def test_product_types_use_whole_words(cleaned):
    df, _, _, _ = cleaned
    types = df.groupby('Product title')['Category'].first()
    assert types['Spinach bunch'] == 'Fresh & prepared food'
    assert types['Watermelon slice'] == 'Fresh & prepared food'
    assert types['Delivery charge'] == 'Services & fees'
    assert types['Bird feed 2 kg'] == 'Packaged food & staples'


def test_writes_report(cleaned):
    _, _, out, report = cleaned
    assert Path(out).exists()
    assert Path(report).read_text(encoding='utf-8').startswith('# Cleaning report')


def test_dashboard_page(cleaned, tmp_path):
    _, _, out, _ = cleaned
    payload = build_payload(out)
    fees = {p.get('f', p['n']) for p in payload['products'] if p['fee']}
    assert fees == {'Delivery charge'}
    assert payload['forecast'] is None  # under 45 days

    page = render_page(payload, 'Test <Shop>', 'USD')
    assert '__DATA__' not in page and '__CSS__' not in page and '__JS__' not in page
    assert '@insert' not in page
    assert 'Test &lt;Shop&gt;' in page
    data = page.split('const D = ', 1)[1].split(';\nconst UNIT', 1)[0]
    assert json.loads(data)['total']['net'] == pytest.approx(1532.25)


def test_replica_demo_builds(tmp_path):
    root = Path(__file__).resolve().parents[2]
    df, _, out, _ = prepare(root / 'demo' / 'replica-sales.csv', tmp_path / 'cleaned.csv')
    assert df['Net sales'].sum() == pytest.approx(pd.read_csv(root / 'demo' / 'replica-sales.csv')['Net sales'].sum())
    payload = build_payload(out)
    assert payload['forecast'] is not None
    assert len(payload['insights']['cards']) >= 10


def test_title_and_currency_cannot_break_out_of_the_page(cleaned):
    _, _, out, _ = cleaned
    page = render_page(build_payload(out), '<script>alert(1)</script>', '</script><script>alert(1)')
    assert '&lt;script&gt;alert(1)&lt;/script&gt;' in page        # title is shown as text
    assert '</script><script>alert(1)' not in page                  # currency cannot close the script tag
    assert r'"<\/script><script>alert(1)"' in page


DUPLICATES = 'Day,Product title,Net sales\n2025-01-01,Tea,5\n2025-01-01,Tea,5\n'


def test_duplicate_rows_are_kept_like_the_browser(tmp_path):
    """tests/web/cleaning.test.js checks the same file gives the same total in the browser."""
    src = tmp_path / 'dup.csv'
    src.write_text(DUPLICATES, encoding='utf-8')
    df, log, _, _ = prepare(src, tmp_path / 'c.csv')
    assert df['Net sales'].sum() == pytest.approx(10)
    assert any('exact copies' in line for line in log)
    df, _, _, _ = prepare(src, tmp_path / 'c.csv', drop_duplicates=True)
    assert df['Net sales'].sum() == pytest.approx(5)


def test_unreadable_export_raises_a_clear_error(tmp_path):
    from sales_insights.prepare import PrepareError
    src = tmp_path / 'no-amount.csv'
    src.write_text('Day,Product title,Colour\n2025-01-01,Tea,green\n', encoding='utf-8')
    with pytest.raises(PrepareError, match='sales amount'):
        prepare(src, tmp_path / 'c.csv')


def test_built_in_rules_load():
    from sales_insights.rules import Categoriser
    assert Categoriser.from_file().default_type == 'Packaged food & staples'
