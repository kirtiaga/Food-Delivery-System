## 2026-12-28 00:28 +05:30 - Count only failed sign-ins

**Status:** complete

**Requested by:** user

**Category:** bug

**Reason:**
Successful sign-ins consumed the shared per-IP login limit, preventing users from signing in again after signing out. The user approved counting only failed sign-ins while retaining protection against password guessing.

**Files added:**

- `.cursor/project-history/changes/2026-12-28/0028-count-only-failed-sign-ins.md` - record this change

**Files modified:**

- `backend/app/auth.py` - exclude successful sign-ins from the login limit
- `backend/tests/test_auth.py` - add regression coverage
- `docs/PROJECT_CONTEXT.md` - document the approved login limit
- `.cursor/project-history/DECISIONS.md` - record the approved decision
- `.cursor/project-history/CHANGE_LOG.md` - index this record and combine duplicate date headings

**Files removed:**

- None

**Implementation:**

- Work was done on the current `feature/flexible-delivery-addresses` branch to preserve existing uncommitted work and apply the fix to the local application.
- Each login still reserves an attempt before checking credentials, keeping concurrent requests bounded.
- A successful login, including a restricted rider applicant session, atomically releases only its own reservation from the same window.
- If a window contains no remaining attempts, the next login starts a new window.
- No database migration is required.

**Removed or replaced behavior:**

- Successful sign-ins previously counted toward the five-attempt, 15-minute login limit.

**Alternatives considered:**

- Reset all failures after a successful login - rejected because a valid account could reset the shared IP counter.
- Record failures only after credential checks - rejected because concurrent requests could exceed the limit.

**Validation:**

- New regression tests before the fix: 3 failed, reproducing the previous behavior.
- `.\.venv\Scripts\python.exe -m pytest backend/tests/test_auth.py backend/tests/test_auth_commands.py backend/tests/test_rider_verification.py backend/tests/test_account_notifications_payments.py -q`
- Result: passed - 64 passed.
- Manual API checks against a disposable migrated SQL Server database: repeated successful login and logout, preservation of failed attempts, blocking after five failures, and expiration.
- Result: passed. The disposable database was removed.
- Black and Ruff on changed Python files.
- Result: passed.
- Browser testing: not run; the change is in the backend and was verified through API tests.

**Tests:**

- Added tests for repeated successful login and logout, preservation of earlier failures, window expiration, completion across windows, and unchanged registration limits.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- Restart the local backend on port 5000 to load the change. It was left running because the workspace also contains unfinished address changes.
