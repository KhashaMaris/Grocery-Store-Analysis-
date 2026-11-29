/* Insight cards: filters and the chart renderers used by each card.
   Inserted into dashboard.js at build time, where it can use the helpers defined above it. */
/* ---------- insights ---------- */
state.ifilter = 'all';
const SECTIONS = { products: 'Products', types: 'Types', forecast: 'Forecast', spread: 'Spread', descriptives: 'Descriptives' };
const EV = {
  'Strong': ['ev-strong', 'Strong evidence', 'Very unlikely to be chance (p < 0.01)'],
  'Moderate': ['ev-mod', 'Moderate evidence', 'Unlikely to be chance (p < 0.05)'],
  'Weak': ['ev-weak', 'Weak evidence', 'Suggestive only (p < 0.20)'],
  'Not significant': ['ev-none', 'Not significant', 'Could easily be chance (p ≥ 0.20)'],
  'Descriptive': ['ev-desc', 'Descriptive', 'Describes these 3 months; not a statistical test'],
  'Estimate': ['ev-desc', 'Estimate', 'A simulated range, not a guarantee'],
};
const INS = D.insights;
function niceStep(range, n = 5) {
  const raw = Math.max(range, 1e-9) / n, e = 10 ** Math.floor(Math.log10(raw));
  return [1, 2, 2.5, 5, 10].map(m => m * e).find(c => c >= raw) || 10 * e;
}
const kfmt = v => Math.abs(v) >= 1000 ? +(v / 1000).toFixed(1) + 'k' : +v.toFixed(2) + '';
const CARD = Object.fromEntries(INS.cards.map(c => [c.id, c]));
const sgn = (v, s) => (v > 0 ? '+' : v < 0 ? '−' : '') + s;
const fmtD = (v, kind) => kind === 'pct' ? sgn(v, Math.abs(v * 100).toFixed(0) + '%') : sgn(v, f0(Math.abs(v)));
const share0 = v => (v * 100).toFixed(v < 0.1 && v > 0 ? 1 : 0) + '%';
const hook = d => d.id != null ? ` data-p="${d.id}"` : d.cat != null ? ` data-cat="${d.cat}"` : '';

function chDiverging(ch, W) {
  const rowH = 24, H = ch.items.length * rowH;
  const labW = Math.min(180, Math.round(W * 0.4)), A = W - labW, zero = labW + A / 2, half = A / 2 - 50;
  const max = Math.max(...ch.items.map(d => Math.abs(d.value)), 1e-9);
  let s = `<svg width="${W}" height="${H + 4}" viewBox="0 0 ${W} ${H + 4}" role="img" aria-label="Change by item">`;
  s += `<line x1="${zero}" x2="${zero}" y1="0" y2="${H}" stroke="var(--d-border)"/>`;
  ch.items.forEach((d, i) => {
    const y = i * rowH, w = Math.max(1.5, Math.abs(d.value) / max * half), pos = d.value >= 0;
    const fill = d.dim ? 'var(--d-bar)' : pos ? 'var(--d-pos)' : 'var(--d-neg)';
    const tip = `<b>${esc(d.label)}</b><br>${fmtD(d.value, ch.fmt)}${ch.fmt === 'money' ? ' a month' : ' a day'}${d.dim ? '<br>not significant' : ''}`;
    s += `<g class="row"${hook(d)} data-tip="${esc(tip)}"><rect class="hit" x="0" y="${y}" width="${W}" height="${rowH}" rx="5" fill="transparent"/>
      <text class="lab" x="${labW - 10}" y="${y + rowH / 2}" text-anchor="end" dominant-baseline="central">${esc(clip(d.label, Math.floor(labW / 6.6)))}</text>
      <rect class="bar" x="${pos ? zero : zero - w}" y="${y + 5}" width="${w}" height="${rowH - 10}" rx="2" fill="${fill}" fill-opacity="${d.dim ? 1 : .85}"/>
      <text class="val" x="${pos ? zero + w + 6 : zero - w - 6}" y="${y + rowH / 2}" text-anchor="${pos ? 'start' : 'end'}" dominant-baseline="central">${fmtD(d.value, ch.fmt)}</text></g>`;
  });
  return s + '</svg>';
}

