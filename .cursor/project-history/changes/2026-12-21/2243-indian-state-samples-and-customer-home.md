## 2026-12-21 22:43 +05:30 - Seed Indian states and streamline customer home

**Status:** completed

**Requested by:** User

**Category:** feature, database, frontend, test, documentation, bug

**Reason:**
Provide demo restaurants throughout India, resolve the catalog API's live
404, and make the post-login customer screen focus on restaurant discovery
instead of the temporary authentication-testing hero.

**Files added:**

- `database/seeds/002_indian_state_restaurants.sql` - idempotently add one
  synthetic restaurant and two menu items for each of 28 Indian states.
- `database/tests/002_indian_state_restaurants.sql` - verify complete state
  coverage and sample menu data.

**Files modified:**

- `.cursor/project-history/DECISIONS.md` - record the sample-data, customer
  home, and stale-server decisions.
- `.cursor/project-history/CHANGE_LOG.md` - index this work item.
- `.cursor/project-history/changes/2026-12-21/2243-indian-state-samples-and-customer-home.md`
  - track the implementation and validation.
- `database/README.md` - document the new seed and verification order.
- `frontend/src/App.jsx` - replace the customer welcome hero with the catalog.
- `frontend/src/App.test.jsx` - verify the compact customer home and existing
  restaurant/rider welcome behavior.
- `frontend/src/styles.css` - remove customer hero spacing.

**Files removed:**

- None

**Implementation:**

- Added one synthetic restaurant and two sample menu items in a representative
  city for each of India's 28 states. The seed is separate from the already
  applied initial demo seed and uses the existing `SeedHistory` tracking.
- Applied the seed only to `FoodDelivery_Test`; rerunning it did not create
  duplicate state samples.
- Restarted the stale Flask API using the repository virtual environment.
- Removed "You are signed in", the customer welcome hero, and the CUSTOMER
  badge from the customer home screen. Restaurant and rider workspace messages
  remain unchanged.

**Removed or replaced behavior:**

- The customer catalog is now the main post-login screen; the shared header and
  sign-out action remain.

**Alternatives considered:**

- Modify `001_demo_data.sql` - rejected because the existing database already
  records that seed as applied.
- Hide the 404 in frontend code - rejected because the backend process is
  missing the route.
- Include Union Territories - deferred because only states were requested.

**Validation:**

- Backend route map includes `GET /api/restaurants`; the live backend and Vite
  proxy returned 404 before the restart. After the restart, both return 401
  without authentication, confirming the route is registered and protected.
- Backend health endpoint returns `ok`.
- Confirmed the live SQL Server database is `FoodDelivery_Test` without
  printing connection credentials.
- SQL Server seed verification passed for all 28 states and their active menu
  items, including after a repeat application.
- Result: complete

**Tests:**

- `pytest backend/tests/test_catalog.py -q` - 12 passed.
- `pytest -q` - 39 passed.
- `npm test` - 17 passed.
- `npm run lint` - passed.
- `npm run build` - passed.
- `ruff check backend` - passed.
- Prettier check for changed frontend and documentation files - passed.

**Commit/push:**

- Commit: not performed
- Push: not performed; the stacked feature branch remains local until PR #1
  merges and the branch is rebased onto `dev`.

**Follow-up:**

- Rebase `feature/restaurant-menu-browsing` onto updated `dev` after PR #1
  merges.
