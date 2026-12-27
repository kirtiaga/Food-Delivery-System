## 2026-12-28 02:30 +05:30 - Complete remaining delivery work

**Status:** complete

**Requested by:** user

**Category:** feature, database, backend, frontend

**Reason:** The user requested completing the remaining work and putting all migrations, backend, and frontend changes into `dev`, with formatting, tests, and lint checks.

**Files added:**

- `.cursor/project-history/changes/2026-12-28/0230-complete-remaining-delivery-work.md` - record project history and decisions
- `backend/app/email_outbox.py` - persist and retry notification emails
- `backend/app/geocoding_store.py` - share address cache and request limits
- `backend/app/payment_expiry.py` - cancel expired unpaid online orders and retry refunds
- `backend/migrate.py` - preview and apply database migrations with backups
- `backend/tests/test_email_outbox.py` - add or extend verification
- `backend/tests/test_location_precision.py` - add or extend verification
- `backend/tests/test_migrations.py` - add or extend verification
- `backend/tests/test_payment_expiry.py` - add or extend verification
- `backend/tests/test_scheduler_deployment.py` - add or extend verification
- `database/migrations/016_location_precision_email_outbox_geocoding.sql` - add location precision, email outbox, and shared geocoding tables
- `database/tests/016_location_precision_email_outbox_geocoding.sql` - add or extend verification
- `deploy/linux/food-delivery-scheduler.service` - run the maintenance worker with systemd
- `deploy/windows/install-scheduler.ps1` - install or remove the Windows maintenance task
- `deploy/windows/run-scheduler.ps1` - run and log the Windows maintenance worker
- `frontend/src/DeliveryReliability.test.jsx` - add or extend verification
- `frontend/src/pages/LocationPrecision.jsx` - display delivery location precision
- `frontend/src/pages/location-precision.css` - style location precision messages

**Files modified:**

- `.cursor/project-history/CHANGE_LOG.md` - record project history and decisions
- `.cursor/project-history/DECISIONS.md` - record project history and decisions
- `.cursor/project-history/OPEN_ISSUES.md` - record project history and decisions
- `.env.example` - update configuration, CI, or documentation
- `.github/workflows/ci.yml` - update configuration, CI, or documentation
- `README.md` - update configuration, CI, or documentation
- `backend/app/__init__.py` - integrate persistent delivery, location, or payment behavior
- `backend/app/batch_preview.py` - integrate persistent delivery, location, or payment behavior
- `backend/app/commands.py` - integrate persistent delivery, location, or payment behavior
- `backend/app/customer_addresses.py` - integrate persistent delivery, location, or payment behavior
- `backend/app/customer_checkout.py` - integrate persistent delivery, location, or payment behavior
- `backend/app/customer_orders.py` - integrate persistent delivery, location, or payment behavior
- `backend/app/email_service.py` - integrate persistent delivery, location, or payment behavior
- `backend/app/geocoding.py` - integrate persistent delivery, location, or payment behavior
- `backend/app/google_maps.py` - integrate persistent delivery, location, or payment behavior
- `backend/app/models.py` - integrate persistent delivery, location, or payment behavior
- `backend/app/operations.py` - integrate persistent delivery, location, or payment behavior
- `backend/app/order_support.py` - integrate persistent delivery, location, or payment behavior
- `backend/app/payments.py` - integrate persistent delivery, location, or payment behavior
- `backend/app/rider.py` - integrate persistent delivery, location, or payment behavior
- `backend/app/trip_matching.py` - integrate persistent delivery, location, or payment behavior
- `backend/scheduler.py` - integrate persistent delivery, location, or payment behavior
- `backend/tests/test_sqlserver_integration.py` - add or extend verification
- `database/README.md` - update configuration, CI, or documentation
- `frontend/src/pages/AddressForm.jsx` - display and preserve delivery precision or payment deadline
- `frontend/src/pages/CheckoutPage.jsx` - display and preserve delivery precision or payment deadline
- `frontend/src/pages/CustomerOrdersPage.jsx` - display and preserve delivery precision or payment deadline
- `frontend/src/pages/OnlinePayment.jsx` - display and preserve delivery precision or payment deadline
- `frontend/src/pages/RestaurantOrdersWorkspace.jsx` - display and preserve delivery precision or payment deadline
- `frontend/src/pages/RiderNavigation.jsx` - display and preserve delivery precision or payment deadline
- `frontend/src/pages/RiderWorkspace.jsx` - display and preserve delivery precision or payment deadline
- `frontend/src/pages/SavedAddresses.jsx` - display and preserve delivery precision or payment deadline
- `frontend/src/useAddressBook.js` - display and preserve delivery precision or payment deadline

**Files removed:**

- None

**Implementation:**

- Added migration 016 and a migration runner that previews pending changes, requires the target database name, and verifies a backup before upgrading an existing database.
- Backed up local `FoodDelivery_Test` and applied migrations 014 and 016.
- Persisted notification emails in the originating transaction and added retries with worker leases.
- Shared OpenStreetMap cache and rate limits across processes.
- Recorded location precision for addresses and orders, displayed it to all three roles, and excluded approximate locations from Saver batching.
- Allowed customers to refresh the location of a saved address.
- Cancelled unpaid online orders after 30 minutes by default, preserved completed payments, and retried refunds for cancelled orders.
- Added maintenance commands and Windows and Linux scheduler deployment files.

**Removed or replaced behavior:**

- Replaced in-memory notification email delivery with a persistent outbox.
- Replaced per-process-only OpenStreetMap caching and rate limiting with shared database state.

**Alternatives considered:**

- Keep emails in memory - rejected because a restart or SMTP failure loses messages.
- Refund every expired online order - rejected because a completed payment should preserve the order.
- Treat all legacy addresses as approximate - rejected to preserve existing delivery behavior until customers refresh those addresses.

**Validation:**

- `python -m pytest -p no:cacheprovider -q`
- Result: 352 passed, 31 skipped, 1 failed because the new SQL test did not enable `QUOTED_IDENTIFIER`; fixed and reran `backend/tests/test_shared_helpers.py`, `test_migrations.py`, and `test_scheduler_deployment.py`: 49 passed.
- SQL Server integration tests on a disposable database
- Result: 30 passed, 1 failed on a timing assertion; fixed the shared rate-limit interval and reran that test successfully on SQL Server and SQLite.
- Migration runner on disposable SQL Server databases, including fresh installation, upgrade from the local migration state, verified backup, and rerun
- Result: passed
- All database seeds and SQL tests on a disposable database
- Result: passed
- Applied migrations 014 and 016 to local `FoodDelivery_Test` after a verified backup and ran the migration 016 database test
- Result: passed
- `python -m black --check backend` and `python -m ruff check backend`
- Result: passed
- `npm run lint`, `npm test -- --pool=threads --maxWorkers=1`, `npm run build`, and Prettier on changed frontend files
- Result: passed; 171 frontend tests passed.
- Manual browser interaction
- Result: not completed; the login page loaded, but further browser interaction was blocked by automatic approval review.

**Tests:**

- Added backend tests for location precision, shared geocoding, email retries, payment expiry, migrations, and scheduler deployment.
- Added frontend tests for location precision, address refresh, rider navigation, and payment deadlines.

**Commit/push:**

- Commit: committed as part of publishing this change to `dev`.
- Push: intended destination `origin/dev`, as requested by the user.

**Follow-up:**

- Apply pending migrations and install the scheduler on other deployment hosts.
- Configure Google Maps and Stripe when credentials are available.
- Verify live notification email delivery.
