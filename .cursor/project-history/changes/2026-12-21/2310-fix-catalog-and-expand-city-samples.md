## 2026-12-21 23:10 +05:30 - Fix catalog SQL Server filters and add city samples

**Status:** completed

**Requested by:** User

**Category:** bug, database, test, documentation

**Reason:**
The authenticated customer catalog showed HTTP 500, and the sample dataset
needed restaurants in well-known cities and state capitals beyond the initial
one-city-per-state coverage.

**Files added:**

- `database/seeds/003_indian_capitals_and_major_cities.sql` - add synthetic
  restaurant/menu samples in 114 selected city locations.
- `database/tests/003_indian_capitals_and_major_cities.sql` - verify capital
  and city sample coverage.
- `.cursor/project-history/changes/2026-12-21/2310-fix-catalog-and-expand-city-samples.md`
  - record this work and its validation.

**Files modified:**

- `backend/app/catalog.py` - use SQL Server-compatible active-flag predicates.
- `backend/tests/test_catalog.py` - add SQL Server boolean compilation coverage.
- `database/README.md` - document the new seed and test sequence.
- `.cursor/project-history/DECISIONS.md` - record the database and city-data
  decisions.
- `.cursor/project-history/CHANGE_LOG.md` - index this work item.

**Files removed:**

- None

**Implementation:**

- Replaced `.is_(True)` catalog filters with equality against SQLAlchemy's
  `true()` expression. On the active SQL Server dialect, the old form compiled
  to `IsActive IS 1`; the new form compiles to `IsActive = 1`.
- Added a dialect-specific regression test for restaurant, city, and menu-item
  active flags.
- Added seed 003 with 114 selected well-known city locations, including state
  capitals and Chandigarh once as the shared capital city of Punjab and
  Haryana. Each synthetic restaurant has two sample menu items.
- Applied seed 003 to `FoodDelivery_Test` only; rerunning the seed remained
  safe and preserved the expected row counts.

**Alternatives considered:**

- Change pagination or suppress the 500 - rejected because the SQL Server
  error was reproduced in the boolean active-flag predicates.
- Modify seed 002 - rejected because it is already recorded as applied on
  existing databases.
- Add other Union Territory locations - deferred; Chandigarh is included only
  because it is the shared capital city for Punjab and Haryana.

**Validation:**

- The original query failed against the actual SQL Server database with
  `IsActive IS 1`; the corrected query returned rows.
- Authenticated requests for Jaipur returned HTTP 200 from both the Flask API
  and Vite proxy; the response included three restaurants.
- The database seed verification passed for all 28 state capitals and 114
  major-city samples, including on repeat application.
- All three database verification scripts passed against `FoodDelivery_Test`.
- Result: complete

**Tests:**

- `pytest backend/tests/test_catalog.py -q` - 13 passed.
- `pytest -q` - 40 passed.
- `ruff check backend` - passed.
- Black check for changed Python files - passed.
- Prettier check for changed documentation files - passed.

**Commit/push:**

- Commit: not performed
- Push: not performed; the stacked feature branch remains local until PR #1
  merges and the branch is rebased onto `dev`.

**Follow-up:**

- Rebase `feature/restaurant-menu-browsing` onto updated `dev` after PR #1
  merges.
