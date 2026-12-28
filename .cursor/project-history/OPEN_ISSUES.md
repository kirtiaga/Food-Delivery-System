# Food-Delivery-System Open Issues

This file tracks bugs, blockers, deferred work, unknown requirements, and
temporary limitations.

---

## Configure the production scheduler for expired Saver trip closure

- Status: open
- Added: 2026-12-20
- Affected area: Python backend, Saver trip creation and order placement
- Reason: The backend command and tests are implemented. The repository does
  not identify the production host or its scheduler service.
- Needed next step: Configure the selected production scheduler to invoke
  `flask --app backend.app close-expired-saver-trips` every 30 seconds.
- Update 2026-12-27: Alternatively, run the new standalone worker
  `python -m backend.scheduler` on the deployment host.
- Workaround: Order placement and rider availability requests still close
  expired trips when they run.
- Update 2026-12-28: Added Windows Task Scheduler installer and Linux systemd service under `deploy/`. Install on the production host when that host is selected.


## Schedule expired JWT revocation cleanup

- Status: open
- Added: 2026-12-25
- Affected area: SQL Server authentication operations
- Reason: Revoked JWT rows remain useful until each token expires, then need
  periodic cleanup to keep the blocklist table bounded.
- Needed next step: Schedule
  `flask --app backend.app purge-expired-revoked-jwts` on the deployment host.
- Update 2026-12-27: Alternatively, run the new standalone worker
  `python -m backend.scheduler` on the deployment host.
- Workaround: Expired rows do not authorize tokens, but remain stored until
  the cleanup command runs.
- Update 2026-12-28: The unified worker and deployment scripts under `deploy/` include this cleanup.


## Schedule expired authentication rate-limit cleanup

- Status: open
- Added: 2026-12-25
- Affected area: SQL Server authentication operations
- Reason: The cleanup command is implemented, but the deployment host and
  scheduler service are not specified in this repository.
- Needed next step: Schedule
  `flask --app backend.app purge-expired-auth-rate-limits` to run periodically.
- Update 2026-12-27: Alternatively, run the new standalone worker
  `python -m backend.scheduler` on the deployment host.
- Workaround: Expired rows no longer affect throttling decisions, but remain
  stored until the cleanup command runs.
- Update 2026-12-28: The unified worker and deployment scripts under `deploy/` include this cleanup.


## Implement refresh-token rotation

- Status: complete
- Added: 2026-12-21
- Completed: 2026-12-26
- Affected area: JWT authentication and session security
- Resolution: Every successful refresh revokes the presented refresh token
  and issues replacement access and refresh cookies in the same database
  transaction. Replayed tokens are rejected, and a concurrent duplicate
  refresh loses on the revocation table's unique JTI key.
- Validation: `backend/tests/test_auth.py` passed, including the focused
  refresh-token replay test.

## Implement customer order reviews

- Status: complete
- Added: 2026-12-26
- Completed: 2026-12-26
- Affected area: Customer order details, Flask API, SQLAlchemy model, SQL Server
- Resolution: Customers can submit one 1–5 rating with an optional comment
  after an owned order reaches `DELIVERED`. The existing `CustomerReviews`
  table enforces uniqueness and order/customer/restaurant ownership; order
  detail and history responses include the saved review.
- Validation: Ordering API tests and frontend review-flow tests passed.

## Expose restaurant rating summaries in discovery

- Status: complete
- Added: 2026-12-26
- Completed: 2026-12-26
- Affected area: Customer catalog API and restaurant discovery cards
- Resolution: Restaurant list results include current average rating and
  review count. Discovery cards show a one-decimal rating or "No reviews yet".
  Review comments remain private.
- Validation: Catalog API and frontend tests passed; SQL-backed read-only
  catalog request passed against `FoodDelivery_Test`.

## Resolve customer experience QA findings

- Status: complete
- Added: 2026-12-26
- Completed: 2026-12-26
- Affected area: Customer tracking, restaurant menu and cart, rider polling,
  administrator application review
- Resolution: Refresh responses are sequenced to ignore stale results, loaded
  order details remain visible through transient refresh failures, menus load
  independently from cart requests, and customers can clear a cart before
  switching restaurants. Admin application pagination stays aligned after
  decisions, and menu quantity controls have item-specific accessible names.
- Validation: Frontend tests, production build, lint, and formatting checks
  passed.

