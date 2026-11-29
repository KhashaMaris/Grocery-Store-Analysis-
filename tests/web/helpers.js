import { readFileSync } from 'node:fs';

const read = (path) => JSON.parse(readFileSync(new URL(path, import.meta.url), 'utf8'));

export const RULES = read('../../shared/category_rules.json');
export const CASES = read('../../shared/test-cases.json');
