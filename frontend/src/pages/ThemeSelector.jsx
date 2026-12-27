import { useLayoutEffect, useSyncExternalStore } from 'react';
import { getThemePreference, setThemePreference, subscribeToTheme, watchTheme } from '../theme.js';
import '../dark-theme.css';

export function ThemeSelector() {
  const preference = useSyncExternalStore(subscribeToTheme, getThemePreference);

  useLayoutEffect(() => watchTheme(), []);

  return (
    <div className="theme-toolbar">
      <label htmlFor="theme-preference">Theme</label>
      <select
        id="theme-preference"
        value={preference}
        onChange={(event) => setThemePreference(event.target.value)}
      >
        <option value="system">System</option>
        <option value="light">Light</option>
        <option value="dark">Dark</option>
      </select>
    </div>
  );
}
