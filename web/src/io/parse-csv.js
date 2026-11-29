/* Parse CSV / TSV / semicolon-separated text into an array of rows (arrays of strings).
   Handles quoted cells, doubled quotes, line breaks inside quotes, CRLF and a UTF-8 BOM.
   The delimiter is whichever of tab, semicolon or comma appears most in the first line. */
export function parseDelimited(text) {
  text = text.replace(/^﻿/, '');
  const firstLine = text.slice(0, text.indexOf('\n') + 1 || text.length);
  const count = (ch) => firstLine.split(ch).length - 1;
  const delim = ['\t', ';', ','].sort((a, b) => count(b) - count(a))[0];

  const rows = [];
  let row = [], cell = '', quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"') {
        if (text[i + 1] === '"') { cell += '"'; i++; } else quoted = false;
      } else cell += c;
    } else if (c === '"' && cell === '') quoted = true;
    else if (c === delim) { row.push(cell); cell = ''; }
    else if (c === '\n' || c === '\r') {
      if (c === '\r' && text[i + 1] === '\n') i++;
      row.push(cell); rows.push(row); row = []; cell = '';
    } else cell += c;
  }
  if (cell !== '' || row.length) { row.push(cell); rows.push(row); }
  return rows;
}

/* quote a value for CSV output */
export const csvCell = (v) => {
  const s = String(v);
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};
