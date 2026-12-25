## 2026-12-22 14:43 +05:30 - Implement customer addresses and ordering

**Status:** in progress

**Requested by:** User

**Category:** feature, database, API, backend, frontend, test, documentation

**Reason:**
Customers can browse restaurants and menus but cannot save delivery addresses,
manage a cart, or place orders. Implement the next customer ordering journey
using the existing SQL Server order schema and approved delivery rules.

**Files added:**

- `database/migrations/005_customer_carts.sql` - create persistent
  customer-cart tables and record the migration.
- `backend/app/ordering.py` - customer address, cart, and order API routes.
- `backend/tests/test_ordering.py` - API, validation, ownership, totals, and
  delivery workflow tests.
- `.cursor/project-history/changes/2026-12-22/1443-customer-address-cart-ordering.md`
  - track the implementation and validation.

**Files modified:**

- `.cursor/project-history/DECISIONS.md` - record approved location,
  cart-persistence, and city-first quantity-control decisions.
- `.cursor/project-history/CHANGE_LOG.md` - index this work item.
- `backend/app/models.py` - map customer addresses, carts, orders, items,
  payments, and delivery trips needed for placement.
- `backend/app/__init__.py` - register customer-ordering routes.
- `database/README.md` - document migration 005 and ordering API behavior.
- `frontend/src/api.js` - add customer-address, cart, and order API calls.
- `frontend/src/App.jsx` - add persistent cart access, address management,
  geolocation capture, city-first customer flow, quantity controls, and
  customer checkout/order confirmation screens.
- `frontend/src/App.test.jsx` - cover city-first entry and cart quantity
  controls alongside the existing customer catalog screens.
- `frontend/src/styles.css` - style the ordering screens, city prompt, and
  quantity controls.
- `README.md` - document the new API routes and ordering behavior.

## UI update — city-first ordering and quantity controls

Customer sessions now require a city choice before opening customer screens.
Restaurant discovery starts filtered to that city, and customers can change
the city from the home or menu header. Checkout uses the chosen city for new
delivery addresses. Menu items already in the cart and checkout lines use
plus/minus quantity controls rather than quantity dropdowns.

## Quantity display fix

The checkout row's generic direct-child grid rule overrode the stepper's flex
layout, stacking its count and plus control vertically inside a clipped
container. Narrowed the grid rule to item details and kept the stepper in a
fixed-width horizontal flex layout. Removed the separate checkout Remove
button; decrementing quantity 1 now removes that item from the cart. Moved
address entry behind an Add address button in checkout while keeping saved
address selection visible; saving a new address selects it for the order.

## Implementation update — customer UI and API wiring

The customer-facing flow is now connected to the address, cart, and order
endpoints: menu items can be added to the persistent cart, and checkout can
update/remove cart lines, save a delivery address with browser geolocation,
select Express or Saver delivery, and place a COD order. The order confirmation
shows the server response. README and database setup guidance now describe the
ordering endpoints and migration prerequisite. The stale Flask process was
restarted, and migration 005 was applied to `FoodDelivery_Test`.

**Files removed:**

- None

**Implementation:**

- Planned: one active persistent cart per customer, limited to a single
  restaurant per order.
- Planned: browser geolocation captures delivery coordinates without exposing
  coordinate inputs or sending addresses to third-party services.
- Planned: server-side validation of address ownership, restaurant/menu
  availability, quantities, prices, delivery fee, COD payment, and totals.
- Planned: create order snapshots, payment, history, and Express/Saver trip
  membership atomically; preserve approved Saver batching rules.

**Removed or replaced behavior:**

- None

**Alternatives considered:**

- Keep the cart in browser-only state - rejected because the user chose
  persistence and project guidance requires durable application state.
- Ask customers to type coordinates - rejected because the user chose browser
  geolocation and previously requested not to show coordinate fields.
- Send addresses to an external geocoding service - rejected because browser
  geolocation avoids sending delivery addresses to a third party.

**Validation:**

- `git diff --check` - passed.
- Applied `database/migrations/005_customer_carts.sql` to `FoodDelivery_Test` -
  passed; the script reported migration 5 created the persistent cart tables.
- `GET /health` on Flask - HTTP 200, SQL Server check passed.
- Unauthenticated `GET /api/customer/cart` - HTTP 401, confirming the route is
  registered and protected.
- `GET /src/App.jsx` from Vite - HTTP 200; city prompt and plus/minus controls
  are served by the running frontend.
- `GET /src/styles.css` from Vite - HTTP 200; checkout stepper layout override
  is served by the running frontend.
- `.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` - 58 passed.
- `npm test` - 19 passed.
- `npm run build` - passed.
- Targeted ESLint on `App.jsx`, `App.test.jsx`, and `api.js` - passed.
- Targeted Prettier check on changed frontend and documentation files - passed.
- Targeted Ruff and Black checks on `ordering.py` and `test_ordering.py` -
  passed.
- SQL Server migration 005 verification script - passed against
  `FoodDelivery_Test`.
- `git diff --check` - passed.
- Result: local checks passed; SQL-backed order placement was not exercised
  end to end.

**Tests:**

- Backend tests cover authenticated customer address/cart/order behavior,
  validation, ownership, authoritative totals, and Saver batching boundaries.
- Frontend tests cover the city prompt and quantity stepper behavior; browser
  geolocation permission interaction is not automated.

**Commit/push:**

- Commit: `23e69a1` - `feat(ordering): add customer address and checkout flow`
- Push: pushed to `origin/feature/customer-ordering`.
- PR: [#3](https://github.com/kirtiaga/Food-Delivery-System/pull/3), open
  against `feature/restaurant-menu-browsing`.

**Follow-up:**

- Open this stacked PR against `feature/restaurant-menu-browsing`; rebase it
  onto updated `dev` after PR #1 and PR #2 merge.
- SQL-backed order placement was not exercised end to end.
