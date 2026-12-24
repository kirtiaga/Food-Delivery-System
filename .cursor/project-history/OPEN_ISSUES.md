# Food-Delivery-System Open Issues

This file tracks bugs, blockers, deferred work, unknown requirements, and
temporary limitations.

---

## Implement Saver matching in the application service

- Status: open
- Added: 2026-12-20
- Affected area: Python backend, Saver trip creation and order placement
- Reason: The database schema can constrain trip membership and capacity, but
  restaurant/radius matching, the fixed 10-minute join window, and concurrent
  first-order/last-place serialization require a transactional application
  operation.
- Needed next step: Implement the Saver matching service using Haversine
  distance and a restaurant-row lock; add boundary and concurrency tests.
- Workaround: None; the SQL seed data demonstrates valid scenarios only.

## Add server-side JWT session revocation

- Status: open
- Added: 2026-12-21
- Affected area: Flask authentication, logout, and refresh-token security
- Reason: Logout clears the browser cookies but does not revoke a copied JWT.
  An access token can remain usable for up to 15 minutes and a refresh token
  for up to 7 days if either is stolen.
- Needed next step: Select and implement persistent token revocation or refresh
  token rotation using a reviewed SQL Server migration; cover logout and token
  replay behavior in tests.
- Workaround: Browser logout removes the local cookies; rotate `JWT_SECRET_KEY`
  to invalidate all outstanding tokens during an emergency.

## Implement customer addresses, cart, and order placement

- Status: open
- Added: 2026-12-21
- Affected area: Customer ordering, Flask API, SQL Server persistence, React
  checkout
- Reason: Customers can now discover active restaurants and view their menus,
  but they cannot save delivery addresses, create a cart, or place orders.
- Needed next step: Implement customer-owned address management, server-side
  menu and address validation, authoritative totals, Express/Saver selection,
  and persisted order/payment creation.
- Workaround: None; ordering is not available yet.

## Clean expired authentication rate-limit rows and split admin pages

- Status: open
- Added: 2026-12-24
- Affected area: SQL Server authentication throttling and React admin UI
- Reason: PR #1 feedback also identified long-term cleanup of persistent rate
  limit records and the large `App.jsx` module. The review fix adds rate limits
  and removes duplicate/paged application requests but does not add scheduled
  cleanup or move pages into separate modules.
- Needed next step: Define a supported SQL Server cleanup mechanism and extract
  application pages after agreeing on the frontend module boundaries.
- Workaround: Rate-limit rows are keyed by a SHA-256 digest and remain small at
  current project scale; admins can use the paged queue.
