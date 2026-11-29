/* Descriptive statistics on plain arrays of numbers. */

export const sum = (a) => a.reduce((s, v) => s + v, 0);
export const mean = (a) => (a.length ? sum(a) / a.length : NaN);

/* sample standard deviation (n - 1) */
export function sdev(a) {
  if (a.length < 2) return 0;
  const m = mean(a);
  return Math.sqrt(sum(a.map((v) => (v - m) ** 2)) / (a.length - 1));
}

/* quantile of an already sorted array, with linear interpolation (the same as numpy's default) */
export function quantile(sorted, q) {
  if (!sorted.length) return NaN;
  const p = (sorted.length - 1) * q, lo = Math.floor(p), hi = Math.ceil(p);
  return sorted[lo] + (sorted[hi] - sorted[lo]) * (p - lo);
}

export function describe(a) {
  const s = [...a].sort((x, y) => x - y), n = a.length, m = mean(a), sd = sdev(a);
  const moment = (k) => sum(a.map((v) => (v - m) ** k)) / n;
  const m2 = moment(2), m3 = moment(3), m4 = moment(4);
  const half = 1.96 * sd / Math.sqrt(n);
  return {
    n, mean: m, sd,
    min: s[0], q1: quantile(s, 0.25), median: quantile(s, 0.5), q3: quantile(s, 0.75), max: s[n - 1],
    cv: m ? sd / m : NaN,
    skew: m2 ? m3 / m2 ** 1.5 : 0,
    kurt: m2 ? m4 / m2 ** 2 - 3 : 0, // excess kurtosis
    ciLo: m - half, ciHi: m + half,
  };
}

/* least-squares slope of y against 0, 1, 2, ... */
export function slope(y) {
  const xs = y.map((_, i) => i), xm = mean(xs), ym = mean(y);
  const sxx = sum(xs.map((x) => (x - xm) ** 2));
  return sxx ? sum(xs.map((x, i) => (x - xm) * (y[i] - ym))) / sxx : 0;
}

/* trailing 7-value average; null until there are 7 values */
export const rollingMean7 = (a) =>
  a.map((_, i) => (i >= 6 ? mean(a.slice(i - 6, i + 1)) : null));
