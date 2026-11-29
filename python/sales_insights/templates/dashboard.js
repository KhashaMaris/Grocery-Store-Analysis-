/* Dashboard page behaviour. D (the data) and UNIT (currency label) are defined by build.py
   in a script tag before this one. build.py inserts insights.js at the marker below. */
const $ = s => document.querySelector(s);
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const f0 = v => Math.round(v).toLocaleString('en-US');
const f2 = v => v.toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2});
const pct = (v, d = 1) => (v * 100).toFixed(d) + '%';
const clip = (s, k) => s.length > k ? s.slice(0, Math.max(1, k - 1)) + '…' : s;
const MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const dlabel = iso => { const [y, m, d] = iso.split('-'); return `${+d} ${MONTHS[+m - 1]}`; };
const dayISO = i => { const t = new Date(D.range[0] + 'T00:00:00Z'); t.setUTCDate(t.getUTCDate() + i); return t.toISOString().slice(0, 10); };
const RANGE = `${dlabel(D.range[0])} – ${dlabel(D.range[1])} ${D.range[1].slice(0, 4)}`;

const P = D.products, C = D.categories, TOTAL = D.total.net;
/* axis titles: y above the chart (left), x below it (right); added right after the chart's <svg> */
function withAxes(html, y, x) {
  const u = t => (t || '').replace('{unit}', UNIT.replace(/\s*\(assumed\)/i, ''));   // '(USD)', not '(USD (assumed))'
  const yl = y ? `<div class="ax-y">${esc(u(y))}</div>` : '';
  const xl = x ? `<div class="ax-x">${esc(u(x))}</div>` : '';
  const i = html.indexOf('</svg>');
  return yl + (i < 0 ? html + xl : html.slice(0, i + 6) + xl + html.slice(i + 6));
}
P.forEach((p, i) => { p.id = i; p.lc = p.n.toLowerCase(); });
const state = { tab: 'overview', sel: null, cat: null, n: 10, hideFees: false, sort: 'v', dir: -1, tcat: 'all', tclass: 'all', tall: false };

/* ---------- tooltip ---------- */
const tip = $('#tip');
function showTip(html, x, y) {
  tip.innerHTML = html; tip.hidden = false;
  const r = tip.getBoundingClientRect();
  tip.style.left = Math.min(x + 14, innerWidth - r.width - 8) + 'px';
  tip.style.top = Math.max(8, y - r.height - 10) + 'px';
}
const hideTip = () => { tip.hidden = true; };
document.addEventListener('mousemove', e => {
  const t = e.target.closest && e.target.closest('[data-tip]');
  if (t) showTip(t.getAttribute('data-tip'), e.clientX, e.clientY);
  else if (!e.target.closest || !e.target.closest('#fc-chart')) hideTip();
});

/* ---------- header + KPIs ---------- */
if (D.journal) $('#tut-link').innerHTML = `New to pandas? <a class="link" href="${encodeURI(D.journal)}">Rebuild this dashboard yourself, step by step →</a>`;
$('#meta').textContent = `${RANGE} · ${D.days} days · ${D.total.rows.toLocaleString('en-US')} rows · source: ${D.source} · amounts in ${UNIT}`;
function kpi(k, v, s, tipText) {
  return `<div class="kpi"${tipText ? ` title="${esc(tipText)}"` : ''}><div class="k">${k}</div><div class="v">${v}</div><div class="s">${s || '&nbsp;'}</div></div>`;
}
const topProduct = P.find(p => !p.fee) || P[0];
$('#kpis').innerHTML =
  kpi('Net sales', f2(TOTAL), UNIT) +
  kpi('Items sold', D.total.items.toLocaleString('en-US'), `${D.total.products.toLocaleString('en-US')} products`) +
  kpi('Largest category', esc(C[0].name), `${pct(C[0].net / TOTAL)} of net sales`, C[0].name) +
  kpi('Top product', esc(topProduct.n), `${f0(topProduct.v)} net`, topProduct.f);

