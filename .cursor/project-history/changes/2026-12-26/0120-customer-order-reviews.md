# 2026-12-26 01:20 +05:30 - Add delivered customer order reviews

**Status:** complete

**Requested by:** User

**Category:** feature, backend, API, frontend, database, test, documentation

**Reason:** The SQL Server schema already contained `CustomerReviews`, but the
application had no model, API, or customer UI for the feature. The ERD also
requires review eligibility to be enforced by the service layer.

**Files added:**

- `frontend/src/pages/CustomerOrderReviewForm.jsx` - accessible rating and
  optional-comment form, including retry and submitted-review states.
- `.cursor/project-history/changes/2026-12-26/0120-customer-order-reviews.md` -
  detailed task record.

**Files modified:**

- `backend/app/models.py` - map `CustomerReviews` and align the composite order
  uniqueness constraint with SQL Server.
- `backend/app/customer_orders.py` - create one review only for an owned,
  delivered order; include saved reviews in order responses.
- `backend/tests/test_ordering.py` - cover ownership, lifecycle, validation,
  duplicate submission, and persistence.
- `frontend/src/api.js` - add the review API call.
- `frontend/src/App.jsx` - show review UI on delivered order details.
- `frontend/src/App.test.jsx` - cover retry and successful review submission.
- `frontend/src/styles.css` - style the review form and summary.
- `README.md`, `docs/PROJECT_CONTEXT.md`, `database/README.md` - document the
  API, delivered-order eligibility, and existing schema.
- `.cursor/project-history/DECISIONS.md` - record review eligibility and scope.
- `.cursor/project-history/OPEN_ISSUES.md` - mark customer order reviews
  complete.
- `.cursor/project-history/CHANGE_LOG.md` - index this work.

**Implementation:**

- Branch: `feature/customer-order-reviews`, based on
  `feature/refresh-token-rotation` (PR #9).
- Reuse the existing SQL Server table; no database migration is needed.
- Customers can submit one rating from 1 through 5 and an optional comment up
  to 1000 SQL Server UTF-16 code units after their order is `DELIVERED`.
- Lock the owned order while checking status and creating the review. The
  unique order constraint is the final duplicate-submission guard.
- Return the saved review in the customer's order list and detail responses.

**Removed or replaced behavior:** None

**Alternatives considered:**

- Allow reviews before delivery - rejected because the customer has not yet
  received the order.
- Allow multiple reviews or edits - rejected because the existing SQL Server
  unique-order constraint permits one review per order.
- Add public restaurant rating aggregates - deferred because the catalog API
  does not define rating or aggregation behavior.

**Validation:**

- `.venv\Scripts\python.exe -m pytest -p no:cacheprovider backend/tests/test_ordering.py -q` - 32 passed.
- `npm run test -- frontend/src/App.test.jsx` - 22 passed.
- `npm run lint` - passed.
- `npm run build` - passed.
- Prettier checks for changed frontend and documentation files - passed.
- Ruff check for changed backend files - passed.
- Black formatting check through its Python API for the three changed Python files - passed.
- `git diff --check` - passed.
- SQL-backed review create/read check against `FoodDelivery_Test` - passed; the
  temporary user, order, and review records were removed and verified absent.

**Tests:** Covers successful review, replay/duplicate review, un-delivered
order, another customer's order, non-customer role, invalid ratings, comment
type and length, Unicode length boundary, frontend save retry, and saved-review
display.

**Commit/push:**

- Commit: `c3807b6` (`feat(orders): add customer order reviews`)
- Push: `origin/feature/customer-order-reviews` at `c3807b6`
- Pull request: [#10](https://github.com/kirtiaga/Food-Delivery-System/pull/10), open against `feature/refresh-token-rotation`;
  wait for the user's approval before merging.

**Follow-up:** Public restaurant rating aggregates remain outside the defined
catalog contract.
