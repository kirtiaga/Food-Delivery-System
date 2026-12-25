# 2026-12-25 23:04 +05:30 - Verify customer ordering against SQL Server

**Status:** complete

**Requested by:** User

**Category:** backend, database, verification, documentation

**Reason:** Customer address, cart, and order placement had passed SQLite
behavior checks but had not been exercised against the configured SQL Server
database.

**Files added:**

- `database/migrations/008_auth_ordering_schema_compatibility.sql` - reconcile
  legacy test database migration history and ensure auth/JWT tables.
- `database/tests/008_auth_ordering_schema_compatibility.sql` - check the
  required auth, cart, and JWT schema.

**Files modified:**

- `database/README.md` - document the standard migration path and legacy
  version-005 recovery path.
- `.cursor/project-history/DECISIONS.md` - record the legacy migration
  reconciliation decision.
- `.cursor/project-history/OPEN_ISSUES.md` - close SQL-backed customer
  ordering verification.
- `.cursor/project-history/CHANGE_LOG.md` - index this work.

**Implementation:**

- Branch: `feature/sqlserver-ordering-verification`, based on
  `feature/admin-application-pages`.
- `FoodDelivery_Test` had migration 005 recorded as `005_customer_carts`, and
  already had cart tables. It lacked `AuthRateLimits` and `RevokedJWTs`.
- Applied migration 008 to `FoodDelivery_Test`. It preserved the version-005
  ledger row, recorded current versions 006 and 007, created the missing auth
  and revocation tables, and recorded version 008.
- Verified through Flask and SQL Server that login, cart addition, and Express
  COD order placement succeeded. Confirmed one order item, one COD payment,
  and one Express trip were created.
- Removed the verification user's linked order fixture and confirmed that no
  verification user or order remained. SQL Server identity values can advance
  across rolled-back or cleaned-up checks.

**Validation:**

- `database/tests/008_auth_ordering_schema_compatibility.sql` - passed against
  `FoodDelivery_Test`.
- SQL-backed Flask order flow - passed with HTTP 201 and expected item,
  payment, and trip records.
- Final SQL read confirmed authentication tables and migration versions 006,
  007, and 008; confirmed zero remaining verification users/orders.

**Tests:** The focused SQL Server migration check and an end-to-end API order
check were run. No broad test suite was run.

**Commit/push:**

- Commit: `0d80e64` (`fix(database): reconcile SQL ordering test schema`)
- Push: pushed to `origin/feature/sqlserver-ordering-verification`
- Pull request: [#7](https://github.com/kirtiaga/Food-Delivery-System/pull/7),
  open against `feature/admin-application-pages` and awaiting review. Do not
  merge before the user's approval.

**Follow-up:** None for customer ordering verification.
