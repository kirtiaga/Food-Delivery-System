import { configure, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import App from './App.jsx';
import { AuthProvider } from './context/AppContext.jsx';
import { useAuth } from './context/appContexts.js';
import {
  SESSION_EXPIRED_EVENT,
  getCustomerOrders,
  login,
  logout,
  requestPasswordReset,
} from './api.js';

configure({ asyncUtilTimeout: 5000 });
vi.setConfig({ testTimeout: 20000 });

const credentials = { email: 'customer@example.com', password: 'ExamplePassword123' };
const user = { id: 1, fullName: 'Taylor Customer', role: 'CUSTOMER' };

function jsonResponse(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

beforeEach(() => {
  sessionStorage.clear();
  Object.defineProperty(navigator, 'locks', { configurable: true, value: undefined });
  globalThis.fetch = vi.fn();
});

function submitLogin(loginResponse) {
  globalThis.fetch.mockImplementation(async (url) => {
    if (url === '/api/auth/login') {
      if (loginResponse instanceof Error) throw loginResponse;
      return loginResponse;
    }
    return jsonResponse({ msg: 'Missing cookie "access_token_cookie"' }, 401);
  });
  window.history.pushState({}, '', '/login');
  render(<App />);
}

async function fillAndSubmit() {
  fireEvent.change(await screen.findByLabelText('Email address'), {
    target: { value: credentials.email },
  });
  fireEvent.change(screen.getByLabelText('Password'), {
    target: { value: credentials.password },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));
}

describe('sign-in error messages', () => {
  it.each([
    [
      'a server failure',
      () => new Response('<h1>Internal Server Error</h1>', { status: 500 }),
      'We could not sign you in because of a problem on our side. Please try again later.',
    ],
    [
      'incorrect credentials',
      () => jsonResponse({ error: 'Invalid email or password.' }, 401),
      'Incorrect email or password. Please check your details and try again.',
    ],
    [
      'a pending application',
      () => jsonResponse({ error: 'Your application is awaiting admin approval.' }, 403),
      'Your application is awaiting admin approval.',
    ],
    [
      'too many attempts',
      () => jsonResponse({ error: 'Too many attempts. Please try again later.' }, 429),
      'Too many attempts. Please try again later.',
    ],
    [
      'a lost connection',
      () => new TypeError('Failed to fetch'),
      'We could not connect to Food Delivery. Please check your internet connection and try again.',
    ],
  ])('shows a clear message for %s', async (_name, createResponse, expected) => {
    submitLogin(createResponse());
    await fillAndSubmit();
    expect(await screen.findByRole('alert')).toHaveTextContent(expected);
    expect(screen.getByRole('button', { name: 'Sign in' })).toBeEnabled();
  });

  it('allows the user to sign in after correcting incorrect credentials', async () => {
    let signedIn = false;
    let attempts = 0;
    globalThis.fetch.mockImplementation(async (url) => {
      if (url === '/api/auth/login') {
        attempts += 1;
        if (attempts === 1) return jsonResponse({ error: 'Invalid email or password.' }, 401);
        signedIn = true;
        return jsonResponse({ user });
      }
      if (url === '/api/auth/me' && signedIn) return jsonResponse({ user });
      if (!signedIn) return jsonResponse({ error: 'Authentication required.' }, 401);
      return jsonResponse({ restaurants: [], notifications: [], unreadCount: 0, cart: null });
    });
    window.history.pushState({}, '', '/login');
    render(<App />);
    await fillAndSubmit();
    expect(await screen.findByRole('alert')).toHaveTextContent('Incorrect email or password.');
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));
    await waitFor(() => expect(window.location.pathname).toBe('/'));
    expect(screen.queryByText(/Incorrect email or password/)).not.toBeInTheDocument();
  });

  it.each([
    ['/login', 'Sign in'],
    ['/register', 'Create your account'],
  ])('shows %s without an error when the previous session is invalid', async (path, heading) => {
    globalThis.fetch.mockImplementation(async () =>
      jsonResponse({ msg: 'Signature verification failed' }, 422),
    );
    window.history.pushState({}, '', path);
    render(<App />);
    expect(await screen.findByRole('heading', { name: heading })).toBeVisible();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(screen.queryByText(/previous session/i)).not.toBeInTheDocument();
  });
});

function SessionProbe() {
  const { user, loading, sessionError, signUp, signOut } = useAuth();
  if (loading) return <p>Loading</p>;
  return (
    <>
      <p>{user ? 'Signed in' : 'Signed out'}</p>
      {sessionError && <p role="alert">{sessionError}</p>}
      <button onClick={() => signUp({ email: credentials.email })}>Register</button>
      <button onClick={() => signOut()}>Sign out</button>
    </>
  );
}

describe('clearing previous session messages', () => {
  it('clears the previous session message after registration and keeps it clear after signing out', async () => {
    globalThis.fetch.mockImplementation(async (url) => {
      if (url === '/api/auth/register') return jsonResponse({ user }, 201);
      if (url === '/api/auth/logout') return jsonResponse({ message: 'Logged out.' });
      return jsonResponse({ error: 'Unavailable.' }, 503);
    });
    render(
      <AuthProvider>
        <SessionProbe />
      </AuthProvider>,
    );
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'We could not restore your previous session.',
    );
    fireEvent.click(screen.getByRole('button', { name: 'Register' }));
    await screen.findByText('Signed in');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Sign out' }));
    await screen.findByText('Signed out');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('clears an expired session message when the user signs out', async () => {
    globalThis.fetch.mockImplementation(async (url) => {
      if (url === '/api/auth/me') return jsonResponse({ user });
      if (url === '/api/auth/logout') return jsonResponse({ message: 'Logged out.' });
      return jsonResponse({}, 404);
    });
    render(
      <AuthProvider>
        <SessionProbe />
      </AuthProvider>,
    );
    await screen.findByText('Signed in');
    fireEvent(window, new Event(SESSION_EXPIRED_EVENT));
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Your session has expired. Please sign in again.',
    );
    fireEvent.click(screen.getByRole('button', { name: 'Sign out' }));
    await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument());
  });
});

