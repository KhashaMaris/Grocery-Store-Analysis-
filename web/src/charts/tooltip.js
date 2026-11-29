/* One shared tooltip. Any chart element with a data-tip attribute shows its text on hover;
   elements marked data-no-tip (like the trend chart's crosshair area) manage the tooltip themselves. */
let tip = null;

export function initTooltips(element) {
  tip = element;
  document.addEventListener('mousemove', (e) => {
    if (!e.target.closest || e.target.closest('[data-no-tip]')) return;
    const g = e.target.closest('[data-tip]');
    if (g) showTip(e, g.getAttribute('data-tip')); else hideTip();
  });
}

export function showTip(e, text) {
  if (!tip) return;
  tip.textContent = text;
  tip.classList.remove('hidden');
  const r = tip.getBoundingClientRect();
  let x = e.clientX + 14, y = e.clientY + 14;
  if (x + r.width > innerWidth - 8) x = e.clientX - r.width - 14;
  if (y + r.height > innerHeight - 8) y = e.clientY - r.height - 14;
  tip.style.left = `${Math.max(8, x)}px`;
  tip.style.top = `${Math.max(8, y)}px`;
}

export function hideTip() {
  tip?.classList.add('hidden');
}
