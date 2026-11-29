import { detectDateOrder, parseDate } from './dates.js';
import { safeUnit } from '../lib/format.js';
import { neededCleaning, parseNumber } from './numbers.js';

/* Turn the raw table into clean sales rows.
   raw:  { header, body, skippedTop, excel } from splitHeader()
   map:  field -> column index, from guessMapping() or the Columns panel
   opts: { order: 'auto'|'dmy'|'mdy', unit: string|null, feeWords: string[] }
   categoriser: from createCategoriser()
   Returns { rows, report, unit }. Nothing is changed in place. */
export function cleanRows(raw, map, opts, categoriser) {
  const { body, skippedTop, excel } = raw;
  const get = (r, k) => (map[k] >= 0 ? r[map[k]] : '');
  const report = {
    read: body.length, skippedTop, blank: 0, totals: 0, badDate: 0, badNet: 0,
    unknown: 0, typed: 0, keyword: 0, numbersFixed: 0, dup: 0, kept: 0, order: null,
  };
  report.order = opts.order === 'auto'
    ? detectDateOrder(body.slice(0, 5000).map((r) => get(r, 'date')))
    : { order: opts.order, sure: true, iso: false };

  const unit = opts.unit !== null && opts.unit !== undefined
    ? safeUnit(opts.unit)
    : detectUnit(body.slice(0, 2000).map((r) => get(r, 'net')));

  const rows = [];
  const seen = new Set();
  for (const r of body) {
    if (!r.some((c) => String(c).trim() !== '')) { report.blank++; continue; }

    let product = String(get(r, 'product') ?? '').replace(/\s+/g, ' ').trim();
    const dateCell = get(r, 'date');
    if (categoriser.isTotalLabel(product) || (!product && categoriser.isTotalLabel(dateCell))) { report.totals++; continue; }

    const date = parseDate(dateCell, report.order.order, excel);
    if (!date) { report.badDate++; continue; }

    const rawNet = get(r, 'net');
    const net = parseNumber(rawNet);
    if (Number.isNaN(net)) { report.badNet++; continue; }
    if (neededCleaning(rawNet)) report.numbersFixed++;

    if (!product) { product = 'Unknown product'; report.unknown++; }

    const typeFromFile = String(get(r, 'type') ?? '').trim();
    let type = typeFromFile;
    if (typeFromFile) report.typed++;
    else { type = categoriser.typeOf(product); report.keyword++; }
    const fee = categoriser.isFee(product, type, opts.feeWords);
    if (fee && !typeFromFile) type = categoriser.feeType;

    const qty = parseNumber(get(r, 'qty'));
    rows.push({
      date, product, type, fee, net,
      qty: Number.isNaN(qty) ? 0 : qty,
      gross: parseNumber(get(r, 'gross')),
      disc: parseNumber(get(r, 'disc')),
      ret: parseNumber(get(r, 'ret')),
    });

    const key = r.join('\u0001');
    if (seen.has(key)) report.dup++; else seen.add(key);
  }
  report.kept = rows.length;
  return { rows, report, unit };
}

/* the currency label: the most common run of letters or currency symbols in the amount column ("USD", "$", "€") */
export function detectUnit(values) {
  const counts = {};
  for (const v of values) {
    if (typeof v !== 'string') continue;
    const u = safeUnit(v);
    if (u) counts[u] = (counts[u] || 0) + 1;
  }
  return Object.entries(counts).sort((a, b) => b[1] - a[1])[0]?.[0] || '';
}