## Implement customer addresses, cart, and order placement

- Status: complete
- Added: 2026-12-21
- Completed: 2026-12-25
- Affected area: Customer ordering, Flask API, SQL Server persistence, React
  checkout
- Resolution: Applied migration 008 to the configured `FoodDelivery_Test`
  database to reconcile its legacy version-005 cart schema with the current
  authentication and ordering schema. The migration schema check passed.
  Verified SQL-backed login, cart addition, and Express COD order placement
  through Flask; the order item, payment, and trip records were present during
  the check. Removed the uniquely identified verification user's linked order
  fixture afterward and confirmed no verification user or order remained.

## Deploy delivery workflow migrations 009, 010, and 011

- Status: open
- Added: 2026-12-27
- Affected area: SQL Server deployment
- Reason: Restaurant rating summaries, Saver capacity, and exclusive rider
  assignments depend on these migrations.
- Needed next step: Apply migrations 009, 010, and 011 in order to each
  deployment database before releasing the corresponding application.
- Update 2026-12-27: Applied to local `FoodDelivery_Test` after taking a backup.
  Other deployment databases remain pending.
- Workaround: None
- Update 2026-12-28: Use `python -m backend.migrate` to preview and apply all pending migrations with a verified backup.


## Split the remaining frontend application file

- Status: complete
- Completed: 2026-12-27
- Resolution: `frontend/src/App.jsx` now contains routing; pages and shared context are in separate files.
- Added: 2026-12-27
- Affected area: `frontend/src/App.jsx`
- Reason: Confirmation, history, restaurant batch, and delivery preview
  components were extracted. Moving the remaining workspaces would create a
  large refactor alongside the functional changes.
- Needed next step: Extract the remaining role workspaces in a separate
  refactoring change.
- Workaround: None

## Optional features requiring external services

- Status: complete
- Completed: 2026-12-27
- Resolution: Implemented in-app notifications, optional SMTP password recovery, and optional Stripe online payments. Deployment configuration is tracked separately.
- Added: 2026-12-27
- Affected area: Password recovery, notifications, online payments
- Reason: These optional features require selecting and configuring email,
  notification, or payment providers. The approved payment method is cash on
  delivery.
- Needed next step: Choose providers and approve requirements before
  implementing these features.
- Workaround: Customers and operators can use the existing sign-in, polling,
  and cash-on-delivery flows.

## Deploy migration 012 and configure optional providers

- Status: open
- Added: 2026-12-27
- Affected area: SQL Server deployment, password recovery, online payments
- Reason: The application requires migration 012. Password reset emails and
  online payments require SMTP and Stripe credentials that are not configured.
- Needed next step: Apply migration 012 after 011, set `FRONTEND_URL`, and
  configure SMTP and Stripe webhooks as described in `README.md`.
- Update 2026-12-27: Migration 012 was applied to local `FoodDelivery_Test`
  after taking a backup. Other deployments and optional provider configuration
  remain pending.
- Workaround: Customers can continue to use cash on delivery.

## Abandoned unpaid online orders

- Status: complete
- Added: 2026-12-27
- Affected area: Online payments and Saver batches
- Reason: An unpaid online order remains placed until the customer pays or
  cancels it, or the restaurant rejects it. It can delay other orders in the
  same Saver batch.
- Needed next step: Decide whether to cancel unpaid online orders automatically
  after a timeout.
- Workaround: The restaurant can reject the unpaid order.
- Completed: 2026-12-28
- Resolution: The maintenance worker cancels unpaid online orders after 30 minutes by default, checks Stripe before cancelling, preserves paid orders, and retries failed refunds for cancelled orders.


## Configure SMTP for notification emails

- Status: open
- Added: 2026-12-27
- Affected area: Registration, application decisions, order emails
- Reason: Notification emails use the existing SMTP settings, which are not configured locally.
- Update 2026-12-27: The user added local SMTP settings and reported that email works. A live test from the application failed with `SMTPServerDisconnected`, and no test emails were accepted.
- Needed next step: Add SMTP settings and `FRONTEND_URL` to the environment, restart the backend, and verify delivery with a real mailbox.
- Limitation: Background notification emails are held in memory and are not retried if sending fails or the process stops.
- Workaround: In-app order notifications remain available.
- Update 2026-12-28: Notification emails are now persisted in `EmailOutbox` and retried up to eight times by the maintenance worker. This replaces the in-memory delivery limitation above. Live mailbox delivery still needs verification.


