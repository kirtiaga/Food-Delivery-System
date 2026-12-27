import { act, configure, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from './App.jsx';
import { ActionPopups } from './pages/ActionPopups.jsx';
import { getRestaurants, login } from './api.js';

configure({ asyncUtilTimeout: 5000 });
vi.setConfig({ testTimeout: 20000 });

function jsonResponse(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

beforeEach(() => {
  sessionStorage.clear();
  document.cookie = 'csrf_access_token=csrf-value; path=/';
  document.cookie = 'csrf_refresh_token=refresh-csrf-value; path=/';
  Object.defineProperty(navigator, 'locks', { configurable: true, value: undefined });
  window.history.pushState({}, '', '/login');
});

async function signIn() {
  fireEvent.change(await screen.findByLabelText('Email address'), {
    target: { value: 'admin@example.com' },
  });
  fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'password123' } });
  fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));
}

describe('action popups', () => {
  it('shows a dismissible failure popup and a success popup across navigation', async () => {
    let fail = true;
    globalThis.fetch = vi.fn(async (url) => {
      if (url === '/api/auth/login') {
        return fail
          ? jsonResponse({ error: 'Invalid email or password.' }, 401)
          : jsonResponse({ user: { id: 1, fullName: 'Admin', role: 'ADMIN' } });
      }
      if (url.startsWith('/api/auth/applications?')) {
        return jsonResponse({ applications: [], hasMore: false });
      }
      if (url === '/api/notifications') {
        return jsonResponse({ notifications: [], unreadCount: 0 });
      }
      return jsonResponse({ error: 'Authentication required.' }, 401);
    });

    render(<App />);
    await signIn();
    const region = screen.getByRole('region', { name: 'Action messages' });
    expect(await within(region).findByText('Sign in failed')).toBeVisible();
    expect(within(region).getByText(/Incorrect email or password/)).toBeVisible();
    fireEvent.click(within(region).getByRole('button', { name: 'Dismiss sign in failed message' }));
    expect(within(region).queryByText('Sign in failed')).not.toBeInTheDocument();

    fail = false;
    await signIn();
    expect(await screen.findByRole('heading', { name: 'Applications' })).toBeVisible();
    expect(await within(region).findByText('Signed in successfully')).toBeVisible();

    fireEvent.click(
      within(region).getByRole('button', { name: 'Dismiss signed in successfully message' }),
    );
    await screen.findByText('There are no pending applications.');
    await waitFor(() =>
      expect(screen.getByRole('button', { name: 'Refresh applications' })).toBeEnabled(),
    );
    fireEvent.click(screen.getByRole('button', { name: 'Refresh applications' }));
    expect(await within(region).findByText('Information loaded')).toBeVisible();
  });

  it('keeps background requests quiet and reports a write only after a token refresh', async () => {
    let writes = 0;
    globalThis.fetch = vi.fn(async (url) => {
      if (url === '/api/auth/refresh') return jsonResponse({ user: {} });
      if (url.startsWith('/api/restaurants')) return jsonResponse({ restaurants: [] });
      writes += 1;
      return writes === 1
        ? jsonResponse({ error: 'Authentication required.' }, 401)
        : jsonResponse({ ok: true });
    });
    render(<ActionPopups />);
    const region = screen.getByRole('region', { name: 'Action messages' });
    await getRestaurants();
    expect(region).toBeEmptyDOMElement();

    const { cancelCustomerOrder } = await import('./api.js');
    await cancelCustomerOrder(1);
    expect(await within(region).findByText('Order cancelled')).toBeVisible();
    expect(within(region).queryByText('Request failed')).not.toBeInTheDocument();
  });

  it('shows local validation errors and removes popups automatically', async () => {
    globalThis.fetch = vi.fn(async () => {
      throw new TypeError('Failed to fetch');
    });
    render(
      <>
        <ActionPopups />
        <form>
          <input aria-label="Required field" required />
          <button type="submit">Save</button>
        </form>
      </>,
    );
    const input = screen.getByLabelText('Required field');
    fireEvent.invalid(input);
    const region = screen.getByRole('region', { name: 'Action messages' });
    expect(await within(region).findByText('Check your details')).toBeVisible();

    await expect(login({})).rejects.toThrow();
    expect(await within(region).findByText('Sign in failed')).toBeVisible();
  });

  it('automatically hides a success popup', async () => {
    globalThis.fetch = vi.fn(async () => jsonResponse({ user: { role: 'CUSTOMER' } }));
    render(<ActionPopups />);
    vi.useFakeTimers();
    try {
      await act(async () => {
        await login({});
      });
      const region = screen.getByRole('region', { name: 'Action messages' });
      expect(within(region).getByText('Signed in successfully')).toBeInTheDocument();
      expect(
        region.querySelector(
          '.action-popup-progress[aria-hidden="true"] .action-popup-progress-bar',
        ),
      ).toBeInTheDocument();
      fireEvent.mouseEnter(
        within(region).getByText('Signed in successfully').closest('.action-popup'),
      );
      await act(async () => {
        await vi.advanceTimersByTimeAsync(6900);
      });
      expect(within(region).getByText('Signed in successfully')).toBeInTheDocument();
      await act(async () => {
        await vi.advanceTimersByTimeAsync(100);
      });
      expect(within(region).queryByText('Signed in successfully')).not.toBeInTheDocument();
    } finally {
      vi.useRealTimers();
    }
    await waitFor(() =>
      expect(screen.getByRole('region', { name: 'Action messages' })).toBeEmptyDOMElement(),
    );
  });
});
