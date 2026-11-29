import { GUIDES } from '../content/guides.js';
import { describe, mean, sdev, sum } from '../analysis/stats.js';
import { $, store } from '../lib/dom.js';
import { dayMonth, fmt0, fmtN, pct, plural } from '../lib/format.js';

const NOTE = 'General suggestions, not advice about your figures. Check them against your margins, suppliers and customers.';

/* Add a collapsible guide to every section marked data-guide="<key>", plus the open/close-all button. */
export function initGuides(toggleButton) {
  const open = store.get('sid-guides-open') === true;
  const list = (items) => `<ul>${items.map((x) => `<li>${x}</li>`).join('')}</ul>`;

  document.querySelectorAll('[data-guide]').forEach((section) => {
    const key = section.dataset.guide, g = GUIDES[key];
    if (!g) return;
    const d = document.createElement('details');
    d.className = 'guide';
    d.open = open;
    d.innerHTML = `<summary>How to use this</summary><div class="guide-body">
      <h4>From this file</h4><p class="guide-facts" id="gf-${key}"></p>
      <h4>How to read it</h4>${list(g.read)}<h4>How to use it</h4>${list(g.use)}<h4>Strategies to try</h4>${list(g.try)}
      <p class="guide-note">${NOTE}</p></div>`;
    section.appendChild(d);
  });

  const all = () => [...document.querySelectorAll('details.guide')];
  const label = () => {
    const allOpen = all().every((d) => d.open);
    toggleButton.textContent = allOpen ? 'Close all guides' : 'Open all guides';
    toggleButton.setAttribute('aria-pressed', allOpen);
  };
  toggleButton.addEventListener('click', () => {
    const toOpen = !all().every((d) => d.open);
    all().forEach((d) => { d.open = toOpen; });
    store.set('sid-guides-open', toOpen);
    label();
  });
  all().forEach((d) => d.addEventListener('toggle', label));
  label();
}

/* The "From this file" line for each guide: figures from the loaded file only, no conclusions. */
export function guideFacts(A) {
  const nd = A.days.length, dd = describe(A.daily);
  const byDay = [...A.daily].sort((a, b) => b - a);
  const iMax = A.daily.indexOf(Math.max(...A.daily)), iMin = A.daily.indexOf(Math.min(...A.daily));
  const nonFeeTypes = A.types.filter((t) => !t.fee);
  const weekdays = [...A.wd].sort((a, b) => b.mean - a.mean);
  const busiest = weekdays[0], quietest = weekdays[weekdays.length - 1];
  const steadiness = nonFeeTypes
    .map((t) => ({ name: t.name, cv: mean(t.daily) ? sdev(t.daily) / mean(t.daily) : Infinity }))
    .sort((a, b) => a.cv - b.cv);
  const bigDays = A.daily.filter((v) => v > 2 * dd.median).length;
  const rareCutoff = Math.max(1, Math.round(nd * 0.05));
  const rare = A.prods.filter((p) => p.days <= rareCutoff).length;
  const everyDay = A.prods.filter((p) => p.days >= nd).length;
  const share = (v) => pct(A.total ? v / A.total : 0);

  const facts = {
    trend: `Highest day ${dayMonth(A.days[iMax])} (${fmt0(A.daily[iMax])}), lowest ${dayMonth(A.days[iMin])} (${fmt0(A.daily[iMin])}). `
      + `The 5 biggest days made ${share(sum(byDay.slice(0, 5)))} of all sales. Trend: ${A.slope >= 0 ? '+' : '−'}${fmt0(Math.abs(A.slope * 30))} per 30 days.`,
    type: nonFeeTypes.length
      ? `${nonFeeTypes[0].name} is ${share(nonFeeTypes[0].net)} of sales`
        + (nonFeeTypes[1] ? `; the top two types together are ${share(nonFeeTypes[0].net + nonFeeTypes[1].net)}.` : '.')
      : '',
    week: weekdays.length > 1
      ? `Busiest: ${busiest.name} (${fmt0(busiest.mean)} a day). Quietest: ${quietest.name} (${fmt0(quietest.mean)} a day), ${pct(1 - quietest.mean / busiest.mean)} lower.`
      : '',
    top: `The top 15 products make ${share(sum(A.prods.slice(0, 15).map((p) => p.net)))} of sales. The number 1 product alone makes ${pct(A.total ? A.prods[0].net / A.total : 0, 1)}.`,
    abc: `${fmtN(A.abc[0].n)} class A products (${pct(A.abc[0].shareProducts)} of products) bring in ${pct(A.abc[0].shareRevenue)} of product revenue. ${fmtN(A.abc[2].n)} products are class C.`,
    hist: `Half of all days fall between ${fmt0(dd.q1)} and ${fmt0(dd.q3)}. ${bigDays} ${plural(bigDays, 'day')} had more than double the median day (${fmt0(dd.median)}).`,
    box: steadiness.length > 1 ? `Steadiest type: ${steadiness[0].name}. Most uneven: ${steadiness[steadiness.length - 1].name}.` : '',
    desc: `Mean day ${fmt0(dd.mean)}, median day ${fmt0(dd.median)}; the mean is ${pct(dd.median ? Math.abs(dd.mean / dd.median - 1) : 0)} `
      + `${dd.mean >= dd.median ? 'above' : 'below'} the median. Coefficient of variation ${pct(dd.cv)}.`,
    prod: `${fmtN(everyDay)} ${plural(everyDay, 'product')} sold on every day. ${fmtN(rare)} ${plural(rare, 'product')} sold on ${rareCutoff} ${plural(rareCutoff, 'day')} or fewer.`,
  };
  for (const [key, text] of Object.entries(facts)) {
    const el = $(`#gf-${key}`);
    if (el) el.textContent = text;
  }
}
