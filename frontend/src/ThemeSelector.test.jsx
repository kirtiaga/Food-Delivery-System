import { act, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ThemeSelector, ThemeWatcher } from './pages/ThemeSelector.jsx';
import { THEME_STORAGE_KEY } from './theme.js';

let media;

beforeEach(() => {
  localStorage.clear();
  media = new EventTarget();
  media.matches = false;
  vi.stubGlobal(
    'matchMedia',
    vi.fn(() => media),
  );
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  localStorage.clear();
  delete document.documentElement.dataset.theme;
  document.documentElement.style.colorScheme = '';
});

function changeSystem(dark) {
  act(() => {
    media.matches = dark;
    media.dispatchEvent(new Event('change'));
  });
}

describe('theme selection', () => {
  it('follows system changes by default', () => {
    media.matches = true;
    render(
      <>
        <ThemeWatcher />
        <ThemeSelector />
      </>,
    );
    expect(screen.queryByRole('combobox')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Switch to light mode' })).toBeVisible();
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark');

    changeSystem(false);
    expect(screen.getByRole('button', { name: 'Switch to dark mode' })).toBeVisible();
    expect(document.documentElement).toHaveAttribute('data-theme', 'light');
    changeSystem(true);
    expect(screen.getByRole('button', { name: 'Switch to light mode' })).toBeVisible();
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark');
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBeNull();
  });

  it('remembers a manual choice when the system theme changes', () => {
    const { unmount } = render(
      <>
        <ThemeWatcher />
        <ThemeSelector />
      </>,
    );
    fireEvent.click(screen.getByRole('button', { name: 'Switch to dark mode' }));
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark');
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe('dark');
    unmount();

    render(
      <>
        <ThemeWatcher />
        <ThemeSelector />
      </>,
    );
    expect(screen.getByRole('button', { name: 'Switch to light mode' })).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Switch to light mode' }));
    changeSystem(true);
    expect(document.documentElement).toHaveAttribute('data-theme', 'light');
    expect(screen.getByRole('button', { name: 'Switch to dark mode' })).toBeVisible();
  });

  it('uses the system theme for an invalid saved preference and syncs other tabs', () => {
    localStorage.setItem(THEME_STORAGE_KEY, 'invalid');
    media.matches = true;
    render(
      <>
        <ThemeWatcher />
        <ThemeSelector />
      </>,
    );
    expect(screen.getByRole('button', { name: 'Switch to light mode' })).toBeVisible();
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark');

    act(() => {
      localStorage.setItem(THEME_STORAGE_KEY, 'light');
      window.dispatchEvent(new StorageEvent('storage', { key: THEME_STORAGE_KEY }));
    });
    expect(screen.getByRole('button', { name: 'Switch to dark mode' })).toBeVisible();
    expect(document.documentElement).toHaveAttribute('data-theme', 'light');
  });

  it('allows changing the theme when browser storage is unavailable', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('Storage unavailable');
    });
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('Storage unavailable');
    });
    render(
      <>
        <ThemeWatcher />
        <ThemeSelector />
      </>,
    );
    fireEvent.click(screen.getByRole('button', { name: 'Switch to dark mode' }));
    expect(screen.getByRole('button', { name: 'Switch to light mode' })).toBeVisible();
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark');
    changeSystem(false);
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark');
  });
});