/* ---------- tabs ---------- */
const hasFc = !!D.forecast;
if (!hasFc) {
  $('#tab-forecast').hidden = true;
  const n = $('#fc-note'); n.hidden = false;
  n.textContent = 'Forecast tab hidden: fewer than 45 days of data, which is too few to backtest a forecast.';
}
function setTab(t) {
  if (t === 'forecast' && !hasFc) t = 'overview';
  state.tab = t;
  document.querySelectorAll('.tab').forEach(b => b.setAttribute('aria-selected', String(b.dataset.tab === t)));
  ['overview', 'insights', 'products', 'forecast'].forEach(id => { $('#panel-' + id).hidden = id !== t; });
  try { localStorage.setItem('ta-tab', t); } catch (e) {}
  renderAll();
}
document.querySelectorAll('.tab').forEach(b => b.addEventListener('click', () => setTab(b.dataset.tab)));

/* ---------- category chart (used on Overview and Products) ---------- */
function catChart(el) {
  const W = Math.max(280, el.clientWidth), rowH = 32;
  const labW = Math.min(200, Math.round(W * 0.38)), valW = 118, barMax = Math.max(30, W - labW - valW);
  const selCat = state.sel != null ? P[state.sel].c : null;
  const focus = state.cat != null ? state.cat : selCat;
  let s = `<svg width="${W}" height="${C.length * rowH}" viewBox="0 0 ${W} ${C.length * rowH}" role="img" aria-label="Net sales by category">`;
  C.forEach((c, i) => {
    const y = i * rowH, w = Math.max(2, c.net / C[0].net * barMax);
    const on = focus === i || (focus == null && i === 0);
    const dim = focus != null && focus !== i;
    const t = `<b>${esc(c.name)}</b><br>${f2(c.net)} net · ${pct(c.net / TOTAL)}<br>${c.items.toLocaleString('en-US')} items · ${c.products} products`;
    s += `<g class="row${dim ? ' dim' : ''}" data-cat="${i}" tabindex="0" role="button" aria-label="${esc(c.name)}, ${f0(c.net)} net" data-tip="${esc(t)}">
      <rect class="hit" x="0" y="${y}" width="${W}" height="${rowH}" rx="6" fill="transparent"/>
      <text class="lab" x="${labW - 10}" y="${y + rowH / 2}" text-anchor="end" dominant-baseline="central">${esc(clip(c.name, Math.floor(labW / 6.8)))}</text>
      <rect class="bar" x="${labW}" y="${y + 7}" width="${w}" height="${rowH - 14}" rx="3" fill="${on ? 'var(--d-accent)' : 'var(--d-bar)'}"/>
      <text class="val" x="${labW + w + 8}" y="${y + rowH / 2}" dominant-baseline="central">${f0(c.net)}<tspan class="sub" dx="6">${pct(c.net / TOTAL)}</tspan></text></g>`;
  });
  el.innerHTML = withAxes(s + '</svg>', 'Product type', 'Net sales ({unit}) and share of all sales →');
  el.querySelectorAll('[data-cat]').forEach(g => {
    const go = () => { const i = +g.dataset.cat; state.cat = state.cat === i ? null : i; state.tall = false; if (state.tab !== 'products') setTab('products'); else renderAll(); };
    g.addEventListener('click', go);
    g.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } });
  });
}

