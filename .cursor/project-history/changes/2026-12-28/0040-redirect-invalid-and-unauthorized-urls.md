## 2026-12-28 00:40 +05:30 - Redirect invalid and unauthorized URLs

**Status:** complete

**Requested by:** user

**Category:** feature

**Reason:**
The user requested that unknown URLs and URLs the current user cannot access redirect to the login page.

**Files added:**

- `frontend/src/routeAccess.js` - central list of public and role-restricted routes
- `frontend/src/RouteAccess.test.jsx` - route access regression tests
- `.cursor/project-history/changes/2026-12-28/0040-redirect-invalid-and-unauthorized-urls.md` - record this change

**Files modified:**

- `frontend/src/App.jsx` - check routes before rendering pages, city selection, or rider verification
- `frontend/src/pages/AuthPages.jsx` - keep redirected users on the login page and explain the redirect
- `frontend/src/pages/CheckoutPage.jsx`, `frontend/src/pages/CustomerOrdersPage.jsx`, `frontend/src/pages/RestaurantPages.jsx` - align page-level role redirects
- `frontend/src/App.test.jsx`, `frontend/src/Verification.test.jsx` - update existing redirect expectations
- `docs/PROJECT_CONTEXT.md` - document URL access behavior
- `.cursor/project-history/DECISIONS.md` - record the decision
- `.cursor/project-history/CHANGE_LOG.md` - index this record

**Files removed:**

- None

**Implementation:**

- Implemented on the current `feature/flexible-delivery-addresses` branch to preserve existing uncommitted work.
- After the session loads, unknown URLs, non-numeric restaurant and order IDs, signed-out protected-page visits, and unauthorized role access redirect to `/login`.
- Login, registration, and password recovery remain public.
- Redirected signed-in users see the login page, remain signed in, and can return home or sign in with another account.

**Removed or replaced behavior:**

- Unknown URLs previously redirected to `/`. Signed-in users opening a page forbidden to their role were also redirected to `/`.
- Customer city selection and pending rider verification previously appeared before unknown URLs were checked.

**Alternatives considered:**

- Automatically sign out redirected users - rejected because a mistyped URL should not end the session.

**Validation:**

- `npm test`
- Result: failed - 146 passed, 1 failed. All routing tests passed. The unrelated DeliveryWorkflow test "creates an address in the restaurant city and edits and deletes addresses" failed because two "Edit Friend address" buttons were present.
- ESLint on changed frontend files
- Result: passed
- Prettier on new files and changed authentication and test files
- Result: passed
- `npm run build`
- Result: passed
- Browser: the local app redirected a signed-out unknown URL and a signed-out checkout URL to login; the public forgot-password page remained accessible. A temporary preview with simulated users verified forbidden and unknown URL redirects, returning to the administrator home page, and opening the customer home page.
- Result: passed
- Live signed-in browser verification was not run because local sign-in was rate limited.

**Tests:**

- Added `frontend/src/RouteAccess.test.jsx`; updated `frontend/src/App.test.jsx` and `frontend/src/Verification.test.jsx`.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- Resolve the unrelated duplicate address test failure in the existing checkout work.