function chScatter(ch, W) {
  const H = 240, L = 40, R = 12, T = 18, B = 28;
  const ys = ch.points.map(p => p.y), lmin = Math.log10(Math.max(1, Math.min(...ys))), lmax = Math.log10(Math.max(...ys));
  const X = v => L + v * (W - L - R), Y = v => T + (H - T - B) * (1 - (Math.log10(Math.max(v, 1)) - lmin) / (lmax - lmin || 1));
  let s = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="How often each product sells against its total sales">`;
  for (let e = Math.ceil(lmin); e <= lmax; e++) { const v = 10 ** e; s += `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--d-border)"/><text class="muted" x="${L - 6}" y="${Y(v)}" text-anchor="end" dominant-baseline="central" font-size="10.5">${v >= 1000 ? v / 1000 + 'k' : v}</text>`; }
  [0, .25, .5, .75, 1].forEach(v => { s += `<text class="muted" x="${X(v)}" y="${H - 8}" text-anchor="middle" font-size="10.5">${v * 100}%</text>`; });
  const [c1, c2] = ch.cuts;
  s += `<rect x="${X(c2)}" y="${T}" width="${X(1) - X(c2)}" height="${H - T - B}" fill="var(--d-accent-soft)"/>`;
  [c1, c2].forEach(c => { s += `<line x1="${X(c)}" x2="${X(c)}" y1="${T}" y2="${H - B}" stroke="var(--d-muted)" stroke-dasharray="3 3" stroke-opacity=".6"/>`; });
  s += `<text class="muted" x="${X(c1) - 4}" y="${T - 6}" text-anchor="end" font-size="10.5">Occasional</text><text class="muted" x="${X(c2) + 4}" y="${T - 6}" font-size="10.5">Everyday</text>`;
  ch.points.forEach(p => {
    const on = p.x >= c2, sel = state.sel === p.id;
    s += `<circle class="row" data-p="${p.id}" cx="${X(p.x).toFixed(1)}" cy="${Y(p.y).toFixed(1)}" r="${sel ? 5.5 : 3.2}" fill="${on || sel ? 'var(--d-accent)' : 'var(--d-muted)'}" fill-opacity="${sel ? 1 : on ? .75 : .35}" data-tip="${esc(`<b>${esc(p.label)}</b><br>sold on ${(p.x * 100).toFixed(0)}% of days · ${f0(p.y)} net`)}"/>`;
  });
  return s + '</svg>';
}

function chPair(ch, W) {
  const rowH = 36, labW = Math.min(170, Math.round(W * 0.36)), barMax = W - labW - 52;
  const max = Math.max(...ch.rows.flatMap(r => [r.a, r.b]), 1e-9);
  let s = `<div class="ilegend"><span><i style="background:var(--d-bar)"></i>${esc(ch.aName)}</span><span><i style="background:var(--d-accent)"></i>${esc(ch.bName)}</span></div>`;
  s += `<svg width="${W}" height="${ch.rows.length * rowH}" viewBox="0 0 ${W} ${ch.rows.length * rowH}" role="img" aria-label="${esc(ch.aName)} against ${esc(ch.bName)}">`;
  ch.rows.forEach((r, i) => {
    const y = i * rowH, wa = Math.max(1.5, r.a / max * barMax), wb = Math.max(1.5, r.b / max * barMax);
    s += `<g class="row"${hook(r)} data-tip="${esc(`<b>${esc(r.label)}</b><br>${esc(ch.aName)}: ${share0(r.a)}<br>${esc(ch.bName)}: ${share0(r.b)}`)}">
      <rect class="hit" x="0" y="${y}" width="${W}" height="${rowH}" rx="5" fill="transparent"/>
      <text class="lab" x="${labW - 10}" y="${y + rowH / 2}" text-anchor="end" dominant-baseline="central">${esc(clip(r.label, Math.floor(labW / 6.6)))}</text>
      <rect x="${labW}" y="${y + 6}" width="${wa}" height="10" rx="2" fill="var(--d-bar)"/>
      <text class="sub" x="${labW + wa + 6}" y="${y + 11}" dominant-baseline="central" font-size="11">${share0(r.a)}</text>
      <rect x="${labW}" y="${y + 19}" width="${wb}" height="10" rx="2" fill="var(--d-accent)"/>
      <text class="val" x="${labW + wb + 6}" y="${y + 24}" dominant-baseline="central" font-size="11">${share0(r.b)}</text></g>`;
  });
  return s + '</svg>';
}