/* ---------- product chart ---------- */
function visible() {
  const list = P.filter(p => (state.cat == null || p.c === state.cat) && !(state.hideFees && p.fee));
  const top = list.slice(0, state.n);
  const extra = state.sel != null && !top.includes(P[state.sel]) ? P[state.sel] : null;
  return { list, top, extra };
}
function prodChart(el) {
  const { list, top, extra } = visible();
  const W = Math.max(280, el.clientWidth), rowH = 26, gap = extra ? 34 : 0;
  const labW = Math.min(270, Math.round(W * 0.44)), valW = 96, barMax = Math.max(30, W - labW - valW);
  const max = Math.max(...top.map(p => p.v), extra ? extra.v : 0, 1);
  const H = top.length * rowH + gap + (extra ? rowH : 0);
  const sum = top.reduce((a, p) => a + p.v, 0), base = list.reduce((a, p) => a + p.v, 0);
  const scope = state.cat != null ? C[state.cat].name : null;
  $('#prod-title').textContent = top.length
    ? `Top ${top.length} ${scope ? 'in ' + scope : 'products'} bring in ${pct(sum / (base || 1), 0)} of ${scope ? 'the category' : 'net sales'}`
    : 'No products match these filters';
  $('#prod-sub').textContent = `Net sales, ${UNIT} · ${RANGE} · click a bar for details`;
  const row = (p, y, rank) => {
    const sel = state.sel === p.id, dim = state.sel != null && !sel;
    const w = Math.max(2, p.v / max * barMax);
    const fill = sel ? 'var(--d-accent)' : p.fee ? 'var(--d-bar-fee)' : 'var(--d-bar)';
    const t = `<b>${esc(p.n)}</b>${p.fee ? ' · fee' : ''}<br><span dir="auto">${esc(p.f)}</span><br>${f2(p.v)} net · ${p.u.toLocaleString('en-US')} units · rank #${p.id + 1}${p.a ? ' · Class ' + p.a : ''}`;
    return `<g class="row${dim ? ' dim' : ''}" data-p="${p.id}" tabindex="0" role="button" aria-pressed="${sel}" aria-label="${esc(p.n)}, ${f0(p.v)} net" data-tip="${esc(t)}">
      <rect class="hit" x="0" y="${y}" width="${W}" height="${rowH}" rx="5" fill="transparent"/>
      <text class="lab" x="${labW - 10}" y="${y + rowH / 2}" text-anchor="end" dominant-baseline="central"${sel ? ' font-weight="700"' : ''}>${esc(clip(p.n, Math.floor(labW / 6.6)))}</text>
      <rect class="bar" x="${labW}" y="${y + 5}" width="${w}" height="${rowH - 10}" rx="3" fill="${fill}"/>
      <text class="val" x="${labW + w + 8}" y="${y + rowH / 2}" dominant-baseline="central">${f0(p.v)}<tspan class="sub" dx="6">${p.fee ? 'fee' : 'Class ' + p.a}</tspan></text></g>`;
  };
  let s = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Top products by net sales">`;
  top.forEach((p, i) => { s += row(p, i * rowH, i + 1); });
  if (extra) {
    const y = top.length * rowH + 10;
    s += `<line x1="0" x2="${W}" y1="${y}" y2="${y}" stroke="var(--d-border)" stroke-dasharray="4 4"/>
      <text class="muted" x="0" y="${y + 15}" font-size="11">Selected · rank #${extra.id + 1} overall${state.cat != null && extra.c !== state.cat ? ' · outside this category' : ''}</text>`;
    s += row(extra, top.length * rowH + gap);
  }
  el.innerHTML = withAxes(s + '</svg>', 'Product (ranked by net sales)', 'Net sales over the whole period ({unit}) →');
  el.querySelectorAll('[data-p]').forEach(g => {
    const go = () => select(+g.dataset.p, true);
    g.addEventListener('click', go);
    g.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } });
  });
}

