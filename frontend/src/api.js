import { CONNECTION_ERROR, UNEXPECTED_RESPONSE, userErrorMessage } from './apiErrors.js';
import { trackRequest } from './feedback.js';
import { finishSessionMigration, getAuthTabId, hasPendingSessionMigration } from './tabSession.js';

export class ApiError extends Error {
  constructor(message, status, code = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
  }
}

let refreshRequest = null;
const REFRESH_LOCK = 'food-delivery-auth-refresh';
const REFRESH_RECOVERY_DELAY_MS = 150;

function withRefreshLock(callback) {
  if (typeof navigator !== 'undefined' && navigator.locks?.request) {
    const tabId = getAuthTabId();
    return navigator.locks.request(tabId ? `${REFRESH_LOCK}-${tabId}` : REFRESH_LOCK, callback);
  }
  return callback();
}

function refreshSession() {
  if (!refreshRequest) {
    const initialCsrf = readCookie('csrf_refresh_token');
    refreshRequest = withRefreshLock(async () => {
      const currentCsrf = readCookie('csrf_refresh_token');
      // Another tab rotated the session while this tab waited for the lock.
      if (initialCsrf && currentCsrf && currentCsrf !== initialCsrf) {
        return null;
      }
      return request('/api/auth/refresh', { method: 'POST' }, false);
    }).finally(() => {
      refreshRequest = null;
    });
  }
  return refreshRequest;
}

function isConcurrentRefresh(error) {
  return error instanceof ApiError && error.status === 401 && error.code === 'refresh_reused';
}

function waitForRefreshWinner() {
  return new Promise((resolve) => setTimeout(resolve, REFRESH_RECOVERY_DELAY_MS));
}

async function refreshOrRecover() {
  try {
    return await refreshSession();
  } catch (error) {
    if (!isConcurrentRefresh(error)) {
      throw error;
    }
    await waitForRefreshWinner();
    return null;
  }
}

export const SESSION_EXPIRED_EVENT = 'food-delivery:session-expired';

function notifySessionExpired() {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
  }
}

function readBrowserCookie(name) {
  const cookie = document.cookie.split('; ').find((part) => part.startsWith(`${name}=`));

  return cookie ? decodeURIComponent(cookie.slice(name.length + 1)) : null;
}

function readCookie(name) {
  const tabId = getAuthTabId();
  return readBrowserCookie(tabId ? `${name}_${tabId}` : name);
}

export async function migrateLegacyTabSession() {
  if (!hasPendingSessionMigration()) return;
  const migrate = async () => {
    const csrfToken =
      readBrowserCookie('csrf_access_token') || readBrowserCookie('csrf_refresh_token');
    if (csrfToken) {
      try {
        const response = await fetch('/api/auth/migrate-tab', {
          method: 'POST',
          credentials: 'include',
          headers: {
            'X-Auth-Tab': getAuthTabId(),
            'X-CSRF-TOKEN': csrfToken,
          },
        });
        if (!response.ok && response.status >= 500) return;
      } catch {
        // Keep the migration pending so a reload can try again.
        return;
      }
    }
    finishSessionMigration();
  };
  if (navigator.locks?.request) {
    await navigator.locks.request('food-delivery-auth-tab-migration', migrate);
  } else {
    await migrate();
  }
}

async function request(path, requestOptions = {}) {
  const tracking = trackRequest(path, requestOptions);
  try {
    const result = await sendRequest(path, requestOptions);
    tracking?.success(result);
    return result;
  } catch (error) {
    tracking?.failure(error);
    if (tracking && error && typeof error === 'object' && error.name !== 'AbortError') {
      error.notified = true;
    }
    throw error;
  }
}