function chBars(ch, W) {
  const rowH = 28, labW = Math.min(180, Math.round(W * 0.4)), barMax = W - labW - 50;
  const max = Math.max(...ch.rows.map(r => r.value), 1e-9), top = ch.rows.reduce((a, r) => r.value > a.value ? r : a);
  let s = `<svg width="${W}" height="${ch.rows.length * rowH}" viewBox="0 0 ${W} ${ch.rows.length * rowH}" role="img" aria-label="Share by type">`;
  ch.rows.forEach((r, i) => {
    const y = i * rowH, w = Math.max(1.5, r.value / max * barMax);
    s += `<g class="row"${hook(r)} data-tip="${esc(`<b>${esc(r.label)}</b><br>${share0(r.value)}`)}"><rect class="hit" x="0" y="${y}" width="${W}" height="${rowH}" rx="5" fill="transparent"/>
      <text class="lab" x="${labW - 10}" y="${y + rowH / 2}" text-anchor="end" dominant-baseline="central">${esc(clip(r.label, Math.floor(labW / 6.6)))}</text>
      <rect x="${labW}" y="${y + 6}" width="${w}" height="${rowH - 12}" rx="2" fill="${r === top ? 'var(--d-accent)' : 'var(--d-bar)'}"/>
      <text class="val" x="${labW + w + 6}" y="${y + rowH / 2}" dominant-baseline="central">${share0(r.value)}</text></g>`;
  });
  return s + '</svg>';
}

function chDotCI(ch, W) {
  const rowH = 26, labW = 44, R = 64, lo = Math.min(...ch.rows.map(r => r.lo)), hi = Math.max(...ch.rows.map(r => r.hi));
  const pad = (hi - lo) * .05, a = Math.max(0, lo - pad), b = hi + pad, X = v => labW + (v - a) / (b - a) * (W - labW - R);
  const best = ch.rows.reduce((m, r) => r.mean > m.mean ? r : m), H = ch.rows.length * rowH + 18;
  let s = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Average sales by weekday with 95% intervals">`;
  const step = niceStep(b - a, 4);
  for (let v = Math.ceil(a / step) * step; v <= b; v += step) s += `<line x1="${X(v)}" x2="${X(v)}" y1="0" y2="${H - 18}" stroke="var(--d-border)"/><text class="muted" x="${X(v)}" y="${H - 4}" text-anchor="middle" font-size="10.5">${f0(v)}</text>`;
  ch.rows.forEach((r, i) => {
    const y = i * rowH + rowH / 2, on = r === best;
    s += `<g data-tip="${esc(`<b>${r.label}</b>: ${f0(r.mean)} on average<br>95% interval ${f0(r.lo)}–${f0(r.hi)} · ${r.n} days`)}">
      <rect x="0" y="${y - rowH / 2}" width="${W}" height="${rowH}" fill="transparent"/>
      <text class="lab" x="0" y="${y}" dominant-baseline="central">${r.label}</text>
      <line x1="${X(r.lo)}" x2="${X(r.hi)}" y1="${y}" y2="${y}" stroke="${on ? 'var(--d-accent)' : 'var(--d-muted)'}" stroke-width="2" stroke-opacity="${on ? 1 : .5}"/>
      <circle cx="${X(r.mean)}" cy="${y}" r="4.5" fill="${on ? 'var(--d-accent)' : 'var(--d-fg)'}"/>
      <text class="val" x="${W}" y="${y}" text-anchor="end" dominant-baseline="central">${f0(r.mean)}</text></g>`;
  });
  return s + '</svg>';
}

