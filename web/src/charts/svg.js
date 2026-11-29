/* Shared chart building blocks: scales, bar shapes, axis titles and legends. */
import { esc } from '../lib/dom.js';
import { getUnit } from '../lib/format.js';

export function niceStep(range, ticks = 4) {
  const raw = range / ticks || 1, mag = 10 ** Math.floor(Math.log10(raw)), f = raw / mag;
  return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * mag;
}

/* round axis limits and tick values covering min..max */
export function niceScale(min, max, ticks = 4) {
  if (min === max) max = min + 1;
  const step = niceStep(max - min, ticks);
  let lo = Math.floor(min / step) * step;
  const hi = Math.ceil(max / step) * step;
  const t = [];
  for (let v = lo; v <= hi + step / 2; v += step) t.push(Math.round(v / step) * step);
  // a small dip below zero (a refund day) shouldn't add a whole empty band under the axis
  if (min < 0 && -min < step * 0.25) {
    lo = min - step * 0.05;
    return { lo, hi, ticks: t.filter((v) => v >= 0) };
  }
  return { lo, hi, ticks: t };
}

/* bar with a 4px rounded data-end, square at the baseline */
export function hBarPath(x0, y, w, h, r = 4) {
  if (w <= 0) return '';
  r = Math.min(r, w, h / 2);
  return `M${x0},${y}h${w - r}a${r},${r} 0 0 1 ${r},${r}v${h - 2 * r}a${r},${r} 0 0 1 -${r},${r}h-${w - r}z`;
}
export function vBarPath(x, y0, w, h, r = 4) {
  if (h <= 0) return '';
  r = Math.min(r, h, w / 2);
  return `M${x},${y0}v-${h - r}a${r},${r} 0 0 1 ${r},-${r}h${w - 2 * r}a${r},${r} 0 0 1 ${r},${r}v${h - r}z`;
}

/* shorten a label to fit roughly px pixels at 11px text */
export const truncate = (s, px) => {
  const max = Math.max(4, Math.floor(px / 6.4));
  return s.length > max ? `${s.slice(0, max - 1)}…` : s;
};

/* y-axis title above the chart (left), x-axis title below it (right); {unit} becomes the currency */
export function axisTitles(y, x) {
  const u = (t) => esc(t.replace('{unit}', getUnit() || 'amount'));
  return [y ? `<div class="ax-y">${u(y)}</div>` : '', x ? `<div class="ax-x">${u(x)}</div>` : ''];
}

/* items: [colour, label, isLine] */
export const legend = (items) =>
  `<div class="legend">${items.map(([c, l, line]) => `<span><i class="${line ? 'line' : ''}" style="background:${c}"></i>${esc(l)}</span>`).join('')}</div>`;

export const chartWidth = (el) => Math.max(280, el.clientWidth);

export const wrapChart = (el, { legendHtml = '', y, x, svg }) => {
  const [ay, ax] = axisTitles(y, x);
  el.innerHTML = `<div class="chart">${legendHtml}${ay}${svg}${ax}</div>`;
};
