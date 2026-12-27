## 2026-12-28 01:28 +05:30 - Independent login sessions per tab

**Status:** complete

**Requested by:** user

**Category:** feature

**Reason:**
The user wants to sign in to different accounts in different browser tabs at the same time to demonstrate the application.

**Files added:**

- `backend/app/tab_sessions.py` - map tab-specific cookies to the existing JWT authentication.
- `backend/tests/test_tab_sessions.py` - backend isolation, refresh, logout, CSRF, and migration tests.
- `frontend/src/tabSession.js` - create and preserve a separate identifier for each tab.
- `frontend/src/tabSession.test.js` - frontend tests for tab identifiers, reloads, and duplicate tabs.
- `frontend/src/pages/NewAccountTab.jsx` - link that opens a new tab for another account.

**Files modified:**

- `backend/app/__init__.py` - install tab-session middleware.
- `backend/app/auth.py` - migrate an existing shared session when its tab reloads.
- `frontend/src/api.js` - send requests, CSRF tokens, and refresh locks for the current tab.
- `frontend/src/main.jsx` - initialize the tab session before rendering.
- `frontend/src/App.jsx`, `frontend/src/pages/AdminApplicationsPage.jsx`, `frontend/src/pages/CheckoutPage.jsx`, `frontend/src/pages/CustomerOrdersPage.jsx`, `frontend/src/pages/HomePage.jsx`, `frontend/src/pages/RestaurantPages.jsx` - show Open another account.
- `frontend/src/pages/AuthPages.jsx` - explain that sign-in applies to the current tab.
- `frontend/src/styles.css` - style the new account link.
- `docs/PROJECT_CONTEXT.md`, `.cursor/project-history/DECISIONS.md`, `.cursor/project-history/CHANGE_LOG.md` - document the behavior.

**Files removed:**

- Temporary `frontend/vite.tabs-test.js`, removed after isolated browser testing.

**Implementation:**

- Each tab stores only a random identifier in session storage. JWTs remain in HttpOnly, SameSite=Lax cookies.
- Tab requests use `/api/tabs/<id>/...`. Token cookies are scoped to that path, so the browser sends only the current tab's tokens.
- Web Locks detect duplicated tabs that copied session storage and assign the duplicate a new identifier.
- Requests without a tab path retain the previous API behavior.
- Reloading a tab that still has a legacy shared session moves that session into the tab.
- Restarted the local backend on port 5000.

**Removed or replaced behavior:**

- All tabs in the same browser previously shared one login session.

**Alternatives considered:**

- Store tokens in session storage - rejected because JavaScript could read the tokens.
- Keep new tabs signed in to a shared account - rejected because opening a new tab should allow signing in as another user.

**Validation:**

- `.\.venv\Scripts\python.exe -m pytest backend/tests/test_tab_sessions.py backend/tests/test_auth.py -q`: passed, 42 tests.
- `npm test -- frontend/src/tabSession.test.js frontend/src/api.test.js frontend/src/App.test.jsx frontend/src/RouteAccess.test.jsx`: passed, 61 tests.
- Black, Ruff, Prettier, and ESLint on changed files: passed.
- `npm run build`: passed.
- Chrome with an isolated SQLite backend: signed in as customer, restaurant, and admin in three tabs; reloaded and refreshed sessions; signed out the restaurant while the other tabs remained signed in; migrated a legacy session; checked mobile layout. Passed.
- IDE browser: clicking Open another account opened a separate login tab. Passed.

**Tests:**

- Added four backend tests and four frontend tests.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- Closed tabs leave their cookies until expiration or logout. Token cookies are sent only for their own tab; small CSRF cookies from closed tabs can remain until they expire.
