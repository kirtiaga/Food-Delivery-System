import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

function jsonResponse(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

let held;
let listeners;

async function loadTab() {
  vi.resetModules();
  const tab = await import('./tabSession.js');
  const api = await import('./api.js');
  return { tab, api };
}

beforeEach(() => {
  sessionStorage.clear();
  window.history.replaceState({}, '', '/login');
  held = new Set();
  listeners = [];
  Object.defineProperty(navigator, 'locks', {
    configurable: true,
    value: {
      request: async (name, options, callback) => {
        if (typeof options === 'function') return options();
        if (held.has(name)) return callback(null);
        held.add(name);
        try {
          return await callback({ name });
        } finally {
          held.delete(name);
        }
      },
    },
  });
  const original = window.addEventListener.bind(window);
  vi.spyOn(window, 'addEventListener').mockImplementation((type, listener, options) => {
    listeners.push([type, listener, options]);
    return original(type, listener, options);
  });
  globalThis.fetch = vi.fn(async () => jsonResponse({ user: { id: 1 } }));
});

afterEach(() => {
  for (const [type, listener, options] of listeners) {
    if (type === 'pagehide') listener(new Event('pagehide'));
    window.removeEventListener(type, listener, options);
  }
  vi.restoreAllMocks();
  Object.defineProperty(navigator, 'locks', { configurable: true, value: undefined });
  for (const part of document.cookie.split('; ')) {
    const name = part.split('=')[0];
    if (name) document.cookie = `${name}=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT`;
  }
  sessionStorage.clear();
});

describe('tab sessions', () => {
  it('sends requests and CSRF tokens for the current tab only', async () => {
    const { tab, api } = await loadTab();
    await tab.initializeTabSession();
    const id = tab.getAuthTabId();
    expect(id).toMatch(/^[a-f0-9]{32}$/);

    document.cookie = `csrf_access_token_${id}=current; path=/`;
    document.cookie = 'csrf_access_token_other=other; path=/';
    await api.logout();

    expect(globalThis.fetch).toHaveBeenCalledTimes(1);
    const [url, options] = globalThis.fetch.mock.calls[0];
    expect(url).toBe(`/api/tabs/${id}/auth/logout`);
    expect(options.headers.get('X-CSRF-TOKEN')).toBe('current');
  });

  it('restores the same tab identifier after reloading', async () => {
    const first = await loadTab();
    await first.tab.initializeTabSession();
    const id = first.tab.getAuthTabId();
    window.dispatchEvent(new Event('pagehide'));
    await Promise.resolve();

    const second = await loadTab();
    await second.tab.initializeTabSession();
    expect(second.tab.getAuthTabId()).toBe(id);
  });

  it('creates a separate session for a duplicated tab', async () => {
    const first = await loadTab();
    await first.tab.initializeTabSession();
    const id = first.tab.getAuthTabId();
    sessionStorage.setItem('customer-city', 'Jaipur');

    const second = await loadTab();
    await second.tab.initializeTabSession();
    expect(second.tab.getAuthTabId()).not.toBe(id);
    expect(sessionStorage.getItem('customer-city')).toBeNull();
  });

  it('opens another account on a clean login page', async () => {
    const previous = 'a'.repeat(32);
    sessionStorage.setItem('food-delivery-auth-tab', previous);
    window.history.replaceState({}, '', '/login?new-session=1');

    const { tab } = await loadTab();
    await tab.initializeTabSession();
    expect(tab.getAuthTabId()).not.toBe(previous);
    expect(window.location.pathname + window.location.search).toBe('/login');
  });
});