/* ---------- detail card + sparkline ---------- */
function detail() {
  const el = $('#detail');
  if (state.sel == null) {
    el.innerHTML = `<h2>Product details</h2><p class="empty">Search for a product, or click a bar or a table row, to see its details here.</p>`;
    return;
  }
  const p = P[state.sel];
  const vals = new Array(D.days).fill(0);
  p.d.forEach(([i, v]) => { vals[i] += v; });
  const W = Math.max(220, el.clientWidth - 32), H = 64;
  const mx = Math.max(...vals, 1), mn = Math.min(0, ...vals);
  const x = i => i / (D.days - 1) * W, y = v => H - 4 - (v - mn) / (mx - mn || 1) * (H - 10);
  const pts = vals.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(' ');
  const pk = vals.indexOf(Math.max(...vals));
  const spark = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Daily net sales for ${esc(p.n)}">
    <line x1="0" x2="${W}" y1="${y(0)}" y2="${y(0)}" stroke="var(--d-border)"/>
    <polyline points="${pts}" fill="none" stroke="var(--d-accent)" stroke-width="1.5" stroke-linejoin="round"/>
    <circle cx="${x(pk)}" cy="${y(vals[pk])}" r="3" fill="var(--d-accent)"/></svg>`;
  const daysSold = vals.filter(v => v !== 0).length;
  el.innerHTML = `<h3>${esc(p.n)}</h3>
    <div class="full" dir="auto">${esc(p.f)}</div>
    <span class="tag">${esc(C[p.c].name)}</span>${p.fee ? ' <span class="tag fee">fee / service: no ABC class</span>' : ` <span class="tag cls-${p.a}">Class ${p.a}</span>`}
    <div class="stats">
      <div><div class="k">Net sales</div><div class="v">${f2(p.v)}</div></div>
      <div><div class="k">Units</div><div class="v">${p.u.toLocaleString('en-US')}</div></div>
      <div><div class="k">Share of total</div><div class="v">${pct(p.v / TOTAL, 2)}</div></div>
      <div><div class="k">Rank</div><div class="v">#${p.id + 1} of ${P.length.toLocaleString('en-US')}</div></div>
      <div><div class="k">Avg price</div><div class="v">${p.u ? f2(p.v / p.u) : '–'}</div></div>
      <div><div class="k">Days sold</div><div class="v">${daysSold} of ${D.days}</div></div>
    </div>
    ${withAxes(spark, '↑ Net sales per day', 'Date, ' + RANGE + ' →')}
    <div class="spark-cap">Daily net sales · peak ${f0(vals[pk])} on ${dlabel(dayISO(pk))}</div>${inferenceHTML(p, vals)}`;
}

/* ---------- chips ---------- */
function chips() {
  const out = [];
  if (state.cat != null) out.push(`<button class="chip" data-x="cat">Category: ${esc(C[state.cat].name)} ×</button>`);
  if (state.sel != null) out.push(`<button class="chip" data-x="sel">Product: ${esc(clip(P[state.sel].n, 34))} ×</button>`);
  if (out.length) out.push(`<button class="chip clear" data-x="all">Clear all (Esc)</button>`);
  const el = $('#chips'); el.innerHTML = out.join('');
  el.querySelectorAll('[data-x]').forEach(b => b.addEventListener('click', () => {
    const x = b.dataset.x;
    if (x === 'cat' || x === 'all') state.cat = null;
    if (x === 'sel' || x === 'all') state.sel = null;
    renderAll();
  }));
}

/* ---------- table ---------- */
const tc = $('#tbl-cat');
tc.innerHTML = `<option value="all">All categories</option>` + C.map((c, i) => `<option value="${i}">${esc(c.name)}</option>`).join('');
tc.addEventListener('change', () => { state.tcat = tc.value; state.tall = false; table(); });
$('#tbl-class').addEventListener('change', e => { state.tclass = e.target.value; state.tall = false; table(); });
const clsTag = p => p.a ? `<span class="tag cls-${p.a}" title="ABC class ${p.a}">${p.a}</span>` : '<span class="tag fee">fee</span>';
function table() {
  let rows = P.filter(p => (state.tcat === 'all' || p.c === +state.tcat) && (state.tclass === 'all' || p.a === state.tclass) && !(state.hideFees && p.fee));
  const k = state.sort, dir = state.dir;
  rows = rows.slice().sort((a, b) => k === 'n' ? dir * a.n.localeCompare(b.n) : k === 'c' ? dir * C[a.c].name.localeCompare(C[b.c].name) || b.v - a.v : k === 'a' ? dir * (a.a || 'Z').localeCompare(b.a || 'Z') || b.v - a.v : dir * (a[k] - b[k]));
  const shown = state.tall ? rows : rows.slice(0, 15);
  const base = state.tcat === 'all' ? TOTAL : C[+state.tcat].net;
  const th = (key, label, cls = '') => `<th class="${cls}" aria-sort="${state.sort === key ? (state.dir > 0 ? 'ascending' : 'descending') : 'none'}"><button data-k="${key}">${label}${state.sort === key ? (state.dir > 0 ? ' ▲' : ' ▼') : ''}</button></th>`;
  $('#tbl').innerHTML = `<thead><tr>${th('n', 'Product')}${th('a', 'Class')}${th('c', 'Category', 'hide-sm')}${th('v', 'Net sales', 'num')}${th('u', 'Units', 'num hide-sm')}<th class="num">Share</th></tr></thead><tbody>` +
    shown.map(p => `<tr data-p="${p.id}" class="${state.sel === p.id ? 'on' : ''}" title="${esc(p.f)}">
      <td><span class="nm">${esc(p.n)}</span></td><td>${clsTag(p)}</td>
      <td class="hide-sm">${esc(C[p.c].name)}</td><td class="num">${f2(p.v)}</td>
      <td class="num hide-sm">${p.u.toLocaleString('en-US')}</td><td class="num">${pct(p.v / base)}</td></tr>`).join('') + '</tbody>';
  $('#tbl').querySelectorAll('th button').forEach(b => b.addEventListener('click', () => {
    const key = b.dataset.k;
    if (state.sort === key) state.dir = -state.dir; else { state.sort = key; state.dir = key === 'n' || key === 'c' ? 1 : -1; }
    table();
  }));
  $('#tbl').querySelectorAll('tbody tr').forEach(tr => tr.addEventListener('click', () => select(+tr.dataset.p, true)));
  const more = $('#tbl-more');
  more.hidden = rows.length <= 15;
  more.textContent = state.tall ? 'Show top 15' : `Show all ${rows.length.toLocaleString('en-US')}`;
}
$('#tbl-more').addEventListener('click', () => { state.tall = !state.tall; table(); });

/* ---------- search ---------- */
const q = $('#q'), sug = $('#suggest');
let matches = [], active = -1;
function openSuggest() {
  const t = q.value.trim().toLowerCase();
  if (!t) { closeSuggest(); return; }
  const starts = [], has = [];
  for (const p of P) { if (p.lc.startsWith(t)) starts.push(p); else if (p.lc.includes(t)) has.push(p); if (starts.length >= 8) break; }
  matches = starts.concat(has).slice(0, 8); active = matches.length ? 0 : -1;
  sug.innerHTML = matches.length
    ? matches.map((p, i) => `<li role="option" id="opt-${i}" data-p="${p.id}" aria-selected="${i === active}"><span>${esc(clip(p.n, 48))}</span><span>${f0(p.v)}</span></li>`).join('')
    : `<li aria-disabled="true"><span>No products match “${esc(q.value)}”</span></li>`;
  sug.hidden = false; q.setAttribute('aria-expanded', 'true');
  sug.querySelectorAll('li[data-p]').forEach(li => li.addEventListener('mousedown', e => { e.preventDefault(); pick(+li.dataset.p); }));
}
function closeSuggest() { sug.hidden = true; q.setAttribute('aria-expanded', 'false'); matches = []; active = -1; }
function pick(id) { q.value = ''; closeSuggest(); select(id, false); }
q.addEventListener('input', openSuggest);
q.addEventListener('blur', () => setTimeout(closeSuggest, 100));
q.addEventListener('keydown', e => {
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    if (!matches.length) return; e.preventDefault();
    active = (active + (e.key === 'ArrowDown' ? 1 : -1) + matches.length) % matches.length;
    sug.querySelectorAll('li').forEach((li, i) => li.setAttribute('aria-selected', String(i === active)));
    q.setAttribute('aria-activedescendant', 'opt-' + active);
  } else if (e.key === 'Enter' && active >= 0) { e.preventDefault(); pick(matches[active].id); }
});

/* ---------- controls ---------- */
document.querySelectorAll('.seg button').forEach(b => b.addEventListener('click', () => { state.n = +b.dataset.n; renderAll(); }));
$('#hide-fees').addEventListener('change', e => { state.hideFees = e.target.checked; renderAll(); });
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') { if (!sug.hidden) { closeSuggest(); return; } state.sel = null; state.cat = null; renderAll(); }
});
function select(id, toggle) {
  state.sel = toggle && state.sel === id ? null : id;
  if (state.tab !== 'products') setTab('products'); else renderAll();
}

/* ---------- forecast ---------- */
function forecast() {
  if (!hasFc) return;
  const F = D.forecast, n = F.dates.length;
  const better = F.ma_mae <= F.trend_mae ? 'moving average' : 'trend fit';
  $('#fc-title').textContent = `The ${better} is the better baseline: it misses by ${f0(Math.min(F.ma_mae, F.trend_mae))} a day on average`;
  $('#fc-sub').textContent = `Backtest of daily net sales, ${dlabel(F.dates[0])} – ${dlabel(F.dates[n - 1])} · ${UNIT} · the average day is ${f0(D.total.net / D.days)}`;
  $('#fc-kpis').innerHTML =
    kpi('Moving-avg error', f0(F.ma_mae), 'mean absolute error / day') +
    kpi('Trend-fit error', f0(F.trend_mae), 'mean absolute error / day') +
    kpi('Next 90 days · naive', f0(F.naive_90d_total), `${f0(F.last30_mean)} a day`) +
    kpi('Next 90 days · trend', f0(F.trend_90d_total), `${(d => (d >= 0 ? '+' : '−') + Math.abs(d).toFixed(0))((F.trend_90d_total / F.naive_90d_total - 1) * 100)}% vs naive`);
  $('#fc-link').innerHTML = D.journal
    ? `Learn to rebuild every number on this dashboard with pandas and matplotlib: <a class="link" href="${encodeURI(D.journal)}">open the step-by-step tutorial →</a>`
    : '';
  const el = $('#fc-chart');
  const W = Math.max(280, el.clientWidth), H = W < 500 ? 220 : 280, L = 40, B = 24, T = 8;
  const all = F.actuals.concat(F.ma_preds, F.trend_preds);
  const ymax = Math.max(...all) * 1.08, ymin = Math.min(0, ...all);
  const x = i => L + i / (n - 1) * (W - L - 8), y = v => T + (H - T - B) * (1 - (v - ymin) / (ymax - ymin));
  const step = niceStep(ymax, 4);
  let s = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Actual daily net sales against the two baselines">`;
  for (let v = 0; v <= ymax; v += step) s += `<line x1="${L}" x2="${W - 8}" y1="${y(v)}" y2="${y(v)}" stroke="var(--d-border)"/><text class="muted" x="${L - 6}" y="${y(v)}" text-anchor="end" dominant-baseline="central" font-size="11">${kfmt(v)}</text>`;
  const every = W < 500 ? 21 : 14;
  for (let i = 0; i < n; i += every) s += `<text class="muted" x="${x(i)}" y="${H - 6}" text-anchor="middle" font-size="11">${dlabel(F.dates[i])}</text>`;
  const line = (arr, stroke, w, dash) => `<polyline points="${arr.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(' ')}" fill="none" stroke="${stroke}" stroke-width="${w}" stroke-linejoin="round"${dash ? ` stroke-dasharray="${dash}"` : ''}/>`;
  s += line(F.actuals, 'var(--d-bar)', 1.3) + line(F.trend_preds, 'var(--d-orange)', 2, '5 4') + line(F.ma_preds, 'var(--d-accent)', 2.2);
  F.actuals.map((v, i) => [v, i]).filter(([v]) => D.insights && v > D.insights.fence).sort((a, b) => b[0] - a[0]).slice(0, 2).forEach(([v, i]) => {  // label only real bulk-order days
    const right = x(i) < W - 120;
    s += `<text class="muted" x="${x(i) + (right ? 6 : -6)}" y="${y(v) + 4}" text-anchor="${right ? 'start' : 'end'}" font-size="11">Bulk order · ${dlabel(F.dates[i])} · ${f0(v)}</text>`;
  });
  s += `<line id="fc-guide" x1="0" x2="0" y1="${T}" y2="${H - B}" stroke="var(--d-muted)" stroke-dasharray="3 3" visibility="hidden"/>
    <rect id="fc-hit" x="${L}" y="${T}" width="${W - L - 8}" height="${H - T - B}" fill="transparent"/></svg>`;
  el.innerHTML = withAxes(s, '↑ Net sales per day ({unit})', 'Date →');
  const hit = el.querySelector('#fc-hit'), guide = el.querySelector('#fc-guide');
  hit.addEventListener('mousemove', e => {
    const r = hit.getBoundingClientRect();
    const i = Math.max(0, Math.min(n - 1, Math.round((e.clientX - r.left) / r.width * (n - 1))));
    guide.setAttribute('x1', x(i)); guide.setAttribute('x2', x(i)); guide.setAttribute('visibility', 'visible');
    showTip(`<b>${dlabel(F.dates[i])}</b><br>Actual ${f0(F.actuals[i])}<br>Moving avg ${f0(F.ma_preds[i])}<br>Trend ${f0(F.trend_preds[i])}`, e.clientX, e.clientY);
  });
  hit.addEventListener('mouseleave', () => { guide.setAttribute('visibility', 'hidden'); hideTip(); });
}

