/* Finding the header row and matching columns to the fields the dashboard needs. */

export const FIELDS = [
  { k: 'date', label: 'Date', req: true, syn: ['day', 'date', 'order date', 'sale date', 'transaction date', 'created at', 'processed at', 'business date', 'datetime', 'time'] },
  { k: 'product', label: 'Product', req: true, syn: ['product title', 'product', 'product name', 'item', 'item name', 'lineitem name', 'description', 'name', 'sku name', 'title'] },
  { k: 'net', label: 'Net sales', req: true, syn: ['net sales', 'net', 'net amount', 'net revenue', 'total sales', 'sales', 'revenue', 'amount', 'total', 'line total', 'subtotal'] },
  { k: 'qty', label: 'Items sold', syn: ['net items sold', 'items sold', 'quantity', 'qty', 'units', 'units sold', 'lineitem quantity', 'count'] },
  { k: 'type', label: 'Product type (optional)', syn: ['product type', 'category', 'type', 'department', 'product category', 'group'] },
  { k: 'gross', label: 'Gross sales (optional)', syn: ['gross sales', 'gross', 'gross amount'] },
  { k: 'disc', label: 'Discounts (optional)', syn: ['discounts', 'discount', 'discount amount'] },
  { k: 'ret', label: 'Returns (optional)', syn: ['returns', 'refunds', 'returned', 'refund amount'] },
];

export const normHeader = (s) =>
  String(s).toLowerCase().replace(/[_\-]+/g, ' ').replace(/[^a-z0-9 ]/g, '').replace(/\s+/g, ' ').trim();

/* The header is the first row (of the first 20) that is mostly filled with text,
   so title lines above the table are skipped. */
export function splitHeader(rows) {
  const filled = (r) => r.filter((c) => String(c).trim() !== '').length;
  const top = rows.slice(0, 20);
  const most = Math.max(0, ...top.map(filled));
  const found = top.findIndex((r) =>
    filled(r) >= Math.max(2, most * 0.8) &&
    r.filter((c) => typeof c === 'string' && /[a-z]/i.test(c)).length >= filled(r) * 0.6);
  const h = found < 0 ? 0 : found;
  const header = rows[h].map((c, i) => String(c).trim() || `Column ${i + 1}`);
  return { header, body: rows.slice(h + 1), skippedTop: h };
}

/* Best column index for each field (-1 when none fits). An exact synonym beats a partial one,
   and earlier synonyms beat later ones. Each column is used once. */
export function guessMapping(header) {
  const used = new Set();
  const map = {};
  const H = header.map(normHeader);
  for (const f of FIELDS) {
    let best = -1, bestScore = 0;
    H.forEach((h, i) => {
      if (used.has(i)) return;
      f.syn.forEach((s, rank) => {
        const score = h === s ? 100 - rank : (h.includes(s) && s.length > 3 ? 50 - rank : 0);
        if (score > bestScore) { bestScore = score; best = i; }
      });
    });
    map[f.k] = best;
    if (best >= 0) used.add(best);
  }
  return map;
}

/* a saved mapping is only reused if it still fits this file's columns */
export const isValidMapping = (map, header) =>
  !!map && !Array.isArray(map) && FIELDS.every((f) => f.k in map && map[f.k] < header.length);
