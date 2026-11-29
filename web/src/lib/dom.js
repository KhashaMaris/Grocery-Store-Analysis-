/* Small DOM and storage helpers used across the UI modules. */

export const $ = (selector) => document.querySelector(selector);

export const esc = (s) =>
  String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

/* localStorage can be missing or blocked (private windows, file:// in some browsers),
   so every read and write is wrapped and simply does nothing when it fails. */
export const store = {
  get(key) {
    try { return JSON.parse(localStorage.getItem(key)); } catch { return null; }
  },
  set(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* storage unavailable */ }
  },
};
