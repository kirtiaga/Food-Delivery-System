## 2026-12-24 00:48 +05:30 - Restore the local restaurant API

**Status:** complete

**Requested by:** User

**Category:** bug, API, backend, database

**Reason:**
Restaurant orders and menu requests returned 404 from an older Flask process.
After loading the current app, detached startup could not use the Windows
integrated SQL Server credentials and the database health check returned 503.

**Files added:**

- `.cursor/project-history/changes/2026-12-24/0048-restore-local-restaurant-api.md`
  - record the local recovery.

**Files modified:**

- `.cursor/project-history/CHANGE_LOG.md` - index this recovery.
- `.cursor/project-history/changes/2026-12-23/2353-restaurant-order-demo-data.md`
  - record that the demo seed was applied successfully.

**Files removed:**

- None

**Implementation:**

- Stopped the stale Flask listeners on local port 5000 and started the current
  Flask app in the foreground with the Windows authentication context needed
  by SQL Server.
- Confirmed `GET /health` returns 200 and `/api/restaurant/menu` returns 401
  without an access cookie, confirming the route is registered and protected.
- Applied seed 004 to `FoodDelivery_Test`; it created PLACED sample orders for
  five restaurant accounts.
- Confirmed the Vite frontend responds on port 5173.

**Removed or replaced behavior:**

- Replaced stale backend processes with the current restaurant operations API.

**Alternatives considered:**

- Hide API errors as an empty result - rejected because the backend had failed
  and returning an empty order/menu list would have been misleading.

**Validation:**

- SQL Server health endpoint - passed (`200 OK`).
- Restaurant menu endpoint without a session - passed (`401 Unauthorized`, as
  expected for a protected route).
- Vite root - passed (`200 OK`).
- Restaurant demo seed - passed; five restaurant records reported.

**Tests:**

- Automated test suites were not run in this recovery.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- Keep the current Flask process running in this session while using the UI.
- Sign in or refresh the customer-facing restaurant account page to load the
  newly seeded menu items and orders.
