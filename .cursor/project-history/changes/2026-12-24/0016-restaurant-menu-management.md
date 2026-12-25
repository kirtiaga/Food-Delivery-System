## 2026-12-24 00:16 +05:30 - Add restaurant menu management

**Status:** complete

**Requested by:** User

**Category:** feature, API, backend, frontend, documentation

**Reason:**
Restaurant users need to add menu items and update prices from their
restaurant workspace. Menu writes must be authorized against the user's
restaurant memberships.

**Files added:**

- `.cursor/project-history/changes/2026-12-24/0016-restaurant-menu-management.md`
  - record this feature.

**Files modified:**

- `backend/app/operations.py` - add restaurant-scoped menu reads and writes.
- `backend/tests/test_operations.py` - cover menu ownership, item creation,
  price updates, order transitions, and rejection payment effects.
- `frontend/src/api.js` - expose menu management requests.
- `frontend/src/App.jsx` and `frontend/src/App.test.jsx` - provide and cover
  restaurant menu creation and price editing.
- `frontend/src/styles.css` - style the restaurant menu workspace.
- `README.md` and `docs/PROJECT_CONTEXT.md` - document menu operations.
- `.cursor/project-history/CHANGE_LOG.md` - index this feature.

**Files removed:**

- None

**Implementation:**

- Planned: allow approved restaurant users to list active menu items for
  associated restaurants, add items, and update prices.
- Planned: enforce restaurant ownership on every write and validate names,
  descriptions, and decimal prices on the server.
- Planned: preserve order item price snapshots for orders already placed.

**Removed or replaced behavior:**

- None

**Alternatives considered:**

- Let the browser write directly to the database - rejected because role and
  restaurant ownership must be enforced by the API.
- Add a menu schema migration - rejected because the existing `MenuItems`
  table already supports the requested fields.

**Validation:**

- `pytest backend/tests` - passed (68 tests).
- Vitest restaurant app suite - passed (20 tests).
- `npm run build` and `npm run lint` - passed.
- Prettier on touched frontend and documentation files - passed.
- Ruff lint and format check on backend app and operations test files - passed.
- `git diff --check` - passed.
- Pytest emitted a cache permission warning for existing `.pytest_cache`;
  all tests passed.
- Result: complete

**Tests:**

- Added and passed focused restaurant menu and order operations behavior tests.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- None
