## 2026-12-26 02:57 +05:30 - Fix customer experience review findings

**Status:** complete

**Requested by:** User

**Category:** bug, frontend, test, documentation

**Reason:** The project QA review found stale-data, pagination, menu/cart
coupling, cart-switching, and accessible-control issues across the customer,
restaurant, rider, and admin screens.

**Files added:**

- `.cursor/project-history/changes/2026-12-26/0257-qa-customer-experience-fixes.md` - record the fixes and validation.

**Files modified:**

- `frontend/src/pages/AdminApplicationsPage.jsx` - keep pending-application pagination aligned when decisions remove rows.
- `frontend/src/pages/RestaurantPages.jsx` - load menu and cart independently and label item quantity controls clearly.
- `frontend/src/App.jsx` - preserve loaded orders during transient failures and ignore stale polling responses.
- `frontend/src/App.test.jsx` - cover the reviewed user-facing regressions.
- `.cursor/project-history/OPEN_ISSUES.md` - track review findings through validation.
- `.cursor/project-history/CHANGE_LOG.md` - index this work.

**Implementation:** Pending.

**Removed or replaced behavior:** Menu display no longer depends on a
successful cart request. Existing loaded order information is retained when a
refresh fails. Older overlapping responses no longer overwrite newer data.

**Alternatives considered:** Separate menu and cart loading so customers can
still browse when cart retrieval is temporarily unavailable. Keep a cart retry
action and disable add-to-cart until the cart state is known.

**Validation:** Frontend Vitest suite passed (27 tests); production Vite build
passed; ESLint and Prettier checks passed. `git diff --check` reported no
whitespace errors (Git also emitted a permission warning while probing the
existing `.pytest_cache` directory).

**Tests:** Added regression coverage for pagination after an admin decision,
menu display and cart retry after a cart API failure, retaining order details
after refresh errors, ignoring older overlapping order responses, and clearing
the cart from checkout. Menu and checkout tests verify item-specific quantity
labels.

**Commit/push:**

- Commit: `ec7dce7` - fix(frontend): resolve customer experience QA findings
- Push: `origin/bugfix/qa-customer-experience`
- Pull request: [#12](https://github.com/kirtiaga/Food-Delivery-System/pull/12)
  targeting `feature/restaurant-rating-summary`; open and awaiting review.

**Follow-up:** Wait for review and approval. Do not merge until approved.
