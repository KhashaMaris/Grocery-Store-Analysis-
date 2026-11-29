/* Sales Import Dashboard: wiring. Opens a file, keeps the current state, and redraws when
   the user changes a column or setting. The work itself lives in cleaning/, analysis/,
   charts/ and ui/. */
import { analyse } from './analysis/analyse.js';
import { createCategoriser, parseCustomRules } from './cleaning/categorise.js';
import { cleanRows } from './cleaning/clean.js';
import { guessMapping, isValidMapping, normHeader, splitHeader } from './cleaning/columns.js';
import { cleanedCsv } from './cleaning/export.js';
import RULES from './cleaning/rules.js';
import { hideTip, initTooltips } from './charts/tooltip.js';
import { isExcel, readFile } from './io/read-file.js';
import { $, esc, store } from './lib/dom.js';
import { setUnit } from './lib/format.js';
import { sampleRows } from './sample-data.js';
import { drawDashboard } from './ui/dashboard.js';
import { guideFacts, initGuides } from './ui/guides.js';
import { missingFields, renderMapping } from './ui/mapping.js';
import { createProductsTable } from './ui/products-table.js';
import { cleaningReport } from './ui/report.js';
import { initTheme } from './ui/theme.js';

const MAX_FILE_BYTES = 200 * 1024 * 1024;

const state = {
  raw: null,      // { header, body, skippedTop, excel }
  map: null,      // field -> column index
  opts: null,     // { order, unit, feeWords, customRulesText }
  cleaned: null,  // { rows, report, unit }
  analysis: null, // from analyse()
};
const table = createProductsTable();

const mappingKey = () => `sid-map:${state.raw.header.map(normHeader).join('|')}`;
const showGrid = (show) => document.querySelector('.grid').classList.toggle('hidden', !show);
const notice = (html) => { $('#kpis').innerHTML = `<div class="card err span-all">${html}</div>`; };

/* clean, analyse and draw with the current file, mapping and settings */
function run() {
  hideTip();
  const missing = missingFields(state.map);
  $('#map-state').textContent = missing.length ? `Needs: ${missing.join(', ')}` : 'Matched';
  if (missing.length) {
    $('#map-panel').open = true;
    notice(`Pick the ${esc(missing.join(' and '))} column${missing.length > 1 ? 's' : ''} under Columns to draw the charts.`);
    showGrid(false);
    return;
  }

  const categoriser = createCategoriser(RULES, parseCustomRules(state.opts.customRulesText));
  state.cleaned = cleanRows(state.raw, state.map, state.opts, categoriser);
  setUnit(state.cleaned.unit);
  if (state.opts.unit === null) $('#m-unit').value = state.cleaned.unit;
  $('#clean').innerHTML = cleaningReport(state.cleaned.report, { autoOrder: state.opts.order === 'auto', defaultType: categoriser.defaultType });

  if (!state.cleaned.rows.length) {
    $('#map-panel').open = true;
    $('#clean-panel').open = true;
    notice('No usable rows. Check that the Date and Net sales columns are the right ones.');
    showGrid(false);
    return;
  }
  showGrid(true);
  state.analysis = analyse(state.cleaned.rows, categoriser.feeType);
  draw();
}

function draw() {
  drawDashboard(state.analysis);
  table.setAnalysis(state.analysis);
  table.render();
  guideFacts(state.analysis);
}

/* a change from the Columns panel */
function applySettings({ map, opts }) {
  if (map) {
    state.map = { ...state.map, ...map };
    store.set(mappingKey(), state.map);
  }
  if (opts) {
    state.opts = { ...state.opts, ...opts };
    if ('feeWords' in opts) store.set('sid-fee-words', opts.feeWords);
    if ('customRulesText' in opts) store.set('sid-type-rules', opts.customRulesText);
  }
  run();
}

function load(rows, name, meta, excel) {
  if (rows.length < 2) throw new Error('The file looks empty: no rows under a header.');
  state.raw = { ...splitHeader(rows), excel };
  const saved = store.get(mappingKey());
  state.map = isValidMapping(saved, state.raw.header) ? saved : guessMapping(state.raw.header);
  state.opts = {
    order: 'auto',
    unit: null,
    feeWords: store.get('sid-fee-words') || [],
    customRulesText: store.get('sid-type-rules') || '',
  };
  table.reset();

  $('#fname').textContent = name;
  $('#fmeta').textContent = meta;
  $('#drop').classList.add('hidden');
  $('#app').classList.remove('hidden');
  $('#err').classList.add('hidden');
  $('#map-panel').open = false;
  $('#clean-panel').open = false;
  renderMapping($('#map'), { header: state.raw.header, map: state.map, opts: state.opts, unit: '' }, applySettings);
  run();
}

function showError(message) {
  $('#drop').classList.remove('hidden');
  $('#app').classList.add('hidden');
  const e = $('#err');
  e.textContent = message;
  e.classList.remove('hidden');
}

async function openFile(file) {
  $('#err').classList.add('hidden');
  if (!file) return;
  if (file.size > MAX_FILE_BYTES) { showError('That file is over 200 MB, which is too big to read in a browser tab.'); return; }
  try {
    const { rows, sheet } = await readFile(file);
    const meta = `${(file.size / 1024).toFixed(0)} KB${sheet ? ` · sheet "${sheet}"` : ''}`;
    load(rows, file.name, meta, isExcel(file.name));
  } catch (e) {
    showError(e.message || String(e));
  }
}

function downloadCleaned() {
  if (!state.cleaned) return;
  const blob = new Blob([`﻿${cleanedCsv(state.cleaned.rows, state.analysis.prods)}`], { type: 'text/csv;charset=utf-8' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `${$('#fname').textContent.replace(/\.[^.]+$/, '') || 'sales'} (cleaned).csv`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function reset() {
  $('#app').classList.add('hidden');
  $('#drop').classList.remove('hidden');
  Object.assign(state, { raw: null, map: null, cleaned: null, analysis: null });
  hideTip();
}

/* ---- start up ---- */
initTheme($('#theme'));
initTooltips($('#tip'));
initGuides($('#guides'));

$('#file').addEventListener('change', (e) => { openFile(e.target.files[0]); e.target.value = ''; });
$('#sample').addEventListener('click', () => load(sampleRows(), 'Made-up sample data', 'random numbers, not a real store', false));
$('#download').addEventListener('click', downloadCleaned);
$('#reset').addEventListener('click', reset);

const drop = $('#drop');
['dragenter', 'dragover'].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add('over'); }));
['dragleave', 'drop'].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove('over'); }));
drop.addEventListener('drop', (e) => openFile(e.dataTransfer.files[0]));
// dropping a new file anywhere on the dashboard opens it too
addEventListener('dragover', (e) => e.preventDefault());
addEventListener('drop', (e) => { e.preventDefault(); if (!$('#app').classList.contains('hidden')) openFile(e.dataTransfer.files[0]); });

let resizeTimer;
addEventListener('resize', () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(() => state.analysis && draw(), 150); });
