# Food-Delivery-System Open Issues

This file tracks bugs, blockers, deferred work, unknown requirements, and
temporary limitations.

---

## Schedule closure of expired Saver trips

- Status: open
- Added: 2026-12-20
- Affected area: Python backend, Saver trip creation and order placement
- Reason: PR #3 implemented restaurant/radius matching, capacity checks, and
  persisted `closes_at` handling. Expired trips are closed when a later order
  runs matching, but an idle expired trip is not closed automatically.
- Needed next step: Schedule a production worker to close expired Saver trips
  at the configured interval and add deterministic expiry coverage.
- Workaround: Later order matching closes expired trips before considering
  them for a new order.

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

## Clean expired authentication rate-limit rows and split admin pages

- Status: open
- Added: 2026-12-24
- Affected area: SQL Server authentication throttling and React admin UI
- Reason: Persistent rate-limit rows still need operational cleanup, and the
  admin application views remain in the large `App.jsx` module.
- Needed next step: Define a supported SQL Server cleanup mechanism and extract
  application pages into focused modules.
- Workaround: Rate-limit keys are hashed and the admin queue is paged; neither
  removes the need for scheduled cleanup or page decomposition.

## Implement customer addresses, cart, and order placement

- Status: in progress
- Added: 2026-12-21
- Affected area: Customer ordering, Flask API, SQL Server persistence, React
  checkout
- Reason: PR #3 is merged into `dev` and its SQLite behavior tests pass, but
  SQL-backed order placement has not been exercised end to end.
- Needed next step: Verify address, cart, and order placement against the
  configured `FoodDelivery_Test` SQL Server database.
- Workaround: Backend behavior tests use SQLite and migration/schema checks
  pass against `FoodDelivery_Test`.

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
