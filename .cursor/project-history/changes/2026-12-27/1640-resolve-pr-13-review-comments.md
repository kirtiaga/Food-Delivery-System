## 2026-12-27 16:40 +05:30 - Resolve PR 13 review comments

**Status:** complete

**Requested by:** user

**Category:** PR feedback

**Reason:**
The user asked to ensure every review comment on the pull requests is resolved.
PRs #1–#14 were checked. Only PR #13 had unresolved review threads: 18 comments
covering backend maintenance, database checks, shared helpers, session refresh
errors, polling, admin applications, checkout addresses, and accessibility.

**Files added:**

- `backend/tests/test_rider_trip_constraints.py` - rider uniqueness and route ordering tests.
- `backend/tests/test_shared_helpers.py` - shared helper and database test script checks.
- `frontend/src/usePolling.js` - skip automatic polls while a load is in flight.
- `frontend/src/useAddressBook.js` - checkout address state and actions.
- `frontend/src/pages/AddressForm.jsx` - checkout address form.
- `frontend/src/cashCollected.js` - shared rider cash calculation.
- `frontend/src/ReviewFeedback.test.jsx` - frontend regression tests.

**Files modified:**

- `backend/scheduler.py`, `backend/app/commands.py` - fix worker startup and run maintenance functions directly with failure logging.
- `backend/app/models.py` - declare the existing filtered unique index for one active trip per rider.
- `backend/app/rider.py`, `backend/app/trip_matching.py`, `backend/app/operations.py` - clarify rider cleanup naming, share route sorting, and share active order statuses.
- `backend/app/validation.py`, `backend/app/operations_validation.py`, `backend/app/customer_orders.py`, `backend/app/time_utils.py`, `backend/app/delivery_estimates.py`, `backend/app/batch_preview.py` - share UTF-16 length and UTC formatting helpers.
- `backend/tests/test_scheduler_worker.py` - test worker startup and failures.
- `database/tests/010_saver_active_capacity.sql` - enable `QUOTED_IDENTIFIER`.
- `database/README.md`, `database/migrations/008_auth_ordering_schema_compatibility.sql`, `database/tests/008_auth_ordering_schema_compatibility.sql` - include the earlier database review fixes from 08d4fe6.
- `frontend/src/api.js` - return the error from a request retried after session refresh.
- `frontend/src/App.jsx`, `frontend/src/pages/CustomerOrdersPage.jsx` - reset customer order state when the order changes and use shared polling.
- `frontend/src/pages/RiderWorkspace.jsx`, `frontend/src/pages/RestaurantOrdersWorkspace.jsx`, `frontend/src/pages/Notifications.jsx` - use shared polling; disable all restaurant order actions during an update.
- `frontend/src/pages/AdminApplicationsPage.jsx` - include the earlier admin review fixes from 6845f7b while keeping the retry button.
- `frontend/src/pages/ConfirmAction.jsx` - restore focus after confirmation.
- `frontend/src/context/AppContext.jsx`, `frontend/src/pages/AuthPages.jsx` - store and render the final session error message.
- `frontend/src/pages/CheckoutPage.jsx` - use the extracted address book and form.
- `frontend/src/pages/HistoryPanel.jsx` - use the shared cash calculation.
- `.cursor/project-history/CHANGE_LOG.md` - index this entry.

**Files removed:**

- None

**Implementation:**

- Work was done on `feature/remaining-product-improvements`, which contains PR #13 and the later product improvements.
- Manual refreshes and reloads after actions still start immediately and supersede older polling requests.
- Confirmation restores focus to its trigger, or to a nearby alert, heading, or status message when the trigger is disabled or removed.
- Rider history now excludes online payments from collected cash, matching the trip completion summary.

**Removed or replaced behavior:**

- The scheduler no longer uses Flask's test CLI runner.
- Duplicate status lists, sorting, UTF-16, and UTC formatting code were consolidated.

**Alternatives considered:**

- Cherry-picking the earlier commits - not used because the current files contain later changes; the required changes were applied manually.
- Scheduling each poll with `setTimeout` after completion - rejected in favor of skipping interval ticks, which keeps the existing interval behavior.

**Validation:**

- `.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q --tb=short`
  - Result: passed, 233 passed and 14 SQL Server integration tests skipped.
- SQL Server integration tests and database scripts on disposable databases
  - Result: passed, 14 integration tests and all database scripts.
- Black and Ruff with line length 100 on changed Python files
  - Result: passed.
- `npm test -- --pool=threads --maxWorkers=1 --reporter=dot`
  - Result: 75 of 77 passed. One failure was an incorrect selector in the new customer navigation test; the other was a checkout test that was still loading.
- Rerun of the customer navigation test, the checkout retry test, and the checkout address test
  - Result: passed, 3 tests.
- ESLint on `frontend/src`, Prettier check on changed frontend files, and `npm run build`
  - Result: passed.
- Browser verification with an isolated in-memory database
  - Result: passed for session restoration message, editing a checkout address, clearing the cart and restoring focus, cancelling a customer order and restoring focus, restaurant order acceptance, rider acceptance, pickup, delivery and history, and administrator refresh.

**Tests:**

- Added 23 frontend tests in `frontend/src/ReviewFeedback.test.jsx` and backend tests for the scheduler, rider constraints, and shared helpers.

**Commit/push:**

- Commit: included with this entry on `feature/remaining-product-improvements`, approved by the user
- Push: approved to `origin/feature/remaining-product-improvements` (PR #14)

**Follow-up:**

- The fixes are published in PR #14, which includes PR #13. PR #13's own branch does not contain these changes.
