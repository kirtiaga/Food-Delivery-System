import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import App from './App.jsx';

function response(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

function account(role, extra = {}) {
  return { id: 1, fullName: 'Test User', email: 'test@example.com', role, ...extra };
}

function openPage(path, user = null, loginUser = user) {
  window.history.pushState({}, '', path);
  globalThis.fetch = vi.fn(async (url) => {
    if (url.endsWith('/api/auth/me')) {
      return user ? response({ user }) : response({ error: 'Authentication required.' }, 401);
    }
    if (url.endsWith('/api/auth/refresh')) {
      return response({ error: 'Authentication required.' }, 401);
    }
    if (url.endsWith('/api/auth/login')) return response({ user: loginUser });
    if (url.includes('/api/restaurants?')) {
      return response({ restaurants: [], pagination: { limit: 20, offset: 0, hasMore: false } });
    }
    if (url.endsWith('/api/notifications')) return response({ notifications: [], unreadCount: 0 });
    if (url.includes('/api/auth/applications?')) {
      return response({ applications: [], hasMore: false });
    }
    if (url.endsWith('/api/orders')) return response({ orders: [] });
    if (url.endsWith('/api/rider/availability')) return response({ available: false });
    if (url.endsWith('/api/trips/available')) return response({ trips: [] });
    if (url.endsWith('/api/trips/current')) return response({ trip: null });
    if (url.endsWith('/api/restaurant/orders')) return response({ orders: [] });
    if (url.endsWith('/api/restaurant/menu')) return response({ restaurants: [] });
    if (url.endsWith('/api/verification')) {
      return response({ status: 'PENDING', documents: [], requiredDocuments: [] });
    }
    return response({ error: 'Not found.' }, 404);
  });
  return render(<App />);
}

async function expectLogin() {
  expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeVisible();
  expect(window.location.pathname).toBe('/login');
}

beforeEach(() => {
  sessionStorage.clear();
  sessionStorage.setItem('customer-city', 'Bengaluru');
});

describe('URL access checks', () => {
  it.each([null, 'CUSTOMER', 'RESTAURANT', 'RIDER', 'ADMIN'])(
    'redirects an unknown URL to login for role %s',
    async (role) => {
      openPage('/does-not-exist', role ? account(role) : null);
      await expectLogin();
      expect(screen.getByRole('alert')).toHaveTextContent('This page does not exist.');
    },
  );

  it.each([
    ['RESTAURANT', '/checkout'],
    ['RIDER', '/orders'],
    ['ADMIN', '/orders/7'],
    ['ADMIN', '/restaurants/7'],
  ])('redirects %s away from forbidden URL %s', async (role, path) => {
    openPage(path, account(role));
    await expectLogin();
    expect(screen.getByRole('alert')).toHaveTextContent(
      'You do not have permission to access this page.',
    );
    expect(
      globalThis.fetch.mock.calls.some(([url]) =>
        /\/api\/(orders|restaurants\/|customer\/)/.test(url),
      ),
    ).toBe(false);
  });

  it.each(['/', '/checkout', '/orders', '/orders/7', '/restaurants/7'])(
    'redirects a signed-out visitor from %s to login',
    async (path) => {
      openPage(path);
      await expectLogin();
    },
  );

  it.each(['/orders/abc', '/restaurants/abc', '/orders/7/extra'])(
    'redirects a malformed URL %s to login',
    async (path) => {
      openPage(path, account('CUSTOMER'));
      await expectLogin();
      expect(screen.getByRole('alert')).toHaveTextContent('This page does not exist.');
    },
  );

  it('checks URLs before asking a customer to choose a city', async () => {
    sessionStorage.removeItem('customer-city');
    openPage('/missing', account('CUSTOMER'));
    await expectLogin();
    expect(
      screen.queryByRole('heading', { name: 'Which city are you ordering in?' }),
    ).not.toBeInTheDocument();
  });

  it.each(['PENDING', 'REJECTED'])('restricts a %s rider to verification', async (status) => {
    openPage('/checkout', account('RIDER', { approvalStatus: status }));
    await expectLogin();
    fireEvent.click(screen.getByRole('link', { name: 'Go to your home page' }));
    expect(await screen.findByRole('heading', { name: 'Verify your identity' })).toBeVisible();
  });

  it('allows returning home or signing in with another account after a redirect', async () => {
    const view = openPage('/checkout', account('ADMIN'));
    await expectLogin();
    fireEvent.click(screen.getByRole('link', { name: 'Go to your home page' }));
    expect(await screen.findByRole('heading', { name: 'Applications' })).toBeVisible();
    view.unmount();

    openPage('/missing', account('ADMIN'), account('CUSTOMER'));
    await expectLogin();
    fireEvent.change(screen.getByLabelText('Email address'), {
      target: { value: 'test@example.com' },
    });
    fireEvent.change(screen.getByLabelText('Password'), {
      target: { value: 'correct-horse-7' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));
    expect(await screen.findByRole('heading', { name: 'Explore restaurants' })).toBeVisible();
    expect(window.location.pathname).toBe('/');
  });

  it('keeps permitted pages and public pages accessible', async () => {
    let view = openPage('/orders/?payment=success', account('CUSTOMER'));
    await waitFor(() =>
      expect(globalThis.fetch.mock.calls.some(([url]) => url.startsWith('/api/orders'))).toBe(true),
    );
    expect(window.location.pathname).toBe('/orders/');
    view.unmount();

    for (const [path, heading] of [
      ['/login', 'Sign in'],
      ['/register', 'Create your account'],
      ['/forgot-password', 'Forgot password'],
      ['/reset-password', 'Reset password'],
    ]) {
      view = openPage(path);
      expect(await screen.findByRole('heading', { name: heading })).toBeVisible();
      expect(window.location.pathname).toBe(path);
      view.unmount();
    }

    openPage('/login', account('ADMIN'));
    expect(await screen.findByRole('heading', { name: 'Applications' })).toBeVisible();
  });

  it('checks browser history navigation', async () => {
    openPage('/', account('ADMIN'));
    expect(await screen.findByRole('heading', { name: 'Applications' })).toBeVisible();
    act(() => {
      window.history.pushState({}, '', '/unknown');
      window.dispatchEvent(new PopStateEvent('popstate'));
    });
    await expectLogin();
  });
});
