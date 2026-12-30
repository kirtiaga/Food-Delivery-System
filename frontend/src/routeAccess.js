import { matchPath } from 'react-router-dom';

const ALL_ROLES = ['CUSTOMER', 'RESTAURANT', 'RIDER', 'ADMIN'];
const CUSTOMER_ONLY = ['CUSTOMER'];

const PROTECTED_ROUTES = [
  { path: '/', roles: ALL_ROLES, allowPendingRider: true },
  { path: '/change-password', roles: ALL_ROLES, allowPendingRider: true },
  { path: '/restaurants/:restaurantId', roles: CUSTOMER_ONLY, id: 'restaurantId' },
  { path: '/checkout', roles: CUSTOMER_ONLY },
  { path: '/orders', roles: CUSTOMER_ONLY },
  { path: '/orders/:orderId', roles: CUSTOMER_ONLY, id: 'orderId' },
];

export const ROUTE_ACCESS_MESSAGES = {
  unknown: 'This page does not exist.',
  forbidden: 'You do not have permission to access this page.',
};

export function getRouteRedirect(pathname, user) {
  if (matchPath('/login', pathname) || matchPath('/register', pathname)) {
    return null;
  }

  for (const route of PROTECTED_ROUTES) {
    const match = matchPath(route.path, pathname);
    if (!match) continue;
    if (route.id && !/^\d+$/.test(match.params[route.id])) {
      return { routeAccessIssue: 'unknown' };
    }
    if (!user) return {};
    const pendingRider =
      user.role === 'RIDER' &&
      (user.approvalStatus === 'PENDING' || user.approvalStatus === 'REJECTED');
    if (!route.roles.includes(user.role) || (pendingRider && !route.allowPendingRider)) {
      return { routeAccessIssue: 'forbidden' };
    }
    return null;
  }

  return { routeAccessIssue: 'unknown' };
}

export function getRouteAccessMessage(state) {
  const issue = state?.routeAccessIssue;
  return typeof issue === 'string' && Object.hasOwn(ROUTE_ACCESS_MESSAGES, issue)
    ? ROUTE_ACCESS_MESSAGES[issue]
    : null;
}
