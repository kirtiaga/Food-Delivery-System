## 2026-12-27 14:53 +05:30 - Fix registration test race

**Status:** complete

**Requested by:** user

**Category:** test

**Reason:**
The frontend CI job for PR #14 failed in the customer registration test. The test returned 401 for the restaurant catalog request, which could expire the new session before the assertion ran.

**Files added:** None

**Files modified:**
- `frontend/src/App.test.jsx` - returns an empty restaurant catalog after registration and waits for catalog loading to finish.

**Files removed:** None

**Implementation:**
- Made the registration test use a successful catalog response, matching normal behavior for a newly registered customer.

**Removed or replaced behavior:**
- The registration test no longer depends on checking the page before an unauthorized catalog response arrives.

**Alternatives considered:**
- Rerunning CI without a change - rejected because the race would remain.

**Validation:**
- PR #14 initial CI: backend and SQL Server passed; frontend failed one test.
- Local `npm test -- --pool=threads --maxWorkers=1`: passed, 54 tests.
- ESLint, Prettier, and `npm run build`: passed.

**Tests:**
- Updated `registers a customer account and opens the authenticated page`.

**Commit/push:**
- Commit: included with this change on `feature/remaining-product-improvements`
- Push: planned to `origin/feature/remaining-product-improvements`

**Follow-up:** None
