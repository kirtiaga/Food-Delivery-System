import { useState } from 'react';
import { act, configure, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import App from './App.jsx';
import { SESSION_EXPIRED_EVENT, getCustomerOrders } from './api.js';
import { ConfirmAction } from './pages/ConfirmAction.jsx';
import { CustomerOrdersPage } from './pages/CustomerOrdersPage.jsx';
import { HistoryPanel } from './pages/HistoryPanel.jsx';
import { RestaurantOrdersWorkspace } from './pages/RestaurantOrdersWorkspace.jsx';
import { RiderWorkspace } from './pages/RiderWorkspace.jsx';
import { AuthContext } from './context/appContexts.js';
import { MemoryRouter, Route, Routes } from 'react-router-dom';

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

function order(id, extra = {}) {
  return {
    id,
    orderNumber: `FD-${id}`,
    restaurant: 'Curry Corner',
    deliveryType: 'EXPRESS',
    deliveryCity: 'Jaipur',
    deliveryAddress: '12 Main Road',
    placedAt: '2026-12-27T06:00:00Z',
    status: 'PLACED',
    items: [],
    history: [],
    grandTotal: '120.00',
    cancellationAllowed: true,
    ...extra,
  };
}

function mockApi(role, handler) {
  globalThis.fetch = vi.fn(async (url, options = {}) => {
    if (url === '/api/auth/me') {
      return jsonResponse({ user: { id: 1, fullName: 'Test User', role } });
    }
    if (url === '/api/notifications') {
      return jsonResponse({ notifications: [], unreadCount: 0 });
    }
    const result = await handler(url, options.method || 'GET');
    return result || jsonResponse({ error: `Unexpected request: ${url}` }, 404);
  });
}

function calls(path) {
  return globalThis.fetch.mock.calls.filter(([url]) => url === path).length;
}

// Allow slower machines to render the full application and larger lists.
configure({ asyncUtilTimeout: 5000 });
vi.setConfig({ testTimeout: 20000 });

beforeEach(() => {
  sessionStorage.clear();
  sessionStorage.setItem('customer-city', 'Jaipur');
  document.cookie = 'csrf_access_token=csrf-value; path=/';
  document.cookie = 'csrf_refresh_token=refresh-csrf-value; path=/';
  Object.defineProperty(navigator, 'locks', { configurable: true, value: undefined });
});

afterEach(() => {
  vi.useRealTimers();
});

describe('session refresh retries', () => {
  it.each([400, 409, 500])('returns the %s error from the retried request', async (status) => {
    const expired = vi.fn();
    window.addEventListener(SESSION_EXPIRED_EVENT, expired);
    globalThis.fetch = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ error: 'Authentication required.' }, 401))
      .mockResolvedValueOnce(jsonResponse({ message: 'Refreshed.' }))
      .mockResolvedValueOnce(jsonResponse({ error: 'Retry failed.', code: 'retry_code' }, status));
    try {
      await expect(getCustomerOrders()).rejects.toMatchObject({
        message:
          status === 500
            ? 'Something went wrong on our side. Please try again later.'
            : 'Retry failed.',
        status,
        code: 'retry_code',
      });
      expect(expired).not.toHaveBeenCalled();
    } finally {
      window.removeEventListener(SESSION_EXPIRED_EVENT, expired);
    }
  });

  it('returns a network error from the retried request', async () => {
    const failure = new TypeError('Failed to fetch');
    globalThis.fetch = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ error: 'Authentication required.' }, 401))
      .mockResolvedValueOnce(jsonResponse({ message: 'Refreshed.' }))
      .mockRejectedValueOnce(failure);
    await expect(getCustomerOrders()).rejects.toMatchObject({
      name: 'ApiError',
      message:
        'We could not connect to Food Delivery. Please check your internet connection and try again.',
      status: 0,
    });
  });

  it('expires the session when the retried request is unauthorized', async () => {
    const expired = vi.fn();
    window.addEventListener(SESSION_EXPIRED_EVENT, expired);
    globalThis.fetch = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ error: 'Authentication required.' }, 401))
      .mockResolvedValueOnce(jsonResponse({ message: 'Refreshed.' }))
      .mockResolvedValueOnce(jsonResponse({ error: 'Still unauthorized.' }, 401));
    try {
      await expect(getCustomerOrders()).rejects.toMatchObject({
        message: 'Your session has expired. Please sign in again.',
        status: 401,
      });
      expect(expired).toHaveBeenCalledTimes(1);
    } finally {
      window.removeEventListener(SESSION_EXPIRED_EVENT, expired);
    }
  });
});

