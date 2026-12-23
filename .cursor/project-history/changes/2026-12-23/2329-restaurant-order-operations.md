## 2026-12-23 23:29 +05:30 - Add restaurant order operations

**Status:** complete

**Requested by:** User

**Category:** feature, API, backend, frontend, documentation

**Reason:**
Customers can place orders, but restaurant owners cannot view incoming orders,
accept or reject them, or mark accepted orders as preparing. Implement the
first restaurant operations workflow on `feature/restaurant-operations`,
stacked on `feature/customer-ordering` and its open PR #3.

**Files added:**

- `backend/app/operations.py` - restaurant order query and status routes.
- `backend/tests/test_operations.py` - restaurant authorization, menu
  management, and order lifecycle tests.
- `.cursor/project-history/changes/2026-12-23/2329-restaurant-order-operations.md`
  - record implementation and validation.

**Files modified:**

- `.cursor/project-history/CHANGE_LOG.md` - index this feature.
- `backend/app/__init__.py` - register the restaurant operations blueprint.
- `frontend/src/api.js` - add restaurant order and transition API helpers.
- `frontend/src/App.jsx` and `frontend/src/App.test.jsx` - show and cover
  incoming and active restaurant orders.
- `frontend/src/styles.css` - style the restaurant order workspace.
- `README.md` and `docs/PROJECT_CONTEXT.md` - document restaurant order APIs
  and workflow.

**Files removed:**

- None

**Implementation:**

- Only approved, active RESTAURANT users associated with an active restaurant
  can view and transition its orders.
- Allow PLACED orders to be accepted or rejected; allow ACCEPTED
  orders to move to PREPARING.
- Record each transition in `OrderStatusHistory`; rejection cancels
  the COD payment and order.
- Show incoming and active orders with order items, delivery type,
  timing, status, loading, error/retry, and empty states.
- Refresh restaurant orders automatically every 10 seconds.

**Removed or replaced behavior:**

- The restaurant role welcome placeholder will be replaced by an order
  operations workspace.

**Alternatives considered:**

- Expose all restaurants' orders to a RESTAURANT role - rejected because
  restaurant ownership must be checked server-side.
- Let the client change status directly - rejected because the server must
  enforce valid lifecycle transitions and payment effects.

**Validation:**

- `git diff --check` - passed.
- `pytest backend/tests` - passed (68 tests).
- Vitest restaurant app suite - passed (20 tests).
- `npm run build`, `npm run lint`, Prettier, and Ruff checks - passed.
- Result: complete

**Tests:**

- Restaurant lifecycle, menu management, price validation, and ownership tests
  added and passed.

**Commit/push:**

- Commit: not performed
- Push: not performed; branch is stacked on `feature/customer-ordering`.

**Follow-up:**

- Rebase on updated `dev` after prerequisite PRs #1, #2, and #3 merge.