function chHist(ch, W) {
  const H = 190, L = 28, R = 8, T = 30, B = 24, x0 = ch.bins[0].x0, x1 = ch.bins.at(-1).x1;
  const X = v => L + (v - x0) / (x1 - x0) * (W - L - R), ymax = Math.max(...ch.bins.map(b => b.n));
  const Y = v => T + (H - T - B) * (1 - v / ymax);
  let s = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Distribution of daily sales">`;
  for (let v = 0; v <= ymax; v += Math.max(1, Math.ceil(ymax / 4))) s += `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--d-border)"/><text class="muted" x="${L - 5}" y="${Y(v)}" text-anchor="end" dominant-baseline="central" font-size="10">${v}</text>`;
  ch.bins.forEach(b => {
    if (!b.n) return;
    s += `<rect x="${X(b.x0) + .5}" y="${Y(b.n)}" width="${Math.max(1, X(b.x1) - X(b.x0) - 1)}" height="${Y(0) - Y(b.n)}" fill="${b.flag ? 'var(--d-orange)' : 'var(--d-bar)'}" data-tip="${esc(`${f0(b.x0)}–${f0(b.x1)}: ${b.n} day${b.n > 1 ? 's' : ''}${b.flag ? ' (bulk orders)' : ''}`)}"/>`;
  });
  ch.markers.forEach((m, i) => {
    s += `<line x1="${X(m.v)}" x2="${X(m.v)}" y1="${T - 4}" y2="${H - B}" stroke="${i ? 'var(--d-muted)' : 'var(--d-accent)'}" stroke-width="1.5" stroke-dasharray="${i ? '4 3' : ''}"/>
      <text x="${X(m.v) + (i ? 4 : -4)}" y="${T - 10 - i * 0}" text-anchor="${i ? 'start' : 'end'}" font-size="11" style="fill:${i ? 'var(--d-muted)' : 'var(--d-accent)'}">${m.label} ${f0(m.v)}</text>`;
  });
  const stepT = niceStep(x1 - x0, 4);
  for (let v = Math.ceil(x0 / stepT) * stepT; v <= x1; v += stepT) s += `<text class="muted" x="${X(v)}" y="${H - 6}" text-anchor="middle" font-size="10.5">${kfmt(v)}</text>`;
  return s + '</svg>';
}

function chTrend(ch, W) {
  const H = 220, L = 36, R = 10, T = 16, B = 24, n = ch.points.length;
  const reg = ch.points.filter(p => !p.bulk), ymax = Math.max(...reg.map(p => p.y)) * 1.12, ymin = Math.min(0, ...reg.map(p => p.y));
  const X = i => L + i / (n - 1) * (W - L - R), Y = v => T + (H - T - B) * (1 - (Math.min(v, ymax) - ymin) / (ymax - ymin));
  let s = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Daily sales with the fitted trend line">`;
  const step = niceStep(ymax, 4);
  for (let v = 0; v <= ymax; v += step) s += `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--d-border)"/><text class="muted" x="${L - 5}" y="${Y(v)}" text-anchor="end" dominant-baseline="central" font-size="10.5">${kfmt(v)}</text>`;
  for (let i = 0; i < n; i += 21) s += `<text class="muted" x="${X(i)}" y="${H - 6}" text-anchor="middle" font-size="10.5">${dlabel(dayISO(i))}</text>`;
  ch.points.forEach(p => {
    const tip = esc(`${dlabel(dayISO(p.x))}: ${f0(p.y)}${p.bulk ? ' (bulk order, left out)' : ''}`);
    s += p.bulk
      ? `<path d="M${X(p.x)},${T - 2} l-5,9 h10 z" fill="none" stroke="var(--d-orange)" stroke-width="1.5" data-tip="${tip}"/>`
      : `<circle cx="${X(p.x).toFixed(1)}" cy="${Y(p.y).toFixed(1)}" r="2.6" fill="var(--d-muted)" fill-opacity=".55" data-tip="${tip}"/>`;
  });
  s += `<line x1="${X(ch.line.x0)}" x2="${X(ch.line.x1)}" y1="${Y(ch.line.y0)}" y2="${Y(ch.line.y1)}" stroke="var(--d-accent)" stroke-width="2.5"/>`;
  return s + '</svg>';
}

