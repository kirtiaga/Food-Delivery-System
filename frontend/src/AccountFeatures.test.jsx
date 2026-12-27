import { StrictMode } from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import App from './App.jsx';
import { Notifications } from './pages/Notifications.jsx';
import { OnlinePayment } from './pages/OnlinePayment.jsx';
import { RiderNavigation } from './pages/RiderNavigation.jsx';

function jsonResponse(body, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: { get: () => 'application/json' },
    json: async () => body,
  };
}

let calls;

function mockApi(handler = () => null) {
  globalThis.fetch = vi.fn(async (url, options = {}) => {
    const body = options.body ? JSON.parse(options.body) : undefined;
    calls.push({ url, method: options.method || 'GET', body });
    const result = await handler(url, body);
    if (result) return result;
    if (url.endsWith('/api/auth/me')) return jsonResponse({ error: 'Sign in required.' }, 401);
    return jsonResponse({ message: 'Done.' });
  });
}

beforeEach(() => {
  calls = [];
  window.history.pushState({}, '', '/');
  sessionStorage.clear();
  mockApi();
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe('password recovery', () => {
  it('requests a reset link from the sign-in page', async () => {
    window.history.pushState({}, '', '/login');
    mockApi((url) =>
      url === '/api/auth/forgot-password'
        ? jsonResponse({ message: 'Check your email for a reset link.' })
        : null,
    );
    render(<App />);
    fireEvent.click(await screen.findByRole('link', { name: 'Forgot your password?' }));
    fireEvent.change(await screen.findByLabelText('Email address'), {
      target: { value: 'customer@example.com' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Send reset link' }));
    expect(await screen.findByText('Check your email for a reset link.')).toBeInTheDocument();
    expect(calls.find((call) => call.url === '/api/auth/forgot-password').body).toEqual({
      email: 'customer@example.com',
    });
  });

  it('validates confirmation and submits the token once', async () => {
    window.history.pushState({}, '', '/reset-password#token=secret-token');
    render(
      <StrictMode>
        <App />
      </StrictMode>,
    );
    const password = await screen.findByLabelText('New password');
    await waitFor(() => expect(window.location.hash).toBe(''));
    fireEvent.change(password, { target: { value: 'new-password-123' } });
    fireEvent.change(screen.getByLabelText('Confirm new password'), {
      target: { value: 'different-password' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Reset password' }));
    expect(await screen.findByText('Passwords do not match.')).toBeInTheDocument();
    expect(calls.some((call) => call.url === '/api/auth/reset-password')).toBe(false);

    fireEvent.change(screen.getByLabelText('Confirm new password'), {
      target: { value: 'new-password-123' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Reset password' }));
    expect(
      await screen.findByText('Your password has been reset. Sign in with your new password.'),
    ).toBeInTheDocument();
    expect(calls.find((call) => call.url === '/api/auth/reset-password').body).toEqual({
      token: 'secret-token',
      password: 'new-password-123',
    });
  });

  it('rejects a missing reset token', async () => {
    window.history.pushState({}, '', '/reset-password');
    render(<App />);
    expect(await screen.findByText(/This reset link is missing or invalid/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Reset password' })).not.toBeInTheDocument();
  });
});

describe('notifications', () => {
  it('shows unread updates and marks them as read', async () => {
    let read = false;
    mockApi((url) => {
      if (url === '/api/notifications/4/read') {
        read = true;
        return jsonResponse({ message: 'Done.' });
      }
      if (url === '/api/notifications') {
        return jsonResponse({
          notifications: [
            {
              id: 4,
              orderId: 9,
              message: 'Order FD-9 has been accepted by the restaurant.',
              createdAt: '2026-12-27T08:00:00Z',
              read,
            },
          ],
          unreadCount: read ? 0 : 1,
        });
      }
      return null;
    });
    render(
      <MemoryRouter>
        <Notifications user={{ id: 1, role: 'CUSTOMER' }} />
      </MemoryRouter>,
    );
    fireEvent.click(await screen.findByRole('button', { name: 'Notifications (1)' }));
    expect(
      await screen.findByText('Order FD-9 has been accepted by the restaurant.'),
    ).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'View order' })).toHaveAttribute('href', '/orders/9');
    fireEvent.click(screen.getByRole('button', { name: 'Mark as read' }));
    expect(await screen.findByRole('button', { name: 'Notifications' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Mark as read' })).not.toBeInTheDocument();
  });

  it('allows retrying after a loading error', async () => {
    let fail = true;
    mockApi((url) => {
      if (url !== '/api/notifications') return null;
      return fail
        ? jsonResponse({ error: 'Unavailable' }, 503)
        : jsonResponse({ notifications: [], unreadCount: 0 });
    });
    render(
      <MemoryRouter>
        <Notifications user={{ id: 1, role: 'RIDER' }} />
      </MemoryRouter>,
    );
    await waitFor(() => expect(calls.some((call) => call.url === '/api/notifications')).toBe(true));
    fireEvent.click(screen.getByRole('button', { name: 'Notifications' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'We couldn’t load your notifications.',
    );
    fail = false;
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }));
    expect(await screen.findByText('No notifications yet.')).toBeInTheDocument();
  });
});

describe('online payments', () => {
  const order = {
    id: 9,
    status: 'PLACED',
    paymentMethod: 'ONLINE',
    paymentStatus: 'PENDING',
    grandTotal: '240.00',
  };

  it('does not treat a return URL as payment confirmation and rejects unsafe redirects', async () => {
    mockApi((url) =>
      url === '/api/orders/9/payment' ? jsonResponse({ url: 'https://example.com/pay' }) : null,
    );
    const { rerender } = render(<OnlinePayment order={order} returnStatus="success" />);
    expect(screen.getByText(/Waiting for payment confirmation/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Pay ₹240.00 online' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'The payment provider returned an invalid checkout link.',
    );
    rerender(<OnlinePayment order={{ ...order, paymentStatus: 'PAID' }} />);
    expect(screen.getByText('Online payment received.')).toBeInTheDocument();
    expect(screen.queryByRole('button')).not.toBeInTheDocument();
  });
});

describe('rider navigation', () => {
  const trip = {
    id: 1,
    status: 'ASSIGNED',
    restaurant: 'Curry Corner',
    restaurantAddress: '1 Market Road',
    restaurantCity: 'Jaipur',
    orders: [
      {
        id: 9,
        status: 'PREPARING',
        deliveryAddress: '12 Main Road',
        deliveryCity: 'Jaipur',
        latitude: '26.912400',
        longitude: '75.787300',
      },
    ],
  };

  it('opens external navigation only after the rider confirms', () => {
    const { rerender } = render(<RiderNavigation trip={trip} />);
    expect(screen.getByRole('heading', { name: 'Navigate to pickup' })).toBeInTheDocument();
    expect(screen.queryByRole('link')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Open navigation' }));
    const pickup = screen.getByRole('link', { name: 'Continue to Google Maps' });
    expect(new URL(pickup.href).searchParams.get('destination')).toBe(
      'Curry Corner, 1 Market Road, Jaipur',
    );
    expect(pickup).toHaveAttribute('rel', 'noopener noreferrer');
    fireEvent.click(screen.getByRole('button', { name: 'Go back' }));
    expect(screen.queryByRole('link')).not.toBeInTheDocument();

    rerender(
      <RiderNavigation
        trip={{
          ...trip,
          status: 'IN_PROGRESS',
          orders: [{ ...trip.orders[0], status: 'OUT_FOR_DELIVERY' }],
        }}
      />,
    );
    fireEvent.click(screen.getByRole('button', { name: 'Open navigation' }));
    const delivery = screen.getByRole('link', { name: 'Continue to Google Maps' });
    expect(new URL(delivery.href).searchParams.get('destination')).toBe('26.9124,75.7873');
    expect(calls).toHaveLength(0);
  });
});
