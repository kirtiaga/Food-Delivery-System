## 2026-12-29 19:43 +05:30 - Add dashboard welcome initial

**Status:** complete

**Requested by:** user

**Category:** frontend

**Reason:**
The user clarified that the first-letter welcome belongs on the dashboard, not in the profile menu.

**Files added:**

- `frontend/src/pages/DashboardWelcome.jsx` - dashboard welcome with the user's first letter
- `.cursor/project-history/changes/2026-12-29/1943-add-dashboard-welcome-initial.md` - records this change

**Files modified:**

- `frontend/src/pages/HomePage.jsx` - show the welcome on customer, restaurant, and rider home dashboards
- `frontend/src/pages/AdminApplicationsPage.jsx` - show the welcome on the admin dashboard
- `frontend/src/pages/ProfileMenu.jsx` - keep the first-letter icon and remove the welcome block from the menu
- `frontend/src/pages/profile-menu.css` - remove unused menu welcome styles
- `frontend/src/styles.css` - style the dashboard welcome initial and heading
- `frontend/src/dark-theme.css` - keep the welcome initial readable in dark mode
- `frontend/src/ProfileMenu.test.jsx` - stop expecting a welcome block in the account menu
- `frontend/src/RouteAccess.test.jsx` - assert the customer dashboard welcome and first letter
- `docs/PROJECT_CONTEXT.md` - record that signed-in dashboards show the first-letter welcome
- `.cursor/project-history/CHANGE_LOG.md` - index this work item
- `.cursor/project-history/DECISIONS.md` - record the dashboard placement decision

**Files removed:**

- None

**Implementation:**

- Show a dashboard welcome with the first letter of the signed-in user's name and `Welcome, <name>`.
- Place that welcome under the header on the signed-in home dashboards.
- Keep the profile menu for name, email, role, Change password, and Sign out.
- Keep the first letter on the header profile icon.

**Removed or replaced behavior:**

- The welcome initial inside the profile menu.

**Alternatives considered:**

- Keep the welcome inside the profile menu - rejected because the user asked for it on the dashboard

**Validation:**

- `npx prettier --write` on the changed frontend, docs, and history files
- Result: passed
- `npx eslint` on the changed frontend files
- Result: passed with two existing `react-refresh/only-export-components` warnings in `ProfileMenu.jsx`
- Browser check on `http://localhost:5173/` as the signed-in customer `Profile Menu User`
- Result: passed. The dashboard showed a green `P` initial and `Welcome, Profile Menu User` under the header. The profile menu showed name, email, role, Change password, and Sign out, with no welcome block. Restaurant search for `dosa`, My orders, dark mode, and a 390px-wide layout still worked.

**Tests:**

- `npx vitest run --config frontend/vite.config.js frontend/src/ProfileMenu.test.jsx frontend/src/RouteAccess.test.jsx frontend/src/App.test.jsx`
- Result: passed, 76 tests
- `npx vitest run --config frontend/vite.config.js frontend/src/DeliveryWorkflow.test.jsx`
- Result: passed, 19 tests
- Added `shows the dashboard welcome with the user first letter`

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- None
