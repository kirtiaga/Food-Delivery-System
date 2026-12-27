## 2026-12-28 01:43 +05:30 - Apply prepared order migration

**Status:** complete

**Requested by:** user

**Category:** database

**Reason:** The user approved backing up the local database, applying migration 015, and restarting the backend to enable the prepared order flow.

**Files added:**

- `.cursor/project-history/changes/2026-12-28/0143-apply-prepared-order-migration.md` - record the migration.

**Files modified:**

- `.cursor/project-history/CHANGE_LOG.md` and `.cursor/project-history/OPEN_ISSUES.md`.

**Files removed:** None

**Implementation:**

- Created and verified a copy-only backup at `C:\Program Files\Microsoft SQL Server\MSSQL17.SQLEXPRESS\MSSQL\Backup\FoodDelivery_Test_before_015_20261228_014442.bak`.
- Applied `database/migrations/015_prepared_order_status.sql` to local `FoodDelivery_Test`.
- Restarted the backend on `127.0.0.1:5000`. Migration 014 remains unapplied.

**Removed or replaced behavior:** The local database now accepts the `PREPARED` order status.

**Alternatives considered:** Applying the migration without a backup was rejected because a backup provides a recovery point.

**Validation:**

- `RESTORE VERIFYONLY ... WITH CHECKSUM`: passed.
- Migration ledger records version 015. All three status constraints allow `PREPARED`, are enabled, and are trusted.
- Counts before and after were unchanged: 21 users, 15 orders, 50 status history entries, and 12 trips.
- Backend `/health` and frontend returned HTTP 200.
- Did not change an existing order in the user's database to test the transition.
- Result: passed.

**Tests:** Read-only database and HTTP checks after the migration.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:** Apply migration 015 to other deployment databases before releasing this version.
