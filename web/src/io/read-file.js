import { parseDelimited } from './parse-csv.js';

/* SheetJS reads Excel files. It is only fetched the first time someone opens an .xlsx/.xls,
   so CSV files work fully offline. The file itself never leaves the browser.
   0.20.3 from SheetJS's own CDN (cdnjs stops at 0.18.5, which has known flaws with crafted files).
   The integrity hash makes the browser refuse the script if the CDN ever serves anything else.
   To update: change the version, then put the new file's hash here:
     curl -s <url> | openssl dgst -sha384 -binary | openssl base64 -A */
const SHEETJS = {
  url: 'https://cdn.sheetjs.com/xlsx-0.20.3/package/dist/xlsx.full.min.js',
  integrity: 'sha384-EnyY0/GSHQGSxSgMwaIPzSESbqoOLSexfnSMN2AP+39Ckmn92stwABZynq1JyzdT',
};
let sheetJs = null;

function loadSheetJs() {
  if (window.XLSX) return Promise.resolve(window.XLSX);
  if (sheetJs) return sheetJs;
  sheetJs = new Promise((resolve, reject) => {
    const s = document.createElement('script');
    s.src = SHEETJS.url;
    s.integrity = SHEETJS.integrity;
    s.crossOrigin = 'anonymous';
    s.referrerPolicy = 'no-referrer';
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