/* @insert insights.js */

/* ---------- light / dark toggle ---------- */
const themeBtn = $('#theme-toggle');
const isDark = () => (document.documentElement.dataset.theme
  || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')) === 'dark';
function paintThemeBtn() {
  const d = isDark();
  themeBtn.textContent = d ? '☀ Light mode' : '☾ Dark mode';
  themeBtn.setAttribute('aria-label', d ? 'Switch to light mode' : 'Switch to dark mode');
}
themeBtn.addEventListener('click', () => {
  const t = isDark() ? 'light' : 'dark';
  document.documentElement.dataset.theme = t;   // an explicit choice uses fixed colours, overriding the system/Hermes theme
  try { localStorage.setItem('ta-theme', t); } catch (e) {}
  paintThemeBtn();
});
paintThemeBtn();

/* ---------- render ---------- */
function renderAll() {
  hideTip();
  document.querySelectorAll('.seg button').forEach(b => b.setAttribute('aria-pressed', String(+b.dataset.n === state.n)));
  if (state.tab === 'overview') {
    $('#cat-title').textContent = `${C[0].name} brings in ${pct(C[0].net / TOTAL, 0)} of net sales`;
    $('#cat-sub').textContent = `Net sales by category, ${UNIT} · ${RANGE} · click a category to explore its products`;
    catChart($('#cat-chart-overview'));
    const top10 = P.slice(0, 10).reduce((a, p) => a + p.v, 0);
    const goods = P.filter(p => !p.fee), n80 = goods.filter(p => p.a === 'A').length;  // same rule as the ABC card: class A, fees left out
    $('#insight').textContent = `${C[0].name} and ${C[1].name} together make ${pct((C[0].net + C[1].net) / TOTAL, 0)} of sales. ` +
      `The top 10 products bring in only ${pct(top10 / TOTAL, 0)}; it takes ${n80.toLocaleString('en-US')} of ${goods.length.toLocaleString('en-US')} products (fees left out) to reach 80% of product sales.`;
    takeaways();
  } else if (state.tab === 'insights') {
    insightsTab();
  } else if (state.tab === 'products') {
    chips(); catChart($('#cat-chart-products')); prodChart($('#prod-chart')); detail(); table();
  } else forecast();
}
let rt; addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(renderAll, 120); });
let saved = 'overview'; try { saved = localStorage.getItem('ta-tab') || 'overview'; } catch (e) {}
setTab(saved);
