import { $, esc } from '../lib/dom.js';
import { fmt2, fmtN, pct } from '../lib/format.js';

const PAGE = 50;
const TEXT_COLUMNS = new Set(['name', 'type', 'abc', 'rank']); // these sort A→Z / 1→n first

/* The searchable, sortable product table. Call setAnalysis() for each new file, then render(). */
export function createProductsTable() {
  const view = { q: '', type: 'all', cls: 'all', sort: 'net', dir: -1, all: false };
  let A = null;

  const filtered = () => {
    const q = view.q.toLowerCase();
    return A.prods.filter((p) =>
      (!q || p.name.toLowerCase().includes(q))
      && (view.type === 'all' || p.type === view.type)
      && (view.cls === 'all' || (view.cls === 'fee' ? p.fee : !p.fee && p.abc === view.cls)));
  };

  const compare = (a, b) => {
    const k = view.sort, dir = view.dir;
    if (k === 'name' || k === 'type') return dir * a[k].localeCompare(b[k]);
    if (k === 'abc') return dir * (a.abc || 'Z').localeCompare(b.abc || 'Z') || b.net - a.net;
    return dir * (a[k] - b[k]);
  };

  function render() {
    const rows = filtered().sort(compare);
    const shown = view.all ? rows : rows.slice(0, PAGE);
    $('#d-prod').textContent = `${fmtN(rows.length)} of ${fmtN(A.prods.length)} products. Click a column to sort.`;

    const th = (key, label, cls = '') => {
      const active = view.sort === key;
      const aria = active ? (view.dir > 0 ? 'ascending' : 'descending') : 'none';
      return `<th class="sortable ${cls}" data-s="${key}" aria-sort="${aria}">${label}${active ? (view.dir > 0 ? ' ↑' : ' ↓') : ''}</th>`;
    };
    const classTag = (p) => (p.fee ? '<span class="tag">fee</span>' : `<span class="tag cls-${p.abc}">${p.abc}</span>`);
    $('#t-prod').innerHTML = `<table><thead><tr>${th('rank', '#', 'num')}${th('name', 'Product')}${th('abc', 'Class')}${th('type', 'Type', 'hide-sm')}`
      + `${th('net', 'Net sales', 'num')}${th('share', 'Share', 'num hide-sm')}${A.hasQty ? th('qty', 'Items', 'num') : ''}${th('days', 'Days sold', 'num hide-sm')}</tr></thead><tbody>`
      + shown.map((p) => `<tr><td class="num">${p.rank}</td><td class="nm">${esc(p.name)}</td><td>${classTag(p)}</td><td class="hide-sm">${esc(p.type)}</td>`
        + `<td class="num">${fmt2(p.net)}</td><td class="num hide-sm">${pct(p.share, 2)}</td>${A.hasQty ? `<td class="num">${fmtN(p.qty)}</td>` : ''}`
        + `<td class="num hide-sm">${p.days}</td></tr>`).join('')
      + '</tbody></table>';

    $('#t-prod').querySelectorAll('th[data-s]').forEach((h) => h.addEventListener('click', () => {
      const key = h.dataset.s;
      if (view.sort === key) view.dir = -view.dir;
      else { view.sort = key; view.dir = TEXT_COLUMNS.has(key) ? 1 : -1; }
      render();
    }));
    const more = $('#more');
    more.classList.toggle('hidden', rows.length <= PAGE);
    more.textContent = view.all ? `Show top ${PAGE}` : `Show all ${fmtN(rows.length)}`;
  }

  /* fill the type filter for a new analysis, keeping the chosen type when it still exists */
  function setAnalysis(analysis) {
    A = analysis;
    const select = $('#f-type');
    select.innerHTML = '<option value="all">All types</option>' + A.types.map((t) => `<option>${esc(t.name)}</option>`).join('');
    if (![...select.options].some((o) => o.value === view.type)) view.type = 'all';
    select.value = view.type;
  }

  function reset() {
    Object.assign(view, { q: '', type: 'all', cls: 'all', all: false });
    $('#q').value = '';
    $('#f-class').value = 'all';
  }

  $('#q').addEventListener('input', (e) => { view.q = e.target.value; view.all = false; render(); });
  $('#f-type').addEventListener('change', (e) => { view.type = e.target.value; view.all = false; render(); });
  $('#f-class').addEventListener('change', (e) => { view.cls = e.target.value; view.all = false; render(); });
  $('#more').addEventListener('click', () => { view.all = !view.all; render(); });

  return { render, setAnalysis, reset };
}
