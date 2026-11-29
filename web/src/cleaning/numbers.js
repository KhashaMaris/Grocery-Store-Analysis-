/* Read an amount written in any common format; NaN when there is no number.
   "1,234.50", "1.234,50", "(12.00)" (negative), "USD 1,200", "€ 7,99", "15%".
   The Python pipeline has the same rules (python/sales_insights/cleaning.py: parse_number),
   and shared/test-cases.json checks both. */
export function parseNumber(v) {
  if (typeof v === 'number') return Number.isFinite(v) ? v : NaN;
  let s = String(v ?? '').trim();
  if (!s) return NaN;
  const negative = /^\(.*\)$/.test(s) || /-\s*$/.test(s) || /^[^\d]*-/.test(s);
  s = s.replace(/[^\d.,]/g, '');
  if (!s) return NaN;

  const hasComma = s.includes(','), hasDot = s.includes('.');
  if (hasComma && hasDot) {
    // whichever separator comes last is the decimal point
    s = s.lastIndexOf(',') > s.lastIndexOf('.') ? s.replace(/\./g, '').replace(',', '.') : s.replace(/,/g, '');
  } else if (hasComma) {
    s = /^\d{1,3}(,\d{3})+$/.test(s) ? s.replace(/,/g, '') : s.replace(',', '.');
  } else if (hasDot && /^\d{1,3}(\.\d{3}){2,}$/.test(s)) {
    s = s.replace(/\./g, ''); // 1.234.567
  }
  const n = parseFloat(s);
  if (Number.isNaN(n)) return NaN;
  return negative ? -n : n;
}

/* true when the raw text needed more than a plain number parse (currency signs, separators, brackets) */
export const neededCleaning = (raw) => typeof raw === 'string' && /[^\d.\-]/.test(raw.trim());
