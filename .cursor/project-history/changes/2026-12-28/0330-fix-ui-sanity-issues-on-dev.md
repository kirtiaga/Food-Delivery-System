## 2026-12-28 03:30 +05:30 - Fix UI sanity issues on dev

**Status:** complete

**Requested by:** user

**Category:** bug, frontend

**Reason:** The user requested switching the project to `dev`, putting all code directly into `dev` after testing, and resolving the issues found during the UI sanity check.

**Files added:**

- `.cursor/project-history/changes/2026-12-28/0330-fix-ui-sanity-issues-on-dev.md`
- `frontend/src/UiSanity.test.jsx`
- `frontend/src/pages/SignOutButton.jsx`

**Files modified:**

- `.cursor/skills/branch-naming/SKILL.md`
- `.cursor/skills/mandatory-skill/SKILL.md`
- `README.md`
- `docs/PROJECT_CONTEXT.md`
- `frontend/src/ActionPopups.test.jsx`
- `frontend/src/App.test.jsx`
- `frontend/src/PreparedOrders.test.jsx`
- `frontend/src/RouteAccess.test.jsx`
- `frontend/src/Verification.test.jsx`
- `frontend/src/account-features.css`
- `frontend/src/feedback.js`
- `frontend/src/orderStatus.js`
- `frontend/src/pages/ActionPopups.jsx`
- `frontend/src/pages/AuthPages.jsx`
- `frontend/src/pages/CheckoutPage.jsx`
- `frontend/src/pages/CustomerOrdersPage.jsx`
- `frontend/src/pages/HistoryPanel.jsx`
- `frontend/src/pages/RestaurantBatches.jsx`
- `frontend/src/pages/RestaurantOrdersWorkspace.jsx`
- `frontend/src/pages/RestaurantPages.jsx`
- `frontend/src/pages/RiderWorkspace.jsx`
- `frontend/src/pages/action-popups.css`
- `frontend/src/pages/order-menu-ui.css`
- `frontend/src/styles.css`
- `.cursor/project-history/CHANGE_LOG.md`
- `.cursor/project-history/DECISIONS.md`

**Files removed:** None

**Implementation:**

- Switched the main project folder to `dev`. Preserved previous line-ending-only changes in a Git stash and a temporary backup.
- Added spacing below the customer home header, expanded the search form across its container, and aligned the restaurant menu workspace.
- Made the rider location diagram span the available width.
- Moved action popups to the bottom, combined repeated identical messages, and cleared previous messages on sign-out.
- Replaced internal order, delivery, trip, and payment labels with readable text and improved mobile order-number layout.
- Added cart, orders, and sign-out navigation to customer pages.
- Show signed-in users a dedicated page for unknown or restricted URLs, retaining the option to sign in with another account.
- Recorded the new workflow to implement and publish tested changes directly on `dev`.

**Removed or replaced behavior:** The default feature-branch workflow was replaced by direct work on `dev`. API contracts and database schema are unchanged.

**Alternatives considered:** Continuing in a separate feature worktree was rejected because the user explicitly requested the `dev` branch. Shortening order numbers was rejected to preserve the full reference used by customers, restaurants, and riders.

**Validation:**

- Prettier check, ESLint, and production build: passed.
- `npm test`: passed, 178 tests in 16 files. An earlier checkout retry test timed out under load and passed on rerun.
- Backend pytest: passed, 353 tests passed and 31 skipped.
- Browser checks on the main project folder running `dev`, using the isolated `FoodDelivery_CI_Upgrade` database: passed for customer search, cart, address, Express order, restaurant preparation, rider pickup and cash delivery, customer review, Saver order cancellation, unknown and restricted pages, admin review, dark mode, and sign-out.
- Viewports checked: 1440px desktop, 768px tablet, 390px and 320px mobile.

**Tests:**

- Added `frontend/src/UiSanity.test.jsx` for readable labels and popup behavior.
- Added navigation and sign-out tests to `frontend/src/RouteAccess.test.jsx`.
- Updated existing tests for the new labels and access pages.

**Commit/push:**

- Commit: this change is committed directly on `dev`.
- Push: `origin/dev`, as requested by the user.

**Follow-up:**

- Live Stripe payments, Google Maps, and email delivery still require verification with configured services.