describe('shared API error messages', () => {
  it.each([
    [
      500,
      { error: 'SQL database exception details' },
      'Something went wrong on our side. Please try again later.',
    ],
    [502, null, 'Food Delivery is temporarily unavailable. Please try again in a few moments.'],
    [503, null, 'Food Delivery is temporarily unavailable. Please try again in a few moments.'],
    [504, null, 'Food Delivery is temporarily unavailable. Please try again in a few moments.'],
    [
      400,
      { error: 'A JSON object is required.' },
      'Please check the details you entered and try again.',
    ],
    [400, null, 'Please check the details you entered and try again.'],
    [403, null, 'You do not have permission to perform this action.'],
    [
      404,
      null,
      'We could not find what you were looking for. Please refresh the page and try again.',
    ],
    [
      409,
      { error: 'This order has already been reviewed.' },
      'This order has already been reviewed.',
    ],
    [
      409,
      { error: 'An order in DELIVERED cannot move to PREPARING.' },
      'This order cannot be changed to that status. Please refresh the page.',
    ],
    [413, null, 'The information you submitted is too large. Please shorten it and try again.'],
    [
      422,
      { msg: 'Signature verification failed' },
      'Your session has expired. Please sign in again.',
    ],
    [
      401,
      { msg: 'Missing CSRF token' },
      'We could not complete this action. Please refresh the page and try again.',
    ],
    [429, null, 'Too many attempts. Please wait a while and try again.'],
    [
      405,
      { error: { detail: 'unexpected' } },
      'We could not complete this action. Please refresh the page and try again.',
    ],
  ])('translates a %s response into a user-facing message', async (status, body, expected) => {
    globalThis.fetch.mockImplementation(async (url) => {
      if (url === '/api/auth/refresh') return jsonResponse({ error: 'Expired.' }, 401);
      return body === null ? new Response(null, { status }) : jsonResponse(body, status);
    });
    await expect(getCustomerOrders()).rejects.toMatchObject({ message: expected, status });
  });

  it('preserves useful messages about unavailable services', async () => {
    globalThis.fetch.mockResolvedValueOnce(
      jsonResponse(
        { error: 'Password reset is currently unavailable because email is not configured.' },
        503,
      ),
    );
    await expect(requestPasswordReset(credentials.email)).rejects.toMatchObject({
      message: 'Password reset is currently unavailable. Please try again later.',
      status: 503,
    });

    const refund =
      'The payment could not be cancelled or refunded. The order was not cancelled. Please try again.';
    globalThis.fetch.mockResolvedValueOnce(jsonResponse({ error: refund }, 503));
    await expect(getCustomerOrders()).rejects.toMatchObject({ message: refund, status: 503 });
  });

  it('handles malformed responses and preserves error codes', async () => {
    globalThis.fetch.mockResolvedValueOnce(
      new Response('{broken', { status: 500, headers: { 'Content-Type': 'application/json' } }),
    );
    await expect(login(credentials)).rejects.toMatchObject({
      message: 'We could not sign you in because of a problem on our side. Please try again later.',
      status: 500,
    });

    globalThis.fetch.mockResolvedValueOnce(
      new Response('{broken', { status: 200, headers: { 'Content-Type': 'application/json' } }),
    );
    await expect(getCustomerOrders()).rejects.toMatchObject({
      message: 'Something went wrong on our side. Please refresh the page and try again.',
      status: 200,
    });

    globalThis.fetch.mockResolvedValueOnce(
      jsonResponse(
        { error: 'The cart changed while adding this item. Please retry.', code: 'changed' },
        409,
      ),
    );
    await expect(getCustomerOrders()).rejects.toMatchObject({
      message: 'The cart changed while adding this item. Please retry.',
      status: 409,
      code: 'changed',
    });
  });

  it('shows a session message when refreshing fails', async () => {
    const expired = vi.fn();
    window.addEventListener(SESSION_EXPIRED_EVENT, expired);
    try {
      globalThis.fetch
        .mockResolvedValueOnce(jsonResponse({ msg: 'Token has expired' }, 401))
        .mockResolvedValueOnce(jsonResponse({ error: 'The token is no longer valid.' }, 401));
      await expect(getCustomerOrders()).rejects.toMatchObject({
        message: 'Your session has expired. Please sign in again.',
        status: 401,
      });
      expect(expired).toHaveBeenCalledTimes(1);
    } finally {
      window.removeEventListener(SESSION_EXPIRED_EVENT, expired);
    }
  });

  it('explains a failed sign-out without exposing security details', async () => {
    globalThis.fetch.mockResolvedValueOnce(
      jsonResponse({ error: 'A valid CSRF token is required to log out.' }, 401),
    );
    await expect(logout()).rejects.toMatchObject({
      message: 'We could not sign you out. Please refresh the page and try again.',
      status: 401,
    });
  });

  it('preserves aborted requests and successful responses', async () => {
    const aborted = new DOMException('The operation was aborted.', 'AbortError');
    globalThis.fetch.mockRejectedValueOnce(aborted);
    await expect(getCustomerOrders()).rejects.toBe(aborted);

    globalThis.fetch.mockResolvedValueOnce(jsonResponse({ orders: [] }));
    await expect(getCustomerOrders()).resolves.toEqual({ orders: [] });
  });
});
