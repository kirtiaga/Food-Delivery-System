export const THEME_STORAGE_KEY = 'food-delivery-theme';
const THEME_EVENT = 'food-delivery-theme-change';
const QUERY = '(prefers-color-scheme: dark)';

let memoryPreference = null;

function validPreference(value) {
  return value === 'light' || value === 'dark' || value === 'system' ? value : 'system';
}

export function getThemePreference() {
  if (memoryPreference !== null) return memoryPreference;
  try {
    return validPreference(window.localStorage.getItem(THEME_STORAGE_KEY));
  } catch {
    // Storage may be unavailable; the current page can still change its theme.
    return 'system';
  }
}

function systemMedia() {
  return typeof window.matchMedia === 'function' ? window.matchMedia(QUERY) : null;
}

export function getResolvedTheme() {
  const preference = getThemePreference();
  return preference === 'system' ? (systemMedia()?.matches ? 'dark' : 'light') : preference;
}

export function applyTheme() {
  const theme = getResolvedTheme();
  document.documentElement.dataset.theme = theme;
  document.documentElement.style.colorScheme = theme;
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute('content', theme === 'dark' ? '#101815' : '#f5f7fb');
  window.dispatchEvent(new Event(THEME_EVENT));
}

export function setThemePreference(value) {
  const preference = validPreference(value);
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, preference);
    memoryPreference = null;
  } catch {
    // Keep the selection for this page when browser storage is unavailable.
    memoryPreference = preference;
  }
  applyTheme();
}

export function subscribeToTheme(listener) {
  window.addEventListener(THEME_EVENT, listener);
  return () => window.removeEventListener(THEME_EVENT, listener);
}

export function watchTheme() {
  const media = systemMedia();
  function onStorage(event) {
    if (event.key === THEME_STORAGE_KEY || event.key === null) {
      memoryPreference = null;
      applyTheme();
    }
  }
  applyTheme();
  if (media?.addEventListener) media.addEventListener('change', applyTheme);
  else if (media?.addListener) media.addListener(applyTheme);
  window.addEventListener('storage', onStorage);
  return () => {
    if (media?.removeEventListener) media.removeEventListener('change', applyTheme);
    else if (media?.removeListener) media.removeListener(applyTheme);
    window.removeEventListener('storage', onStorage);
  };
}
