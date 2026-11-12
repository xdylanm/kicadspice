// Browser storage for per-viewer UI state (panel sizes, workspace layouts). Storage can be
// unavailable (private windows, blocked site data) or hold unreadable values; every access is
// guarded so the UI falls back to defaults and keeps working.

export function loadJSON(key, fallback) {
  try {
    const text = window.localStorage.getItem(key);
    return text === null ? fallback : JSON.parse(text);
  } catch {
    return fallback;
  }
}

export function saveJSON(key, value) {
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
  } catch {
    /* storage unavailable or full: the state simply is not remembered */
  }
}