async function sendRequest(path, requestOptions = {}, retryAfterRefresh = true) {
  const { responseType, ...options } = requestOptions;
  const method = (options.method || 'GET').toUpperCase();
  const headers = new Headers(options.headers);

  if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
    let csrfToken;
    if (path.endsWith('/refresh')) {
      csrfToken = readCookie('csrf_refresh_token');
    } else if (path.endsWith('/logout')) {
      csrfToken = readCookie('csrf_access_token') || readCookie('csrf_refresh_token');
    } else {
      csrfToken = readCookie('csrf_access_token');
    }
    if (csrfToken) {
      headers.set('X-CSRF-TOKEN', csrfToken);
    }
  }

  if (options.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  let response;
  let payload;
  try {
    const tabId = getAuthTabId();
    const requestPath =
      tabId && path.startsWith('/api/') ? `/api/tabs/${tabId}${path.slice(4)}` : path;
    response = await fetch(requestPath, {
      ...options,
      credentials: 'include',
      headers,
    });
    const contentType = response.headers.get('content-type') || '';
    try {
      if (response.ok && responseType === 'blob') {
        payload = await response.blob();
      } else {
        payload = contentType.includes('application/json') ? await response.json() : null;
      }
    } catch (error) {
      if (!(error instanceof SyntaxError)) {
        throw error;
      }
      if (response.ok) {
        throw new ApiError(UNEXPECTED_RESPONSE, response.status);
      }
      payload = null;
    }
  } catch (error) {
    if (error instanceof TypeError) {
      throw new ApiError(CONNECTION_ERROR, 0);
    }
    throw error;
  }

  if (!response.ok) {
    const responseError = new ApiError(
      userErrorMessage(response.status, payload, path),
      response.status,
      payload?.code || null,
    );
    if (response.status === 401 && retryAfterRefresh && !path.startsWith('/api/auth/')) {
      try {
        await refreshOrRecover();
      } catch (refreshError) {
        if (refreshError instanceof ApiError && refreshError.status === 401) {
          notifySessionExpired();
        }
        // Preserve the original authentication error when refreshing fails.
        throw responseError;
      }
      try {
        return await sendRequest(path, requestOptions, false);
      } catch (retryError) {
        if (retryError instanceof ApiError && retryError.status === 401) {
          notifySessionExpired();
        }
        throw retryError;
      }
    }
    throw responseError;
  }

  if (payload === null) {
    throw new ApiError(UNEXPECTED_RESPONSE, response.status);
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

export function requestPasswordReset(email) {
  return request('/api/auth/forgot-password', {
    method: 'POST',
    body: JSON.stringify({ email }),
  });
}

export function resetPassword(token, password) {
  return request('/api/auth/reset-password', {
    method: 'POST',
    body: JSON.stringify({ token, password }),
  });
}

export function changePassword(currentPassword, newPassword) {
  return request('/api/auth/change-password', {
    method: 'POST',
    body: JSON.stringify({ currentPassword, newPassword }),
  });
}

export function getNotifications() {
  return request('/api/notifications');
}

export function markNotificationRead(id) {
  return request(`/api/notifications/${encodeURIComponent(id)}/read`, { method: 'POST' });
}

export function markAllNotificationsRead() {
  return request('/api/notifications/read-all', { method: 'POST' });
}

export function startOnlinePayment(orderId) {
  return request(`/api/orders/${encodeURIComponent(orderId)}/payment`, { method: 'POST' });
}

export function getApplications({ limit = 50, offset = 0, role, status } = {}) {
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  if (role) query.set('role', role);
  if (status) query.set('status', status);
  return request(`/api/auth/applications?${query}`);
}

export function getApplication(userId) {
  return request(`/api/auth/applications/${encodeURIComponent(userId)}`);
}

export function decideApplication(userId, decision, details = {}) {
  return request(`/api/auth/applications/${userId}/decision`, {
    method: 'POST',
    body: JSON.stringify({ decision, ...details }),
  });
}

export function getRiderVerification() {
  return request('/api/verification');
}

export function uploadRiderDocument(type, file) {
  return request(`/api/verification/documents/${encodeURIComponent(type)}`, {
    method: 'PUT',
    headers: { 'Content-Type': file.type || 'application/octet-stream' },
    body: file,
  });
}

export function submitRiderVerification(aadhaarName, consent) {
  return jsonRequest('/api/verification/submit', 'POST', { aadhaarName, consent });
}

export function reopenRiderVerification() {
  return request('/api/verification/reopen', { method: 'POST' });
}

export function getVerificationDocument(userId, type) {
  return request(
    `/api/verification/${encodeURIComponent(userId)}/documents/${encodeURIComponent(type)}`,
    { responseType: 'blob' },
  );
}

export function getRestaurants({ limit = 20, offset = 0, city = '', q = '' } = {}) {
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  if (city) {
    query.set('city', city);
  }
  if (q) {
    query.set('q', q);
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

export function getMapsConfig() {
  return request('/api/customer/maps/config');
}

export function getAddressSuggestions(details) {
  return jsonRequest('/api/customer/maps/suggestions', 'POST', details);
}

export function getAddressPlace(details) {
  return jsonRequest('/api/customer/maps/place', 'POST', details);
}

export function locateDeliveryAddress(details) {
  return jsonRequest('/api/customer/maps/locate', 'POST', details);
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

function jsonRequest(path, method, body) {
  return request(path, { method, body: JSON.stringify(body) });
}

export function updateCustomerAddress(addressId, address) {
  return jsonRequest(`/api/customer/addresses/${encodeURIComponent(addressId)}`, 'PUT', address);
}

export function deleteCustomerAddress(addressId) {
  return request(`/api/customer/addresses/${encodeURIComponent(addressId)}`, { method: 'DELETE' });
}

export function checkDeliveryBatch(addressId) {
  return jsonRequest('/api/batches/check', 'POST', { addressId });
}

export function placeCustomerOrder(addressId, deliveryType, expectedTotal, paymentMethod = 'COD') {
  const body = { addressId, deliveryType, paymentMethod };
  if (expectedTotal !== undefined) body.expectedTotal = expectedTotal;
  return jsonRequest('/api/orders', 'POST', body);
}

export function getCustomerOrders({ limit, offset = 0 } = {}) {
  if (limit === undefined) return request('/api/orders');
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  return request(`/api/orders?${query}`);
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

export function updateRestaurantMenuItem(menuItemId, changes) {
  return jsonRequest(
    `/api/restaurant/menu-items/${encodeURIComponent(menuItemId)}`,
    'PUT',
    changes,
  );
}

export function deleteRestaurantMenuItem(menuItemId) {
  return request(`/api/restaurant/menu-items/${encodeURIComponent(menuItemId)}`, {
    method: 'DELETE',
  });
}

export function updateRestaurantTripStatus(tripId, status) {
  return jsonRequest(`/api/restaurant/trips/${encodeURIComponent(tripId)}/status`, 'PATCH', {
    status,
  });
}

export function getRestaurantOrderHistory() {
  return request('/api/restaurant/orders/history');
}

export function getRiderTripHistory() {
  return request('/api/rider/trips/history');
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
    await refreshOrRecover();
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      return null;
    }
    throw error;
  }

  try {
    const response = await request('/api/auth/me');
    return response.user;
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      return null;
    }
    throw error;
  }
}

export async function logout() {
  if (refreshRequest) {
    // Wait for an in-flight refresh so its response cannot restore cookies after logout.
    await Promise.allSettled([refreshRequest]);
  }
  return withRefreshLock(() => request('/api/auth/logout', { method: 'POST' }));
}
