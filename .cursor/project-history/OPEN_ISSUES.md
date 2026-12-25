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
- Workaround: Order placement and rider availability requests still close
  expired trips when they run.

## Schedule expired JWT revocation cleanup

- Status: open
- Added: 2026-12-25
- Affected area: SQL Server authentication operations
- Reason: Revoked JWT rows remain useful until each token expires, then need
  periodic cleanup to keep the blocklist table bounded.
- Needed next step: Schedule
  `flask --app backend.app purge-expired-revoked-jwts` on the deployment host.
- Workaround: Expired rows do not authorize tokens, but remain stored until
  the cleanup command runs.

## Schedule expired authentication rate-limit cleanup

- Status: open
- Added: 2026-12-25
- Affected area: SQL Server authentication operations
- Reason: The cleanup command is implemented, but the deployment host and
  scheduler service are not specified in this repository.
- Needed next step: Schedule
  `flask --app backend.app purge-expired-auth-rate-limits` to run periodically.
- Workaround: Expired rows no longer affect throttling decisions, but remain
  stored until the cleanup command runs.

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