describe('polling slow requests', () => {
  const cases = [
    {
      name: 'rider trips',
      path: '/api/trips/current',
      delay: 10000,
      render: () => <RiderWorkspace />,
      response: { trip: null },
      loaded: 'You are offline',
    },
    {
      name: 'restaurant orders',
      path: '/api/restaurant/orders',
      delay: 10000,
      render: () => <RestaurantOrdersWorkspace />,
      response: { orders: [] },
      loaded: 'No active orders',
    },
    {
      name: 'customer order list',
      path: '/api/orders?limit=20&offset=0',
      delay: 15000,
      render: () => (
        <AuthContext.Provider value={{ user: { role: 'CUSTOMER' }, loading: false }}>
          <MemoryRouter initialEntries={['/orders']}>
            <Routes>
              <Route path="/orders" element={<CustomerOrdersPage />} />
            </Routes>
          </MemoryRouter>
        </AuthContext.Provider>
      ),
      response: { orders: [], pagination: { hasMore: false } },
      loaded: 'No orders yet',
    },
    {
      name: 'customer order details',
      path: '/api/orders/1',
      delay: 7000,
      render: () => (
        <AuthContext.Provider value={{ user: { role: 'CUSTOMER' }, loading: false }}>
          <MemoryRouter initialEntries={['/orders/1']}>
            <Routes>
              <Route path="/orders/:orderId" element={<CustomerOrdersPage />} />
            </Routes>
          </MemoryRouter>
        </AuthContext.Provider>
      ),
      response: { order: order(1) },
      loaded: 'Order FD-1',
    },
  ];

  it.each(cases)('waits for a slow load of $name before polling again', async (testCase) => {
    vi.useFakeTimers();
    const pending = deferred();
    let first = true;
    mockApi('CUSTOMER', async (url) => {
      if (url === testCase.path) {
        if (first) {
          first = false;
          await pending.promise;
        }
        return jsonResponse(testCase.response);
      }
      if (url === '/api/rider/availability') return jsonResponse({ available: false });
      if (url === '/api/trips/available') return jsonResponse({ trips: [] });
      return null;
    });
    render(testCase.render());
    await act(async () => vi.advanceTimersByTimeAsync(1));
    expect(calls(testCase.path)).toBe(1);

    await act(async () => vi.advanceTimersByTimeAsync(testCase.delay * 2));
    expect(calls(testCase.path)).toBe(1);

    await act(async () => pending.resolve());
    expect(screen.getByText(testCase.loaded)).toBeVisible();

    await act(async () => vi.advanceTimersByTimeAsync(testCase.delay));
    expect(calls(testCase.path)).toBe(2);
  });

  it('reloads restaurant orders immediately after an action during a slow poll', async () => {
    vi.useFakeTimers();
    const pending = deferred();
    let requests = 0;
    let status = 'PLACED';
    mockApi('RESTAURANT', async (url, method) => {
      if (url === '/api/restaurant/orders') {
        requests += 1;
        const snapshot = status;
        if (requests === 2) await pending.promise;
        return jsonResponse({ orders: [order(1, { status: snapshot })] });
      }
      if (url === '/api/orders/1/status' && method === 'PATCH') {
        status = 'ACCEPTED';
        return jsonResponse({ message: 'Updated.' });
      }
      return null;
    });
    render(<RestaurantOrdersWorkspace />);
    await act(async () => vi.advanceTimersByTimeAsync(1));
    await act(async () => vi.advanceTimersByTimeAsync(10000));
    expect(requests).toBe(2);

    fireEvent.click(screen.getByRole('button', { name: 'Accept order' }));
    await act(async () => vi.advanceTimersByTimeAsync(1));
    expect(requests).toBe(3);
    expect(screen.getByRole('button', { name: 'Start preparing' })).toBeEnabled();

    await act(async () => pending.resolve());
    expect(screen.getByRole('button', { name: 'Start preparing' })).toBeEnabled();
  });
});