## Apply rider verification migration 013

- Status: open
- Added: 2026-12-27
- Affected area: Database, administrator approvals, rider onboarding
- Reason: The new administrator and rider verification features require migration 013.
- Update 2026-12-27: Applied to local `FoodDelivery_Test` after taking a verified backup, and restarted the local backend.
- Needed next step: Apply database/migrations/013_rider_verification_review_history.sql to other deployment databases before releasing this version.
- Workaround: None

## Public address lookup service limits

- Status: open
- Added: 2026-12-27
- Affected area: Customer delivery addresses
- Reason: The default public OpenStreetMap Nominatim service has usage limits and advises against submitting personal data. Its results can be approximate, and the rate limit and cache apply separately to each backend process.
- Needed next step: Configure a self-hosted or dedicated Nominatim-compatible service through GEOCODING_URL before production use or when running multiple backend workers.
- Workaround: Customers can optionally use their current device location when they are at the delivery address.
- Update 2026-12-28: OpenStreetMap cache entries and request limits are shared through SQL Server. Google Maps or a dedicated geocoding service should still be configured for production use.


## Configure and verify Google Maps

- Status: open
- Added: 2026-12-27
- Affected area: Customer delivery addresses
- Reason: Google Maps address suggestions and the delivery map require server and browser API keys, which have not been provided.
- Needed next step: Add GOOGLE_MAPS_SERVER_API_KEY and GOOGLE_MAPS_BROWSER_API_KEY, restart the backend, and verify live searches, including Multi Story Gandhi Nagar, Jaipur.
- Workaround: OpenStreetMap address lookup remains available until Google Maps is configured.

## Apply optional delivery coordinates migration 014

- Status: resolved
- Added: 2026-12-28
- Affected area: Database, customer delivery addresses, orders
- Reason: Saving addresses without coordinates requires migration 014.
- Needed next step: Back up each database and apply database/migrations/014_optional_delivery_coordinates.sql after approval.
- Workaround: Before migration, unresolved addresses use the city center if the city can be found. Addresses saved this way retain those approximate coordinates after migration.
- Resolution: Backed up local `FoodDelivery_Test`, applied migration 014, and verified the schema on 2026-12-28. Apply it to other deployment databases before releasing this version.


## Approximate locations for partially recognized addresses

- Status: complete
- Added: 2026-12-28
- Affected area: Customer delivery addresses, Saver batching, rider navigation
- Reason: When only part of a written address is recognized, the locality coordinates are stored and may be approximate.
- Needed next step: Consider recording location precision if more accurate batching is needed.
- Workaround: Customers can optionally capture their device location or choose a Google Maps pin when configured.
- Completed: 2026-12-28
- Resolution: Addresses and orders record location precision. Approximate locations are shown to customers, restaurants, and riders and are excluded from Saver batching. Customers can refresh the location of an existing address.


## Apply prepared order status migration 015

- Status: resolved
- Added: 2026-12-28
- Affected area: Database, restaurant orders, rider pickup, customer tracking
- Reason: The `PREPARED` status requires updated SQL Server check constraints.
- Resolution: Backed up `FoodDelivery_Test`, applied `database/migrations/015_prepared_order_status.sql`, and restarted the backend on 2026-12-28.
- Needed next step: Apply migration 015 to other deployment databases before releasing this version.
- Workaround: None

## Apply migration 017 for HTML email bodies

- Status: open
- Added: 2026-12-28
- Affected area: SQL Server, notification email outbox
- Reason: HTML emails are stored in `EmailOutbox.HtmlBody`. SQLite tests create
  the column from the model; SQL Server needs migration 017.
- Needed next step: Run `python -m backend.migrate --apply --database <name>`
  on each deployment database before releasing this version.
- Workaround: None

## Apply migration 016 to other deployment databases

- Status: open
- Added: 2026-12-28
- Affected area: SQL Server deployment, backend, frontend
- Reason: The application requires location precision, email outbox, and shared geocoding tables from migration 016.
- Update: Applied to local `FoodDelivery_Test` after a verified backup on 2026-12-28.
- Needed next step: Run `python -m backend.migrate --apply --database <name>` for each other deployment database before releasing this version.
- Workaround: None
