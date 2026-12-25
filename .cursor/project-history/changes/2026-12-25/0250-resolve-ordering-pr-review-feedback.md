## 2026-12-25 02:50 +05:30 - Resolve customer ordering PR review feedback

**Status:** complete

**Requested by:** User

**Category:** PR feedback, backend, frontend, API, database, test, documentation

**Reason:** Resolve PR #3 feedback about duplicate cart reads and writes,
hard-coded checkout configuration, ordering module size, authorization and
city lookup duplication, trip matching, checkout helper size, and timestamps.

**Files added:**

- `backend/app/authorization.py` - shared role decorators.
- `backend/app/city_services.py` - shared city lookup/create behavior.
- `backend/app/customer_addresses.py` - customer address routes.
- `backend/app/customer_cart.py` - customer cart routes.
- `backend/app/customer_checkout.py` - order placement and focused checkout helpers.
- `backend/app/order_support.py` - shared address/cart validation and serialization.
- `backend/app/time_utils.py` - UTC timestamp helper.
- `backend/app/trip_matching.py` - Express and Saver trip matching.
- `database/migrations/006_customer_carts.sql` - customer cart schema after migration 005 was assigned to auth rate limits.
- `database/tests/006_customer_carts.sql` - cart schema verification.
- `frontend/src/pages/RestaurantPages.jsx` - catalog and menu screens with one cart load.

**Files modified:**

- `backend/app/auth.py` - reuse shared city creation.
- `backend/app/ordering.py` - register the focused customer blueprints.
- `backend/app/models.py` - map persistent cart entities.
- `backend/tests/test_auth.py` - cover shared city behavior.
- `backend/tests/test_ordering.py` - cover address, cart, checkout, batching, and expiry behavior.
- `database/README.md`, `database/seeds/001_demo_data.sql`, and `database/tests/001_schema_constraints.sql` - document migration order and prerequisites.
- `frontend/src/App.jsx`, `frontend/src/api.js`, and `frontend/src/App.test.jsx` - wire extracted pages and API-provided cart configuration.
- `README.md` - document migration 006 and customer ordering APIs.

**Files removed:**

- `database/migrations/005_customer_carts.sql` - renamed to migration 006 to avoid collision with auth rate limits.
- `database/tests/005_customer_carts.sql` - renamed to verification script 006.

**Implementation:**

- The menu page requests the cart once and passes current quantities to controls. A ref guard prevents overlapping quantity updates.
- Cart responses include the maximum item quantity and delivery fees; checkout uses those API values.
- Checkout helpers load address/cart state, calculate totals, create order records, and build the response.
- Customer and restaurant routes use shared authorization decorators; registration and address handling share city lookup/create behavior.
- Saver matching extracts trip creation and membership helpers, closes expired trips before matching another order, and excludes cancelled orders from active batch capacity.
- `utc_now()` centralizes naive UTC timestamps for SQL Server.
- Customer carts were assigned migration 006 because authentication rate limiting uses migration 005.

**Removed or replaced behavior:**

- Per-menu-item cart fetches were replaced by one menu-page cart request.
- Client hard-coded quantity and delivery-fee values were replaced by API configuration.
- The large ordering module was replaced with focused route/support modules.

**Alternatives considered:**

- Keep address, cart, checkout, and matching in one module - rejected because the PR review requested focused modules.
- Persist the cart migration as version 005 - rejected because the merged auth feature already owns that version.

**Validation:**

- `pytest -q -p no:cacheprovider backend/tests/test_ordering.py backend/tests/test_auth.py backend/tests/test_catalog.py` - passed, 55 tests before the final helper extraction.
- `pytest -q -p no:cacheprovider backend/tests/test_ordering.py` - passed, 18 tests after checkout helper extraction.
- Frontend App suite - passed, 20 tests during PR #4 validation.
- Frontend ESLint and production build - passed before the helper-only backend refactor.
- Result: passed.

**Tests:**

- Existing ordering tests exercised server-calculated totals, cart persistence, role access, Saver matching, and invalid checkout inputs.
- Added Saver expiry and cancelled-member capacity coverage.

**Commit/push:**

- Commit: `66fbef2` and follow-up `acbee03` on `feature/customer-ordering`.
- Push: `origin/feature/customer-ordering`; merged into `dev` as `94e341256d4774994eebb1f04b19906121401a9f`.

**Follow-up:**

- Full SQL Server order-placement integration remains unverified.
- Production scheduling for idle expired Saver trips remains open.