describe('restaurant actions', () => {
  it('disables individual order actions while a batch update is in flight', async () => {
    const pending = deferred();
    const trip = { id: 4, status: 'CLOSED', deliveryType: 'SAVER', orderCount: 2 };
    mockApi('RESTAURANT', async (url, method) => {
      if (url === '/api/restaurant/orders') {
        return jsonResponse({
          orders: [order(1, { trip }), order(2, { trip }), order(3, { status: 'ACCEPTED' })],
        });
      }
      if (url === '/api/restaurant/trips/4/status' && method === 'PATCH') {
        await pending.promise;
        return jsonResponse({ error: 'Batch update failed.' }, 409);
      }
      return null;
    });
    render(<RestaurantOrdersWorkspace />);
    fireEvent.click(await screen.findByRole('button', { name: 'Accept all orders' }));
    await waitFor(() => {
      for (const button of screen.getAllByRole('button', { name: /^(Accept order|Reject)$/ })) {
        expect(button).toBeDisabled();
      }
      expect(screen.getByRole('button', { name: 'Start preparing' })).toBeDisabled();
    });
    await act(async () => pending.resolve());
    expect(await screen.findByText('Batch update failed.')).toBeVisible();
    for (const button of screen.getAllByRole('button', { name: /^(Accept order|Reject)$/ })) {
      expect(button).toBeEnabled();
    }
    expect(screen.getByRole('button', { name: 'Start preparing' })).toBeEnabled();
  });
});

describe('customer order navigation', () => {
  it('clears a cancellation error when opening another order', async () => {
    mockApi('CUSTOMER', (url, method) => {
      if (url === '/api/orders/1/cancel' && method === 'POST') {
        return jsonResponse({ error: 'Cannot cancel.' }, 409);
      }
      if (url === '/api/orders/1') return jsonResponse({ order: order(1) });
      if (url === '/api/orders/2') return jsonResponse({ order: order(2) });
      if (url.startsWith('/api/orders?')) {
        return jsonResponse({ orders: [order(1), order(2)], pagination: { hasMore: false } });
      }
      return null;
    });
    window.history.pushState({}, '', '/orders/1');
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Cancel order' }));
    fireEvent.click(screen.getByRole('button', { name: 'Yes, cancel order' }));
    expect(await screen.findByText(/This order can no longer be cancelled/)).toBeVisible();

    fireEvent.click(screen.getByRole('link', { name: 'All orders' }));
    fireEvent.click(await screen.findByRole('link', { name: /Order FD-2/ }));
    expect(await screen.findByRole('heading', { name: 'Order FD-2' })).toBeVisible();
    expect(screen.queryByText(/This order can no longer be cancelled/)).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('link', { name: 'All orders' }));
    fireEvent.click(await screen.findByRole('link', { name: /Order FD-1/ }));
    fireEvent.click(await screen.findByRole('button', { name: 'Cancel order' }));
    fireEvent.click(screen.getByRole('button', { name: 'Yes, cancel order' }));
    expect(await screen.findByText(/This order can no longer be cancelled/)).toBeVisible();

    act(() => {
      window.history.pushState({}, '', '/orders/2');
      window.dispatchEvent(new PopStateEvent('popstate'));
    });
    expect(await screen.findByRole('heading', { name: 'Order FD-2' })).toBeVisible();
    expect(screen.queryByText(/This order can no longer be cancelled/)).not.toBeInTheDocument();
  });
});

