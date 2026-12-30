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

async function openAccountMenu() {
  fireEvent.click(await screen.findByRole('button', { name: 'Account menu for Test User' }));
}

async function findSignOut() {
  await openAccountMenu();
  return screen.findByRole('button', { name: 'Sign out' });
}

async function expectAccessPage(heading) {
  expect(await screen.findByRole('heading', { name: heading })).toBeVisible();
  expect(window.location.pathname).toBe('/login');
  expect(screen.queryByLabelText('Email address')).not.toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Go to your home page' })).toBeVisible();
}

const missingPage = 'We couldn’t find this page';
const restrictedPage = 'This page is unavailable';

beforeEach(() => {
  sessionStorage.clear();
  sessionStorage.setItem('customer-city', 'Bengaluru');
});

describe('URL access checks', () => {
  it.each([null, 'CUSTOMER', 'RESTAURANT', 'RIDER', 'ADMIN'])(
    'redirects an unknown URL to login for role %s',
    async (role) => {
      openPage('/does-not-exist', role ? account(role) : null);
      if (role) {
        await expectAccessPage(missingPage);
      } else {
        await expectLogin();
        expect(screen.getByRole('alert')).toHaveTextContent('This page does not exist.');
      }
    },
  );

  it.each([
    ['RESTAURANT', '/checkout'],
    ['RIDER', '/orders'],
    ['ADMIN', '/orders/7'],
    ['ADMIN', '/restaurants/7'],
  ])('redirects %s away from forbidden URL %s', async (role, path) => {
    openPage(path, account(role));
    await expectAccessPage(restrictedPage);
    expect(
      screen.getByText(/Your account does not have permission to view this page/),
    ).toBeVisible();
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
      await expectAccessPage(missingPage);
    },
  );

  it('checks URLs before asking a customer to choose a city', async () => {
    sessionStorage.removeItem('customer-city');
    openPage('/missing', account('CUSTOMER'));
    await expectAccessPage(missingPage);
    expect(
      screen.queryByRole('heading', { name: 'Which city are you ordering in?' }),
    ).not.toBeInTheDocument();
  });

  it.each(['PENDING', 'REJECTED'])('restricts a %s rider to verification', async (status) => {
    openPage('/checkout', account('RIDER', { approvalStatus: status }));
    await expectAccessPage(restrictedPage);
    fireEvent.click(screen.getByRole('link', { name: 'Go to your home page' }));
    expect(await screen.findByRole('heading', { name: 'Verify your identity' })).toBeVisible();
  });

  it('allows returning home or signing in with another account after a redirect', async () => {
    const view = openPage('/checkout', account('ADMIN'));
    await expectAccessPage(restrictedPage);
    fireEvent.click(screen.getByRole('link', { name: 'Go to your home page' }));
    expect(await screen.findByRole('heading', { name: 'Applications' })).toBeVisible();
    view.unmount();

    openPage('/missing', account('ADMIN'), account('CUSTOMER'));
    await expectAccessPage(missingPage);
    fireEvent.click(screen.getByRole('button', { name: 'Sign in with another account' }));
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
    await expectAccessPage(missingPage);
  });
});

describe('customer navigation across pages', () => {
  it.each(['/restaurants/7', '/checkout', '/orders'])(
    'provides orders and sign out on %s',
    async (path) => {
      openPage(path, account('CUSTOMER'));
      const signOut = await findSignOut();
      expect(screen.getByRole('link', { name: 'My orders' })).toHaveAttribute('href', '/orders');
      const originalFetch = globalThis.fetch;
      globalThis.fetch = vi.fn(async (url, options) => {
        if (url.endsWith('/api/auth/logout')) return response({ ok: true });
        return originalFetch(url, options);
      });
      fireEvent.click(signOut);
      await expectLogin();
      expect(globalThis.fetch.mock.calls.some(([url]) => url.endsWith('/api/auth/logout'))).toBe(
        true,
      );
    },
  );

  it('keeps the customer signed in when signing out fails', async () => {
    openPage('/orders', account('CUSTOMER'));
    const signOut = await findSignOut();
    const originalFetch = globalThis.fetch;
    globalThis.fetch = vi.fn(async (url, options) => {
      if (url.endsWith('/api/auth/logout')) {
        return response({ error: 'Please try signing out again.' }, 500);
      }
      return originalFetch(url, options);
    });
    fireEvent.click(signOut);
    await waitFor(() =>
      expect(document.querySelector('.header-signout-error')).toHaveAttribute('role', 'alert'),
    );
    expect(document.querySelector('.header-signout-error')).toBeVisible();
    expect(window.location.pathname).toBe('/orders');
    expect(screen.getByRole('button', { name: 'Sign out' })).toBeEnabled();
  });
});

