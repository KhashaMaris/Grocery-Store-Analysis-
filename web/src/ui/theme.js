import { store } from '../lib/dom.js';

/* Light / dark toggle. The choice is remembered in this browser; otherwise the OS setting is used. */
export function initTheme(button) {
  const root = document.documentElement;
  const saved = store.get('sid-theme');
  if (saved) root.dataset.theme = saved;
  const system = matchMedia('(prefers-color-scheme: dark)');
  const isDark = () => (root.dataset.theme ? root.dataset.theme === 'dark' : system.matches);
  const label = () => { button.textContent = isDark() ? 'Light mode' : 'Dark mode'; };

  label();
  button.addEventListener('click', () => {
    root.dataset.theme = isDark() ? 'light' : 'dark';
    store.set('sid-theme', root.dataset.theme);
    label();
  });
  system.addEventListener('change', label);
}
