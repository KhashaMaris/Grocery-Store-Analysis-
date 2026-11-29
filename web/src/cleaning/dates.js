/* Dates are turned into 'YYYY-MM-DD' strings. Impossible dates (31 Feb) give null. */

const pad = (n) => String(n).padStart(2, '0');
const MONTHS = { jan: 1, feb: 2, mar: 3, apr: 4, may: 5, jun: 6, jul: 7, aug: 8, sep: 9, oct: 10, nov: 11, dec: 12 };

export function ymd(y, m, d) {
  const t = new Date(Date.UTC(y, m - 1, d));
  const valid = t.getUTCFullYear() === y && t.getUTCMonth() === m - 1 && t.getUTCDate() === d;
  return valid ? `${y}-${pad(m)}-${pad(d)}` : null;
}

/* Decide whether 03/04/2026 means 3 April or 4 March by looking at the whole column:
   any first part above 12 means day first, any second part above 12 means month first.
   Returns { order: 'dmy' | 'mdy', sure, iso } where iso means no ambiguous dates at all. */
export function detectDateOrder(values) {
  let dmy = 0, mdy = 0, ambiguous = 0;
  for (const v of values) {
    const m = typeof v === 'string' && v.trim().match(/^(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4})/);
    if (!m) continue;
    ambiguous++;
    if (+m[1] > 12) dmy++;
    else if (+m[2] > 12) mdy++;
  }
  if (!ambiguous) return { order: 'dmy', sure: true, iso: true };
  return { order: mdy > dmy ? 'mdy' : 'dmy', sure: dmy + mdy > 0, iso: false };
}

/* order: 'dmy' or 'mdy' for slash dates; excel: true when numbers may be Excel serial dates */
export function parseDate(v, order = 'dmy', excel = false) {
  if (v instanceof Date) return Number.isNaN(v.getTime()) ? null : ymd(v.getFullYear(), v.getMonth() + 1, v.getDate());
  if (typeof v === 'number') {
    if (v > 19000101 && v < 21001231) return ymd(Math.floor(v / 1e4), Math.floor(v / 100) % 100, v % 100);
    if (excel && v > 20000 && v < 80000) {
      const t = new Date(Math.round((v - 25569) * 864e5));
      return ymd(t.getUTCFullYear(), t.getUTCMonth() + 1, t.getUTCDate());
    }
    return null;
  }
  const s = String(v ?? '').trim();
  if (!s) return null;
  let m;
  if ((m = s.match(/^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})/))) return ymd(+m[1], +m[2], +m[3]);
  if ((m = s.match(/^(\d{4})(\d{2})(\d{2})$/))) return ymd(+m[1], +m[2], +m[3]);
  if ((m = s.match(/^(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4})/))) {
    let y = +m[3];
    if (y < 100) y += 2000;
    return order === 'mdy' ? ymd(y, +m[1], +m[2]) : ymd(y, +m[2], +m[1]);
  }
  if ((m = s.match(/^(\d{1,2})[\s-]([a-z]{3})[a-z]*[\s\-,]+(\d{4})/i)) && MONTHS[m[2].toLowerCase()]) {
    return ymd(+m[3], MONTHS[m[2].toLowerCase()], +m[1]);
  }
  if ((m = s.match(/^([a-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+(\d{4})/i)) && MONTHS[m[1].toLowerCase()]) {
    return ymd(+m[3], MONTHS[m[1].toLowerCase()], +m[2]);
  }
  return null;
}
