## 2026-12-28 00:23 +05:30 - Delete requested restaurant account

**Status:** complete

**Requested by:** user

**Category:** database

**Reason:**
The user requested deletion of the account associated with a specified email address and confirmed deletion of that account together with its restaurant, menu items, order, and delivery trip.

**Files added:**

- `.cursor/project-history/changes/2026-12-28/0023-delete-requested-restaurant-account.md` - record the database deletion

**Files modified:**

- `.cursor/project-history/CHANGE_LOG.md` - index this record

**Files removed:**

- None

**Implementation:**

- In one serializable transaction in local `FoodDelivery_Test`, deleted restaurant user 29, its ownership link, restaurant 6 (Punjabi Rasoi), two menu items, order 35, its order item, pending COD payment, status history, trip 11, and the trip-order link. Total: 11 rows.
- Preserved the customer who placed the order and that customer's address.

**Removed or replaced behavior:**

- Removed the account and restaurant data listed above at the user's request. Application behavior is unchanged.

**Alternatives considered:**

- Delete only the account and retain the restaurant - the user selected full deletion.

**Validation:**

- Transaction checked the target identities and dependent row counts before deletion and verified each deleted row count.
- Subsequent queries confirmed that all targeted rows were removed, no user with the requested email remains, and the customer and address still exist.
- Result: passed
- A backup verification attempt failed because SQL Server could not find the backup file. The deletion proceeded without a verified backup, as explicitly confirmed by the user.

**Tests:**

- Manual read-only SQL verification after the transaction.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- None
