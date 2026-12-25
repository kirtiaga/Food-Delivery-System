export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

let refreshRequest = null;

function readCookie(name) {
  const cookie = document.cookie.split('; ').find((part) => part.startsWith(`${name}=`));

  return cookie ? decodeURIComponent(cookie.slice(name.length + 1)) : null;
}

async function request(path, options = {}, retryAfterRefresh = true) {
  const method = (options.method || 'GET').toUpperCase();
  const headers = new Headers(options.headers);

  if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
    const cookieName = path.endsWith('/refresh') ? 'csrf_refresh_token' : 'csrf_access_token';
    const csrfToken = readCookie(cookieName);
    if (csrfToken) {
      headers.set('X-CSRF-TOKEN', csrfToken);
    }
  }

  if (options.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const response = await fetch(path, {
    ...options,
    credentials: 'include',
    headers,
  });
  const contentType = response.headers.get('content-type') || '';
  const payload = contentType.includes('application/json') ? await response.json() : null;

  if (!response.ok) {
    if (response.status === 401 && retryAfterRefresh && !path.startsWith('/api/auth/')) {
      try {
        refreshRequest ??= request('/api/auth/refresh', { method: 'POST' }, false).finally(() => {
          refreshRequest = null;
        });
        await refreshRequest;
        return request(path, options, false);
      } catch {
        refreshRequest = null;
      }
    }
    throw new ApiError(
      payload?.error || payload?.msg || `The request failed with status ${response.status}.`,
      response.status,
    );
  }

  if (payload === null) {
    throw new ApiError('The server returned an unexpected response.', response.status);
  }

  return payload;
}

export function login(credentials) {
  return request('/api/auth/login', {
    method: 'POST',
    body: JSON.stringify(credentials),
  });
}

export function register(details) {
  return request('/api/auth/register', {
    method: 'POST',
    body: JSON.stringify(details),
  });
}

export function getApplications({ limit = 50, offset = 0 } = {}) {
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  return request(`/api/auth/applications?${query}`);
}

export function decideApplication(userId, decision) {
  return request(`/api/auth/applications/${userId}/decision`, {
    method: 'POST',
    body: JSON.stringify({ decision }),
  });
}

export function getRestaurants({ limit = 20, offset = 0, city = '' } = {}) {
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  if (city) {
    query.set('city', city);
  }
  return request(`/api/restaurants?${query}`);
}

export function getRestaurantMenu(restaurantId) {
  return request(`/api/restaurants/${encodeURIComponent(restaurantId)}/menu`);
}

export function getCustomerCart() {
  return request('/api/customer/cart');
}

export function addCartItem(restaurantId, menuItemId, quantity = 1) {
  return request('/api/customer/cart/items', {
    method: 'POST',
    body: JSON.stringify({ restaurantId, menuItemId, quantity }),
  });
}

export function updateCartItem(menuItemId, quantity) {
  return request(`/api/customer/cart/items/${encodeURIComponent(menuItemId)}`, {
    method: 'PUT',
    body: JSON.stringify({ quantity }),
  });
}

export function removeCartItem(menuItemId) {
  return request(`/api/customer/cart/items/${encodeURIComponent(menuItemId)}`, {
    method: 'DELETE',
  });
}

export function clearCustomerCart() {
  return request('/api/customer/cart', { method: 'DELETE' });
}

export function getCustomerAddresses() {
  return request('/api/customer/addresses');
}

export function createCustomerAddress(address) {
  return request('/api/customer/addresses', {
    method: 'POST',
    body: JSON.stringify(address),
  });
}

export function placeCustomerOrder(addressId, deliveryType) {
  return request('/api/orders', {
    method: 'POST',
    body: JSON.stringify({ addressId, deliveryType, paymentMethod: 'COD' }),
  });
}

export function getCustomerOrders() {
  return request('/api/orders');
}

export function getCustomerOrder(orderId) {
  return request(`/api/orders/${encodeURIComponent(orderId)}`);
}

export function createCustomerOrderReview(orderId, review) {
  return request(`/api/orders/${encodeURIComponent(orderId)}/review`, {
    method: 'POST',
    body: JSON.stringify(review),
  });
}

export function cancelCustomerOrder(orderId) {
  return request(`/api/orders/${encodeURIComponent(orderId)}/cancel`, { method: 'POST' });
}

export function getRestaurantOrders() {
  return request('/api/restaurant/orders');
}

export function updateRestaurantOrderStatus(orderId, status) {
  return request(`/api/orders/${encodeURIComponent(orderId)}/status`, {
    method: 'PATCH',
    body: JSON.stringify({ status }),
  });
}

export function getRestaurantMenus() {
  return request('/api/restaurant/menu');
}

export function createRestaurantMenuItem(restaurantId, item) {
  return request('/api/restaurant/menu', {
    method: 'POST',
    body: JSON.stringify({ restaurantId, ...item }),
  });
}

export function updateRestaurantMenuItemPrice(menuItemId, price) {
  return request(`/api/restaurant/menu-items/${encodeURIComponent(menuItemId)}`, {
    method: 'PUT',
    body: JSON.stringify({ price }),
  });
}

export function getRiderAvailability() {
  return request('/api/rider/availability');
}

export function setRiderAvailability(available) {
  return request('/api/rider/availability', {
    method: 'PUT',
    body: JSON.stringify({ available }),
  });
}

export function getAvailableTrips() {
  return request('/api/trips/available');
}

export function getCurrentRiderTrip() {
  return request('/api/trips/current');
}

export function acceptRiderTrip(tripId) {
  return request(`/api/trips/${encodeURIComponent(tripId)}/accept`, { method: 'POST' });
}

export function pickupRiderTrip(tripId) {
  return request(`/api/trips/${encodeURIComponent(tripId)}/pickup`, { method: 'POST' });
}

export function deliverRiderOrder(tripId, orderId) {
  return request(`/api/trips/${encodeURIComponent(tripId)}/deliver`, {
    method: 'POST',
    body: JSON.stringify({ orderId }),
  });
}

export async function getCurrentUser() {
  try {
    const response = await request('/api/auth/me');
    return response.user;
  } catch (error) {
    if (!(error instanceof ApiError) || error.status !== 401) {
      throw error;
    }
  }

  try {
    await request('/api/auth/refresh', { method: 'POST' });
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      return null;
    }
    throw error;
  }

  const response = await request('/api/auth/me');
  return response.user;
}

export function logout() {
  return request('/api/auth/logout', { method: 'POST' });
}
