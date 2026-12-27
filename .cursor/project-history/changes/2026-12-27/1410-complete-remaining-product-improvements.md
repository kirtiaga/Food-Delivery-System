## 2026-12-27 14:10 +05:30 - Complete remaining product improvements

**Status:** complete

**Requested by:** user

**Category:** feature | bug | refactor | database | frontend | backend | test | security

**Reason:**
Complete the remaining improvements identified in the project review.

**Files added:**

- `frontend/src/context/AppContext.jsx`, `frontend/src/context/appContexts.js` - authentication and city providers and their hooks.
- `frontend/src/pages/SharedLayout.jsx`, `AuthPages.jsx`, `HomePage.jsx`, `RiderWorkspace.jsx`, `RestaurantOrdersWorkspace.jsx`, `RestaurantMenuWorkspace.jsx`, `CheckoutPage.jsx`, `CustomerOrdersPage.jsx` - pages extracted from `App.jsx`.
- `frontend/src/pages/RiderNavigation.jsx` - local delivery diagram, address copying, optional local distance and direction, and confirmed external navigation.
- `frontend/src/pages/PasswordResetPages.jsx`, `Notifications.jsx`, `OnlinePayment.jsx` - account recovery, notification panel, and payment controls.
- `frontend/src/account-features.css` - responsive styles for the new components.
- `frontend/src/AccountFeatures.test.jsx` - frontend tests for the new features.
- `backend/app/password_reset.py`, `notifications.py`, `payments.py` - SMTP password recovery, persistent notifications, and Stripe Checkout.
- `backend/tests/test_account_notifications_payments.py`, `backend/tests/test_sqlserver_integration.py` - feature tests and SQL Server API integration tests.
- `database/migrations/012_account_notifications_payments.sql`, `database/tests/012_account_notifications_payments.sql` - schema migration and database verification.

**Files modified:**

- `frontend/src/App.jsx` - retains routing and adds password recovery routes and the notification panel.
- `frontend/src/api.js` - adds API calls for recovery, notifications, and payments.
- `frontend/src/pages/RestaurantBatches.jsx` - prevents accepting batches with unpaid online orders.
- `frontend/src/App.test.jsx` - supplies default notifications to existing authentication tests.
- `backend/app/__init__.py`, `models.py`, `auth.py` - registers features, maps new tables, and invalidates sessions after password resets.
- `backend/app/customer_checkout.py`, `customer_orders.py`, `order_support.py`, `operations.py`, `rider.py` - supports online payments, refunds, and reuse of removed menu item names.
- `backend/app/trip_matching.py` - inserts the fourth Saver order before closing its trip, satisfying the SQL Server trigger.
- `backend/tests/test_ordering.py` - cancels the Saver order through the API so the test satisfies SQL Server constraints.
- `database/seeds/002_indian_state_restaurants.sql`, `database/seeds/003_indian_capitals_and_major_cities.sql` - checks active menu items.
- `.github/workflows/ci.yml` - fixes ODBC key installation and adds an automatic SQL Server integration job.
- `.env.example`, `README.md`, `database/README.md`, `docs/PROJECT_CONTEXT.md`, `.cursor/skills/project-context/SKILL.md` - documents configuration and behavior.
- `.cursor/project-history/CHANGE_LOG.md`, `DECISIONS.md`, `OPEN_ISSUES.md` - records this work.

**Files removed:**

- None

**Implementation:**

- Split the 2,300-line application file into role-specific pages and shared context.
- Added a CI job that creates disposable SQL Server databases, applies migrations, loads seeds, and runs database and API tests.
- Added private rider navigation by default. Google Maps receives the destination only after the rider confirms.
- Added single-use, 30-minute password reset tokens stored as hashes.
- Added in-app notifications created in the same transaction as order changes.
- Added optional Stripe Checkout with signed webhooks and refunds on cancellation or rejection.
- Replaced the menu name constraint with a unique index on active items.

**Removed or replaced behavior:**

- Removed menu item names are no longer reserved.
- SQL Server integration tests are no longer only manual.

**Alternatives considered:**

- Always opening an external map - rejected because it would share locations without confirmation.
- Email or SMS for every order update - rejected in favor of in-app notifications, which need no external provider.
- Hard-deleting removed menu items - rejected because historical orders reference them.

**Validation:**

- `.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q backend/tests` - passed: 192 passed, 14 skipped SQL Server tests.
- SQL Server on two disposable local databases - passed: all migrations, rerun of migration 012, all seeds, all database tests, and 14 API integration tests.
- Initial SQL Server run - failed: two Saver tests exposed the fourth-order flush bug and a test that cancelled an order without cancellation details. Both were fixed and rerun successfully.
- `npm test -- --pool=threads --maxWorkers=1` - passed: 54 tests.
- `npm run build` - passed.
- Prettier, ESLint, Black, and Ruff - passed.
- Browser checks with an isolated in-memory database - passed for customer sign-in, checkout payment options, COD order placement, notification display and marking all as read, order tracking, mobile layout, and an invalid password reset link.
- Browser checks for restaurant, rider, completed password reset, and online payment were not completed because further browser actions were blocked by automatic approval. Automated tests cover these flows.

**Tests:**

- Added backend and frontend tests for password reset, notifications, online payments, refunds, rider navigation, and menu name reuse.
- Added SQL Server integration coverage for existing and new workflows.

**Commit/push:**

- Commit: included with this change on `feature/remaining-product-improvements`
- Push: planned to `origin/feature/remaining-product-improvements` under the standing feature PR authorization

**Follow-up:**

- Apply migrations 009 through 012 before deploying.
- Configure SMTP and Stripe to enable password reset emails and online payments.
- Confirm the new CI job on GitHub after pushing.
