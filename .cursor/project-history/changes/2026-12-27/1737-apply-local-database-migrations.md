## 2026-12-27 17:37 +05:30 - Apply local database migrations

**Status:** complete

**Requested by:** user

**Category:** database

**Reason:**
Sign-in and registration failed because the local `FoodDelivery_Test` database
was at migration 008. The user approved backing up this database and applying
migrations 009 through 012.

**Files added:**

- None

**Files modified:**

- `.cursor/project-history/CHANGE_LOG.md` - indexes this change.
- `.cursor/project-history/OPEN_ISSUES.md` - records local migration status.

**Files removed:**

- None

**Implementation:**

- Created and verified a copy-only backup at `C:\Program Files\Microsoft SQL Server\MSSQL17.SQLEXPRESS\MSSQL\Backup\FoodDelivery_Test_before_009_20261227_1737.bak`.
- Applied migrations 009, 010, 011, and 012 in order to `FoodDelivery_Test` on `.\SQLEXPRESS`.

**Removed or replaced behavior:**

- The local database now uses the schema required by the current application.

**Alternatives considered:**

- Applying migrations without a backup was rejected because a backup provides a recovery point.

**Validation:**

- `RESTORE VERIFYONLY ... WITH CHECKSUM`: passed.
- Migration ledger records versions 009–012. Counts before and after were unchanged: 16 users, 14 orders, and 294 menu items. All 16 users have credential version 0.
- The configured application successfully read users and notifications. Backend health and frontend returned HTTP 200.
- Restored the backup into a disposable database, applied the migrations, and verified registration (201), current session (200), incorrect password (401), successful login (200), and notifications (200). The first login check returned 429 because the restored database retained the login rate limit; the rerun used a separate test client address. The disposable database was dropped.

**Tests:**

- Read-only checks against `FoodDelivery_Test` and authentication checks against a disposable restored copy.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- Apply the migrations to other deployment databases before releasing this version.
