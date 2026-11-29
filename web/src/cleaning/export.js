import { csvCell } from '../io/parse-csv.js';

/* Spreadsheet apps run a cell starting with = + - @ (or a tab / carriage return) as a formula.
   Text cells are prefixed with an apostrophe so a product name can never become one. */
export const formulaSafe = (s) => (/^[=+\-@\t\r]/.test(s) ? `'${s}` : s);

/* The cleaned rows as CSV text, with each product's ABC class added.
   Optional columns (gross, discounts, returns) are only written when the file had them. */
export function cleanedCsv(rows, products) {
  const classOf = new Map(products.map((p) => [p.name, p.fee ? '' : p.abc]));
  const has = (k) => rows.some((r) => !Number.isNaN(r[k]));
  const optional = [['gross', 'Gross sales'], ['disc', 'Discounts'], ['ret', 'Returns']].filter(([k]) => has(k));
  const money = (v) => (Number.isNaN(v) ? '' : v.toFixed(2));

  const head = ['Date', 'Product', 'Product type', 'Fee or service', 'ABC class', 'Items sold', 'Net sales', ...optional.map(([, l]) => l)];
  const lines = [head.join(',')];
  for (const r of rows) {
    const cells = [r.date, formulaSafe(r.product), formulaSafe(r.type), r.fee ? 'yes' : 'no', classOf.get(r.product) || '', r.qty, money(r.net),
      ...optional.map(([k]) => money(r[k]))];
    lines.push(cells.map(csvCell).join(','));
  }
  return lines.join('\r\n');
}
