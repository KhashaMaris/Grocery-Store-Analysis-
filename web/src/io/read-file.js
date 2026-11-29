import { parseDelimited } from './parse-csv.js';

/* SheetJS reads Excel files. It is only fetched the first time someone opens an .xlsx/.xls,
   so CSV files work fully offline. The file itself never leaves the browser. */
const SHEETJS_URL = 'https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js';
let sheetJs = null;

function loadSheetJs() {
  if (window.XLSX) return Promise.resolve(window.XLSX);
  if (sheetJs) return sheetJs;
  sheetJs = new Promise((resolve, reject) => {
    const s = document.createElement('script');
    s.src = SHEETJS_URL;
    s.onload = () => resolve(window.XLSX);
    s.onerror = () => {
      sheetJs = null;
      reject(new Error('Could not load the Excel reader. Excel files need an internet connection the first time; or save the sheet as CSV and open that.'));
    };
    document.head.appendChild(s);
  });
  return sheetJs;
}

export const isExcel = (name) => /\.(xlsx|xls)$/i.test(name);

/* Returns { rows, sheet }: rows as arrays of cells, and the sheet name when a workbook had several. */
export async function readFile(file) {
  if (!isExcel(file.name)) return { rows: parseDelimited(await file.text()), sheet: '' };

  const XLSX = await loadSheetJs();
  const wb = XLSX.read(await file.arrayBuffer(), { type: 'array', cellDates: true });
  let best = null; // the sheet with the most rows
  for (const name of wb.SheetNames) {
    const rows = XLSX.utils.sheet_to_json(wb.Sheets[name], { header: 1, raw: true, defval: '' });
    if (!best || rows.length > best.rows.length) best = { name, rows };
  }
  return { rows: best ? best.rows : [], sheet: best && wb.SheetNames.length > 1 ? best.name : '' };
}