describe('signed-in page headers', () => {
  it.each([
    ['CUSTOMER', '/', {}],
    ['CUSTOMER', '/restaurants/7', {}],
    ['CUSTOMER', '/checkout', {}],
    ['CUSTOMER', '/orders', {}],
    ['CUSTOMER', '/orders/7', {}],
    ['RESTAURANT', '/', {}],
    ['RIDER', '/', {}],
    ['RIDER', '/', { approvalStatus: 'PENDING' }],
    ['ADMIN', '/', {}],
  ])(
    'keeps sign out without an open another account button for %s on %s',
    async (role, path, extra) => {
      openPage(path, account(role, extra));
      expect(
        await screen.findByRole('button', { name: 'Account menu for Test User' }),
      ).toBeVisible();
      expect(screen.queryByRole('button', { name: 'Sign out' })).not.toBeInTheDocument();
      await openAccountMenu();
      expect(screen.getByText('Test User')).toBeVisible();
      expect(screen.getByText('test@example.com')).toBeVisible();
      expect(screen.queryByRole('link', { name: 'Profile' })).not.toBeInTheDocument();
      expect(screen.getByRole('link', { name: 'Change password' })).toBeVisible();
      expect(screen.getByRole('button', { name: 'Sign out' })).toBeVisible();
      expect(screen.queryByText('Open another account')).not.toBeInTheDocument();
    },
  );

  it('shows only the welcome greeting on the dashboard', async () => {
    openPage('/', account('CUSTOMER'));
    expect(await screen.findByRole('heading', { name: 'Welcome Test User' })).toBeVisible();
    expect(screen.getByLabelText('Welcome')).toHaveTextContent(/^Welcome Test User$/);
    expect(screen.getByRole('heading', { name: 'Explore restaurants' })).toBeVisible();
  });

  it.each([
    ['CUSTOMER', 'Explore restaurants'],
    ['RESTAURANT', 'Incoming and active orders'],
    ['RIDER', 'Your delivery trips'],
    ['ADMIN', 'Applications'],
  ])('makes the greeting the only main heading on the %s dashboard', async (role, title) => {
    openPage('/', account(role));
    expect(await screen.findByRole('heading', { level: 2, name: title })).toBeVisible();
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Welcome Test User');
  });

  it('shows city selection without an open another account button', async () => {
    sessionStorage.removeItem('customer-city');
    openPage('/', account('CUSTOMER'));
    expect(
      await screen.findByRole('heading', { name: 'Which city are you ordering in?' }),
    ).toBeVisible();
    expect(screen.queryByText('Open another account')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Account menu for Test User' })).toBeVisible();
  });
});

describe('signed-in account pages', () => {
  it('shows the profile details in the account menu', async () => {
    openPage('/', account('CUSTOMER'));
    await openAccountMenu();
    expect(screen.getByText('Test User')).toBeVisible();
    expect(screen.getByText('test@example.com')).toBeVisible();
    expect(screen.getByText('Customer')).toBeVisible();
    expect(screen.queryByRole('link', { name: 'Profile' })).not.toBeInTheDocument();
    expect(window.location.pathname).toBe('/');
  });

  it('opens the change password form from the account menu', async () => {
    openPage('/', account('CUSTOMER'));
    await openAccountMenu();
    fireEvent.click(screen.getByRole('link', { name: 'Change password' }));
    expect(await screen.findByRole('heading', { name: 'Change password' })).toBeVisible();
    expect(screen.getByLabelText('Current password')).toBeVisible();
    expect(screen.getByLabelText('New password')).toBeVisible();
    expect(window.location.pathname).toBe('/change-password');
  });

  it('lets a pending rider open the change password page', async () => {
    openPage('/change-password', account('RIDER', { approvalStatus: 'PENDING' }));
    expect(await screen.findByRole('heading', { name: 'Change password' })).toBeVisible();
  });

  it('redirects a signed-out visitor from the change password page to login', async () => {
    openPage('/change-password');
    await expectLogin();
  });
});
