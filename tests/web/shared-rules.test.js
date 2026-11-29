/* The JavaScript side of shared/test-cases.json. tests/python/test_shared_rules.py checks the same cases in Python. */
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { assignAbc } from '../../web/src/analysis/abc.js';
import { createCategoriser } from '../../web/src/cleaning/categorise.js';
import { parseNumber } from '../../web/src/cleaning/numbers.js';
import { CASES, RULES } from './helpers.js';

const categoriser = createCategoriser(RULES);

test('product types', () => {
  for (const [title, expected] of CASES.product_type) assert.equal(categoriser.typeOf(title), expected, title);
});

test('fee lines', () => {
  for (const [title, expected] of CASES.fee) assert.equal(categoriser.isFee(title, categoriser.typeOf(title)), expected, title);
});

test('total rows', () => {
  for (const [cell, expected] of CASES.total_row) assert.equal(categoriser.isTotalLabel(cell), expected, JSON.stringify(cell));
});

test('numbers', () => {
  for (const [text, expected] of CASES.number) {
    const got = parseNumber(text);
    if (expected === null) assert.ok(Number.isNaN(got), text);
    else assert.ok(Math.abs(got - expected) < 1e-9, `${text}: ${got}`);
  }
});

test('ABC classes', () => {
  for (const [nets, expected] of CASES.abc) {
    const products = nets.map((net, i) => ({ name: `p${i}`, net, fee: false }));
    assignAbc(products);
    assert.deepEqual(products.map((p) => p.abc), expected, JSON.stringify(nets));
  }
});

test('custom rules are checked before the built-in ones', () => {
  const custom = createCategoriser(RULES, [['Beverages', ['kombucha', 'lassi']]]);
  assert.equal(custom.typeOf('Kombucha ginger 330 ml'), 'Beverages');
  assert.equal(categoriser.typeOf('Kombucha ginger 330 ml'), RULES.default);
});

test('extra fee words are plain substrings', () => {
  assert.ok(categoriser.isFee('Courier service', null, ['courier']));
  assert.ok(!categoriser.isFee('Coffee beans', null, ['courier']));
});