function chRange(ch, W) {
  const H = 132, L = 10, R = 10, vals = [ch.p5, ch.p95, ...ch.markers.map(m => m.v)];
  const a = Math.min(...vals) * .96, b = Math.max(...vals) * 1.03, X = v => L + (v - a) / (b - a) * (W - L - R), y = 46;
  let s = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Range of likely 90-day totals">`;
  s += `<rect x="${X(ch.p5)}" y="${y - 10}" width="${X(ch.p95) - X(ch.p5)}" height="20" rx="4" fill="var(--d-accent)" fill-opacity=".15" data-tip="${esc(`90% of simulations: ${f0(ch.p5)}–${f0(ch.p95)}`)}"/>`;
  s += `<rect x="${X(ch.lo)}" y="${y - 10}" width="${X(ch.hi) - X(ch.lo)}" height="20" rx="4" fill="var(--d-accent)" fill-opacity=".4" data-tip="${esc(`80% of simulations: ${f0(ch.lo)}–${f0(ch.hi)}`)}"/>`;
  s += `<circle cx="${X(ch.mid)}" cy="${y}" r="6" fill="var(--d-accent)" stroke="var(--d-card)" stroke-width="2"/>`;
  s += `<text x="${X(ch.mid)}" y="${y - 18}" text-anchor="middle" font-size="12" font-weight="700">${f0(ch.mid)}</text>`;
  s += `<text class="muted" x="${X(ch.lo)}" y="${y + 26}" text-anchor="middle" font-size="10.5">${f0(ch.lo)}</text><text class="muted" x="${X(ch.hi)}" y="${y + 26}" text-anchor="middle" font-size="10.5">${f0(ch.hi)}</text>`;
  // reference markers: a tick across the band each, named in a legend under the chart (labels never collide)
  const dashes = ['', '4 3', '1 3'];
  ch.markers.forEach((m, i) => {
    s += `<line x1="${X(m.v)}" x2="${X(m.v)}" y1="${y - 15}" y2="${y + 15}" stroke="var(--d-fg)" stroke-width="1.6" stroke-dasharray="${dashes[i % 3]}" data-tip="${esc(`${m.label}: ${f0(m.v)}`)}"/>`;
  });
  const legend = ch.markers.map((m, i) => `<span><svg width="14" height="12" style="display:inline;vertical-align:-1px;margin-right:5px"><line x1="7" x2="7" y1="0" y2="12" stroke="var(--d-fg)" stroke-width="1.6" stroke-dasharray="${dashes[i % 3]}"/></svg>${esc(m.label)}: ${f0(m.v)}</span>`).join('');
  return s.replace(`height="${H}" viewBox="0 0 ${W} ${H}"`, `height="84" viewBox="0 0 ${W} 84"`) + `</svg><div class="ilegend" style="margin-top:4px">${legend}</div>`;
}

