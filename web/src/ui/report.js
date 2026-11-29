import { fmtN, plural } from '../lib/format.js';

/* The "What was cleaned" list, from the report returned by cleanRows(). */
export function cleaningReport(r, { autoOrder, defaultType }) {
  const items = [`<b>${fmtN(r.read)}</b> rows read, <b>${fmtN(r.kept)}</b> kept.`];
  if (r.skippedTop) items.push(`Skipped <b>${r.skippedTop}</b> ${plural(r.skippedTop, 'line')} above the header row.`);
  if (r.blank) items.push(`Removed <b>${fmtN(r.blank)}</b> empty rows.`);
  if (r.totals) items.push(`Removed <b>${fmtN(r.totals)}</b> total or subtotal rows.`);
  if (r.badDate) items.push(`Removed <b>${fmtN(r.badDate)}</b> rows with a missing or unreadable date.`);
  if (r.badNet) items.push(`Removed <b>${fmtN(r.badNet)}</b> rows with a missing or unreadable net sales amount.`);
  if (r.numbersFixed) items.push(`Read <b>${fmtN(r.numbersFixed)}</b> amounts written with currency signs, thousands separators or brackets.`);
  if (r.unknown) items.push(`<b>${fmtN(r.unknown)}</b> rows had no product name and are listed as "Unknown product".`);

  if (r.order.iso) items.push('Dates were already in an unambiguous format (year first, or Excel dates).');
  else if (r.order.sure) items.push(`Dates read as ${r.order.order === 'mdy' ? 'month / day / year' : 'day / month / year'}${autoOrder ? ' (detected)' : ''}.`);
  else items.push('Dates like 03/04 could be either order; read as day / month. Change it under Columns if that\'s wrong.');

  if (r.keyword) items.push(`<b>${fmtN(r.keyword)}</b> rows had no product type, so the type was guessed from keywords in the product name (anything unmatched is "${defaultType}").`);
  if (r.dup) items.push(`<b>${fmtN(r.dup)}</b> rows are exact copies of another row. They were kept, since exports often repeat identical sales; check the file if that looks wrong.`);
  return items.map((x) => `<li>${x}</li>`).join('');
}
