## 2026-12-24 18:23 +05:30 - Add customer order history and tracking

**Status:** complete

**Requested by:** User

**Category:** feature, API, backend, frontend, documentation

**Reason:**
Customers can place orders but cannot reopen them to see restaurant/rider
progress or follow their Saver trip after checkout.

**Files added:**

- None

**Files modified:**

- `backend/app/customer_orders.py` - provide customer-owned order list, detail, and cancellation routes
- `backend/tests/test_ordering.py` - customer ownership, tracking, and cancel coverage
- `frontend/src/api.js` - customer order tracking requests
- `frontend/src/App.jsx` - my orders and order detail screens
- `frontend/src/App.test.jsx` - customer tracking and rider workspace coverage
- `frontend/src/styles.css` - tracking and history UI
- `README.md` - document customer order endpoints
- `docs/PROJECT_CONTEXT.md` - document the implemented customer flow
- `.cursor/project-history/CHANGE_LOG.md` - index this work item

**Implementation:**

- Customers can open My orders from home or checkout, then view order items,
  status history, delivery address, payment state, and Saver trip countdown and
  membership count.
- The API scopes order list and detail to the signed-in customer. It allows
  cancellation while `PLACED`, with Saver orders limited to open unexpired
  trips; cancellation updates pending COD payment and status history.

**Removed or replaced behavior:**

- None

**Alternatives considered:**

- None; customer tracking and order history are already required in project
  context.

**Validation:**

- `pytest backend/tests/test_ordering.py backend/tests/test_rider.py`
- Result: 24 passed
- Ruff checks passed for changed Python source and tests.
- Frontend lint and production build passed.
- Prettier check passed.
- Vitest passed all 21 frontend tests with the single forked worker pool after
  updating stale UI assertions.
- Black check did not finish during final promotion; the user authorized
  proceeding with the other required checks passing.

**Tests:**

- Added backend coverage for customer order history, ownership, Saver batch
  details, cancellation, payment state, and trip closure.
- Added a frontend scenario for order status, Saver count, and eligible
  cancellation; the complete 21-test frontend suite passed.

**Commit/push:**

- Commit: `56c0b71`, integrated by merge commit `6fe5d17`
- Push: `origin/dev` at `6fe5d170563b3a3b56151194ec1f7bc0591a2927`

**Follow-up:**

- SQL-backed customer order placement remains tracked in `OPEN_ISSUES.md`.
