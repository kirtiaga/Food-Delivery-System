## 2026-12-27 18:16 +05:30 - Apply rider verification migration

**Status:** complete

**Requested by:** user

**Category:** database

**Reason:**
The admin page could not show approved applications because the running backend
was the previous version. The user approved backing up `FoodDelivery_Test`,
applying migration 013, and restarting the backend.

**Files added:**

- None

**Files modified:**

- `.cursor/project-history/CHANGE_LOG.md` - indexes this change.
- `.cursor/project-history/OPEN_ISSUES.md` - records local migration status.

**Files removed:**

- None

**Implementation:**

- Created and verified a copy-only backup at `C:\Program Files\Microsoft SQL Server\MSSQL17.SQLEXPRESS\MSSQL\Backup\FoodDelivery_Test_before_013_20261227_181604.bak`.
- Applied migration 013 to `FoodDelivery_Test` and restarted the backend on port 5000.

**Removed or replaced behavior:**

- Replaced the running backend that only listed pending applications.

**Alternatives considered:**

- Applying the migration without a backup was rejected because a backup provides a recovery point.

**Validation:**

- Backup verification and `database/tests/013_rider_verification_review_history.sql`: passed.
- Counts before and after were unchanged: 18 users, 4 approved riders, 5 approved restaurants, 14 orders, and 294 menu items.
- Backend health and frontend returned HTTP 200.
- Read-only application requests returned 4 approved riders and 5 approved restaurants, and returned HTTP 200 for their details.
- Result: passed

**Tests:**

- Database schema check and read-only API checks.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- Apply migration 013 to other deployment databases before releasing this version.
