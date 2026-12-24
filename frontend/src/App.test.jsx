import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import App from './App.jsx';

function jsonResponse(body, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: { get: () => 'application/json' },
    json: async () => body,
  };
}

describe('authentication screens', () => {
  beforeEach(() => {
    window.history.pushState({}, '', '/login');
    document.cookie = 'csrf_access_token=csrf-value; path=/';
    document.cookie = 'csrf_refresh_token=refresh-csrf-value; path=/';
    globalThis.fetch = vi.fn(async (url) => {
      if (url.endsWith('/me') || url.endsWith('/refresh')) {
        return jsonResponse({ error: 'Authentication required.' }, 401);
      }
      throw new Error(`Unexpected request: ${url}`);
    });
  });

  it.each(['CUSTOMER', 'RESTAURANT', 'RIDER'])('signs in a %s account', async (role) => {
    render(<App />);
    await screen.findByRole('heading', { name: 'Sign in' });
    globalThis.fetch.mockImplementation(async (url) => {
      if (url.endsWith('/login')) {
        return jsonResponse({
          user: { id: 1, fullName: 'Alex User', email: 'alex@example.com', role },
        });
      }
      return jsonResponse({ error: 'Authentication required.' }, 401);
    });

    fireEvent.change(screen.getByLabelText('Email address'), {
      target: { value: 'alex@example.com' },
    });
    fireEvent.change(screen.getByLabelText('Password'), {
      target: { value: 'correct-horse-7' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(await screen.findByRole('heading', { name: 'Welcome, Alex User' })).toBeVisible();
    expect(screen.getByText(role)).toBeVisible();
    const loginCall = globalThis.fetch.mock.calls.find(([url]) => url.endsWith('/login'));
    expect(loginCall[1].credentials).toBe('include');
    expect(JSON.parse(loginCall[1].body)).toEqual({
      email: 'alex@example.com',
      password: 'correct-horse-7',
    });
  });

  it('registers a customer account and opens the authenticated page', async () => {
    window.history.pushState({}, '', '/register');
    render(<App />);
    await screen.findByRole('heading', { name: 'Create your account' });
    globalThis.fetch.mockImplementation(async (url) => {
      if (url.endsWith('/register')) {
        return jsonResponse({
          user: {
            id: 3,
            fullName: 'Alex Customer',
            email: 'alex@example.com',
            role: 'CUSTOMER',
          },
        });
      }
      return jsonResponse({ error: 'Authentication required.' }, 401);
    });

    fireEvent.change(screen.getByLabelText('Full name'), {
      target: { value: 'Alex Customer' },
    });
    fireEvent.change(screen.getByLabelText('Email address'), {
      target: { value: 'alex@example.com' },
    });
    fireEvent.change(screen.getByLabelText('Password'), {
      target: { value: 'correct-horse-7' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Create account' }));

    expect(await screen.findByRole('heading', { name: 'Welcome, Alex Customer' })).toBeVisible();
    expect(screen.getByText('CUSTOMER')).toBeVisible();
  });

  it('creates a customer account and reports server validation errors', async () => {
    window.history.pushState({}, '', '/register');
    render(<App />);
    await screen.findByRole('heading', { name: 'Create your account' });
    globalThis.fetch.mockImplementation(async (url) => {
      if (url.endsWith('/register')) {
        return jsonResponse({ error: 'An account with that email already exists.' }, 409);
      }
      return jsonResponse({ error: 'Authentication required.' }, 401);
    });

    fireEvent.change(screen.getByLabelText('Full name'), {
      target: { value: 'Alex Customer' },
    });
    fireEvent.change(screen.getByLabelText('Email address'), {
      target: { value: 'alex@example.com' },
    });
    fireEvent.change(screen.getByLabelText('Password'), {
      target: { value: 'correct-horse-7' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Create account' }));

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'An account with that email already exists.',
    );
    const registerCall = globalThis.fetch.mock.calls.find(([url]) => url.endsWith('/register'));
    expect(JSON.parse(registerCall[1].body)).toEqual({
      fullName: 'Alex Customer',
      email: 'alex@example.com',
      phone: null,
      password: 'correct-horse-7',
      role: 'CUSTOMER',
    });
  });

  it('submits a rider application and shows the pending approval state', async () => {
    window.history.pushState({}, '', '/register');
    render(<App />);
    await screen.findByRole('heading', { name: 'Create your account' });
    globalThis.fetch.mockImplementation(async (url) => {
      if (url.endsWith('/register')) {
        return jsonResponse({ status: 'PENDING', role: 'RIDER' }, 202);
      }
      return jsonResponse({ error: 'Authentication required.' }, 401);
    });

    fireEvent.change(screen.getByLabelText('Register as'), {
      target: { value: 'RIDER' },
    });
    fireEvent.change(screen.getByLabelText('Full name'), {
      target: { value: 'Alex Rider' },
    });
    fireEvent.change(screen.getByLabelText('Email address'), {
      target: { value: 'rider@example.com' },
    });
    fireEvent.change(screen.getByLabelText('Phone number (required)'), {
      target: { value: '+919876543210' },
    });
    fireEvent.change(screen.getByLabelText('Vehicle type'), {
      target: { value: 'BICYCLE' },
    });
    fireEvent.change(screen.getByLabelText('Password'), {
      target: { value: 'correct-horse-7' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Submit application' }));

    expect(await screen.findByText('Your rider application is pending approval.')).toBeVisible();
    const registerCall = globalThis.fetch.mock.calls.find(([url]) => url.endsWith('/register'));
    expect(JSON.parse(registerCall[1].body)).toEqual({
      fullName: 'Alex Rider',
      email: 'rider@example.com',
      phone: '+919876543210',
      password: 'correct-horse-7',
      role: 'RIDER',
      vehicleType: 'BICYCLE',
    });
  });

  it('submits a restaurant application with typed city details and no coordinates', async () => {
    window.history.pushState({}, '', '/register');
    render(<App />);
    await screen.findByRole('heading', { name: 'Create your account' });
    globalThis.fetch.mockImplementation(async (url) => {
      if (url.endsWith('/register')) {
        return jsonResponse({ status: 'PENDING', role: 'RESTAURANT' }, 202);
      }
      return jsonResponse({ error: 'Authentication required.' }, 401);
    });

    fireEvent.change(screen.getByLabelText('Register as'), {
      target: { value: 'RESTAURANT' },
    });
    fireEvent.change(screen.getByLabelText('Full name'), {
      target: { value: 'Alex Owner' },
    });
    fireEvent.change(screen.getByLabelText('Email address'), {
      target: { value: 'owner@example.com' },
    });
    fireEvent.change(screen.getByLabelText('Phone number (required)'), {
      target: { value: '+919876543210' },
    });
    fireEvent.change(screen.getByLabelText('Restaurant name'), {
      target: { value: 'Mysuru Meals' },
    });
    fireEvent.change(screen.getByLabelText('City'), {
      target: { value: 'Mysuru' },
    });
    fireEvent.change(screen.getByLabelText('State / Province'), {
      target: { value: 'Karnataka' },
    });
    fireEvent.change(screen.getByLabelText('Restaurant address'), {
      target: { value: '12 Sample Road' },
    });
    fireEvent.change(screen.getByLabelText('Password'), {
      target: { value: 'correct-horse-7' },
    });

    expect(screen.queryByLabelText('Latitude')).not.toBeInTheDocument();
    expect(screen.queryByLabelText('Longitude')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Submit application' }));

    expect(
      await screen.findByText('Your restaurant application is pending approval.'),
    ).toBeVisible();
    const registerCall = globalThis.fetch.mock.calls.find(([url]) => url.endsWith('/register'));
    expect(JSON.parse(registerCall[1].body)).toEqual({
      fullName: 'Alex Owner',
      email: 'owner@example.com',
      phone: '+919876543210',
      password: 'correct-horse-7',
      role: 'RESTAURANT',
      restaurantName: 'Mysuru Meals',
      city: 'Mysuru',
      stateProvince: 'Karnataka',
      addressText: '12 Sample Road',
    });
  });

  it('allows an administrator to approve a pending rider application', async () => {
    globalThis.fetch.mockImplementation(async (url) => {
      if (url.endsWith('/me')) {
        return jsonResponse({
          user: { id: 1, fullName: 'Admin User', email: 'admin@example.com', role: 'ADMIN' },
        });
      }
      if (url.includes('/applications?')) {
        return jsonResponse({
          applications: [
            {
              user: {
                id: 8,
                fullName: 'Alex Rider',
                email: 'rider@example.com',
                phone: '+919876543210',
                role: 'RIDER',
              },
              status: 'PENDING',
              vehicleType: 'BICYCLE',
            },
          ],
        });
      }
      if (url.endsWith('/applications/8/decision')) {
        return jsonResponse({
          user: { id: 8, role: 'RIDER' },
          approvalStatus: 'APPROVED',
        });
      }
      return jsonResponse({ error: 'Authentication required.' }, 401);
    });

    window.history.pushState({}, '', '/');
    render(<App />);

    expect(await screen.findByRole('heading', { name: 'Pending applications' })).toBeVisible();
    expect(await screen.findByText('Alex Rider')).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Approve' }));

    await waitFor(() => {
      expect(screen.getByText('There are no pending applications.')).toBeVisible();
    });
    const decisionCall = globalThis.fetch.mock.calls.find(([url]) =>
      url.endsWith('/applications/8/decision'),
    );
    expect(decisionCall[1].method).toBe('POST');
    expect(JSON.parse(decisionCall[1].body)).toEqual({ decision: 'APPROVE' });
  });

  it('restores a session with the refresh cookie', async () => {
    let accessCookieAvailable = false;
    globalThis.fetch.mockImplementation(async (url) => {
      if (url.endsWith('/me') && !accessCookieAvailable) {
        return jsonResponse({ error: 'Authentication required.' }, 401);
      }
      if (url.endsWith('/refresh')) {
        accessCookieAvailable = true;
        return jsonResponse({
          user: { id: 2, fullName: 'Sam Rider', email: 'sam@example.com', role: 'RIDER' },
        });
      }
      if (url.endsWith('/me')) {
        return jsonResponse({
          user: { id: 2, fullName: 'Sam Rider', email: 'sam@example.com', role: 'RIDER' },
        });
      }
      return jsonResponse({}, 404);
    });

    window.history.pushState({}, '', '/');
    render(<App />);

    expect(await screen.findByRole('heading', { name: 'Welcome, Sam Rider' })).toBeVisible();
    await waitFor(() => {
      const refreshCall = globalThis.fetch.mock.calls.find(([url]) => url.endsWith('/refresh'));
      expect(refreshCall[1].method).toBe('POST');
      expect(refreshCall[1].credentials).toBe('include');
      expect(refreshCall[1].headers.get('X-CSRF-TOKEN')).toBe('refresh-csrf-value');
    });
  });

  it('logs out with the access CSRF token and returns to sign in', async () => {
    globalThis.fetch.mockImplementation(async (url) => {
      if (url.endsWith('/me')) {
        return jsonResponse({
          user: { id: 4, fullName: 'Taylor User', email: 'taylor@example.com', role: 'RIDER' },
        });
      }
      if (url.endsWith('/logout')) {
        return jsonResponse({ message: 'Logged out.' });
      }
      return jsonResponse({}, 404);
    });

    window.history.pushState({}, '', '/');
    render(<App />);
    await screen.findByRole('heading', { name: 'Welcome, Taylor User' });
    fireEvent.click(screen.getByRole('button', { name: 'Sign out' }));

    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeVisible();
    const logoutCall = globalThis.fetch.mock.calls.find(([url]) => url.endsWith('/logout'));
    expect(logoutCall[1].credentials).toBe('include');
    expect(logoutCall[1].headers.get('X-CSRF-TOKEN')).toBe('csrf-value');
  });
});
