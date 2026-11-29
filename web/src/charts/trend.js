import { dayMonth, fmt2, fmtN, longDate, short } from '../lib/format.js';
import { chartWidth, legend, niceScale, wrapChart } from './svg.js';
import { hideTip, showTip } from './tooltip.js';

/* Daily net sales (faint) with the 7-day average (bold) and a crosshair tooltip. */
export function trendChart(el, A) {
  const w = chartWidth(el), h = 260, m = { l: 48, r: 12, t: 10, b: 26 };
  const n = A.days.length, pw = w - m.l - m.r, ph = h - m.t - m.b;
  const sc = niceScale(Math.min(0, ...A.daily), Math.max(...A.daily, 1));
  const xs = (i) => m.l + (n > 1 ? i / (n - 1) : 0.5) * pw;
  const ys = (v) => m.t + ph - (v - sc.lo) / (sc.hi - sc.lo) * ph;

  let s = `<svg viewBox="0 0 ${w} ${h}" height="${h}" role="img" aria-label="Net sales per day line chart">`;
  for (const t of sc.ticks) {
    s += `<line class="gridl" x1="${m.l}" x2="${w - m.r}" y1="${ys(t)}" y2="${ys(t)}"/><text x="${m.l - 6}" y="${ys(t)}" text-anchor="end" dominant-baseline="central">${short(t)}</text>`;
  }
  const labelCount = Math.min(6, n), labelled = new Set();
  for (let k = 0; k < labelCount; k++) {
    const i = Math.round(k * (n - 1) / Math.max(1, labelCount - 1));
    if (labelled.has(i)) continue;
    labelled.add(i);
    const anchor = k === 0 ? 'start' : k === labelCount - 1 ? 'end' : 'middle';
    s += `<text x="${xs(i)}" y="${h - 6}" text-anchor="${anchor}">${dayMonth(A.days[i])}</text>`;
  }

  /* a path that lifts the pen over null values */
  const path = (values) => {
    let d = '', pen = 'M';
    values.forEach((v, i) => {
      if (v == null) { pen = 'M'; return; }
      d += `${pen}${xs(i).toFixed(1)},${ys(v).toFixed(1)}`;
      pen = 'L';
    });
    return d;
  };
  s += `<path d="${path(A.daily)}" fill="none" stroke="var(--series-1)" stroke-opacity=".35" stroke-width="1.5" stroke-linejoin="round"/>`;
  s += `<path d="${path(A.avg7)}" fill="none" stroke="var(--series-1)" stroke-width="2" stroke-linejoin="round"/>`;
  const base = ys(Math.max(0, sc.lo));
  s += `<line class="base" x1="${m.l}" x2="${w - m.r}" y1="${base}" y2="${base}"/>`;
  s += `<g class="xh hidden"><line class="xh-line" y1="${m.t}" y2="${m.t + ph}" stroke="var(--muted)" stroke-dasharray="3 3"/>`;
  s += '<circle class="xh-day" r="4" fill="var(--series-1)" stroke="var(--surface)" stroke-width="2"/>';
  s += '<circle class="xh-avg" r="4" fill="var(--surface)" stroke="var(--series-1)" stroke-width="2"/></g>';
  s += `<rect class="xh-hit" data-no-tip x="${m.l}" y="${m.t}" width="${pw}" height="${ph}" fill="transparent"/></svg>`;

  wrapChart(el, {
    legendHtml: legend([['color-mix(in srgb, var(--series-1) 35%, var(--surface))', 'Each day', 1], ['var(--series-1)', '7-day average', 1]]),
    y: '↑ Net sales per day ({unit})', x: 'Date →', svg: s,
  });

  const svg = el.querySelector('svg'), cross = el.querySelector('.xh'), hit = el.querySelector('.xh-hit');
  const line = el.querySelector('.xh-line'), dot = el.querySelector('.xh-day'), avg = el.querySelector('.xh-avg');
  hit.addEventListener('mousemove', (e) => {
    const r = svg.getBoundingClientRect(), px = (e.clientX - r.left) * (w / r.width);
    const i = Math.max(0, Math.min(n - 1, Math.round((px - m.l) / pw * (n - 1))));
    cross.classList.remove('hidden');
    line.setAttribute('x1', xs(i)); line.setAttribute('x2', xs(i));
    dot.setAttribute('cx', xs(i)); dot.setAttribute('cy', ys(A.daily[i]));
    if (A.avg7[i] != null) {
      avg.style.display = '';
      avg.setAttribute('cx', xs(i)); avg.setAttribute('cy', ys(A.avg7[i]));
    } else avg.style.display = 'none';
    showTip(e, `${longDate(A.days[i])}\nNet sales: ${fmt2(A.daily[i])}`
      + (A.avg7[i] != null ? `\n7-day average: ${fmt2(A.avg7[i])}` : '')
      + (A.hasQty ? `\nItems sold: ${fmtN(A.dailyQty[i])}` : ''));
  });
  hit.addEventListener('mouseleave', () => { cross.classList.add('hidden'); hideTip(); });
}
