import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import App from './App.jsx';

// Notification behavior is covered separately in AccountFeatures.test.jsx.
vi.mock('./api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  getNotifications: async () => ({ notifications: [], unreadCount: 0 }),
}));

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
    sessionStorage.clear();
    sessionStorage.setItem('customer-city', 'Bengaluru');
    document.cookie = 'csrf_access_token=csrf-value; path=/';
    document.cookie = 'csrf_refresh_token=refresh-csrf-value; path=/';
    globalThis.fetch = vi.fn(async (url) => {
      if (url.endsWith('/me') || url.endsWith('/refresh')) {
        return jsonResponse({ error: 'Authentication required.' }, 401);
      }
      throw new Error(`Unexpected request: ${url}`);
    });
  });

  it('asks customers for their city before loading restaurant results', async () => {
    sessionStorage.removeItem('customer-city');
    globalThis.fetch.mockImplementation(async (url) => {
      if (url.endsWith('/me')) {
        return jsonResponse({
          user: { id: 5, fullName: 'Alex Customer', email: 'alex@example.com', role: 'CUSTOMER' },
        });
      }
      if (url.includes('/api/restaurants?')) {
        return jsonResponse({
          restaurants: [],
          pagination: { limit: 20, offset: 0, hasMore: false },
        });
      }
      return jsonResponse({}, 404);
    });

    window.history.pushState({}, '', '/');
    render(<App />);

    expect(
      await screen.findByRole('heading', { name: 'Which city are you ordering in?' }),
    ).toBeVisible();
    expect(globalThis.fetch.mock.calls.some(([url]) => url.includes('/api/restaurants?'))).toBe(
      false,
    );
    fireEvent.change(screen.getByLabelText('Your city'), { target: { value: 'Jaipur' } });
    fireEvent.click(screen.getByRole('button', { name: 'Continue' }));

    expect(await screen.findByRole('heading', { name: 'Explore restaurants' })).toBeVisible();
    expect(globalThis.fetch.mock.calls.some(([url]) => url.includes('city=Jaipur'))).toBe(true);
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
      if (url.endsWith('/api/restaurant/orders')) return jsonResponse({ orders: [] });
      if (url.endsWith('/api/restaurant/menu')) return jsonResponse({ restaurants: [] });
      if (url.endsWith('/api/rider/availability')) return jsonResponse({ available: false });
      if (url.endsWith('/api/trips/available')) return jsonResponse({ trips: [] });
      if (url.endsWith('/api/trips/current')) return jsonResponse({ trip: null });
      return jsonResponse({ error: 'Authentication required.' }, 401);
    });

    fireEvent.change(screen.getByLabelText('Email address'), {
      target: { value: 'alex@example.com' },
    });
    fireEvent.change(screen.getByLabelText('Password'), {
      target: { value: 'correct-horse-7' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));

    if (role === 'CUSTOMER') {
      expect(await screen.findByRole('heading', { name: 'Explore restaurants' })).toBeVisible();
      expect(screen.queryByText('You are signed in')).not.toBeInTheDocument();
      expect(screen.queryByText('CUSTOMER')).not.toBeInTheDocument();
    } else if (role === 'RESTAURANT') {
      expect(
        await screen.findByRole('heading', { name: 'Incoming and active orders' }),
      ).toBeVisible();
      expect(await screen.findByRole('heading', { name: 'Menu items and prices' })).toBeVisible();
    } else {
      expect(await screen.findByRole('heading', { name: 'Your delivery trips' })).toBeVisible();
      expect(screen.getByRole('button', { name: 'Go available' })).toBeVisible();
    }
    const loginCall = globalThis.fetch.mock.calls.find(([url]) => url.endsWith('/login'));
    expect(loginCall[1].credentials).toBe('include');
    expect(JSON.parse(loginCall[1].body)).toEqual({
      email: 'alex@example.com',
      password: 'correct-horse-7',
    });
  });

  it('shows customer order status and allows cancelling an eligible order', async () => {
    window.history.pushState({}, '', '/orders/7');
    let orderStatus = 'PLACED';
    globalThis.fetch.mockImplementation(async (url) => {
      if (url.endsWith('/api/auth/me')) {
        return jsonResponse({
          user: { id: 7, fullName: 'Alex Customer', email: 'alex@example.com', role: 'CUSTOMER' },
        });
      }
      if (url.endsWith('/api/orders/7/cancel')) {
        orderStatus = 'CANCELLED';
        return jsonResponse({ order: { id: 7, status: orderStatus } });
      }
      if (url.endsWith('/api/orders/7')) {
        return jsonResponse({
          order: {
            id: 7,
            orderNumber: 'FD-ORDER-7',
            status: orderStatus,
            restaurant: 'Curry Corner',
            deliveryType: 'SAVER',
            placedAt: '2026-12-24T10:00:00Z',
            deliveryAddress: '12 Main Road',
            deliveryCity: 'Jaipur',
            grandTotal: '145.00',
            paymentMethod: 'COD',
            paymentStatus: orderStatus === 'CANCELLED' ? 'CANCELLED' : 'PENDING',
            cancellationAllowed: orderStatus === 'PLACED',
            items: [{ name: 'Paneer Bowl', quantity: 1, lineTotal: '125.00' }],
            history: [
              {
                fromStatus: null,
                status: orderStatus,
                changedAt: '2026-12-24T10:00:00Z',
                note: 'Customer order placed.',
              },
            ],
            trip: { id: 4, status: 'OPEN', closesAt: '2026-12-24T10:10:00Z', orderCount: 2 },
          },
        });
      }
      return jsonResponse({}, 404);
    });

    render(<App />);

    expect(await screen.findByRole('heading', { name: 'Order FD-ORDER-7' })).toBeVisible();
    expect(screen.getByText('2 of 4')).toBeVisible();
    expect(screen.getByText(/Paneer Bowl/)).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Cancel order' }));
    fireEvent.click(screen.getByRole('button', { name: 'Go back' }));
    expect(globalThis.fetch.mock.calls.some(([url]) => url.endsWith('/cancel'))).toBe(false);
    fireEvent.click(screen.getByRole('button', { name: 'Cancel order' }));
    fireEvent.click(screen.getByRole('button', { name: 'Yes, cancel order' }));
    expect(await screen.findByText('Cancelled', { selector: '.order-status' })).toBeVisible();
    expect(screen.queryByRole('button', { name: 'Cancel order' })).not.toBeInTheDocument();
  });

  it('keeps loaded order details visible when a polling refresh fails', async () => {
    window.history.pushState({}, '', '/orders/7');
    let orderRequests = 0;
    globalThis.fetch.mockImplementation(async (url) => {
      if (url.endsWith('/api/auth/me')) {
        return jsonResponse({
          user: { id: 7, fullName: 'Alex Customer', email: 'alex@example.com', role: 'CUSTOMER' },
        });
      }
      if (url.endsWith('/api/orders/7')) {
        orderRequests += 1;
        if (orderRequests > 1) return jsonResponse({ error: 'Temporarily unavailable.' }, 503);
        return jsonResponse({
          order: {
            id: 7,
            orderNumber: 'FD-ORDER-7',
            status: 'PLACED',
            restaurant: 'Curry Corner',
            deliveryType: 'SAVER',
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
          },
        });
      }
      return jsonResponse({}, 404);
    });

    render(<App />);
    expect(await screen.findByRole('heading', { name: 'Order FD-ORDER-7' })).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Refresh order' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('couldn’t load this order');
    expect(screen.getByRole('heading', { name: 'Order FD-ORDER-7' })).toBeVisible();
  });

  it('ignores an older order response that arrives after a newer refresh', async () => {
    window.history.pushState({}, '', '/orders/7');
    let orderRequests = 0;
    let resolveOlderRequest;
    const orderResponse = (status) =>
      jsonResponse({
        order: {
          id: 7,
          orderNumber: 'FD-ORDER-7',
          status,
          restaurant: 'Curry Corner',
          deliveryType: 'SAVER',
          placedAt: '2026-12-24T10:00:00Z',
          deliveryAddress: '12 Main Road',
          deliveryCity: 'Jaipur',
          grandTotal: '145.00',
          paymentMethod: 'COD',
          paymentStatus: 'PENDING',
          cancellationAllowed: false,
          items: [],
          history: [],
          trip: null,
        },
      });
    globalThis.fetch.mockImplementation(async (url) => {
      if (url.endsWith('/api/auth/me')) {
        return jsonResponse({
          user: { id: 7, fullName: 'Alex Customer', email: 'alex@example.com', role: 'CUSTOMER' },
        });
      }
      if (url.endsWith('/api/orders/7')) {
        orderRequests += 1;
        if (orderRequests === 1) return orderResponse('PLACED');
        if (orderRequests === 2) {
          return new Promise((resolve) => {
            resolveOlderRequest = resolve;
          });
        }
        return orderResponse('DELIVERED');
      }
      return jsonResponse({}, 404);
    });

    render(<App />);
    expect(await screen.findByRole('heading', { name: 'Order FD-ORDER-7' })).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Refresh order' }));
    fireEvent.click(screen.getByRole('button', { name: 'Refresh order' }));
    expect(await screen.findByText('Delivered', { selector: '.order-status' })).toBeVisible();
    await act(async () => resolveOlderRequest(orderResponse('PLACED')));

    expect(screen.getByText('Delivered', { selector: '.order-status' })).toBeVisible();
  });

  it('lets a customer retry and review a delivered order', async () => {
    window.history.pushState({}, '', '/orders/7');
    let review = null;
    let reviewAttempts = 0;
    globalThis.fetch.mockImplementation(async (url, options = {}) => {
      if (url.endsWith('/api/auth/me')) {
        return jsonResponse({
          user: { id: 7, fullName: 'Alex Customer', email: 'alex@example.com', role: 'CUSTOMER' },
        });
      }
      if (url.endsWith('/api/orders/7/review') && options.method === 'POST') {
        reviewAttempts += 1;
        if (reviewAttempts === 1) {
          return jsonResponse({ error: 'Review could not be saved.' }, 503);
        }
        const submitted = JSON.parse(options.body);
        review = {
          rating: submitted.rating,
          comment: submitted.comment,
          createdAt: '2026-12-26T10:00:00Z',
        };
        return jsonResponse({ review });
      }
      if (url.endsWith('/api/orders/7')) {
        return jsonResponse({
          order: {
            id: 7,
            orderNumber: 'FD-ORDER-7',
            status: 'DELIVERED',
            restaurant: 'Curry Corner',
            deliveryType: 'EXPRESS',
            placedAt: '2026-12-24T10:00:00Z',
            deliveryAddress: '12 Main Road',
            deliveryCity: 'Jaipur',
            grandTotal: '165.00',
            paymentMethod: 'COD',
            paymentStatus: 'PAID',
            cancellationAllowed: false,
            items: [],
            history: [],
            trip: null,
            review,
          },
        });
      }
      return jsonResponse({}, 404);
    });

    render(<App />);

    expect(await screen.findByRole('heading', { name: 'How was your order?' })).toBeVisible();
    fireEvent.click(screen.getByRole('radio', { name: /5 stars/ }));
    fireEvent.change(screen.getByLabelText('Comment (optional)'), {
      target: { value: 'Tasty meal.' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Submit review' }));

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Food Delivery is temporarily unavailable. Please try again in a few moments.',
    );
    fireEvent.click(screen.getByRole('button', { name: 'Submit review' }));

    expect(await screen.findByRole('region', { name: 'Your review' })).toBeVisible();
    expect(screen.getByText('Tasty meal.')).toBeVisible();
    expect(reviewAttempts).toBe(2);
    const submitCall = globalThis.fetch.mock.calls.find(([url]) =>
      url.endsWith('/api/orders/7/review'),
    );
    expect(JSON.parse(submitCall[1].body)).toEqual({ rating: 5, comment: 'Tasty meal.' });
  });

  it('preserves a review draft when order polling fails', async () => {
    window.history.pushState({}, '', '/orders/7');
    let pollOrder;
    const originalSetInterval = window.setInterval.bind(window);
    vi.spyOn(window, 'setInterval').mockImplementation((callback, delay, ...args) => {
      if (delay === 7000) {
        pollOrder = callback;
        return originalSetInterval(() => {}, 60000);
      }
      return originalSetInterval(callback, delay, ...args);
    });

    let failLoading = false;
    let orderRequests = 0;
    globalThis.fetch.mockImplementation(async (url) => {
      if (url.endsWith('/api/auth/me')) {
        return jsonResponse({
          user: { id: 7, fullName: 'Alex Customer', email: 'alex@example.com', role: 'CUSTOMER' },
        });
      }
      if (url.endsWith('/api/orders/7')) {
        orderRequests += 1;
        if (failLoading) return jsonResponse({ error: 'Temporarily unavailable.' }, 503);
        return jsonResponse({
          order: {
            id: 7,
            orderNumber: 'FD-ORDER-7',
            status: 'DELIVERED',
            restaurant: 'Curry Corner',
            deliveryType: 'EXPRESS',
            placedAt: '2026-12-24T10:00:00Z',
            deliveryAddress: '12 Main Road',
            deliveryCity: 'Jaipur',
            grandTotal: '165.00',
            paymentMethod: 'COD',
            paymentStatus: 'PAID',
            cancellationAllowed: false,
            items: [],
            history: [],
            trip: null,
            review: null,
          },
        });
      }
      return jsonResponse({}, 404);
    });

    render(<App />);
    const oneStar = await screen.findByRole('radio', { name: '1 star' });
    expect(screen.getByRole('radio', { name: '2 stars' })).toBeInTheDocument();
    fireEvent.click(oneStar);
    fireEvent.change(screen.getByLabelText('Comment (optional)'), {
      target: { value: 'Draft review comment.' },
    });
    await waitFor(() => expect(pollOrder).toBeTypeOf('function'));

    failLoading = true;
    await act(async () => {
      await pollOrder();
    });

    expect(await screen.findByRole('alert')).toHaveTextContent('We couldn’t load this order.');
    expect(screen.getByRole('heading', { name: 'Order FD-ORDER-7' })).toBeVisible();
    expect(screen.getByRole('radio', { name: '1 star' })).toBeChecked();
    expect(screen.getByLabelText('Comment (optional)')).toHaveValue('Draft review comment.');

    failLoading = false;
    const previousRequests = orderRequests;
    await act(async () => {
      await pollOrder();
    });
    expect(orderRequests).toBe(previousRequests + 1);
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(screen.getByRole('radio', { name: '1 star' })).toBeChecked();
    expect(screen.getByLabelText('Comment (optional)')).toHaveValue('Draft review comment.');
  });

  it('shows a retry action when the initial order request fails', async () => {
    window.history.pushState({}, '', '/orders/7');
    globalThis.fetch.mockImplementation(async (url) => {
      if (url.endsWith('/api/auth/me')) {
        return jsonResponse({
          user: { id: 7, fullName: 'Alex Customer', email: 'alex@example.com', role: 'CUSTOMER' },
        });
      }
      return jsonResponse({ error: 'Order not found.' }, 404);
    });

    render(<App />);
    expect(await screen.findByRole('heading', { name: 'Orders couldn’t load' })).toBeVisible();
    expect(screen.getAllByRole('button', { name: 'Try again' })).toHaveLength(1);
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
      if (url.includes('/api/restaurants?')) {
        return jsonResponse({
          restaurants: [],
          pagination: { limit: 20, offset: 0, hasMore: false },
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

    expect(await screen.findByRole('heading', { name: 'Explore restaurants' })).toBeVisible();
    await waitFor(() => {
      expect(globalThis.fetch.mock.calls.some(([url]) => url.includes('/api/restaurants?'))).toBe(
        true,
      );
      expect(screen.queryByText('Loading restaurants...')).not.toBeInTheDocument();
    });
    expect(screen.getByRole('heading', { name: 'Explore restaurants' })).toBeVisible();
    expect(screen.queryByText('CUSTOMER')).not.toBeInTheDocument();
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

    expect(
      await screen.findByText('Your rider account is ready. Sign in to upload your documents.'),
    ).toBeVisible();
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

  function submittedBicycleVerification(name) {
    return {
      aadhaarName: name,
      nameMatches: true,
      submittedAt: '2026-12-27T06:00:00Z',
      revision: 1,
      complete: true,
      requiredDocuments: ['AADHAAR', 'PHOTO'],
      documents: [
        { type: 'AADHAAR', contentType: 'image/png' },
        { type: 'PHOTO', contentType: 'image/png' },
      ],
    };
  }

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
              verification: submittedBicycleVerification('Alex Rider'),
            },
          ],
        });
      }
      if (url.endsWith('/api/auth/applications/8')) {
        return jsonResponse({
          application: {
            user: {
              id: 8,
              fullName: 'Alex Rider',
              email: 'rider@example.com',
              phone: '+919876543210',
              role: 'RIDER',
            },
            status: 'PENDING',
            vehicleType: 'BICYCLE',
            verification: submittedBicycleVerification('Alex Rider'),
          },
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

    expect(await screen.findByRole('heading', { name: 'Applications' })).toBeVisible();
    expect(await screen.findByText('Alex Rider')).toBeVisible();
    expect(screen.queryByText('+919876543210')).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Approve' })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'View details for Alex Rider' }));
    const approve = await screen.findByRole('button', { name: 'Approve' });
    expect(screen.getByText('+919876543210')).toBeVisible();
    expect(approve).toBeDisabled();
    fireEvent.click(screen.getByRole('checkbox'));
    fireEvent.click(approve);

    await waitFor(() => {
      expect(screen.getByText('There are no pending applications.')).toBeVisible();
    });
    const decisionCall = globalThis.fetch.mock.calls.find(([url]) =>
      url.endsWith('/applications/8/decision'),
    );
    expect(decisionCall[1].method).toBe('POST');
    expect(JSON.parse(decisionCall[1].body)).toEqual({
      decision: 'APPROVE',
      revision: 1,
      identityVerified: true,
    });
  });

  it('keeps application pagination aligned after approving a row', async () => {
    let pending = Array.from({ length: 51 }, (_, index) => ({
      user: {
        id: index + 1,
        fullName: `Rider ${index + 1}`,
        email: `rider${index + 1}@example.com`,
        phone: '+919876543210',
        role: 'RIDER',
      },
      status: 'PENDING',
      vehicleType: 'BICYCLE',
      verification: submittedBicycleVerification(`Rider ${index + 1}`),
    }));
    globalThis.fetch.mockImplementation(async (url) => {
      if (url.endsWith('/api/auth/me')) {
        return jsonResponse({
          user: { id: 1, fullName: 'Admin User', email: 'admin@example.com', role: 'ADMIN' },
        });
      }
      if (url.includes('/api/auth/applications?')) {
        const offset = Number(new URL(url, window.location.origin).searchParams.get('offset'));
        return jsonResponse({
          applications: pending.slice(offset, offset + 50),
          hasMore: offset + 50 < pending.length,
        });
      }
      if (url.endsWith('/api/auth/applications/1')) {
        return jsonResponse({ application: pending.find((item) => item.user.id === 1) });
      }
      if (url.endsWith('/api/auth/applications/1/decision')) {
        pending = pending.filter((application) => application.user.id !== 1);
        return jsonResponse({ user: { id: 1, role: 'RIDER' }, approvalStatus: 'APPROVED' });
      }
      return jsonResponse({}, 404);
    });

    window.history.pushState({}, '', '/');
    render(<App />);
    expect(await screen.findByRole('heading', { name: 'Applications' })).toBeVisible();
    expect(await screen.findByText('Rider 1')).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'View details for Rider 1' }));
    const approve = await screen.findByRole('button', { name: 'Approve' });
    fireEvent.click(screen.getByRole('checkbox'));
    fireEvent.click(approve);
    await waitFor(() => expect(screen.queryByText('Rider 1')).not.toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: 'Load more applications' }));

    expect(await screen.findByText('Rider 51')).toBeVisible();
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
      if (url.endsWith('/api/rider/availability')) return jsonResponse({ available: false });
      if (url.endsWith('/api/trips/available')) return jsonResponse({ trips: [] });
      if (url.endsWith('/api/trips/current')) return jsonResponse({ trip: null });
      return jsonResponse({}, 404);
    });

    window.history.pushState({}, '', '/');
    render(<App />);

    expect(await screen.findByRole('heading', { name: 'Your delivery trips' })).toBeVisible();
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
      if (url.endsWith('/api/rider/availability')) return jsonResponse({ available: false });
      if (url.endsWith('/api/trips/available')) return jsonResponse({ trips: [] });
      if (url.endsWith('/api/trips/current')) return jsonResponse({ trip: null });
      return jsonResponse({}, 404);
    });

    window.history.pushState({}, '', '/');
    render(<App />);
    await screen.findByRole('heading', { name: 'Your delivery trips' });
    fireEvent.click(screen.getByRole('button', { name: 'Account menu for Taylor User' }));
    fireEvent.click(screen.getByRole('menuitem', { name: 'Sign out' }));

    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeVisible();
    const logoutCall = globalThis.fetch.mock.calls.find(([url]) => url.endsWith('/logout'));
    expect(logoutCall[1].credentials).toBe('include');
    expect(logoutCall[1].headers.get('X-CSRF-TOKEN')).toBe('csrf-value');
  });

  it('lets a signed-in customer browse restaurants and view menu availability', async () => {
    globalThis.fetch.mockImplementation(async (url) => {
      if (url.endsWith('/me')) {
        return jsonResponse({
          user: {
            id: 5,
            fullName: 'Alex Customer',
            email: 'alex@example.com',
            role: 'CUSTOMER',
          },
        });
      }
      if (url.includes('/api/restaurants?')) {
        return jsonResponse({
          restaurants: [
            {
              id: 7,
              name: 'Curry Corner',
              address: '1 Curry Corner Road',
              city: 'Bengaluru',
              stateProvince: 'Karnataka',
              averageRating: '4.50',
              reviewCount: 2,
            },
            {
              id: 8,
              name: 'Dosa House',
              address: '2 Dosa House Road',
              city: 'Bengaluru',
              stateProvince: 'Karnataka',
              averageRating: '3.00',
              reviewCount: 1,
            },
          ],
          pagination: { limit: 20, offset: 0, hasMore: false },
        });
      }
      if (url.endsWith('/api/restaurants/7/menu')) {
        return jsonResponse({
          restaurant: {
            id: 7,
            name: 'Curry Corner',
            address: '1 Curry Corner Road',
            city: 'Bengaluru',
            stateProvince: 'Karnataka',
          },
          items: [
            {
              id: 10,
              name: 'Paneer Bowl',
              description: 'Fresh paneer with rice',
              price: '240.00',
              available: false,
            },
          ],
        });
      }
      if (url.endsWith('/api/customer/cart')) return jsonResponse({ cart: null });
      return jsonResponse({}, 404);
    });

    window.history.pushState({}, '', '/');
    render(<App />);

    expect(await screen.findByRole('heading', { name: 'Explore restaurants' })).toBeVisible();
    expect(screen.queryByText('You are signed in')).not.toBeInTheDocument();
    expect(screen.queryByText('CUSTOMER')).not.toBeInTheDocument();
    const curryCorner = await screen.findByRole('heading', { name: 'Curry Corner' });
    expect(curryCorner).toBeVisible();
    const curryCornerCard = within(curryCorner.closest('article'));
    expect(curryCorner.closest('article')).toHaveTextContent('Rated out of 5: 4.5 · 2 reviews');
    expect(
      screen.getByRole('heading', { name: 'Dosa House' }).closest('article'),
    ).toHaveTextContent('Rated out of 5: 3.0 · 1 review');
    fireEvent.click(curryCornerCard.getByRole('link', { name: 'View menu' }));

    expect(await screen.findByRole('heading', { name: 'Menu' })).toBeVisible();
    expect(await screen.findByText('Paneer Bowl')).toBeVisible();
    expect(screen.getByText('Currently unavailable')).toBeVisible();
    expect(screen.getByText('₹240.00')).toBeVisible();
  });

  it('shows the menu when the cart request fails and lets the customer retry the cart', async () => {
    let cartRequests = 0;
    globalThis.fetch.mockImplementation(async (url) => {
      if (url.endsWith('/api/auth/me')) {
        return jsonResponse({
          user: { id: 5, fullName: 'Alex Customer', email: 'alex@example.com', role: 'CUSTOMER' },
        });
      }
      if (url.endsWith('/api/restaurants/7/menu')) {
        return jsonResponse({
          restaurant: {
            id: 7,
            name: 'Curry Corner',
            address: '1 Curry Corner Road',
            city: 'Bengaluru',
            stateProvince: 'Karnataka',
          },
          items: [{ id: 10, name: 'Paneer Bowl', price: '240.00', available: true }],
        });
      }
      if (url.endsWith('/api/customer/cart')) {
        cartRequests += 1;
        return cartRequests === 1
          ? jsonResponse({ error: 'Cart unavailable.' }, 503)
          : jsonResponse({
              cart: {
                restaurant: { id: 7, name: 'Curry Corner' },
                items: [{ menuItemId: 10, name: 'Paneer Bowl', price: '240.00', quantity: 1 }],
              },
            });
      }
      return jsonResponse({}, 404);
    });

    window.history.pushState({}, '', '/restaurants/7');
    render(<App />);

    expect(await screen.findByRole('heading', { name: 'Curry Corner' })).toBeVisible();
    expect(screen.getByText('Paneer Bowl')).toBeVisible();
    expect(screen.getByRole('alert')).toHaveTextContent('your cart could not');
    expect(screen.getByRole('button', { name: 'Add to cart' })).toBeDisabled();
    fireEvent.click(screen.getByRole('button', { name: 'Retry cart' }));
    await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument());
    expect(cartRequests).toBe(2);
    expect(screen.getByRole('button', { name: 'Increase Paneer Bowl quantity' })).toBeVisible();
    expect(screen.getByRole('button', { name: 'Decrease Paneer Bowl quantity' })).toBeVisible();
  });

  it('filters restaurants by a typed city name', async () => {
    globalThis.fetch.mockImplementation(async (url) => {
      if (url.endsWith('/me')) {
        return jsonResponse({
          user: {
            id: 5,
            fullName: 'Alex Customer',
            email: 'alex@example.com',
            role: 'CUSTOMER',
          },
        });
      }
      if (url.includes('/api/restaurants?')) {
        const restaurants = url.includes('city=Mangaluru')
          ? [
              {
                id: 8,
                name: 'Coastal Kitchen',
                address: '1 Coastal Kitchen Road',
                city: 'Mangaluru',
                stateProvince: 'Karnataka',
              },
            ]
          : [
              {
                id: 9,
                name: 'Bengaluru Bistro',
                address: '1 Bengaluru Bistro Road',
                city: 'Bengaluru',
                stateProvince: 'Karnataka',
              },
            ];
        return jsonResponse({
          restaurants,
          pagination: { limit: 20, offset: 0, hasMore: false },
        });
      }
      return jsonResponse({}, 404);
    });

    window.history.pushState({}, '', '/');
    render(<App />);
    expect(await screen.findByText('Bengaluru Bistro')).toBeVisible();
    expect(screen.getByText('No reviews yet')).toBeVisible();

    fireEvent.change(screen.getByLabelText('Filter by city'), {
      target: { value: 'Mangaluru' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Search' }));

    expect(await screen.findByText('Coastal Kitchen')).toBeVisible();
    expect(screen.getByText('Restaurants in Mangaluru')).toBeVisible();
    expect(screen.queryByText('Bengaluru Bistro')).not.toBeInTheDocument();
    expect(globalThis.fetch.mock.calls.some(([url]) => url.includes('city=Mangaluru'))).toBe(true);
  });

  it('loads the next restaurant page without replacing the current page', async () => {
    globalThis.fetch.mockImplementation(async (url) => {
      if (url.endsWith('/me')) {
        return jsonResponse({
          user: {
            id: 5,
            fullName: 'Alex Customer',
            email: 'alex@example.com',
            role: 'CUSTOMER',
          },
        });
      }
      if (url.includes('/api/restaurants?') && url.includes('offset=1')) {
        return jsonResponse({
          restaurants: [
            {
              id: 8,
              name: 'Green Bowl',
              address: '1 Green Bowl Road',
              city: 'Bengaluru',
              stateProvince: 'Karnataka',
            },
          ],
          pagination: { limit: 20, offset: 1, hasMore: false },
        });
      }
      if (url.includes('/api/restaurants?')) {
        return jsonResponse({
          restaurants: [
            {
              id: 7,
              name: 'Curry Corner',
              address: '1 Curry Corner Road',
              city: 'Bengaluru',
              stateProvince: 'Karnataka',
            },
          ],
          pagination: { limit: 20, offset: 0, hasMore: true },
        });
      }
      return jsonResponse({}, 404);
    });

    window.history.pushState({}, '', '/');
    render(<App />);
    expect(await screen.findByText('Curry Corner')).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Load more restaurants' }));

    expect(await screen.findByText('Green Bowl')).toBeVisible();
    expect(screen.getByText('Curry Corner')).toBeVisible();
    expect(
      globalThis.fetch.mock.calls.some(
        ([url]) => url.includes('/api/restaurants?') && url.includes('offset=1'),
      ),
    ).toBe(true);
  });

  it('reports a catalog error and retries the failed request', async () => {
    let catalogRequests = 0;
    globalThis.fetch.mockImplementation(async (url) => {
      if (url.endsWith('/me')) {
        return jsonResponse({
          user: {
            id: 5,
            fullName: 'Alex Customer',
            email: 'alex@example.com',
            role: 'CUSTOMER',
          },
        });
      }
      if (url.includes('/api/restaurants?')) {
        catalogRequests += 1;
        if (catalogRequests === 1) {
          return jsonResponse({ error: 'Catalog is temporarily unavailable.' }, 503);
        }
        return jsonResponse({
          restaurants: [
            {
              id: 7,
              name: 'Curry Corner',
              address: '1 Curry Corner Road',
              city: 'Bengaluru',
              stateProvince: 'Karnataka',
            },
          ],
          pagination: { limit: 20, offset: 0, hasMore: false },
        });
      }
      return jsonResponse({}, 404);
    });

    window.history.pushState({}, '', '/');
    render(<App />);

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Food Delivery is temporarily unavailable. Please try again in a few moments.',
    );
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }));

    expect(await screen.findByText('Curry Corner')).toBeVisible();
    expect(catalogRequests).toBe(2);
  });

  it('retries a failed restaurant menu request', async () => {
    let menuRequests = 0;
    globalThis.fetch.mockImplementation(async (url) => {
      if (url.endsWith('/me')) {
        return jsonResponse({
          user: {
            id: 5,
            fullName: 'Alex Customer',
            email: 'alex@example.com',
            role: 'CUSTOMER',
          },
        });
      }
      if (url.endsWith('/api/restaurants/7/menu')) {
        menuRequests += 1;
        if (menuRequests === 1) {
          return jsonResponse({ error: 'Restaurant not found.' }, 404);
        }
        return jsonResponse({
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
      if (url.endsWith('/api/customer/cart')) return jsonResponse({ cart: null });
      return jsonResponse({}, 404);
    });

    window.history.pushState({}, '', '/restaurants/7');
    render(<App />);

    expect(await screen.findByRole('alert')).toHaveTextContent('Restaurant not found.');
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }));

    expect(await screen.findByRole('heading', { name: 'Curry Corner' })).toBeVisible();
    expect(menuRequests).toBe(2);
  });

  it('shows an empty state when no restaurants are available', async () => {
    globalThis.fetch.mockImplementation(async (url) => {
      if (url.endsWith('/me')) {
        return jsonResponse({
          user: {
            id: 5,
            fullName: 'Alex Customer',
            email: 'alex@example.com',
            role: 'CUSTOMER',
          },
        });
      }
      if (url.includes('/api/restaurants?')) {
        return jsonResponse({
          restaurants: [],
          pagination: { limit: 20, offset: 0, hasMore: false },
        });
      }
      return jsonResponse({}, 404);
    });

    window.history.pushState({}, '', '/');
    render(<App />);

    expect(await screen.findByText('No restaurants are currently available.')).toBeVisible();
  });

  it('keeps restaurant menu routes away from non-customer dashboards', async () => {
    globalThis.fetch.mockImplementation(async (url) => {
      if (url.endsWith('/me')) {
        return jsonResponse({
          user: { id: 6, fullName: 'Riley Rider', email: 'riley@example.com', role: 'RIDER' },
        });
      }
      if (url.endsWith('/api/rider/availability')) return jsonResponse({ available: false });
      if (url.endsWith('/api/trips/available')) return jsonResponse({ trips: [] });
      if (url.endsWith('/api/trips/current')) return jsonResponse({ trip: null });
      return jsonResponse({}, 404);
    });

    window.history.pushState({}, '', '/restaurants/7');
    render(<App />);

    expect(await screen.findByRole('heading', { name: 'This page is unavailable' })).toBeVisible();
    expect(window.location.pathname).toBe('/login');
    expect(
      screen.getByText(/Your account does not have permission to view this page/),
    ).toBeVisible();
    expect(globalThis.fetch.mock.calls.some(([url]) => url.includes('/api/restaurants/'))).toBe(
      false,
    );
  });

  it('shows and updates the cart quantity with plus and minus controls', async () => {
    let quantity = 3;
    const cart = () => ({
      restaurant: { id: 7, name: 'Curry Corner', city: 'Bengaluru', stateProvince: 'Karnataka' },
      items: [{ menuItemId: 10, name: 'Paneer Bowl', price: '240.00', quantity, available: true }],
      subtotal: (quantity * 240).toFixed(2),
    });
    globalThis.fetch.mockImplementation(async (url, options = {}) => {
      if (url.endsWith('/me')) {
        return jsonResponse({
          user: { id: 5, fullName: 'Alex Customer', email: 'alex@example.com', role: 'CUSTOMER' },
        });
      }
      if (url.endsWith('/api/customer/cart/items/10') && options.method === 'PUT') {
        quantity = JSON.parse(options.body).quantity;
        return jsonResponse({ cart: cart() });
      }
      if (url.endsWith('/api/customer/cart')) return jsonResponse({ cart: cart() });
      if (url.endsWith('/api/customer/addresses')) return jsonResponse({ addresses: [] });
      return jsonResponse({}, 404);
    });

    window.history.pushState({}, '', '/checkout');
    render(<App />);

    expect(await screen.findByText('3', { selector: '.quantity-control span' })).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Increase Paneer Bowl quantity' }));
    expect(await screen.findByText('4', { selector: '.quantity-control span' })).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Decrease Paneer Bowl quantity' }));
    expect(await screen.findByText('3', { selector: '.quantity-control span' })).toBeVisible();
  });

  it('lets a customer clear the current cart from checkout', async () => {
    globalThis.fetch.mockImplementation(async (url, options = {}) => {
      if (url.endsWith('/api/auth/me')) {
        return jsonResponse({
          user: { id: 5, fullName: 'Alex Customer', email: 'alex@example.com', role: 'CUSTOMER' },
        });
      }
      if (url.endsWith('/api/customer/cart') && options.method === 'DELETE') {
        return jsonResponse({ cart: null });
      }
      if (url.endsWith('/api/customer/cart')) {
        return jsonResponse({
          cart: {
            restaurant: { id: 7, name: 'Curry Corner' },
            items: [{ menuItemId: 10, name: 'Paneer Bowl', price: '240.00', quantity: 1 }],
            subtotal: '240.00',
          },
        });
      }
      if (url.endsWith('/api/customer/addresses')) return jsonResponse({ addresses: [] });
      return jsonResponse({}, 404);
    });

    window.history.pushState({}, '', '/checkout');
    render(<App />);
    expect(await screen.findByText('Paneer Bowl')).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Clear cart' }));
    expect(screen.getByText('Paneer Bowl')).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Yes, clear cart' }));

    expect(await screen.findByText(/Your cart is empty/)).toBeVisible();
  });

  it('lets a restaurant add menu items and update item prices', async () => {
    const items = [
      { id: 10, name: 'Masala Dosa', description: 'Fresh dosa', price: '90.00', available: true },
    ];
    globalThis.fetch.mockImplementation(async (url, options = {}) => {
      if (url.endsWith('/me')) {
        return jsonResponse({
          user: {
            id: 8,
            fullName: 'Riley Restaurant',
            email: 'riley@example.com',
            role: 'RESTAURANT',
          },
        });
      }
      if (url.endsWith('/api/restaurant/orders')) return jsonResponse({ orders: [] });
      if (url.endsWith('/api/restaurant/menu') && options.method === 'POST') {
        const item = { id: 11, ...JSON.parse(options.body), available: true };
        items.push(item);
        return jsonResponse({ item }, 201);
      }
      if (url.endsWith('/api/restaurant/menu')) {
        return jsonResponse({
          restaurants: [{ id: 7, name: 'Curry Corner', items: [...items] }],
        });
      }
      if (url.endsWith('/api/restaurant/menu-items/10') && options.method === 'PUT') {
        items[0].price = JSON.parse(options.body).price;
        return jsonResponse({ item: items[0] });
      }
      return jsonResponse({}, 404);
    });

    window.history.pushState({}, '', '/');
    render(<App />);

    expect(await screen.findByText('Masala Dosa')).toBeVisible();
    fireEvent.change(screen.getByLabelText('Price'), { target: { value: '99.00' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save price: Masala Dosa' }));
    expect(await screen.findByText('Menu price updated.')).toBeVisible();
    expect(items[0].price).toBe('99.00');

    fireEvent.change(screen.getByLabelText('Item name'), { target: { value: 'Paneer Bowl' } });
    fireEvent.change(screen.getByLabelText('Description'), {
      target: { value: 'Paneer with seasonal vegetables' },
    });
    fireEvent.change(screen.getByLabelText('Price (₹)'), { target: { value: '145.50' } });
    fireEvent.click(screen.getByRole('button', { name: 'Add item' }));

    expect(await screen.findByText('Paneer Bowl')).toBeVisible();
    expect(items[1].price).toBe('145.50');
  });
});
