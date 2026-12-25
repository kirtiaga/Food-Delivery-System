## 2026-12-25 03:00 +05:30 - Resolve restaurant operations PR review feedback

**Status:** complete

**Requested by:** User

**Category:** PR feedback, backend, frontend, test, documentation

**Reason:** Resolve PR #4 findings about SQL Server boolean syntax, cancelled
Saver membership capacity, status transitions, repeated role checks, menu
validation, polling errors, and workspace component ownership.

**Files added:**

- `backend/app/operations_validation.py` - menu input validation helpers.

**Files modified:**

- `backend/app/operations.py` - use SQL Server-compatible predicates, the shared restaurant decorator, validation helpers, and an `OrderStatus` enum with a transition table.
- `backend/app/trip_matching.py` - count active orders rather than cancelled historical memberships when filling Saver trips.
- `backend/tests/test_ordering.py` - cover cancelled membership capacity and unique trip drop sequences.
- `frontend/src/App.jsx` - preserve loaded orders on poll failure and render order/menu workspaces as sibling sections.
- `frontend/src/App.test.jsx` - mock the single menu-page cart request.
- `.cursor/project-history/CHANGE_LOG.md` and this file - record the review fixes.

**Files removed:**

- None

**Implementation:**

- Restaurant active predicates compile with SQL Server-compatible `== true()` comparisons.
- Restaurant routes inject the authenticated user through `@restaurant_required`.
- `operations_validation.py` owns menu item field and price validation.
- Restaurant order transitions are modeled by `OrderStatus` and a module-level transition table.
- Saver capacity excludes cancelled orders but leaves historical membership rows intact; new membership sequences remain unique.
- Polling errors are displayed above the previously loaded orders. Restaurant menu management is rendered from the parent workspace beside order operations.

**Removed or replaced behavior:**

- Per-route restaurant role checks were replaced by the shared decorator.
- A failed poll no longer replaces a loaded order list with an error-only panel.

**Alternatives considered:**

- Delete cancelled trip membership history - rejected to preserve membership records; active capacity is calculated from non-cancelled orders.
- Keep string-only order transition checks - replaced with an enum and explicit transition table.

**Validation:**

- `pytest -q -p no:cacheprovider backend/tests/test_operations.py backend/tests/test_ordering.py backend/tests/test_auth.py backend/tests/test_catalog.py` - passed, 66 tests before the final enum change.
- Restaurant transition tests after the enum change - passed, 2 tests.
- `npm test -- --run src/App.test.jsx` - passed, 20 tests.
- Frontend lint, Ruff, and Vite production build - passed.
- Result: passed.

**Tests:**

- Added a regression case proving cancelled orders do not consume active Saver batch capacity.
- Existing operations tests cover menu input, ownership, order status transitions, and restaurant access.

**Commit/push:**

- Commits: `3fe3a56`, `b67602f`, and `9883e00` on `feature/restaurant-operations`.
- Push: `origin/feature/restaurant-operations`; merged into `dev` as `b88756e9d22526ca3818e25d1a931c1c9d035f83`.

**Follow-up:**

- None for the PR #4 review comments. SQL Server integration risks remain tracked in `OPEN_ISSUES.md`.
