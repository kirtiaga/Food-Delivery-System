## 2026-12-23 23:53 +05:30 - Add restaurant order demo data

**Status:** complete

**Requested by:** User

**Category:** bug, database, API, documentation

**Reason:**
The restaurant workspace returned HTTP 404 because the running Flask process
does not yet have the new route registered. Existing demo data also has active
orders for only two of the four restaurant memberships, leaving two restaurant
workspaces empty.

**Files added:**

- `database/seeds/004_restaurant_incoming_orders.sql` - add one repeatable,
  incoming Express order for each active restaurant membership with a
  same-city customer address, adding a demo menu item when needed.
- `.cursor/project-history/changes/2026-12-23/2353-restaurant-order-demo-data.md`
  - record this follow-up.

**Files modified:**

- `database/README.md` - document the new demo seed and run command.
- `README.md` - explain the 404 restart and demo-seed steps.
- `frontend/src/App.jsx` - show an actionable retry state instead of an empty
  state when the order request fails.
- `.cursor/project-history/CHANGE_LOG.md` - index this follow-up.

**Files removed:**

- None

**Implementation:**

- Planned: use the `/api/restaurant/orders` route already registered by the
  current Flask app; the local Flask process must be restarted to load it.
- Seed one PLACED order per active restaurant membership and create its
  item, pending COD payment, closed Express trip, trip membership, and initial
  status history. Add a basic demo menu item if the restaurant has none.
- Keep the seed idempotent and scoped to the development/test
  database workflow.

**Removed or replaced behavior:**

- None

**Alternatives considered:**

- Return fake orders from the API - rejected because this would bypass the
  persisted order workflow.
- Edit only the original seed - rejected because existing databases mark it
  applied and will skip it.

**Validation:**

- `git diff --check` - passed.
- Prettier on the changed frontend and documentation files - passed.
- `sqlcmd -S ITT-KRITI-A\SQLEXPRESS -E -d FoodDelivery_Test -b -i database\seeds\004_restaurant_incoming_orders.sql` - passed; seeded five restaurant accounts.
- Result: complete; seed applied to `FoodDelivery_Test`.

**Tests:**

- Not added or run in this pass.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- None
