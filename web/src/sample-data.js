/* Made-up sales rows for the "Try with made-up data" button: invented products and random
   amounts from a fixed seed, in the same shape as a Shopify "Sales by product" export. */
const NAMES = [
  'Jasmine tea 200 ml', 'Instant coffee sachets', 'Orange juice 1 L', 'Mineral water 600 ml', 'Chocolate wafer',
  'Potato chips', 'Butter cookies', 'Rice 5 kg', 'Instant noodles chicken', 'Soy sauce 600 ml', 'Cooking flour 1 kg',
  'Coconut milk 400 ml', 'Fresh chicken 1 kg', 'Eggs 10 pack', 'Bananas', 'Tofu', 'Shampoo 340 ml', 'Bath soap',
  'Toothpaste', 'Chili sauce', 'Sweet bread', 'Ice cream cup', 'Green tea drink', 'Delivery fee',
];

export function sampleRows() {
  let seed = 7;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const base = NAMES.map((_, i) => 400 / (i + 1.5) + rnd() * 20);
  const rows = [['Day', 'Product title', 'Net items sold', 'Net sales']];
  const start = Date.UTC(2025, 0, 6);
  for (let d = 0; d < 120; d++) {
    const day = new Date(start + d * 864e5), weekday = day.getUTCDay();
    const lift = (weekday === 5 || weekday === 6 ? 1.35 : 1) * (1 + d / 400);
    NAMES.forEach((name, i) => {
      if (rnd() < 0.25 + i * 0.02) return;
      const qty = Math.max(1, Math.round(base[i] / 12 * lift * (0.5 + rnd())));
      const price = name === 'Delivery fee' ? 10 : 2 + (i * 37 % 23);
      rows.push([day.toISOString().slice(0, 10), name, String(qty), (qty * price * (0.9 + rnd() * 0.1)).toFixed(2)]);
    });
  }
  rows.push(['', 'Total', '', '']); // a summary row, which the cleaner should remove
  return rows;
}
