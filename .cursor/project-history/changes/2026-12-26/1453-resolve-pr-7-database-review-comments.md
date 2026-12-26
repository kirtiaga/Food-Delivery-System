## 2026-12-26 14:53 +05:30 - Resolve PR 7 database review comments

**Status:** in progress

**Requested by:** User

**Category:** bug, database, documentation, PR feedback, test

**Reason:** PR #7 has four actionable review comments about the migration
008 verification script, its diagnostic number, and the legacy database setup
instructions.

**Files added:**

- `.cursor/project-history/changes/2026-12-26/1453-resolve-pr-7-database-review-comments.md` - track fixes, replies, validation, and push state.

**Files modified:**

- `database/tests/008_auth_ordering_schema_compatibility.sql` - verify order prerequisites and cart constraints.
- `database/migrations/008_auth_ordering_schema_compatibility.sql` - use a unique migration diagnostic number.
- `database/README.md` - separate standard and legacy migration instructions.
- `.cursor/project-history/CHANGE_LOG.md` - index this work.

**Files removed:**

- None

**Implementation:**

- Added `Orders`, `OrderItems`, `Payments`, `DeliveryTrips`, and `TripOrders` to the schema prerequisite check.
- Added catalog checks for both cart unique constraints and the quantity check constraint.
- Changed migration 008's precondition diagnostic to error 51080, unique in the repository.
- Split the README's standard migration sequence from a verified legacy version-005 cart path with direct migration and test commands.

**Removed or replaced behavior:** None.

**Alternatives considered:** Narrowing the success message instead of validating the referenced order tables was rejected because the review specifically requested the prerequisites be checked and the ordering check relies on them.

**Validation:** `sqlcmd -S .\SQLEXPRESS -E -d FoodDelivery_Test -b -i database\tests\008_auth_ordering_schema_compatibility.sql` passed. Targeted Prettier and `git diff --check` are pending final rerun.

**Tests:** The updated read-only SQL Server schema verification script passed against `FoodDelivery_Test`. Migration 008 itself was not rerun because it writes migration history and schema state.

**Commit/push:**

- Commit: not performed
- Push: not performed
- Review replies and thread resolutions: pending

**Follow-up:** Finish PR #7 and stop for user approval before PR #8.
