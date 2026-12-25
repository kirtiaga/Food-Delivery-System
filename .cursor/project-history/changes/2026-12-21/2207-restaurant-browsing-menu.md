## 2026-12-21 22:07 +05:30 - Add customer restaurant discovery and menu browsing

**Status:** complete

**Requested by:** User

**Category:** feature, API, frontend, backend, test, documentation

**Reason:**
Implement the next product module so customers can discover active restaurants
and view their menus after signing in.

**Files added:**

- `backend/app/catalog.py` - customer-only restaurant and menu read endpoints.
- `backend/tests/test_catalog.py` - focused catalog API behavior tests.

**Files modified:**

- `.cursor/project-history/DECISIONS.md` - record the approved catalog access
  and stacked-branch decisions.
- `.cursor/project-history/CHANGE_LOG.md` - index this work item.
- `.cursor/project-history/OPEN_ISSUES.md` - track the next customer ordering
  workflow.
- `.cursor/project-history/changes/2026-12-21/2207-restaurant-browsing-menu.md`
  - track implementation, validation, and follow-up.
- `backend/app/__init__.py` - register catalog routes.
- `backend/app/auth.py` - expose the existing active-user lookup for catalog
  authorization.
- `backend/app/models.py` - map the existing SQL Server `MenuItems` table.
- `frontend/src/api.js` - add restaurant-list and menu API calls.
- `frontend/src/App.jsx` - add customer restaurant discovery and menu screens.
- `frontend/src/App.test.jsx` - cover customer catalog loading and states.
- `frontend/src/styles.css` - style the catalog screens responsively.
- `README.md` - document the catalog endpoints and user flow.
- `docs/PROJECT_CONTEXT.md` - document catalog authorization, filtering, and
  item availability behavior.

**Files removed:**

- None

**Implementation:**

- Added paginated restaurant discovery with city/state details and an optional
  case-insensitive exact city filter (page size capped at 100).
- Added restaurant menu views for active menu items, including sold-out
  availability and decimal-string prices.
- Restricted catalog endpoints and screens to approved, active CUSTOMER
  accounts; inactive restaurants and cities are not exposed.
- Mapped the existing `dbo.MenuItems` table; no database migration was needed.
- Added loading, empty, error/retry, filter, pagination, and non-customer
  redirect behavior in React.

**Removed or replaced behavior:**

- None

**Alternatives considered:**

- Public catalog browsing - deferred to preserve the login-first customer flow.
- Add this feature to authentication PR #1 - rejected to keep its scope focused.
- Branch from current `dev` - rejected because PR #1 has not merged yet and
  contains the required auth foundation.

**Validation:**

- `.venv\Scripts\python.exe -m pytest -q` - 39 passed.
- `npm test` - 17 passed.
- `npm run lint` - passed.
- Black check and Ruff check on changed Python files - passed.
- Prettier check on changed frontend and documentation files - passed.
- `npm run build` - passed.
- Pylance diagnostics for `backend/app/auth.py` and `backend/app/catalog.py` -
  no diagnostics.
- SQL Server integration was not run; tests use the repository's isolated
  SQLite test fixture and the feature adds no migration.
- Result: passed, with SQL Server integration limitation noted.

**Tests:**

- Added backend tests for role/session authorization, active restaurant/city
  filtering, exact city matching, menu availability and inactive items,
  missing/inactive restaurants, pagination, and invalid input.
- Added frontend tests for menu navigation, availability display, city
  filtering, load-more pagination, empty states, retry behavior, and
  non-customer route protection.

**Commit/push:**

- Commit: not performed
- Push: not performed; `feature/restaurant-menu-browsing` depends on open PR #1
  and remains local until that PR merges and this branch is rebased onto `dev`.

**Follow-up:**

- After PR #1 merges, rebase `feature/restaurant-menu-browsing` onto updated
  `dev` before opening a separate PR.
- Implement customer address management, cart, and order placement as the
  next customer-facing module.
