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
    });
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
