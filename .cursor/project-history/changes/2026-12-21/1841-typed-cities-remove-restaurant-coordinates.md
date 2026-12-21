## 2026-12-21 18:41 +05:30 - Use typed restaurant cities and remove restaurant coordinates

**Status:** complete

**Requested by:** User

**Category:** feature, database, API, frontend, backend, test, documentation

**Reason:**
Make restaurant city entry typeable, create new Indian city records from
applications, and remove restaurant latitude/longitude from the entire
restaurant application and persistence flow.

**Files added:**

- `database/migrations/004_remove_restaurant_coordinates.sql` - remove the
  restaurant coordinate constraints and columns.

**Files modified:**

- `.cursor/project-history/CHANGE_LOG.md` and `DECISIONS.md` - index and record
  the approved behavior.
- `docs/PROJECT_CONTEXT.md` and `README.md` - document the typed city and
  coordinate policy.
- `backend/app/auth.py`, `models.py`, and `backend/tests/test_auth.py` - create
  Indian cities from typed names and remove restaurant coordinates from the
  API and persistence model.
- `frontend/src/App.jsx`, `api.js`, `App.test.jsx`, and
  `frontend/src/styles.css` - use text fields and remove coordinate inputs and
  review details.
- `database/migrations/`, `database/seeds/001_demo_data.sql`,
  `database/tests/001_schema_constraints.sql`, and
  `docs/food-delivery-database-design.svg` - align the physical schema, seed,
  checks, and diagram.

**Files removed:**

- None

**Implementation:**

- Restaurant signup accepts typed city and state/province values. New city
  records use country code `IN`.
- Restaurant latitude/longitude are removed from signup, admin review, API
  payloads, ORM mapping, SQL Server schema, seed, and ERD.
- Customer address, order drop, and trip anchor coordinates remain.

**Removed or replaced behavior:**

- The restaurant city dropdown/API is replaced with text entry and server-side
  city lookup/creation.
- Restaurant coordinate capture and storage are removed; this does not remove
  customer delivery or trip-batching coordinates.

**Alternatives considered:**

- Keep an existing-city dropdown - rejected at the user's request.
- Preserve restaurant coordinates in the database - rejected at the user's
  request.
- Remove all delivery coordinates - rejected because they remain required by
  customer delivery and batching rules.

**Validation:**

- 27 backend tests and 10 frontend tests passed.
- Ruff, Black, ESLint, Prettier, and the Vite production build passed.
- SQL Server migration 004 applied and passed schema checks and an idempotency
  check on `FoodDelivery_Test` only.
- SQL Server-backed restaurant signup, automatic city creation, admin approval,
  and owner login passed; temporary test records were cleaned up.
- Backend health returned 200 and the frontend returned 200.
- Result: passed.

**Tests:**

- Added coverage for existing/new typed cities, inactive-city rejection,
  failed-application cleanup, and restaurant API output without coordinates.
- UI tests verify typed city/state fields and no coordinate inputs.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- None
