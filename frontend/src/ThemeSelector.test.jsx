import { act, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ThemeSelector } from './pages/ThemeSelector.jsx';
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
    render(<ThemeSelector />);
    expect(screen.getByLabelText('Theme')).toHaveValue('system');
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark');

    changeSystem(false);
    expect(document.documentElement).toHaveAttribute('data-theme', 'light');
    changeSystem(true);
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark');
  });

  it('remembers a manual choice and allows returning to the system theme', () => {
    const { unmount } = render(<ThemeSelector />);
    fireEvent.change(screen.getByLabelText('Theme'), { target: { value: 'dark' } });
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark');
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe('dark');
    unmount();

    render(<ThemeSelector />);
    expect(screen.getByLabelText('Theme')).toHaveValue('dark');
    fireEvent.change(screen.getByLabelText('Theme'), { target: { value: 'light' } });
    changeSystem(true);
    expect(document.documentElement).toHaveAttribute('data-theme', 'light');

    fireEvent.change(screen.getByLabelText('Theme'), { target: { value: 'system' } });
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark');
  });

  it('uses the system theme for an invalid saved preference and syncs other tabs', () => {
    localStorage.setItem(THEME_STORAGE_KEY, 'invalid');
    media.matches = true;
    render(<ThemeSelector />);
    expect(screen.getByLabelText('Theme')).toHaveValue('system');
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark');

    act(() => {
      localStorage.setItem(THEME_STORAGE_KEY, 'light');
      window.dispatchEvent(new StorageEvent('storage', { key: THEME_STORAGE_KEY }));
    });
    expect(screen.getByLabelText('Theme')).toHaveValue('light');
    expect(document.documentElement).toHaveAttribute('data-theme', 'light');
  });

  it('allows changing the theme when browser storage is unavailable', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('Storage unavailable');
    });
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('Storage unavailable');
    });
    render(<ThemeSelector />);
    fireEvent.change(screen.getByLabelText('Theme'), { target: { value: 'dark' } });
    expect(screen.getByLabelText('Theme')).toHaveValue('dark');
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark');
    changeSystem(false);
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark');
  });
});
