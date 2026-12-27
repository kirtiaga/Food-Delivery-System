## 2026-12-28 01:16 +05:30 - Add prepared order status

**Status:** complete

**Requested by:** user

**Category:** feature

**Reason:** The user wants restaurants to move orders from accepted to preparing to prepared. Riders should see orders and confirm pickup only after preparation, and customers should see the complete progress through on the way and delivered.

**Files added:**

- `database/migrations/015_prepared_order_status.sql` - allow `PREPARED` in orders and order status history.
- `frontend/src/pages/OrderProgress.jsx` and `frontend/src/pages/order-progress.css` - customer progress tracker.
- `frontend/src/orderStatus.js` - shared order status labels.
- `backend/tests/test_prepared_orders.py` and `frontend/src/PreparedOrders.test.jsx` - tests for the new workflow.
- `.cursor/project-history/changes/2026-12-28/0116-add-prepared-order-status.md` - this record.

**Files modified:**

- `backend/app/operations.py` - individual and batch restaurant transitions to prepared; keep prepared orders in the active restaurant list.
- `backend/app/rider.py` - show and allow acceptance of trips only when all active orders are prepared; require prepared orders for pickup.
- `backend/app/trip_matching.py` and `backend/app/payments.py` - treat prepared orders as active and check their online payments.
- `backend/app/notifications.py` - notify when an order is prepared and when it is on the way.
- `frontend/src/pages/RestaurantOrdersWorkspace.jsx` and `frontend/src/pages/RestaurantBatches.jsx` - prepared actions.
- `frontend/src/pages/RiderWorkspace.jsx` - show pickup confirmation only for prepared orders.
- `frontend/src/pages/CustomerOrdersPage.jsx` and `frontend/src/pages/HistoryPanel.jsx` - customer progress and On the way labels.
- `frontend/src/apiErrors.js` and `frontend/src/feedback.js` - updated messages.
- `backend/tests/test_account_notifications_payments.py`, `backend/tests/test_delivery_workflow_improvements.py`, `backend/tests/test_email_notifications.py`, `backend/tests/test_full_order_lifecycle.py`, `backend/tests/test_rider.py`, and `backend/tests/test_shared_helpers.py` - update existing lifecycle tests.
- `README.md`, `database/README.md`, `docs/PROJECT_CONTEXT.md`, and `.cursor/skills/project-context/SKILL.md` - document the lifecycle and migration.
- `.cursor/project-history/CHANGE_LOG.md`, `.cursor/project-history/DECISIONS.md`, and `.cursor/project-history/OPEN_ISSUES.md` - record the change, decision, and pending migration.

**Files removed:** None

**Implementation:**

- Order lifecycle: `PLACED -> ACCEPTED -> PREPARING -> PREPARED -> OUT_FOR_DELIVERY -> DELIVERED`.
- Restaurants use Mark as prepared for one order or Mark all orders as prepared for a batch.
- Cancelled orders do not prevent a Saver trip from becoming available. Saver trips still wait until the batch closes.
- Previously assigned trips remain assigned. Their rider sees a waiting message until all active orders are prepared.
- Customer tracking shows Accepted, Preparing, Prepared, On the way, and Delivered. Cancelled orders retain their existing history view.
- Migration 015 preserves existing data and can be applied after migration 013 independently of migration 014.

**Removed or replaced behavior:**

- Riders previously saw closed trips before food was prepared and could confirm pickup while orders were preparing.

**Alternatives considered:**

- Allow riders to accept trips earlier and gate only pickup - rejected because the user said delivery should see the order only after it is prepared.

**Validation:**

- `pytest -p no:cacheprovider -q`: 287 passed, 19 skipped.
- Disposable SQL Server database: migration 015 applied after 013, applied again successfully, and followed by migration 014. Six prepared-order and full lifecycle tests passed.
- Frontend tests: 160 passed.
- Black, Ruff, ESLint, Prettier, and production build: passed.
- Browser verification on an isolated backend: rider initially saw no unprepared trips; restaurant marked an Express order prepared and moved a Saver batch through all stages; rider accepted the Express trip, confirmed pickup, and delivered it; customer saw Prepared, On the way, and Delivered, with cash payment marked paid.
- Checked customer progress on a narrow screen and in dark mode.
- Result: passed.

**Tests:**

- Added backend tests for sequential transitions, authorization, duplicate and skipped transitions, Saver batches with cancelled orders, notifications, and unpaid online orders.
- Added frontend tests for restaurant actions and errors, batch actions, rider pickup, and customer progress.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- Back up `FoodDelivery_Test` and apply migration 015 after user approval, then restart the backend.
