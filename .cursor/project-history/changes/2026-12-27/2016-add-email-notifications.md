## 2026-12-27 20:16 +05:30 - Add email notifications

**Status:** complete

**Requested by:** user

**Category:** feature

**Reason:**
The user selected email notifications for registration, rider and restaurant approvals and rejections, and order updates including delivery.

**Files added:**

- `backend/app/email_service.py` - shared SMTP transport and transactional notification emails
- `backend/tests/test_email_notifications.py` - email notification tests

**Files modified:**

- `backend/app/auth.py` - queue registration and application decision emails
- `backend/app/notifications.py` - queue order status and rider assignment emails
- `backend/app/password_reset.py` - reuse shared SMTP transport
- `backend/tests/conftest.py`, `backend/tests/test_sqlserver_integration.py` - disable SMTP by default in tests
- `README.md`, `.env.example`, `docs/PROJECT_CONTEXT.md` - document email notifications
- `.cursor/project-history/CHANGE_LOG.md`, `.cursor/project-history/DECISIONS.md`, `.cursor/project-history/OPEN_ISSUES.md` - record the change

**Files removed:**

- None

**Implementation:**

- Branch `feature/email-notifications`, based on `feature/dark-theme`, which contains the unmerged rider verification and notification features.
- Customers receive a welcome email. Rider and restaurant applicants receive registration, reapplication, approval, and rejection emails.
- Customers receive every order update, including delivery. Restaurants receive new-order and customer-cancellation emails. Riders receive assignment and assigned-order cancellation emails.
- Emails are sent by a serial background worker only after the database transaction commits. Rollbacks discard pending emails.
- SMTP failures are logged without private content and do not undo the saved action.
- No database migration is required.

**Removed or replaced behavior:**

- Password reset SMTP code moved into the shared email service with the same behavior.

**Alternatives considered:**

- Persistent email outbox - provides retries but requires a database migration.
- Emailing all participants for every order update - creates unnecessary email volume.

**Validation:**

- `.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q`
- Result: passed - 257 passed, 19 skipped
- Black and Ruff on changed Python files
- Result: passed
- Real email delivery and SQL Server integration tests
- Result: not run - local SMTP is not configured; SQL Server integration tests were skipped

**Tests:**

- Added tests for registration of all roles, approvals, rejections, reapplication, full order lifecycle, cancellation, Saver batches, rollback, missing SMTP configuration, SMTP failure, and background delivery.

**Commit/push:**

- Commit: authorized by the standing feature PR workflow on `feature/email-notifications`
- Push: authorized by the standing feature PR workflow to `origin/feature/email-notifications`

**Follow-up:**

- Configure SMTP settings, restart the backend, and verify delivery to a real mailbox.
