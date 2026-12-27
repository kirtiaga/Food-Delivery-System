## 2026-12-26 01:32 +05:30 - Show restaurant rating summaries

**Status:** complete

**Requested by:** User

**Category:** feature, API, frontend, backend, test, documentation

**Reason:** Customers can now leave reviews for delivered orders, but cannot
compare restaurants using the resulting ratings in restaurant discovery.

**Files added:**

- `.cursor/project-history/changes/2026-12-26/0132-restaurant-rating-summary.md` - record this work.

**Files modified:**

- `backend/app/catalog.py` - add average rating and review count to restaurant list results.
- `backend/tests/test_catalog.py` - cover aggregate values, unrated restaurants, and isolation between restaurants.
- `frontend/src/pages/RestaurantPages.jsx` - display rating summaries in restaurant cards.
- `frontend/src/styles.css` - style the rating summary.
- `frontend/src/App.test.jsx` - verify a rating summary is shown in discovery.
- `README.md` and `docs/PROJECT_CONTEXT.md` - document the public aggregate contract.
- `.cursor/project-history/DECISIONS.md` - record the approved aggregate behavior.
- `.cursor/project-history/OPEN_ISSUES.md` - resolve the deferred aggregate follow-up.
- `.cursor/project-history/CHANGE_LOG.md` - index this work.

**Implementation:**

- Branch: `feature/restaurant-rating-summary`, based on
  `feature/customer-order-reviews` (PR #10).
- The customer restaurant-list API adds `averageRating` and `reviewCount`
  from a grouped query over existing `CustomerReviews` rows.
- Corrected the preceding customer-review change-log link to its existing
  `0120-customer-order-reviews.md` history file.
- Average values are returned with two decimal places as strings; restaurants
  without reviews return a null average and count zero.
- Discovery cards show the rating to one decimal place with a correctly
  pluralized review count, or "No reviews yet".
- Review comments stay private and no schema migration is needed.

**Removed or replaced behavior:** None.

**Alternatives considered:**

- Expose only average rating - rejected because customers need review volume to interpret a small sample.
- Expose review comments publicly - rejected to preserve comment privacy and keep this feature limited to aggregate catalog data.
- Add stored aggregate columns or a migration - rejected because the summary can be calculated from the existing reviews table and should remain current without synchronization work.

**Validation:**

- `.venv\Scripts\python.exe -m pytest -p no:cacheprovider backend/tests/test_catalog.py -q` - 14 passed.
- `npm run test -- frontend/src/App.test.jsx` - 22 passed.
- `npm run lint` - passed.
- `npm run build` - passed.
- Ruff check on changed Python files - passed.
- Black formatting check through its Python API on changed Python files - passed.
- Prettier check on changed frontend and documentation files - passed.
- `git diff --check` - passed.
- Read-only catalog request against `FoodDelivery_Test` - passed on SQL Server.

**Tests:** Covers current averages, review counts, restaurant isolation,
unrated API values, rated discovery cards, and the "No reviews yet" state.

**Commit/push:**

- Commit: `df3a61c` (`feat(catalog): show restaurant rating summaries`)
- Push: `origin/feature/restaurant-rating-summary`
- Pull request: [#11](https://github.com/kirtiaga/Food-Delivery-System/pull/11), open against `feature/customer-order-reviews`; wait for the user's approval before merging.

**Follow-up:** None.
