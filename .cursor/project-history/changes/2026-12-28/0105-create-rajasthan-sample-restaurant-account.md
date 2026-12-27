## 2026-12-28 01:05 +05:30 - Create Rajasthan sample restaurant account

**Status:** complete

**Requested by:** user

**Category:** database

**Reason:** The user asked to change the login credentials for State Sample - Rajasthan. The restaurant had no account, and the user supplied credentials to create one.

**Files added:**

- `.cursor/project-history/changes/2026-12-28/0105-create-rajasthan-sample-restaurant-account.md` - record the database change.

**Files modified:**

- `.cursor/project-history/CHANGE_LOG.md` - index this record.

**Files removed:** None

**Implementation:**

- In one serializable transaction in local `FoodDelivery_Test`, created user 54 with the email supplied by the user, role `RESTAURANT`, active status, and `APPROVED` approval status.
- Stored a Werkzeug password hash. Left the optional phone number empty.
- Linked user 54 to existing restaurant 29 as `OWNER` in `dbo.RestaurantUsers`.
- Preserved the restaurant, its menu, orders, and trips. Sent no registration email.

**Removed or replaced behavior:** None. The restaurant previously had no login account.

**Alternatives considered:**

- Register through the public registration form - this would create a separate restaurant and require admin approval and a phone number.

**Validation:**

- Signed in through the running backend at `POST /api/auth/login`: 200, restaurant role.
- `GET /api/auth/me`: 200.
- `GET /api/restaurant/menu`: 200, returned only State Sample - Rajasthan and its two menu items.
- `GET /api/restaurant/orders`: 200, returned one order.
- Signed out the verification session: 200.
- Result: passed.

**Tests:** Manual API verification.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:** None
