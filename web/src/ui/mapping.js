import { FIELDS } from '../cleaning/columns.js';
import { $, esc } from '../lib/dom.js';

/* The "Columns" panel: which column holds each field, the date format, the currency label,
   and the shop's own fee and product type keywords (saved in this browser only).
   onChange(patch) is called with the changed part only: { map: { field: column } } or { opts: { name: value } }. */
export function renderMapping(container, { header, map, opts, unit }, onChange) {
  const columnOptions = ['<option value="-1">(none)</option>', ...header.map((h, i) => `<option value="${i}">${esc(h)}</option>`)].join('');
  container.innerHTML = [
    ...FIELDS.map((f) => `<div><label for="m-${f.k}">${esc(f.label)}${f.req ? ' <span class="req">*</span>' : ''}</label>`
      + `<select id="m-${f.k}" data-k="${f.k}">${columnOptions}</select></div>`),
    `<div><label for="m-order">Date format</label><select id="m-order">
      <option value="auto">Detect automatically</option><option value="dmy">Day / month / year</option><option value="mdy">Month / day / year</option>
    </select></div>`,
    '<div><label for="m-unit">Currency label</label><input id="m-unit" type="text" maxlength="6" placeholder="e.g. $, €, USD"></div>',
    `<div class="span-all"><label for="m-fee">Extra fee or service keywords, comma separated (saved in this browser only)</label>
      <input id="m-fee" type="text" placeholder="e.g. courier, gift wrap"></div>`,
    `<div class="span-all"><label for="m-rules">Your own product type keywords, one type per line as "Type: word, word". Checked before the built-in ones; any language works (saved in this browser only)</label>
      <textarea id="m-rules" rows="4" placeholder="Beverages: kombucha, lassi&#10;Fresh &amp; prepared food: paneer, kimchi"></textarea></div>`,
  ].join('');

  for (const f of FIELDS) $(`#m-${f.k}`).value = map[f.k];
  $('#m-order').value = opts.order;
  $('#m-unit').value = unit;
  $('#m-fee').value = opts.feeWords.join(', ');
  $('#m-rules').value = opts.customRulesText;

  container.querySelectorAll('select[data-k]').forEach((sel) =>
    sel.addEventListener('change', () => onChange({ map: { [sel.dataset.k]: +sel.value } })));
  $('#m-order').addEventListener('change', (e) => onChange({ opts: { order: e.target.value } }));
  $('#m-unit').addEventListener('change', (e) => onChange({ opts: { unit: e.target.value.trim() } }));
  $('#m-fee').addEventListener('change', (e) =>
    onChange({ opts: { feeWords: e.target.value.split(',').map((w) => w.trim().toLowerCase()).filter(Boolean) } }));
  $('#m-rules').addEventListener('change', (e) => onChange({ opts: { customRulesText: e.target.value } }));
}

export const missingFields = (map) => FIELDS.filter((f) => f.req && map[f.k] < 0).map((f) => f.label);
