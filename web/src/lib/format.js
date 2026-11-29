/* Number and date formatting. The currency label is set once per file with setUnit(). */

/* A currency label may only hold letters and currency symbols ("USD", "$", "€", "Rp"), at most 6.
   It comes from the user's file, and the formatted numbers below go into the page's HTML,
   so anything else (like "<" or quotes) is dropped here, before it can reach the page. */
export const safeUnit = (u) => (String(u ?? '').match(/[\p{L}\p{Sc}]+/u)?.[0] ?? '').slice(0, 6);

let unit = '';
export const setUnit = (u) => { unit = safeUnit(u); };
export const getUnit = () => unit;

const withUnit = (s) => (unit ? `${unit} ${s}` : s);

export const fmt0 = (v) => withUnit(Math.round(v).toLocaleString('en-US'));
export const fmt2 = (v) => withUnit(v.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
export const fmtN = (v, d = 0) => v.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
export const pct = (v, d = 0) => `${(v * 100).toFixed(d)}%`;
export const plural = (n, word) => `${word}${n === 1 ? '' : 's'}`;

/* compact axis labels: 1.2k, 15k, 3.4M */
export function short(v) {
  const a = Math.abs(v);
  if (a >= 1e6) return `${(v / 1e6).toFixed(a >= 1e7 ? 0 : 1)}M`;
  if (a >= 1e3) return `${(v / 1e3).toFixed(a >= 1e4 ? 0 : 1)}k`;
  return String(a >= 100 ? Math.round(v) : Math.round(v * 100) / 100);
}

export const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

/* dates are kept as 'YYYY-MM-DD' strings and read as UTC, so time zones never shift a day */
export const toUTC = (iso) => new Date(`${iso}T00:00:00Z`);
export const weekdayIndex = (iso) => (toUTC(iso).getUTCDay() + 6) % 7;
export const dayMonth = (iso) => {
  const t = toUTC(iso);
  return `${t.getUTCDate()} ${t.toLocaleString('en-US', { month: 'short', timeZone: 'UTC' })}`;
};
export const longDate = (iso) => {
  const t = toUTC(iso);
  return `${WEEKDAYS[weekdayIndex(iso)]} ${t.getUTCDate()} ${t.toLocaleString('en-US', { month: 'short', year: 'numeric', timeZone: 'UTC' })}`;
};
