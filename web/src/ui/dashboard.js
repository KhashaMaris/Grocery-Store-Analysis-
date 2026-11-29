import { describe } from '../analysis/stats.js';
import { horizontalBars, pairedBars } from '../charts/bars.js';
import { boxPlots } from '../charts/boxplot.js';
import { histogram } from '../charts/histogram.js';
import { legend } from '../charts/svg.js';
import { trendChart } from '../charts/trend.js';
import { $, esc } from '../lib/dom.js';
import { fmt0, fmt2, fmtN, getUnit, pct, plural, short } from '../lib/format.js';

const CLASS_SHADE = { A: 1, B: 0.55, C: 0.25 };

/* Draw the headline numbers, every chart and the statistics table for analysis A. */
export function drawDashboard(A) {
  const nd = A.days.length, d = describe(A.daily);
  const feeLines = A.prods.filter((p) => p.fee).length;
  const kpis = [
    ['Net sales', fmt0(A.total), `${A.days[0]} to ${A.days[nd - 1]}`],
    ['Average per day', fmt0(d.mean), `Median day ${fmt0(d.median)}`],
    ['Days', fmtN(nd), `${fmtN(A.daily.filter((v) => v !== 0).length)} with sales`],
    ['Products', fmtN(A.prods.length), `${fmtN(feeLines)} fee / service ${plural(feeLines, 'line')}`],
  ];
  if (A.hasQty) kpis.push(['Items sold', fmtN(A.qty), `${fmtN(A.qty / nd, 1)} per day`]);
  if (A.gross != null) kpis.push(['Gross sales', fmt0(A.gross), `Net is ${pct(A.total / A.gross, 1)} of gross`]);
  $('#kpis').innerHTML = kpis.map(([label, value, sub]) =>
    `<div class="card kpi"><div class="lab">${label}</div><div class="val">${value}</div><div class="sub">${esc(sub)}</div></div>`).join('');

  $('#d-trend').textContent = `${nd} days. Least-squares trend: ${A.slope >= 0 ? '+' : '−'}${fmt2(Math.abs(A.slope))} per day.`;
  trendChart($('#c-trend'), A);

  horizontalBars($('#c-type'), A.types.map((t) => ({
    label: t.name, value: t.net, note: `${short(t.net)} · ${pct(t.net / A.total)}`,
    fill: t.fee ? 'var(--bar-neutral)' : 'var(--series-1)',
    tip: `${t.name}\nNet sales: ${fmt2(t.net)} (${pct(t.net / A.total, 1)})${A.hasQty ? `\nItems sold: ${fmtN(t.qty)}` : ''}`,
  })), { y: 'Product type', x: 'Net sales ({unit}) and share of all sales →' });

  horizontalBars($('#c-week'), A.wd.map((w) => ({
    label: w.name, value: w.mean, ci: [w.lo, w.hi], note: short(w.mean),
    tip: `${w.name} (${w.n} days)\nAverage: ${fmt2(w.mean)}\n95% interval: ${fmt0(w.lo)} to ${fmt0(w.hi)}`,
  })), { y: 'Weekday', x: 'Average net sales per day ({unit}) →', labelW: 44 });

  horizontalBars($('#c-top'), A.prods.slice(0, 15).map((p) => ({
    label: p.name, value: p.net,
    opacity: p.fee ? 1 : CLASS_SHADE[p.abc], fill: p.fee ? 'var(--bar-neutral)' : 'var(--series-1)',
    note: `${short(p.net)} · ${p.fee ? 'fee' : p.abc}`,
    tip: `#${p.rank} ${p.name}\nNet sales: ${fmt2(p.net)}\n${p.fee ? 'Fee / service line (no ABC class)' : `Class ${p.abc}`}\nType: ${p.type}`
      + (A.hasQty ? `\nItems sold: ${fmtN(p.qty)}` : '') + `\nSold on ${p.days} of ${nd} days`,
  })), {
    y: 'Product (ranked by net sales)', x: 'Net sales over the whole period ({unit}) →',
    legendHtml: legend([
      ['var(--series-1)', 'Class A'],
      ['color-mix(in srgb, var(--series-1) 55%, var(--surface))', 'Class B'],
      ['color-mix(in srgb, var(--series-1) 25%, var(--surface))', 'Class C'],
      ['var(--bar-neutral)', 'Fee / service'],
    ]),
  });

  pairedBars($('#c-abc'), A.abc.map((c) => ({
    label: `Class ${c.k}`, a: c.shareProducts, b: c.shareRevenue,
    tip: `Class ${c.k}: ${fmtN(c.n)} products\n${pct(c.shareProducts, 1)} of products\n${pct(c.shareRevenue, 1)} of product revenue`,
  })), { y: 'ABC class', x: 'Share of products (grey) and of revenue (blue) →', names: ['Share of products', 'Share of revenue'] });

  const step = histogram($('#c-hist'), A.daily);
  $('#d-hist').textContent = `Each bar is a range of ${fmt0(step)}; its height is how many days fell in it.`;
  boxPlots($('#c-box'), A.types);

  $('#t-desc').innerHTML = statisticsTable(d, A.hasQty ? describe(A.dailyQty) : null);
}

function statisticsTable(d, q) {
  const rows = [
    ['Days (n)', 'n', 0], ['Mean', 'mean', 2], ['95% interval for the mean', 'ci', 2], ['Median', 'median', 2],
    ['Standard deviation', 'sd', 2], ['Lowest', 'min', 2], ['Lower quartile (Q1)', 'q1', 2], ['Upper quartile (Q3)', 'q3', 2],
    ['Highest', 'max', 2], ['Coefficient of variation', 'cv', 'pct'], ['Skewness', 'skew', 2], ['Excess kurtosis', 'kurt', 2],
  ];
  const cell = (s, key, digits) => {
    if (key === 'ci') return `${fmtN(s.ciLo, 2)} to ${fmtN(s.ciHi, 2)}`;
    const v = s[key];
    if (v == null || Number.isNaN(v)) return '–';
    return digits === 'pct' ? pct(v, 1) : fmtN(v, digits);
  };
  const unit = getUnit();
  return `<table><thead><tr><th>Measure</th><th class="num">Net sales per day${unit ? ` (${esc(unit)})` : ''}</th>`
    + `${q ? '<th class="num">Items sold per day</th>' : ''}</tr></thead><tbody>`
    + rows.map(([label, key, digits]) => `<tr><td>${label}</td><td class="num">${cell(d, key, digits)}</td>${q ? `<td class="num">${cell(q, key, digits)}</td>` : ''}</tr>`).join('')
    + '</tbody></table>';
}