describe('confirmation focus', () => {
  it('restores focus to the trigger after cancelling or confirming an action', async () => {
    render(
      <section>
        <h2>Menu</h2>
        <ConfirmAction message="Remove item?" confirmLabel="Confirm" onConfirm={() => {}}>
          Remove
        </ConfirmAction>
      </section>,
    );
    const trigger = screen.getByRole('button', { name: 'Remove' });
    fireEvent.click(trigger);
    expect(screen.getByRole('button', { name: 'Confirm' })).toHaveFocus();
    fireEvent.click(screen.getByRole('button', { name: 'Go back' }));
    expect(screen.getByRole('button', { name: 'Remove' })).toHaveFocus();

    fireEvent.click(screen.getByRole('button', { name: 'Remove' }));
    fireEvent.click(screen.getByRole('button', { name: 'Confirm' }));
    expect(screen.getByRole('button', { name: 'Remove' })).toHaveFocus();
  });

  it.each(['remove', 'disable'])(
    'moves focus to the section heading when confirming will %s the trigger',
    async (behavior) => {
      function Example() {
        const [state, setState] = useState('idle');
        const [pending] = useState(() => deferred());
        return (
          <section>
            <h2>Menu</h2>
            {state !== 'removed' && (
              <ConfirmAction
                message="Remove item?"
                confirmLabel="Confirm"
                disabled={state === 'disabled'}
                onConfirm={() => {
                  setState(behavior === 'remove' ? 'removed' : 'disabled');
                  return pending.promise;
                }}
              >
                Remove
              </ConfirmAction>
            )}
            <button type="button" onClick={() => pending.resolve()}>
              Finish
            </button>
          </section>
        );
      }
      render(<Example />);
      fireEvent.click(screen.getByRole('button', { name: 'Remove' }));
      fireEvent.click(screen.getByRole('button', { name: 'Confirm' }));
      await waitFor(() => expect(screen.getByRole('heading', { name: 'Menu' })).toHaveFocus());
    },
  );

  it('moves focus to a status message when an asynchronous action removes the control', async () => {
    const pending = deferred();
    function Example() {
      const [removed, setRemoved] = useState(false);
      return (
        <section>
          {removed ? (
            <p role="status">Item removed.</p>
          ) : (
            <ConfirmAction
              message="Remove item?"
              confirmLabel="Confirm"
              onConfirm={async () => {
                await pending.promise;
                setRemoved(true);
              }}
            >
              Remove
            </ConfirmAction>
          )}
        </section>
      );
    }
    render(<Example />);
    fireEvent.click(screen.getByRole('button', { name: 'Remove' }));
    fireEvent.click(screen.getByRole('button', { name: 'Confirm' }));
    await act(async () => pending.resolve());
    await waitFor(() => expect(screen.getByRole('status')).toHaveFocus());
  });
});

describe('session restoration messages', () => {
  it.each(['/login', '/register'])('shows the session restoration error on %s', async (path) => {
    globalThis.fetch = vi.fn(async () => jsonResponse({ error: 'Server unavailable.' }, 500));
    window.history.pushState({}, '', path);
    render(<App />);
    expect(
      await screen.findByText(
        'We could not restore your previous session. Something went wrong on our side. Please try again later.',
      ),
    ).toBeVisible();
  });
});

describe('rider cash history', () => {
  it('counts only delivered cash orders', async () => {
    mockApi('RIDER', (url) => {
      if (url === '/api/rider/trips/history') {
        return jsonResponse({
          trips: [
            {
              id: 5,
              restaurant: 'Curry Corner',
              deliveryType: 'SAVER',
              status: 'COMPLETED',
              orders: [
                order(1, { status: 'DELIVERED', paymentMethod: 'COD', grandTotal: '100.00' }),
                order(2, { status: 'DELIVERED', paymentMethod: 'ONLINE', grandTotal: '200.00' }),
                order(3, { status: 'CANCELLED', paymentMethod: 'COD', grandTotal: '50.00' }),
              ],
            },
          ],
        });
      }
      return null;
    });
    render(<HistoryPanel role="RIDER" />);
    const details = screen.getByText('Delivery history').closest('details');
    details.open = true;
    fireEvent(details, new Event('toggle'));
    const panel = screen.getByRole('region', { name: 'Delivery history' });
    expect(await within(panel).findByText('₹100.00')).toBeVisible();
  });
});

function riderApplication(id) {
  return {
    user: {
      id,
      fullName: `Rider ${id}`,
      email: `rider${id}@example.com`,
      phone: '+919876543210',
      role: 'RIDER',
    },
    status: 'PENDING',
    vehicleType: 'BICYCLE',
    verification: {
      aadhaarName: `Rider ${id}`,
      nameMatches: true,
      submittedAt: '2026-12-27T06:00:00Z',
      revision: 1,
      complete: true,
      requiredDocuments: ['AADHAAR', 'PHOTO'],
      documents: [
        { type: 'AADHAAR', contentType: 'image/png' },
        { type: 'PHOTO', contentType: 'image/png' },
      ],
    },
  };
}

function riderDetailResponse(url) {
  const match = url.match(/\/api\/auth\/applications\/(\d+)$/);
  return match ? jsonResponse({ application: riderApplication(Number(match[1])) }) : null;
}

async function openRiderApplication(id) {
  fireEvent.click(await screen.findByRole('button', { name: `View details for Rider ${id}` }));
  await screen.findByRole('region', { name: 'Application details' });
  const approve = await screen.findByRole('button', { name: 'Approve' });
  fireEvent.click(screen.getByRole('checkbox'));
  return approve;
}

