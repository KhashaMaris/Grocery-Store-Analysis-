import { WEEKDAYS, toUTC, weekdayIndex } from '../lib/format.js';
import { assignAbc } from './abc.js';
import { mean, rollingMean7, sdev, slope, sum } from './stats.js';

/* every date from first to last, so days with no sales count as 0 */
function dateRange(first, last) {
  const days = [];
  for (let t = toUTC(first); t <= toUTC(last); t = new Date(t.getTime() + 864e5)) days.push(t.toISOString().slice(0, 10));
  return days;
}

/* Everything the charts need, from the cleaned rows (see cleaning/clean.js). */
export function analyse(rows, feeType) {
  const dates = [...new Set(rows.map((r) => r.date))].sort();
  const days = dateRange(dates[0], dates[dates.length - 1]);
  const dayIndex = new Map(days.map((d, i) => [d, i]));
  const daily = new Array(days.length).fill(0);
  const dailyQty = new Array(days.length).fill(0);

  const byProduct = new Map(), byType = new Map();
  for (const r of rows) {
    const i = dayIndex.get(r.date);
    daily[i] += r.net;
    dailyQty[i] += r.qty;

    let p = byProduct.get(r.product);
    if (!p) byProduct.set(r.product, (p = { name: r.product, type: r.type, fee: r.fee, net: 0, qty: 0, days: new Set() }));
    p.net += r.net; p.qty += r.qty; p.days.add(r.date); p.fee ||= r.fee;

    let t = byType.get(r.type);
    if (!t) byType.set(r.type, (t = { name: r.type, net: 0, qty: 0, fee: r.type === feeType, daily: new Array(days.length).fill(0) }));
    t.net += r.net; t.qty += r.qty; t.daily[i] += r.net;
  }

  const total = sum(rows.map((r) => r.net));
  const prods = [...byProduct.values()]
    .map((p) => ({ ...p, days: p.days.size }))
    .sort((a, b) => b.net - a.net);
  prods.forEach((p, i) => { p.rank = i + 1; p.share = total ? p.net / total : 0; });
  const abc = assignAbc(prods);

  const weekdays = WEEKDAYS.map((name, w) => {
    const values = days.map((d, i) => [d, daily[i]]).filter(([d]) => weekdayIndex(d) === w).map(([, v]) => v);
    const m = mean(values), se = values.length > 1 ? sdev(values) / Math.sqrt(values.length) : 0;
    return { name, n: values.length, mean: m, lo: m - 1.96 * se, hi: m + 1.96 * se };
  }).filter((w) => w.n > 0);

  const hasGross = rows.some((r) => !Number.isNaN(r.gross));
  return {
    days, daily, dailyQty,
    avg7: rollingMean7(daily),
    slope: slope(daily),
    prods,
    types: [...byType.values()].sort((a, b) => b.net - a.net),
    abc,
    wd: weekdays,
    total,
    gross: hasGross ? sum(rows.map((r) => (Number.isNaN(r.gross) ? 0 : r.gross))) : null,
    hasQty: rows.some((r) => r.qty !== 0),
    qty: sum(rows.map((r) => r.qty)),
  };
}
