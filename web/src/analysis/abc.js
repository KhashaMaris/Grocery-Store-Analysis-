import { sum } from './stats.js';

/* ABC analysis. Products must be sorted by net sales, largest first.
   A = products bringing in the first 80% of revenue, B = the next 15%, C = the last 5%.
   Fee and service lines get no class. Products with the same sales (to the cent) share the
   class of the first of them, so a cut never splits identical products by sort order.
   Sets p.abc on each product and returns a summary per class.
   python/sales_insights/insights/cards.py uses the same rules. */
export function assignAbc(products) {
  const goods = products.filter((p) => !p.fee);
  const total = sum(goods.map((p) => p.net));
  const firstShareFor = new Map();
  let running = 0;
  for (const p of goods) {
    const key = Math.round(p.net * 100);
    if (!firstShareFor.has(key)) firstShareFor.set(key, total ? running / total : 0);
    const before = firstShareFor.get(key);
    p.abc = before < 0.8 ? 'A' : before < 0.95 ? 'B' : 'C';
    running += p.net;
  }
  for (const p of products) if (p.fee) p.abc = null;

  return ['A', 'B', 'C'].map((k) => {
    const inClass = goods.filter((p) => p.abc === k);
    return {
      k,
      n: inClass.length,
      shareProducts: goods.length ? inClass.length / goods.length : 0,
      shareRevenue: total ? sum(inClass.map((p) => p.net)) / total : 0,
    };
  });
}
