import assert from 'node:assert/strict';
import { test } from 'node:test';

import { analyse } from '../../web/src/analysis/analyse.js';
import { describe as stats } from '../../web/src/analysis/stats.js';
import { createCategoriser, parseCustomRules } from '../../web/src/cleaning/categorise.js';
import { cleanRows } from '../../web/src/cleaning/clean.js';
import { guessMapping, splitHeader } from '../../web/src/cleaning/columns.js';
import { detectDateOrder, parseDate } from '../../web/src/cleaning/dates.js';
import { cleanedCsv } from '../../web/src/cleaning/export.js';
import { parseDelimited } from '../../web/src/io/parse-csv.js';
import { RULES } from './helpers.js';

const EXPORT = `Sales by product,,,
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
`;

function cleanExport(text = EXPORT, opts = {}) {
  const raw = { ...splitHeader(parseDelimited(text)), excel: false };
  const map = guessMapping(raw.header);
  const options = { order: 'auto', unit: null, feeWords: [], ...opts };
  return cleanRows(raw, map, options, createCategoriser(RULES));
}

test('finds the header under title lines and matches the columns', () => {
  const { header, skippedTop } = splitHeader(parseDelimited(EXPORT));
  assert.equal(skippedTop, 2);
  assert.deepEqual(guessMapping(header), { date: 0, product: 1, net: 3, qty: 2, type: -1, gross: -1, disc: -1, ret: -1 });
});

test('keeps a product named "Total ..." and drops summary rows', () => {
  const { rows, report } = cleanExport();
  const wash = rows.filter((r) => r.product === 'Total Wash detergent');
  assert.equal(wash.length, 2);
  assert.equal(report.totals, 2);
  assert.ok(!rows.some((r) => r.product === 'Total'));
});

test('reads amounts and totals them correctly', () => {
  const { rows, report, unit } = cleanExport();
  const total = rows.reduce((s, r) => s + r.net, 0);
  assert.ok(Math.abs(total - 1532.25) < 1e-9);
  assert.equal(unit, 'USD');
  assert.equal(report.unknown, 1);
  assert.equal(report.kept, 7);
});

test('types and fee lines use whole words', () => {
  const { rows } = cleanExport();
  const typeOf = Object.fromEntries(rows.map((r) => [r.product, [r.type, r.fee]]));
  assert.deepEqual(typeOf['Spinach bunch'], ['Fresh & prepared food', false]);
  assert.deepEqual(typeOf['Watermelon slice'], ['Fresh & prepared food', false]);
  assert.deepEqual(typeOf['Delivery charge'], ['Services & fees', true]);
  assert.deepEqual(typeOf['Bird feed 2 kg'], [RULES.default, false]);
});

test('the shop\'s own keywords sort products in any language', () => {
  const text = 'Day,Product,Net sales\n2025-01-01,Kombucha ginger,3\n2025-01-01,Paneer tikka,8\n';
  const categoriser = createCategoriser(RULES, parseCustomRules('Beverages: kombucha\nFresh & prepared food: paneer'));
  const raw = { ...splitHeader(parseDelimited(text)), excel: false };
  const { rows } = cleanRows(raw, guessMapping(raw.header), { order: 'auto', unit: null, feeWords: [] }, categoriser);
  assert.deepEqual(rows.map((r) => r.type), ['Beverages', 'Fresh & prepared food']);
});

test('date order is detected from the whole column', () => {
  assert.equal(detectDateOrder(['03/04/2025', '25/04/2025']).order, 'dmy');
  assert.equal(detectDateOrder(['03/04/2025', '04/25/2025']).order, 'mdy');
  assert.equal(detectDateOrder(['2025-04-03']).iso, true);
  assert.equal(parseDate('03/04/2025', 'mdy'), '2025-03-04');
  assert.equal(parseDate('31/02/2025', 'dmy'), null);
  assert.equal(parseDate(45748, 'dmy', true), '2025-04-01');
});

test('analysis covers every day and ranks products', () => {
  const { rows } = cleanExport();
  const A = analyse(rows, RULES.fee_type);
  assert.deepEqual(A.days, ['2025-03-01', '2025-03-02', '2025-03-03']);
  assert.equal(A.prods[0].name, 'Total Wash detergent');
  assert.equal(A.prods.find((p) => p.fee).abc, null);
  assert.equal(A.wd.length, 3);
});

test('cleaned CSV export quotes text and adds ABC classes', () => {
  const { rows } = cleanExport();
  const csv = cleanedCsv(rows, analyse(rows, RULES.fee_type).prods).split('\r\n');
  assert.equal(csv[0], 'Date,Product,Product type,Fee or service,ABC class,Items sold,Net sales');
  assert.ok(csv.some((l) => l.startsWith('2025-03-01,Total Wash detergent,') && l.endsWith(',A,2,1000.50')));
});

test('descriptive statistics', () => {
  const d = stats([1, 2, 3, 4, 10]);
  assert.equal(d.median, 3);
  assert.equal(d.q1, 2);
  assert.equal(d.q3, 4);
  assert.equal(d.mean, 4);
  assert.ok(d.skew > 0);
});

test('CSV parser handles quotes, semicolons and line breaks in cells', () => {
  assert.deepEqual(parseDelimited('a;b\n"x;y";"line\nbreak"\r\n"say ""hi""";2'), [['a', 'b'], ['x;y', 'line\nbreak'], ['say "hi"', '2']]);
});

test('a currency label from the file cannot carry HTML', async () => {
  const { safeUnit } = await import('../../web/src/lib/format.js');
  const payload = '<img/src="x"/onerror=document[`title`]=`PWNED`>5';
  const text = `Day,Product,Net sales\n2025-01-01,Tea,"${payload.replace(/"/g, '""')}"\n`;
  const raw = { ...splitHeader(parseDelimited(text)), excel: false };
  const { unit } = cleanRows(raw, guessMapping(raw.header), { order: 'auto', unit: null, feeWords: [] }, createCategoriser(RULES));
  assert.match(unit, /^[\p{L}\p{Sc}]{0,6}$/u);
  assert.equal(safeUnit('<script>'), 'script');
  assert.equal(safeUnit('US$ 1,200'), 'US$');
  assert.equal(safeUnit('€'), '€');
});

test('the cleaned CSV cannot carry spreadsheet formulas', async () => {
  const { formulaSafe } = await import('../../web/src/cleaning/export.js');
  assert.equal(formulaSafe('=HYPERLINK("http://x")'), '\'=HYPERLINK("http://x")');
  assert.equal(formulaSafe('@SUM(A1)'), '\'@SUM(A1)');
  assert.equal(formulaSafe('Tea 200 ml'), 'Tea 200 ml');
  const text = 'Day,Product,Net sales\n2025-01-01,"=1+1",-3\n';
  const raw = { ...splitHeader(parseDelimited(text)), excel: false };
  const { rows } = cleanRows(raw, guessMapping(raw.header), { order: 'auto', unit: null, feeWords: [] }, createCategoriser(RULES));
  const csv = cleanedCsv(rows, analyse(rows, RULES.fee_type).prods);
  assert.ok(csv.includes('\'=1+1') && csv.includes(',-3.00'));
});

test('duplicate rows are kept and reported, like the Python cleaner', () => {
  const { rows, report } = cleanExport('Day,Product title,Net sales\n2025-01-01,Tea,5\n2025-01-01,Tea,5\n');
  assert.equal(rows.reduce((s, r) => s + r.net, 0), 10);
  assert.equal(report.dup, 1);
});