const STAT_COLS = [
  ['n', 'n', 'Number of values'],
  ['mean', 'Mean', 'Average: the total divided by n'],
  ['sd', 'SD', 'Standard deviation: the typical distance of a value from the mean'],
  ['min', 'Min', 'Smallest value'],
  ['q1', 'Q1', 'First quartile: a quarter of values are below this'],
  ['median', 'Median', 'The middle value: half are below, half above'],
  ['q3', 'Q3', 'Third quartile: three quarters of values are below this'],
  ['max', 'Max', 'Largest value'],
  ['cv', 'CV', 'Coefficient of variation = SD ÷ mean. Above 1 means very variable'],
  ['skew', 'Skew', 'Skewness: 0 = symmetric, above 0 = long right tail (mean above median), above 1 = strongly skewed'],
  ['kurt', 'Kurtosis', 'Excess kurtosis: 0 = like a bell curve, above 0 = more extreme values than a bell curve'],
  ['ci', '95% CI of mean', 'Range that likely contains the true long-run mean: mean ± 1.96 × SD ÷ √n'],
];
const numD = (v, d) => v == null ? '–' : v.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
function statsTable(rows) {
  const cell = (row, k) => {
    const d = row.dec || 0;
    if (k === 'n') return row.n.toLocaleString('en-US');
    if (k === 'ci') return `${numD(row.lo, d)} – ${numD(row.hi, d)}`;
    if (k === 'cv' || k === 'skew' || k === 'kurt') return numD(row[k], 2);
    return numD(row[k], d);
  };
  const hl = (row, k) => (k === 'skew' && row.skew > 1) || (k === 'cv' && row.cv > 1) || (k === 'kurt' && row.kurt > 3);
  return `<div class="stats-wrap"><table class="stats-t"><thead><tr><th title="What is measured">Measure</th>${STAT_COLS.map(([, h, t]) => `<th title="${esc(t)}">${h}</th>`).join('')}</tr></thead><tbody>` +
    rows.map(row => `<tr${hook(row)}${row.cat != null ? ' class="row" style="cursor:pointer"' : ''}><td>${esc(row.label)}</td>${STAT_COLS.map(([k]) => `<td class="${hl(row, k) ? 'hl' : ''}">${cell(row, k)}</td>`).join('')}</tr>`).join('') +
    '</tbody></table></div>';
}
const chStats = ch => statsTable(ch.rows) + `<div class="spark-cap">Blue figures flag strong skew (above 1), high variability (CV above 1) or heavy tails (kurtosis above 3).</div>`;

