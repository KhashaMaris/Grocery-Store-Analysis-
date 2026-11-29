import { esc } from '../lib/dom.js';
import { fmt0, short } from '../lib/format.js';
import { mean, quantile } from '../analysis/stats.js';
import { chartWidth, niceScale, truncate, wrapChart } from './svg.js';

/* Tukey box plot summary: whiskers reach the furthest value within 1.5 × IQR of the box. */
export function boxSummary(values) {
  const s = [...values].sort((a, b) => a - b);
  const q1 = quantile(s, 0.25), q3 = quantile(s, 0.75), iqr = q3 - q1;
  const lo = s.find((v) => v >= q1 - 1.5 * iqr);
  const hi = [...s].reverse().find((v) => v <= q3 + 1.5 * iqr);
  return { q1, q3, median: quantile(s, 0.5), lo, hi, outliers: s.filter((v) => v < lo || v > hi), mean: mean(s) };
}

/* One horizontal box per product type, from each type's daily net sales. */
export function boxPlots(el, types) {
  const w = chartWidth(el), lw = Math.min(Math.round(w * 0.36), 190), rowH = 30, top = 4, bottom = 22;
  const pw = Math.max(80, w - lw - 16);
  const boxes = types.map((t) => ({ name: t.name, ...boxSummary(t.daily) }));
  const sc = niceScale(
    Math.min(0, ...boxes.map((b) => Math.min(b.lo, ...b.outliers))),
    Math.max(1, ...boxes.map((b) => Math.max(b.hi, ...b.outliers))),
  );
  const xs = (v) => lw + (v - sc.lo) / (sc.hi - sc.lo) * pw;
  const h = top + boxes.length * rowH + bottom;

  let s = `<svg viewBox="0 0 ${w} ${h}" height="${h}" role="img">`;
  for (const t of sc.ticks) {
    s += `<line class="gridl" x1="${xs(t)}" x2="${xs(t)}" y1="${top}" y2="${h - bottom}"/><text x="${xs(t)}" y="${h - 6}" text-anchor="middle">${short(t)}</text>`;
  }
  boxes.forEach((b, i) => {
    const cy = top + i * rowH + rowH / 2, bh = 14;
    const tipText = `${b.name}\nMedian day: ${fmt0(b.median)}\nMiddle half: ${fmt0(b.q1)} to ${fmt0(b.q3)}\nAverage day: ${fmt0(b.mean)}\nDays outside whiskers: ${b.outliers.length}`;
    s += `<g data-tip="${esc(tipText)}"><rect x="0" y="${cy - rowH / 2}" width="${w}" height="${rowH}" fill="transparent"/>`;
    s += `<text class="lab" x="${lw - 8}" y="${cy}" text-anchor="end" dominant-baseline="central">${esc(truncate(b.name, lw - 10))}</text>`;
    s += `<line x1="${xs(b.lo)}" x2="${xs(b.hi)}" y1="${cy}" y2="${cy}" stroke="var(--muted)" stroke-width="1.5"/>`;
    s += `<rect x="${xs(b.q1)}" y="${cy - bh / 2}" width="${Math.max(1, xs(b.q3) - xs(b.q1))}" height="${bh}" rx="3" fill="color-mix(in srgb, var(--series-1) 30%, var(--surface))" stroke="var(--series-1)" stroke-width="1.5"/>`;
    s += `<line x1="${xs(b.median)}" x2="${xs(b.median)}" y1="${cy - bh / 2}" y2="${cy + bh / 2}" stroke="var(--series-1)" stroke-width="2.5"/>`;
    for (const o of b.outliers.slice(0, 80)) s += `<circle cx="${xs(o)}" cy="${cy}" r="2.5" fill="none" stroke="var(--muted)" stroke-width="1"/>`;
    s += '</g>';
  });
  s += '</svg>';
  wrapChart(el, { y: 'Product type', x: 'Net sales per day ({unit}) →', svg: s });
}
