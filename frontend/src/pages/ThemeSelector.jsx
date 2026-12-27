import { useLayoutEffect, useSyncExternalStore } from 'react';
import { getResolvedTheme, setThemePreference, subscribeToTheme, watchTheme } from '../theme.js';
import '../dark-theme.css';

export function ThemeWatcher() {
  useLayoutEffect(() => watchTheme(), []);
  return null;
}

export function ThemeSelector() {
  const theme = useSyncExternalStore(subscribeToTheme, getResolvedTheme);
  const dark = theme === 'dark';
  const label = dark ? 'Switch to light mode' : 'Switch to dark mode';

  return (
    <button
      type="button"
      className="secondary-button theme-toggle"
      aria-label={label}
      title={label}
      onClick={() => setThemePreference(dark ? 'light' : 'dark')}
    >
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
        focusable="false"
      >
        {dark ? (
          <>
            <circle cx="12" cy="12" r="4" />
            <path d="M12 2v2m0 16v2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M2 12h2m16 0h2M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42" />
          </>
        ) : (
          <path d="M20.9 13A9 9 0 0 1 11 3.1 9 9 0 1 0 20.9 13Z" />
        )}
      </svg>
    </button>
  );
}
