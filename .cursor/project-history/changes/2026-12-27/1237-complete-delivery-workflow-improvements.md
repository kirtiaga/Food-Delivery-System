## 2026-12-27 12:37 +05:30 - Complete delivery workflow improvements

**Status:** complete

**Requested by:** User

**Category:** bug, feature, frontend, backend, database, test

**Reason:** The user asked to complete the bugs, missing features, UI fixes, and
improvements identified in the project review, using the assistant's judgment,
and to raise a PR if needed.

**Files added:**

- `backend/app/batch_preview.py` - read-only Saver batch preview.
- `backend/app/delivery_estimates.py` - server delivery estimates and city matching.
- `backend/scheduler.py` - standalone maintenance worker.
- `backend/tests/test_delivery_workflow_improvements.py`,
  `backend/tests/test_address_updates.py`, `backend/tests/test_scheduler_worker.py`,
  `backend/tests/test_full_order_lifecycle.py` - regression and lifecycle tests.
- `database/migrations/010_saver_active_capacity.sql` - exclude cancelled orders
  from Saver capacity.
- `database/migrations/011_rider_single_active_trip.sql` - enforce one active trip
  per rider.
- `database/tests/010_saver_active_capacity.sql` - SQL Server capacity checks.
- `frontend/src/pages/ConfirmAction.jsx` - accessible inline confirmations.
- `frontend/src/pages/DeliveryPreview.jsx` - delivery estimates and Saver preview.
- `frontend/src/pages/HistoryPanel.jsx` - restaurant and rider history.
- `frontend/src/pages/RestaurantBatches.jsx` - restaurant batch view and bulk actions.
- `frontend/src/DeliveryWorkflow.test.jsx` - frontend workflow tests.
- `.github/workflows/ci.yml` - automated backend and frontend checks.
- `.cursor/project-history/changes/2026-12-27/1237-complete-delivery-workflow-improvements.md`
  - this record.

**Files modified:**

- `backend/app/__init__.py` - register preview API and add security headers.
- `backend/app/auth.py` - require the original password to resubmit a rejected application.
- `backend/app/catalog.py` - search restaurants and active dishes.
- `backend/app/customer_addresses.py` - retain coordinates when an unchanged
  address is edited.
- `backend/app/customer_checkout.py` - same-city delivery and expected-total validation.
- `backend/app/customer_orders.py` - cancellation details, pagination, and estimates.
- `backend/app/models.py`, `backend/app/order_support.py` - support cancellation
  and checkout data.
- `backend/app/operations.py`, `backend/app/operations_validation.py` - menu
  management, bulk restaurant actions, and history.
- `backend/app/rider.py`, `backend/app/trip_matching.py` - rider locking,
  releasing trips without active orders, pickup addresses, and Saver capacity.
- `backend/tests/test_auth.py`, `backend/tests/test_ordering.py` - update existing tests.
- `backend/app/customer_cart.py`, `backend/tests/test_catalog.py` - formatting
  required by CI.
- `frontend/src/App.jsx`, `frontend/src/api.js`, `frontend/src/styles.css`,
  `frontend/src/pages/AdminApplicationsPage.jsx`,
  `frontend/src/pages/RestaurantPages.jsx` - customer, restaurant, rider, and
  administrator interface improvements.
- `frontend/src/App.test.jsx` - update tests for confirmations and menu saving.
- `frontend/src/api.test.js`, `frontend/src/main.jsx`, `frontend/src/test-setup.js`
  - formatting required by CI.
- `README.md`, `database/README.md` - document APIs, worker, CI, and migrations.
- `.cursor/project-history/CHANGE_LOG.md`, `.cursor/project-history/DECISIONS.md`,
  `.cursor/project-history/OPEN_ISSUES.md` - index, decisions, and remaining work.

**Files removed:**

- None

**Implementation:**

- Branch `feature/delivery-workflow-improvements`, based on
  `bugfix/qa-customer-experience`, includes the review fixes from PRs #9, #10,
  and #11.
- Customer cancellation and restaurant rejection record cancellation time and
  reason. Trips with no remaining active orders are cancelled or completed,
  releasing the rider.
- Checkout uses server configuration, defaults new addresses to the restaurant
  city, blocks cross-city delivery, flags unavailable items, and warns about
  changed prices. Customers can edit, delete, and set default addresses.
- Customers can search for restaurants or dishes and page through orders.
- Restaurants can edit, remove, and change availability of menu items and
  advance a whole batch.
- Riders see pickup addresses, confirm cash collection, and see a completion
  summary.
- Sign-out falls back to the refresh CSRF cookie; expired sessions return the
  user to sign-in.
- Responsive headers, loading and retry states, confirmations, and improved
  contrast address the reported UI issues.

**Removed or replaced behavior:**

- Unbounded customer order listing is replaced by bounded pagination.
- Immediate cancellation, rejection, and cash delivery now require confirmation.
- Removed menu items are deactivated so existing orders retain their history.

**Alternatives considered:**

- Third-party navigation links - rejected because coordinates must not be sent
  to third parties.
- Splitting all of `frontend/src/App.jsx` - deferred to a separate refactor;
  new components were extracted into separate files.
- Password reset, external notifications, and online payments - deferred because
  they require external service providers.

**Validation:**

- `.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q --tb=short -p no:warnings`
  - Result: passed, 172 tests.
- `.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q --tb=short -p no:warnings backend/tests/test_full_order_lifecycle.py`
  - Result: passed, 2 additional Express and Saver lifecycle tests.
- `npm test -- --pool=threads --maxWorkers=1`
  - Result: passed, 47 tests in 3 files.
- ESLint on `frontend/src`, Prettier check on `frontend/src`, Ruff check on
  `backend`, Black check on `backend`, and `npm run build`
  - Result: passed after applying formatting.
- Applied migrations 001–011 to a disposable SQL Server database, reran 010 and
  011, and ran the Saver capacity test and a rider uniqueness check.
  - Result: passed. The first capacity test run exposed a test error: a trigger
    rejection makes the transaction uncommittable. The test now uses a separate
    rolled-back transaction for each scenario. Disposable databases were dropped.
- Browser verification with an isolated in-memory database
  - Result: passed for customer search, mobile header, Saver preview, city
    mismatch, address editing and deletion, order placement and cancellation,
    order pagination, restaurant bulk acceptance, menu price drafts,
    availability and removal, restaurant and rider history, and rider pickup,
    cash confirmation, and completion.
- Stopped temporary browser test servers after verification.

**Tests:**

- Backend and frontend tests listed under Files added and Files modified.

**Commit/push:**

- Commit: included with this entry on `feature/delivery-workflow-improvements`
- Push: planned to `origin/feature/delivery-workflow-improvements` for a PR targeting `dev`

**Follow-up:**

- Apply migrations 009–011 to deployment databases and run the maintenance worker.
