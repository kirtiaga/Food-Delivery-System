import { beforeEach, describe, expect, it, vi } from 'vitest';

import { getCurrentUser, getCustomerOrders, logout } from './api.js';

const user = { id: 1, fullName: 'Taylor Customer', role: 'CUSTOMER' };

function jsonResponse(body, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: { get: () => 'application/json' },
    json: async () => body,
  };
}

function deferred() {
  let resolve;
  const promise = new Promise((done) => {
    resolve = done;
  });
  return { promise, resolve };
}

function setRefreshCsrf(value) {
  document.cookie = `csrf_refresh_token=${value}; path=/`;
}

describe('shared session refresh', () => {
  beforeEach(() => {
    document.cookie = 'csrf_access_token=access-csrf; path=/';
    setRefreshCsrf('refresh-csrf');
    Object.defineProperty(navigator, 'locks', { configurable: true, value: undefined });
    globalThis.fetch = vi.fn();
  });

  it('shares one refresh between session restoration and protected requests', async () => {
    const refresh = deferred();
    let refreshed = false;
    globalThis.fetch.mockImplementation(async (url) => {
      if (url === '/api/auth/refresh') {
        await refresh.promise;
        refreshed = true;
        return jsonResponse({ user });
      }
      if (!refreshed) {
        return jsonResponse({ error: 'Authentication required.' }, 401);
      }
      if (url === '/api/auth/me') return jsonResponse({ user });
      if (url === '/api/orders') return jsonResponse({ orders: [] });
      throw new Error(`Unexpected request: ${url}`);
    });

    const first = getCurrentUser();
    const second = getCurrentUser();
    const orders = getCustomerOrders();

    await vi.waitFor(() => {
      expect(
        globalThis.fetch.mock.calls.filter(([url]) => url === '/api/auth/refresh'),
      ).toHaveLength(1);
    });
    refresh.resolve();

    await expect(first).resolves.toEqual(user);
    await expect(second).resolves.toEqual(user);
    await expect(orders).resolves.toEqual({ orders: [] });
    expect(globalThis.fetch.mock.calls.filter(([url]) => url === '/api/auth/refresh')).toHaveLength(
      1,
    );
  });

  it('restores the session when another tab completed a concurrent refresh', async () => {
    let refreshAttempted = false;
    globalThis.fetch.mockImplementation(async (url) => {
      if (url === '/api/auth/refresh') {
        refreshAttempted = true;
        return jsonResponse(
          { error: 'The token is no longer valid.', code: 'refresh_reused' },
          401,
        );
      }
      if (url === '/api/auth/me') {
        return refreshAttempted
          ? jsonResponse({ user })
          : jsonResponse({ error: 'Authentication required.' }, 401);
      }
      throw new Error(`Unexpected request: ${url}`);
    });

    await expect(getCurrentUser()).resolves.toEqual(user);
  });

  it('skips a duplicate refresh after another tab rotated the cookies', async () => {
    let refreshed = false;
    Object.defineProperty(navigator, 'locks', {
      configurable: true,
      value: {
        request: async (_name, callback) => {
          refreshed = true;
          setRefreshCsrf('rotated-csrf');
          return callback();
        },
      },
    });
    globalThis.fetch.mockImplementation(async (url) => {
      if (url === '/api/auth/me') {
        return refreshed
          ? jsonResponse({ user })
          : jsonResponse({ error: 'Authentication required.' }, 401);
      }
      throw new Error(`Unexpected request: ${url}`);
    });

    await expect(getCurrentUser()).resolves.toEqual(user);
    expect(globalThis.fetch.mock.calls.some(([url]) => url === '/api/auth/refresh')).toBe(false);
  });

  it('returns no user when refresh fails and allows a later refresh', async () => {
    globalThis.fetch.mockImplementation(async () =>
      jsonResponse({ error: 'Authentication required.' }, 401),
    );

    await expect(getCurrentUser()).resolves.toBeNull();
    await expect(getCurrentUser()).resolves.toBeNull();
    expect(globalThis.fetch.mock.calls.filter(([url]) => url === '/api/auth/refresh')).toHaveLength(
      2,
    );
  });

  it('waits for an active refresh before logging out', async () => {
    const refresh = deferred();
    let refreshed = false;
    globalThis.fetch.mockImplementation(async (url) => {
      if (url === '/api/auth/refresh') {
        await refresh.promise;
        refreshed = true;
        return jsonResponse({ user });
      }
      if (url === '/api/auth/me') {
        return refreshed
          ? jsonResponse({ user })
          : jsonResponse({ error: 'Authentication required.' }, 401);
      }
      if (url === '/api/auth/logout') return jsonResponse({ message: 'Logged out.' });
      throw new Error(`Unexpected request: ${url}`);
    });

    const current = getCurrentUser();
    await vi.waitFor(() => {
      expect(globalThis.fetch.mock.calls.some(([url]) => url === '/api/auth/refresh')).toBe(true);
    });
    const signingOut = logout();
    expect(globalThis.fetch.mock.calls.some(([url]) => url === '/api/auth/logout')).toBe(false);

    refresh.resolve();
    await current;
    await expect(signingOut).resolves.toEqual({ message: 'Logged out.' });
  });
});
