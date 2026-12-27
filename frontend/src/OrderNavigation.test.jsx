import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from './App.jsx';

const order = {
  id: 7,
  orderNumber: 'FD-ORDER-7',
  status: 'PLACED',
  restaurant: 'Curry Corner',
  deliveryType: 'EXPRESS',
  placedAt: '2026-12-24T10:00:00Z',
  deliveryAddress: '12 Main Road',
  deliveryCity: 'Jaipur',
  grandTotal: '145.00',
  paymentMethod: 'COD',
  paymentStatus: 'PENDING',
  cancellationAllowed: true,
  items: [],
  history: [],
  trip: null,
};

function response(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

let state;

beforeEach(() => {
  sessionStorage.clear();
  sessionStorage.setItem('customer-city', 'Jaipur');
  state = { orders: [order], fail: false };
  globalThis.fetch = vi.fn(async (url) => {
    if (url.endsWith('/api/auth/me')) {
      return response({
        user: { id: 5, fullName: 'Alex Customer', email: 'alex@example.com', role: 'CUSTOMER' },
      });
    }
    if (url.endsWith('/api/orders/7')) {
      return state.fail ? response({ error: 'Unavailable' }, 503) : response({ order });
    }
    if (url.includes('/api/orders?')) {
      return state.fail
        ? response({ error: 'Unavailable' }, 503)
        : response({ orders: state.orders, pagination: { hasMore: false } });
    }
    if (url.includes('/api/restaurants?')) {
      return response({ restaurants: [], pagination: { limit: 20, offset: 0, hasMore: false } });
    }
    if (url.endsWith('/api/notifications')) {
      return response({ notifications: [], unreadCount: 0 });
    }
    return response({ error: 'Not found.' }, 404);
  });
});

function openPage(path) {
  window.history.pushState({}, '', path);
  render(<App />);
}

describe('customer order navigation', () => {
  it('returns from order tracking to the order list and then to restaurants', async () => {
    openPage('/orders');
    fireEvent.click(await screen.findByRole('link', { name: /Curry Corner/ }));
    expect(await screen.findByRole('heading', { name: 'Order FD-ORDER-7' })).toBeVisible();

    fireEvent.click(screen.getByRole('link', { name: 'Back to my orders' }));
    expect(await screen.findByRole('heading', { name: 'My orders' })).toBeVisible();
    expect(window.location.pathname).toBe('/orders');

    fireEvent.click(screen.getByRole('link', { name: 'Back to restaurants' }));
    expect(await screen.findByRole('heading', { name: 'Explore restaurants' })).toBeVisible();
    expect(window.location.pathname).toBe('/');
  });

  it('keeps back navigation available when the order list is empty or fails to load', async () => {
    state.orders = [];
    openPage('/orders');
    expect(await screen.findByRole('heading', { name: 'No orders yet' })).toBeVisible();

    state.fail = true;
    fireEvent.click(screen.getByRole('button', { name: 'Refresh orders' }));
    await waitFor(() =>
      expect(screen.getByRole('alert')).toHaveTextContent('couldn’t load your orders'),
    );
    expect(screen.getByRole('link', { name: 'Back to restaurants' })).toHaveAttribute('href', '/');
  });

  it('allows leaving an order that could not be loaded', async () => {
    state.fail = true;
    openPage('/orders/7');
    expect(await screen.findByRole('heading', { name: 'Orders couldn’t load' })).toBeVisible();
    fireEvent.click(screen.getByRole('link', { name: 'Back to my orders' }));
    expect(await screen.findByRole('heading', { name: 'My orders' })).toBeVisible();
  });
});
