## 2026-12-20 01:57 +05:30 - Implement SQL Server schema and demo data

**Status:** completed

**Requested by:** User

**Category:** database

**Reason:**
Implement the approved conceptual ERD as SQL Server tables and load a small
linked demo dataset into the isolated `FoodDelivery_Test` database.

**Files added:**

- `database/migrations/001_initial_schema.sql` - initial SQL Server schema
- `database/migrations/002_trip_membership_guard.sql` - trip membership trigger
- `database/seeds/001_demo_data.sql` - linked, non-production sample records
- `database/tests/001_schema_constraints.sql` - focused SQL Server constraint checks
- `database/README.md` - apply order and safety notes
- `.cursor/project-history/changes/2026-12-20/0157-implement-database-schema-and-demo-data.md` - records this work

**Files modified:**

- `.cursor/project-history/CHANGE_LOG.md` - index this work
- `.cursor/project-history/DECISIONS.md` - record the approved initial schema approach
- `.cursor/project-history/OPEN_ISSUES.md` - track future application-side Saver matching
- `docs/food-delivery-database-design.svg` - align the ERD with implemented columns and schema metadata

**Implementation:**

- Added a versioned SQL Server schema with 14 domain tables, keys, constraints,
  indexes, computed totals, and order-time address/item snapshots.
- Added trip membership constraints and a trigger enforcing the four-order
  Saver limit, one-order Express limit, and rejection of expired or closed trips.
- Seeded linked demo records into `FoodDelivery_Test`: 4 cities, 9 users, 5
  addresses, 4 restaurants, 4 restaurant-user assignments, 2 rider profiles,
  5 menu items, 6 trips, 9 orders, 9 trip-order links, 9 order items, 9
  payments, 33 order-status-history rows, and 4 reviews.
- Updated the ERD and recorded remaining application-side Saver matching work.

**Removed or replaced behavior:**

- None

**Alternatives considered:**

- Manual SSMS-only changes were rejected because they are not reproducible or
  source-controlled.
- Seeding `FoodDelivery_Prod` was rejected to keep demo data isolated.
- PostgreSQL and MySQL were rejected; the project uses Microsoft SQL Server.

**Validation:**

- Applied both migrations and the demo seed to `FoodDelivery_Test`; reruns are
  guarded by migration and seed history.
- Confirmed `FoodDelivery_Prod` was not modified.
- Saver sample drops in the full trip are within 300 meters of its anchor; the
  separate Saver sample is outside that radius.
- The ERD parses as valid SVG XML.
- Saver matching by restaurant, distance, and the 10-minute window, plus
  concurrent batch serialization, remain application-service work.

**Tests:**

- `database/tests/001_schema_constraints.sql` passed, including expected table
  counts, payment/fee checks, Saver distance checks, invalid role and price
  rejection, trip capacity, and same-restaurant membership.
- Prettier formatting check passed for the four updated Markdown files.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- Implement Python-side Saver matching and transactional concurrency handling,
  with radius/time boundary and concurrency tests.
