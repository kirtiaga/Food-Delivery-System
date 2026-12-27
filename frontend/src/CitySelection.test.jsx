import { fireEvent, render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import App from './App.jsx';

function response(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

function openPage(path = '/') {
  window.history.pushState({}, '', path);
  render(<App />);
}

beforeEach(() => {
  sessionStorage.clear();
  globalThis.fetch = vi.fn(async (url) => {
    if (url.endsWith('/api/auth/me')) {
      return response({
        user: { id: 5, fullName: 'Alex Customer', email: 'alex@example.com', role: 'CUSTOMER' },
      });
    }
    if (url.includes('/api/restaurants?')) {
      return response({ restaurants: [], pagination: { limit: 20, offset: 0, hasMore: false } });
    }
    if (url.endsWith('/api/restaurants/7/menu')) {
      return response({
        restaurant: {
          id: 7,
          name: 'Curry Corner',
          address: '1 Curry Corner Road',
          city: 'Bengaluru',
          stateProvince: 'Karnataka',
        },
        items: [],
      });
    }
    if (url.endsWith('/api/customer/cart')) return response({ cart: null });
    if (url.endsWith('/api/notifications')) {
      return response({ notifications: [], unreadCount: 0 });
    }
    return response({ error: 'Not found.' }, 404);
  });
});

describe('city selection', () => {
  it('shows Cancel only after the initial city is selected and saves a confirmed change', async () => {
    openPage();
    await screen.findByRole('heading', { name: 'Which city are you ordering in?' });
    expect(screen.queryByRole('button', { name: 'Cancel' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Continue' })).toBeDisabled();

    fireEvent.change(screen.getByLabelText('Your city'), { target: { value: 'Bengaluru' } });
    fireEvent.click(screen.getByRole('button', { name: 'Continue' }));
    fireEvent.click(await screen.findByRole('button', { name: 'City: Bengaluru · Change' }));

    expect(screen.getByLabelText('Your city')).toHaveValue('');
    fireEvent.change(screen.getByLabelText('Your city'), { target: { value: 'Delhi' } });
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));

    expect(await screen.findByRole('button', { name: 'City: Bengaluru · Change' })).toBeVisible();
    expect(sessionStorage.getItem('customer-city')).toBe('Bengaluru');

    fireEvent.click(screen.getByRole('button', { name: 'City: Bengaluru · Change' }));
    expect(screen.getByLabelText('Your city')).toHaveValue('');
    fireEvent.change(screen.getByLabelText('Your city'), { target: { value: 'Jaipur' } });
    fireEvent.click(screen.getByRole('button', { name: 'Continue' }));

    expect(await screen.findByRole('button', { name: 'City: Jaipur · Change' })).toBeVisible();
    expect(sessionStorage.getItem('customer-city')).toBe('Jaipur');
  });

  it('cancels a city change from a restaurant menu and returns to that page', async () => {
    sessionStorage.setItem('customer-city', 'Bengaluru');
    openPage('/restaurants/7');
    fireEvent.click(await screen.findByRole('button', { name: 'City: Bengaluru · Change' }));
    expect(sessionStorage.getItem('customer-city')).toBe('Bengaluru');

    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));

    expect(await screen.findByRole('heading', { name: 'Curry Corner' })).toBeVisible();
    expect(window.location.pathname).toBe('/restaurants/7');
    expect(screen.getByRole('button', { name: 'City: Bengaluru · Change' })).toBeVisible();
  });
});
