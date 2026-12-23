## 2026-12-24 00:02 +05:30 - Hide technical order request errors

**Status:** complete

**Requested by:** User

**Category:** bug, frontend

**Reason:**
The restaurant workspace exposed the raw HTTP status and backend restart
instructions in its order error panel. That technical detail is not useful to
restaurant staff.

**Files added:**

- `.cursor/project-history/changes/2026-12-24/0002-hide-technical-order-errors.md`
  - record this UI correction.

**Files modified:**

- `frontend/src/App.jsx` - use brief customer-facing load and update errors;
  retain the retry action and avoid showing a false empty-order state.
- `.cursor/project-history/CHANGE_LOG.md` - index this correction.

**Files removed:**

- None

**Implementation:**

- Hide raw HTTP status and Flask restart guidance from the restaurant UI.
- Keep an actionable retry state when orders cannot be fetched.
- Show a concise message if an order status update fails.

**Removed or replaced behavior:**

- Replaced raw request error details with short user-facing messages.

**Alternatives considered:**

- Hide all failure feedback - rejected because users still need to know why
  orders are absent and how to retry.

**Validation:**

- Prettier - passed.
- `git diff --check` - passed.
- API diagnosis: current source registers `GET /api/restaurant/orders`; the
  screenshot's 404 indicates the responding Flask process does not have this
  route loaded, commonly because it has not been restarted.
- Result: complete; backend process reload remains necessary to clear the 404.

**Tests:**

- Not added or run in this pass.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- Restart Flask to load the restaurant operations blueprint.
