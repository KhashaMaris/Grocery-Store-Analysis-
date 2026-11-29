import { esc } from '../lib/dom.js';
import { fmt0, plural, short } from '../lib/format.js';
import { chartWidth, niceScale, niceStep, vBarPath, wrapChart } from './svg.js';

/* Histogram of daily values. Returns the bin width so the caption can state it. */
export function histogram(el, values) {
  const w = chartWidth(el), h = 220, m = { l: 40, r: 10, t: 8, b: 26 };
  const lo = Math.min(...values), hi = Math.max(...values);
  const bins = Math.max(5, Math.min(24, Math.ceil(Math.sqrt(values.length))));
  const step = niceStep(hi - lo || 1, bins), start = Math.floor(lo / step) * step;
  const nb = Math.max(1, Math.ceil((hi - start) / step + 1e-9)) || 1;
  const counts = new Array(nb).fill(0);
  for (const v of values) counts[Math.min(nb - 1, Math.floor((v - start) / step))]++;

  const sc = niceScale(0, Math.max(...counts, 1));
  const pw = w - m.l - m.r, ph = h - m.t - m.b, bw = pw / nb;
  const ys = (v) => m.t + ph - v / sc.hi * ph;

  let s = `<svg viewBox="0 0 ${w} ${h}" height="${h}" role="img">`;
  for (const t of sc.ticks) {
    s += `<line class="gridl" x1="${m.l}" x2="${w - m.r}" y1="${ys(t)}" y2="${ys(t)}"/><text x="${m.l - 6}" y="${ys(t)}" text-anchor="end" dominant-baseline="central">${t}</text>`;
  }
  counts.forEach((c, i) => {
    const x = m.l + i * bw, from = start + i * step;
    s += `<g data-tip="${esc(`${fmt0(from)} to ${fmt0(from + step)}\n${c} ${plural(c, 'day')}`)}"><rect x="${x}" y="${m.t}" width="${bw}" height="${ph}" fill="transparent"/>`;
    s += `<path d="${vBarPath(x + 1, m.t + ph, Math.max(1, bw - 2), ph - (ys(c) - m.t))}" fill="var(--series-1)"/></g>`;
  });
  const every = Math.ceil(nb / Math.max(2, Math.floor(pw / 60)));
  for (let i = 0; i <= nb; i += every) s += `<text x="${m.l + i * bw}" y="${h - 6}" text-anchor="middle">${short(start + i * step)}</text>`;
  s += `<line class="base" x1="${m.l}" x2="${w - m.r}" y1="${m.t + ph}" y2="${m.t + ph}"/></svg>`;

  wrapChart(el, { y: '↑ Number of days', x: 'Net sales on the day ({unit}) →', svg: s });
  return step;
}