function chBox(ch, W) {
  const rowH = 34, labW = Math.min(180, Math.round(W * 0.34)), R = 16, H = ch.rows.length * rowH + 22;
  // axis stops a little past the longest whisker; days beyond it are counted at the right edge
  const lo = Math.min(0, ...ch.rows.flatMap(r => [r.lo, ...r.out])), hi = Math.max(...ch.rows.map(r => r.hi)) * 1.3;
  const X = v => labW + (v - lo) / (hi - lo || 1) * (W - labW - R);
  const step = niceStep(hi - lo, 5);
  let s = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Box plots of daily sales by type">`;
  for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) s += `<line x1="${X(v)}" x2="${X(v)}" y1="0" y2="${H - 22}" stroke="var(--d-border)"/><text class="muted" x="${X(v)}" y="${H - 6}" text-anchor="middle" font-size="10.5">${kfmt(v)}</text>`;
  ch.rows.forEach((r, i) => {
    const y = i * rowH + rowH / 2;
    const tip = `<b>${esc(r.label)}</b> · daily net sales<br>median ${f0(r.med)} · mean ${f0(r.mean)}<br>middle half ${f0(r.q1)}–${f0(r.q3)}<br>whiskers ${f0(r.lo)}–${f0(r.hi)} · ${r.out.length} unusual day${r.out.length === 1 ? '' : 's'}`;
    s += `<g class="row"${hook(r)} data-tip="${esc(tip)}"><rect class="hit" x="0" y="${y - rowH / 2}" width="${W}" height="${rowH}" rx="5" fill="transparent"/>
      <text class="lab" x="${labW - 10}" y="${y}" text-anchor="end" dominant-baseline="central">${esc(clip(r.label, Math.floor(labW / 6.6)))}</text>
      <line x1="${X(r.lo)}" x2="${X(r.hi)}" y1="${y}" y2="${y}" stroke="var(--d-muted)"/>
      <rect x="${X(r.q1)}" y="${y - 9}" width="${Math.max(1.5, X(r.q3) - X(r.q1))}" height="18" rx="2" fill="var(--d-bar)"/>
      <line x1="${X(r.med)}" x2="${X(r.med)}" y1="${y - 9}" y2="${y + 9}" stroke="var(--d-accent)" stroke-width="2.5"/>
      <path d="M${X(r.mean)},${y - 5} l4,5 l-4,5 l-4,-5 z" fill="var(--d-fg)"/>
      ${r.out.filter(v => v <= hi).map(v => `<circle cx="${X(v).toFixed(1)}" cy="${y}" r="2.6" fill="var(--d-orange)" fill-opacity=".8"/>`).join('')}
      ${(n => n ? `<path d="M${W - R + 2},${y - 5} l7,5 l-7,5 z" fill="var(--d-orange)"/><text class="muted" x="${W - R - 2}" y="${y - 9}" text-anchor="end" font-size="10">+${n} off scale</text>` : '')(r.out.filter(v => v > hi).length)}</g>`;
  });
  return s + '</svg>' + `<div class="ilegend" style="margin-top:6px"><span><i style="background:var(--d-bar)"></i>Middle half of days (Q1–Q3)</span><span><i style="background:var(--d-accent);width:3px"></i>Median</span><span>◆ Mean</span><span><i style="background:var(--d-orange);border-radius:50%"></i>Unusual day</span></div>` +
    `<div style="margin-top:12px">${statsTable(ch.table)}</div>`;
}

const CHARTS = { diverging: chDiverging, scatter: chScatter, pair: chPair, bars: chBars, dotci: chDotCI, hist: chHist, trend: chTrend, range: chRange, stats: chStats, box: chBox };

function cardHTML(c) {
  const [cls, label, tipText] = EV[c.evidence];
  return `<article class="icard${c.wide ? ' wide' : ''}" data-sec="${c.section}">
    <div class="ihead"><span class="isec">${SECTIONS[c.section]}</span><span class="ev ${cls}" title="${esc(tipText)}">${label}</span></div>
    <h3>${esc(c.title)}</h3>
    <div class="ival"><b>${esc(c.value)}</b>${esc(c.valueLabel)}</div>
    ${c.chartTitle ? `<div class="ctitle">${esc(c.chartTitle)}</div>` : ''}
    <div class="ichart" data-card="${c.id}"></div>
    <div class="implies"><span class="t">What it implies</span>${esc(c.implies)}</div>
    <details><summary>How this was worked out</summary><p>${esc(c.method)}</p></details>
  </article>`;
}

function insightsTab() {
  const f = $('#ifilter');
  f.innerHTML = [['all', 'All'], ...Object.entries(SECTIONS)].map(([k, v]) =>
    `<button data-f="${k}" aria-pressed="${state.ifilter === k}">${v}</button>`).join('');
  f.querySelectorAll('button').forEach(b => b.addEventListener('click', () => { state.ifilter = b.dataset.f; insightsTab(); }));
  const grid = $('#igrid');
  grid.innerHTML = INS.cards.filter(c => state.ifilter === 'all' || c.section === state.ifilter).map(cardHTML).join('');
  grid.querySelectorAll('.ichart').forEach(el => {
    const c = CARD[el.dataset.card];
    el.innerHTML = withAxes(CHARTS[c.chart.type](c.chart, Math.max(260, el.clientWidth)), ...(c.axes || ['', '']));
  });
  grid.querySelectorAll('[data-p]').forEach(g => g.addEventListener('click', () => select(+g.dataset.p, false)));
  grid.querySelectorAll('[data-cat]').forEach(g => g.addEventListener('click', () => { state.cat = +g.dataset.cat; state.tall = false; setTab('products'); }));
}

