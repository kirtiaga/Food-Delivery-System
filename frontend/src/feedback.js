export const FEEDBACK_EVENT = 'food-delivery:feedback';

let interaction = null;
let sequence = 0;

export function recordInteraction(kind = 'action') {
  interaction = { id: ++sequence, kind, time: Date.now(), notified: false, failed: false };
  return interaction;
}

export function currentInteraction() {
  return interaction;
}

export function clearInteraction() {
  interaction = null;
}

export function showFeedback(type, title, message, reset = false) {
  if (typeof window === 'undefined') return;
  if (interaction) {
    interaction.notified = true;
    if (type === 'error') interaction.failed = true;
  }
  window.dispatchEvent(
    new CustomEvent(FEEDBACK_EVENT, { detail: { type, title, message, reset } }),
  );
}

function bodyOf(options) {
  try {
    return typeof options.body === 'string' ? JSON.parse(options.body) : {};
  } catch {
    return {};
  }
}

function successMessage(path, method, options, result) {
  const body = bodyOf(options);
  if (path === '/api/auth/login') {
    const pending = ['PENDING', 'REJECTED'].includes(result?.user?.approvalStatus);
    return [
      'Signed in successfully',
      pending
        ? 'Complete your verification to start accepting deliveries.'
        : 'Welcome back to Food Delivery.',
    ];
  }
  if (path === '/api/auth/register') {
    return result?.status === 'PENDING'
      ? [
          'Application submitted',
          result.role === 'RIDER'
            ? 'Your rider account was created. Sign in to upload your documents.'
            : 'Your application was submitted and is waiting for admin approval.',
        ]
      : ['Account created', 'Your account was created successfully.'];
  }
  if (path === '/api/auth/logout') return ['Signed out', 'You have signed out successfully.'];
  if (path === '/api/auth/forgot-password') {
    return ['Check your email', 'If an account exists for that email, a reset link has been sent.'];
  }
  if (path === '/api/auth/reset-password') {
    return ['Password updated', 'You can now sign in with your new password.'];
  }
  if (path === '/api/auth/change-password') {
    return ['Password updated', 'Your password has been changed.'];
  }
  if (/^\/api\/auth\/applications\/[^/]+\/decision$/.test(path)) {
    return body.decision === 'APPROVE'
      ? ['Application approved', 'The applicant can now access their account.']
      : ['Application rejected', 'The rejection was saved.'];
  }
  if (path.startsWith('/api/verification/documents/')) {
    return ['Document uploaded', 'Your document was uploaded successfully.'];
  }
  if (path === '/api/verification/submit') {
    return ['Documents submitted', 'Your documents were sent to the admin for review.'];
  }
  if (path === '/api/verification/reopen') {
    return ['Application reopened', 'You can now update and resubmit your documents.'];
  }
  if (path.startsWith('/api/notifications')) {
    return ['Notifications updated', 'Your notifications were marked as read.'];
  }
  if (/\/payment$/.test(path)) {
    return ['Payment started', 'You will be redirected to complete your payment.'];
  }
  if (path.startsWith('/api/customer/cart')) {
    if (method === 'POST') return ['Added to cart', 'The item was added to your cart.'];
    if (method === 'DELETE')
      return ['Cart updated', 'The selected items were removed from your cart.'];
    return ['Cart updated', 'Your cart was updated successfully.'];
  }
  if (path.startsWith('/api/customer/addresses')) {
    if (method === 'DELETE') return ['Address deleted', 'Your delivery address was deleted.'];
    return ['Address saved', 'Your delivery address was saved successfully.'];
  }
  if (path === '/api/orders' && method === 'POST') {
    return ['Order placed', 'Your order was placed successfully.'];
  }
  if (/^\/api\/orders\/[^/]+\/cancel$/.test(path)) {
    return ['Order cancelled', 'Your order was cancelled successfully.'];
  }
  if (/^\/api\/orders\/[^/]+\/review$/.test(path)) {
    return ['Review submitted', 'Thank you for sharing your feedback.'];
  }
  if (path.startsWith('/api/restaurant/menu')) {
    if (method === 'DELETE') return ['Menu item removed', 'The item was removed from your menu.'];
    return ['Menu saved', 'Your menu was updated successfully.'];
  }
  if (path === '/api/rider/availability') {
    return [
      'Availability updated',
      body.available
        ? 'You are now available for deliveries.'
        : 'You are now unavailable for deliveries.',
    ];
  }
  if (/^\/api\/trips\/[^/]+\/accept$/.test(path)) {
    return ['Trip accepted', 'The delivery trip was assigned to you.'];
  }
  if (/^\/api\/trips\/[^/]+\/pickup$/.test(path)) {
    return ['Pickup confirmed', 'The order is now on the way.'];
  }
  if (/\/deliver$/.test(path)) {
    return ['Delivery confirmed', 'The order was marked as delivered.'];
  }
  if (/\/status$/.test(path)) {
    return ['Status updated', 'The status was updated successfully.'];
  }
  return ['Done', 'Your changes were saved successfully.'];
}

function failureTitle(path, method) {
  if (path === '/api/auth/login') return 'Sign in failed';
  if (path === '/api/auth/register') return 'Registration failed';
  if (path === '/api/auth/logout') return 'Sign out failed';
  if (path.startsWith('/api/verification/documents/')) return 'Upload failed';
  if (path === '/api/orders' && method === 'POST') return 'Order failed';
  if (method === 'GET') return 'Could not load information';
  return 'Something went wrong';
}

export function trackRequest(path, options = {}) {
  const method = (options.method || 'GET').toUpperCase();
  const cleanPath = path.split('?')[0];
  if (cleanPath === '/api/auth/refresh' || cleanPath === '/api/batches/check') return null;
  if (cleanPath === '/api/auth/me') return null;
  if (cleanPath.startsWith('/api/customer/maps/')) return null;

  const current = interaction;
  const mutation = ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method);
  const manualRead =
    method === 'GET' && current?.kind === 'read' && Date.now() - current.time < 1500;

  if (!mutation && !manualRead) return null;

  return {
    success(result) {
      if (manualRead) {
        if (!current.notified) {
          current.notified = true;
          window.dispatchEvent(
            new CustomEvent(FEEDBACK_EVENT, {
              detail: {
                type: 'success',
                title: 'Updated',
                message: 'You are seeing the latest information.',
              },
            }),
          );
        }
        return;
      }
      const [title, message] = successMessage(cleanPath, method, options, result);
      showFeedback('success', title, message, cleanPath === '/api/auth/logout');
    },
    failure(error) {
      if (error?.name === 'AbortError') return;
      if (manualRead) {
        if (current.failed) return;
        current.failed = true;
        current.notified = true;
      }
      showFeedback(
        'error',
        failureTitle(cleanPath, method),
        error?.message || 'Something went wrong. Please try again.',
      );
    },
  };
}