describe('administrator application review', () => {
  function renderAdmin() {
    window.history.pushState({}, '', '/');
    render(<App />);
  }

  it('uses the remaining application count for pagination after a decision', async () => {
    let pendingApplications = Array.from({ length: 51 }, (_, index) => riderApplication(index + 1));
    mockApi('ADMIN', (url) => {
      if (url.includes('/applications?')) {
        const offset = Number(new URL(url, window.location.origin).searchParams.get('offset'));
        return jsonResponse({
          applications: pendingApplications.slice(offset, offset + 50),
          hasMore: offset + 50 < pendingApplications.length,
        });
      }
      const match = url.match(/\/applications\/(\d+)\/decision$/);
      if (match) {
        const id = Number(match[1]);
        pendingApplications = pendingApplications.filter((item) => item.user.id !== id);
        return jsonResponse({ user: { id }, approvalStatus: 'APPROVED' });
      }
      return riderDetailResponse(url);
    });
    renderAdmin();
    expect(await screen.findByText('Rider 1')).toBeVisible();
    fireEvent.click(await openRiderApplication(1));
    await waitFor(() => expect(screen.queryByText('Rider 1')).not.toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: 'Load more applications' }));
    expect(await screen.findByText('Rider 51')).toBeVisible();
    expect(
      globalThis.fetch.mock.calls.some(
        ([url]) =>
          url.includes('/applications?') &&
          new URL(url, window.location.origin).searchParams.get('offset') === '49',
      ),
    ).toBe(true);
  });

  it('does not show an empty queue while more applications are available', async () => {
    mockApi('ADMIN', (url) => {
      if (url.includes('/applications?')) {
        const offset = Number(new URL(url, window.location.origin).searchParams.get('offset'));
        return jsonResponse({
          applications: offset === 0 ? [riderApplication(1)] : [riderApplication(2)],
          hasMore: offset === 0,
        });
      }
      if (url.endsWith('/applications/1/decision')) {
        return jsonResponse({ user: { id: 1 }, approvalStatus: 'APPROVED' });
      }
      return riderDetailResponse(url);
    });
    renderAdmin();
    expect(await screen.findByText('Rider 1')).toBeVisible();
    fireEvent.click(await openRiderApplication(1));
    await waitFor(() => expect(screen.queryByText('Rider 1')).not.toBeInTheDocument());
    expect(screen.queryByText('There are no pending applications.')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Load more applications' })).toBeVisible();
  });

  it('keeps applications visible and disables controls while loading more', async () => {
    const pending = deferred();
    mockApi('ADMIN', async (url) => {
      if (!url.includes('/applications?')) return null;
      const offset = Number(new URL(url, window.location.origin).searchParams.get('offset'));
      if (offset === 0) {
        return jsonResponse({ applications: [riderApplication(1)], hasMore: true });
      }
      await pending.promise;
      return jsonResponse({ applications: [riderApplication(2)], hasMore: false });
    });
    renderAdmin();
    fireEvent.click(await screen.findByRole('button', { name: 'Load more applications' }));
    expect(screen.getByText('Rider 1')).toBeVisible();
    expect(screen.getByRole('button', { name: 'Loading more applications...' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Refresh applications' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'View details for Rider 1' })).toBeDisabled();
    await act(async () => pending.resolve());
    expect(await screen.findByText('Rider 2')).toBeVisible();
  });

  it('disables all application decisions while one review is in flight', async () => {
    const pending = deferred();
    let decisions = 0;
    mockApi('ADMIN', async (url) => {
      if (url.includes('/applications?')) {
        return jsonResponse({
          applications: [riderApplication(1), riderApplication(2)],
          hasMore: false,
        });
      }
      if (url.endsWith('/decision')) {
        decisions += 1;
        await pending.promise;
        return jsonResponse({ user: { id: 1 }, approvalStatus: 'APPROVED' });
      }
      return riderDetailResponse(url);
    });
    renderAdmin();
    const approve = await openRiderApplication(1);
    fireEvent.click(approve);
    await waitFor(() => expect(screen.getByRole('button', { name: 'Reject' })).toBeDisabled());
    expect(screen.getByRole('button', { name: /Back to applications/ })).toBeDisabled();
    expect(screen.getByRole('tab', { name: 'Restaurants' })).toBeDisabled();
    fireEvent.click(approve);
    expect(decisions).toBe(1);
    await act(async () => pending.resolve());
    await waitFor(() => expect(screen.queryByText('Rider 1')).not.toBeInTheDocument());
  });
});