function takeaways() {
  const ids = ['growth', 'momentum', 'daily-spread'];
  $('#takeaways').innerHTML = `<h2 class="sec-h">What the data implies</h2><div class="takeaways">` +
    ids.map(id => CARD[id]).filter(Boolean).map(c => `<div class="tk"><span class="isec">${SECTIONS[c.section]} · ${EV[c.evidence][1]}</span>
      <h3>${esc(c.title)}</h3><p>${esc(c.implies)}</p><button data-go="${c.section}">See all ${INS.cards.length} insights →</button></div>`).join('') + '</div>';
  $('#takeaways').querySelectorAll('[data-go]').forEach(b => b.addEventListener('click', () => { state.ifilter = 'all'; setTab('insights'); }));
}

function inferenceHTML(p, vals) {
  const bulk = new Set(INS.bulk), midLabel = dlabel(dayISO(INS.mid));
  const sold = vals.filter(v => v !== 0).length, share = sold / D.days;
  let h1 = 0, h2 = 0, n1 = 0, n2 = 0, bulkNet = 0;
  vals.forEach((v, i) => { if (bulk.has(i)) { bulkNet += v; return; } if (i < INS.mid) { h1 += v; n1++; } else { h2 += v; n2++; } });
  const r1 = h1 / n1, r2 = h2 / n2, out = [];
  if (p.fee) {
    out.push('A fee or service line, not a product customers choose: leave it out of product decisions.');
    out.push(`Charged on ${sold} of ${D.days} days, ${f0(p.v)} in total (${(p.v / TOTAL * 100).toFixed(1)}% of net sales).`);
    return `<div class="infer"><span class="t">What this suggests</span><ul>${out.map(l => `<li>${esc(l)}</li>`).join('')}</ul></div>`;
  }
  out.push(share >= .5 ? `Sold on ${sold} of ${D.days} days: an everyday staple. Running out would cost sales almost every day.`
    : share < .15 ? `Sold on only ${sold} of ${D.days} days: an occasional buy. Stock it lightly or to order.`
    : `Sold on ${sold} of ${D.days} days: a regular seller.`);
  if (sold < 6) out.push('Too few sales to judge a trend yet.');
  else if (r1 <= 0 && r2 > 0) out.push(`Only started selling after ${midLabel}: a new or returning item to watch.`);
  else if (r1 > 0) {
    const ch = r2 / r1 - 1, pc = Math.abs(ch * 100).toFixed(0);
    out.push(Math.abs(ch) < .15 ? `Steady: daily sales changed ${ch >= 0 ? '+' : '−'}${pc}% after ${midLabel}.`
      : ch > 0 ? `Rising: daily sales up ${pc}% after ${midLabel} (bulk days left out). Make sure stock keeps up.`
      : `Falling: daily sales down ${pc}% after ${midLabel} (bulk days left out). Check price, placement or supply.`);
  }
  out.push(p.a === 'A' ? 'Class A: one of the products that make 80% of revenue. Review it weekly.'
    : p.a === 'B' ? 'Class B: in the middle of the range (the next 15% of revenue).'
    : 'Class C: in the long tail that makes the last 5% of revenue.');
  const bs = p.v > 0 ? bulkNet / p.v : 0;
  if (bs >= .3) out.push(`${(bs * 100).toFixed(0)}% of its sales came on bulk-order days, so it depends on wholesale-sized orders.`);
  return `<div class="infer"><span class="t">What this suggests</span><ul>${out.map(l => `<li>${esc(l)}</li>`).join('')}</ul>
    <div class="spark-cap">Rules of thumb on 3 months of data, not a statistical test.</div></div>`;
}
