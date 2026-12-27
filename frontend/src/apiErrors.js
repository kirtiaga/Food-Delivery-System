const SESSION_EXPIRED = 'Your session has expired. Please sign in again.';
const CHECK_DETAILS = 'Please check the details you entered and try again.';
const REFRESH_PAGE = 'We could not complete this action. Please refresh the page and try again.';

export const CONNECTION_ERROR =
  'We could not connect to Food Delivery. Please check your internet connection and try again.';
export const UNEXPECTED_RESPONSE =
  'Something went wrong on our side. Please refresh the page and try again.';

const USER_MESSAGES = new Map([
  [
    'Invalid email or password.',
    'Incorrect email or password. Please check your details and try again.',
  ],
  ['Email and password are required.', 'Please enter your email address and password.'],
  ['A JSON object is required.', CHECK_DETAILS],
  ['The token is no longer valid.', SESSION_EXPIRED],
  ['The refresh token is no longer valid.', SESSION_EXPIRED],
  ['Authentication required.', 'Please sign in to continue.'],
  [
    'The account is unavailable.',
    'Your account is currently unavailable. Please contact support for help.',
  ],
  [
    'A valid CSRF token is required to log out.',
    'We could not sign you out. Please refresh the page and try again.',
  ],
  ['Administrator access is required.', 'You do not have permission to perform this action.'],
  ['Customer access is required.', 'You do not have permission to perform this action.'],
  ['Approved restaurant access is required.', 'You do not have permission to perform this action.'],
  ['Approved rider access is required.', 'You do not have permission to perform this action.'],
  ['Approved account access is required.', 'You do not have permission to perform this action.'],
  ['Limit and offset must be integers.', REFRESH_PAGE],
  ['Decision must be APPROVE or REJECT.', 'Please choose to approve or reject this application.'],
  [
    'Restaurant and menu item identifiers must be positive integers.',
    'Please select a menu item again.',
  ],
  ['Delivery type must be EXPRESS or SAVER.', 'Please choose Express or Saver delivery.'],
  ['Payment method must be COD or ONLINE.', 'Please choose cash on delivery or online payment.'],
  [
    'Expected total must be a valid non-negative amount.',
    'We could not confirm your order total. Please refresh your cart and try again.',
  ],
  ['Choose ACCEPTED, PREPARING, or PREPARED.', 'Please choose a valid order action.'],
  [
    'Review comment must contain valid Unicode text.',
    'Your review contains unsupported characters. Please remove them and try again.',
  ],
  [
    'The password reset request contains invalid text.',
    'Your password reset details contain unsupported characters. Please try again.',
  ],
  [
    'Menu item availability must be true or false.',
    'Please choose whether this menu item is available.',
  ],
  [
    'Default address selection must be true or false.',
    'Please choose whether to use this address as your default.',
  ],
  [
    'Provide at least one menu item field to update.',
    'Please change at least one menu item detail.',
  ],
  ['Only price, name, description, and available can be updated.', CHECK_DETAILS],
  [
    'Password reset is currently unavailable because email is not configured.',
    'Password reset is currently unavailable. Please try again later.',
  ],
  [
    'The payment provider is unavailable. Please try again.',
    'Online payment is temporarily unavailable. Please try again later.',
  ],
  [
    'The checkout session expired. Please try again.',
    'Your payment session expired. Please start the payment again.',
  ],
  ['Invalid checkout session.', 'We could not start the payment. Please try again.'],
  [
    'Online payment tracking information is missing.',
    'We could not process this payment. Please contact support for help.',
  ],
]);

const SAFE_UNAVAILABLE_MESSAGES = new Set([
  'Address lookup is currently unavailable. Please try again later.',
  'Online payments are currently unavailable.',
  'Password reset is currently unavailable because email is not configured.',
  'The payment provider is unavailable. Please try again.',
  'The payment could not be cancelled or refunded. The order was not cancelled. Please try again.',
  'The payment could not be cancelled or refunded. The order was not rejected. Please try again.',
  'The refund could not be completed. Please retry.',
]);

const FALLBACK_MESSAGES = new Map([
  [400, CHECK_DETAILS],
  [403, 'You do not have permission to perform this action.'],
  [404, 'We could not find what you were looking for. Please refresh the page and try again.'],
  [408, 'This is taking longer than expected. Please try again.'],
  [409, 'This information has changed. Please refresh the page and try again.'],
  [413, 'The information you submitted is too large. Please shorten it and try again.'],
  [415, CHECK_DETAILS],
  [422, CHECK_DETAILS],
  [429, 'Too many attempts. Please wait a while and try again.'],
]);

function serverError(status, path) {
  if (path === '/api/auth/login') {
    return 'We could not sign you in because of a problem on our side. Please try again later.';
  }
  if (status === 502 || status === 503 || status === 504) {
    return 'Food Delivery is temporarily unavailable. Please try again in a few moments.';
  }
  return 'Something went wrong on our side. Please try again later.';
}

export function userErrorMessage(status, payload, path) {
  const message =
    typeof payload?.error === 'string' && payload.error.trim() ? payload.error.trim() : '';

  if (status >= 500) {
    if (status === 503 && SAFE_UNAVAILABLE_MESSAGES.has(message)) {
      return USER_MESSAGES.get(message) || message;
    }
    return serverError(status, path);
  }

  if (path === '/api/auth/login' && status === 401) {
    return USER_MESSAGES.get('Invalid email or password.');
  }

  if (message && USER_MESSAGES.has(message)) {
    return USER_MESSAGES.get(message);
  }

  // Flask-JWT-Extended returns authentication details in the msg field.
  if (!message && typeof payload?.msg === 'string') {
    if (/csrf/i.test(payload.msg)) {
      return path === '/api/auth/logout'
        ? USER_MESSAGES.get('A valid CSRF token is required to log out.')
        : REFRESH_PAGE;
    }
    return SESSION_EXPIRED;
  }

  if (status === 401) {
    return SESSION_EXPIRED;
  }

  if (/^Limit (and offset )?must be /.test(message)) {
    return REFRESH_PAGE;
  }
  if (/^An order in .+ cannot move to .+\.$/.test(message)) {
    return 'This order cannot be changed to that status. Please refresh the page.';
  }
  if (/^Every active order in the trip must be able to move to /.test(message)) {
    return 'Some orders in this trip cannot be updated. No orders were changed. Please refresh the page.';
  }

  if (
    message &&
    !/\b(JSON|JWT|CSRF|API|SQL|SQLAlchemy|Traceback|Internal Server Error)\b/i.test(message) &&
    !/\b(request failed|status \d{3}|HTTP \d{3})\b/i.test(message)
  ) {
    return message;
  }

  return FALLBACK_MESSAGES.get(status) || REFRESH_PAGE;
}
