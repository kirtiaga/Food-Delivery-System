## 2026-12-28 18:29 +05:30 - Remove Open another account button

**Status:** complete

**Requested by:** user

**Category:** removal

**Reason:** The user said the Open another account button is not required.

**Files added:**

- `.cursor/project-history/changes/2026-12-28/1829-remove-open-another-account.md` - records this removal.

**Files modified:**

- `frontend/src/App.jsx`, `frontend/src/pages/AdminApplicationsPage.jsx`, `frontend/src/pages/CheckoutPage.jsx`, `frontend/src/pages/CustomerOrdersPage.jsx`, `frontend/src/pages/HomePage.jsx`, `frontend/src/pages/RestaurantPages.jsx` - removed the button from every signed-in page.
- `frontend/src/styles.css` - removed the button's styles.
- `frontend/src/tabSession.js` - removed the `new-session` handling used only by the button.
- `frontend/src/tabSession.test.js`, `frontend/src/RouteAccess.test.jsx` - updated tests.
- `docs/PROJECT_CONTEXT.md` - removed the mention of opening another account from the interface.
- `.cursor/project-history/CHANGE_LOG.md`, `.cursor/project-history/DECISIONS.md` - indexed the change and recorded the decision.

**Files removed:**

- `frontend/src/pages/NewAccountTab.jsx` - the button component is no longer used.

**Implementation:**

- Removed Open another account from the customer, restaurant, rider, admin, rider verification, and city selection pages.
- Kept independent browser tab sessions, including session restoration on reload and separate sessions for duplicated tabs.

**Removed or replaced behavior:**

- The Open another account button and its `/login?new-session=1` handling no longer exist.

**Alternatives considered:**

- Removing independent tab sessions entirely - rejected because the user asked only to remove the button.

**Validation:**

- Prettier check for frontend sources and `docs/PROJECT_CONTEXT.md`: passed.
- `npm run lint`: passed.
- `npm test`: passed, 187 tests in 16 files.
- `npm run build`: passed.
- Browser check on `dev` with the isolated `FoodDelivery_CI_Upgrade` database: passed for city selection, customer home, menu, checkout, orders, restaurant, rider, and admin. Reload kept the session, and the theme toggle and Sign out still worked.
- Backend tests: not run because no backend code changed.

**Tests:**

- Added header checks in `frontend/src/RouteAccess.test.jsx` for each signed-in page.
- Removed the obsolete `new-session` test from `frontend/src/tabSession.test.js`.

**Commit/push:**

- Commit: committed directly on `dev`.
- Push: `origin/dev` under the direct-to-`dev` workflow.

**Follow-up:**

- None
