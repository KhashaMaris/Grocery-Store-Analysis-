import { esc } from '../lib/dom.js';
import { pct, short } from '../lib/format.js';
import { chartWidth, hBarPath, legend, niceScale, truncate, wrapChart } from './svg.js';

/* Horizontal bars. items: { label, value, fill, opacity, tip, note, ci: [lo, hi] } */
export function horizontalBars(el, items, { y, x, labelW, showVal = true, legendHtml = '' }) {
  const w = chartWidth(el), rowH = 24, gap = 6, top = 4, bottom = 22;
  const lw = labelW ?? Math.min(Math.round(w * 0.36), 200);
  const plotW = Math.max(60, w - lw - (showVal ? 92 : 12) - 8);
  const max = Math.max(...items.map((i) => Math.max(i.value, i.ci ? i.ci[1] : 0)), 0);
  const sc = niceScale(0, max || 1);
  const xs = (v) => lw + (v - sc.lo) / (sc.hi - sc.lo) * plotW;
  const h = top + items.length * (rowH + gap) + bottom;

  let s = `<svg viewBox="0 0 ${w} ${h}" height="${h}" role="img">`;
  for (const t of sc.ticks) {
    s += `<line class="gridl" x1="${xs(t)}" x2="${xs(t)}" y1="${top}" y2="${h - bottom}"/><text x="${xs(t)}" y="${h - 6}" text-anchor="middle">${short(t)}</text>`;
  }
  items.forEach((it, i) => {
    const yy = top + i * (rowH + gap), cy = yy + rowH / 2;
    s += `<g data-tip="${esc(it.tip)}">`;
    s += `<rect x="0" y="${yy - gap / 2}" width="${w}" height="${rowH + gap}" fill="transparent"/>`;
    s += `<text class="lab" x="${lw - 8}" y="${cy}" text-anchor="end" dominant-baseline="central">${esc(truncate(it.label, lw - 10))}</text>`;
    s += `<path d="${hBarPath(lw, yy + 3, Math.max(0, xs(it.value) - lw), rowH - 6)}" fill="${it.fill || 'var(--series-1)'}" fill-opacity="${it.opacity ?? 1}"/>`;
    if (it.ci) {
      const a = xs(Math.max(0, it.ci[0])), b = xs(it.ci[1]);
      s += `<g stroke="var(--fg)" stroke-width="1.5"><line x1="${a}" x2="${b}" y1="${cy}" y2="${cy}"/><line x1="${a}" x2="${a}" y1="${cy - 5}" y2="${cy + 5}"/><line x1="${b}" x2="${b}" y1="${cy - 5}" y2="${cy + 5}"/></g>`;
    }
    if (showVal) {
      s += `<text x="${Math.max(xs(it.value), it.ci ? xs(it.ci[1]) : 0) + 6}" y="${cy}" dominant-baseline="central">${esc(it.note ?? short(it.value))}</text>`;
    }
    s += '</g>';
  });
  s += `<line class="base" x1="${lw}" x2="${lw}" y1="${top}" y2="${h - bottom}"/></svg>`;
  wrapChart(el, { legendHtml, y, x, svg: s });
}

/* Two bars per group (grey a, blue b), for comparing two shares. groups: { label, a, b, tip } */
export function pairedBars(el, groups, { y, x, names }) {
  const w = chartWidth(el), lw = 70, plotW = Math.max(60, w - lw - 52), bh = 14, inner = 2, gap = 14, top = 4, bottom = 22;
  const h = top + groups.length * (bh * 2 + inner + gap) + bottom;
  const xs = (v) => lw + v * plotW;

  let s = `<svg viewBox="0 0 ${w} ${h}" height="${h}" role="img">`;
  for (const t of [0, 0.25, 0.5, 0.75, 1]) {
    s += `<line class="gridl" x1="${xs(t)}" x2="${xs(t)}" y1="${top}" y2="${h - bottom}"/><text x="${xs(t)}" y="${h - 6}" text-anchor="middle">${t * 100}%</text>`;
  }
  groups.forEach((g, i) => {
    const yy = top + i * (bh * 2 + inner + gap);
    s += `<g data-tip="${esc(g.tip)}"><rect x="0" y="${yy - gap / 2}" width="${w}" height="${bh * 2 + inner + gap}" fill="transparent"/>`;
    s += `<text class="lab" x="${lw - 8}" y="${yy + bh + inner / 2}" text-anchor="end" dominant-baseline="central">${esc(g.label)}</text>`;
    s += `<path d="${hBarPath(lw, yy, g.a * plotW, bh)}" fill="var(--bar-neutral)"/>`;
    s += `<path d="${hBarPath(lw, yy + bh + inner, g.b * plotW, bh)}" fill="var(--series-1)"/>`;
    s += `<text x="${xs(g.a) + 5}" y="${yy + bh / 2}" dominant-baseline="central">${pct(g.a)}</text>`;
    s += `<text x="${xs(g.b) + 5}" y="${yy + bh * 1.5 + inner}" dominant-baseline="central">${pct(g.b)}</text></g>`;
  });
  s += `<line class="base" x1="${lw}" x2="${lw}" y1="${top}" y2="${h - bottom}"/></svg>`;
  wrapChart(el, { legendHtml: legend([['var(--bar-neutral)', names[0]], ['var(--series-1)', names[1]]]), y, x, svg: s });
}
