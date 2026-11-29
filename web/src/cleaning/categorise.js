/* Product types from keywords, fee detection and total-row detection.
   The rules live in shared/category_rules.json and are also used by the Python pipeline;
   that file's "_about" explains the matching. Both implementations are checked against
   shared/test-cases.json. */

const escapeRe = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const NOT_WORD_BEFORE = '(?<![\\p{L}\\p{N}])';
const NOT_WORD_AFTER = '(?![\\p{L}\\p{N}])';

/* 'bun' matches "bun" and "buns" but not "bunch"; 'tooth*' matches any word starting "tooth" */
export function keywordPattern(keyword) {
  const k = keyword.trim().toLowerCase();
  const body = k.endsWith('*')
    ? escapeRe(k.slice(0, -1))
    : `${escapeRe(k)}(?:e?s)?${NOT_WORD_AFTER}`;
  return new RegExp(NOT_WORD_BEFORE + body, 'u');
}

const compile = (rules) =>
  rules.map(([type, keywords]) => [type, keywords.map((k) => ({ length: k.replace(/\*$/, '').length, re: keywordPattern(k) }))]);

/* The longest matching keyword wins, so 'sweet potato' beats 'sweet'; on a tie the earlier type wins. */
function bestMatch(title, compiled) {
  let best = null, bestLength = 0;
  for (const [type, patterns] of compiled) {
    for (const p of patterns) {
      if (p.length > bestLength && p.re.test(title)) { best = type; bestLength = p.length; }
    }
  }
  return best;
}

/* "Beverages: kombucha, lassi" lines typed on the page -> [['Beverages', ['kombucha', 'lassi']]] */
export function parseCustomRules(text) {
  return String(text || '')
    .split(/\n/)
    .map((line) => line.match(/^\s*([^:]+?)\s*:\s*(.+)$/))
    .filter(Boolean)
    .map((m) => [m[1], m[2].split(',').map((w) => w.trim()).filter(Boolean)])
    .filter(([, words]) => words.length);
}

/* Build the categoriser from the shared rules file (and optional custom rules typed on the page,
   which are checked first). */
export function createCategoriser(rulesFile, customRules = []) {
  const builtIn = compile(rulesFile.rules);
  const custom = compile(customRules);
  const feeRule = builtIn.find(([type]) => type === rulesFile.fee_type);
  const feeOnly = feeRule ? [feeRule] : [];
  const totals = new Set(rulesFile.total_labels.map((t) => t.toLowerCase()));

  return {
    feeType: rulesFile.fee_type,
    defaultType: rulesFile.default,
    typeOf(title) {
      const s = String(title).toLowerCase();
      return bestMatch(s, custom) || bestMatch(s, builtIn) || rulesFile.default;
    },
    /* extraWords: plain substrings typed on the page, e.g. a shop's own service line names */
    isFee(title, type, extraWords = []) {
      const s = String(title).toLowerCase();
      return type === rulesFile.fee_type || bestMatch(s, feeOnly) !== null || extraWords.some((w) => s.includes(w));
    },
    /* only a cell that is exactly a total label counts, so "Total Wash detergent" is a product */
    isTotalLabel(cell) {
      const s = String(cell ?? '').toLowerCase().replace(/[:\s]+$/, '').replace(/\s+/g, ' ').trim();
      return s !== '' && totals.has(s);
    },
  };
}
