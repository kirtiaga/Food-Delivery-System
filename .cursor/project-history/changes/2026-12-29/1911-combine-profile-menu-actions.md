## 2026-12-29 19:11 +05:30 - Combine profile icon with account actions

**Status:** complete

**Requested by:** user

**Category:** frontend

**Reason:**
The user asked to combine the header Sign out button with the profile icon. Opening the icon should show the signed-in name, Profile, Change password, and Sign out. The user asked to keep the change local and not update Git, then start the project.

**Files added:**

- `frontend/src/pages/AccountPages.jsx` - signed-in profile and change-password pages
- `frontend/src/pages/ProfileMenu.jsx` - combined header profile menu
- `frontend/src/pages/profile-menu.css` - profile icon, menu, and account page styles
- `frontend/src/ProfileMenu.test.jsx` - profile menu open, close, and sign-out tests
- `backend/tests/test_change_password.py` - change-password API tests
- `.cursor/project-history/changes/2026-12-29/1911-combine-profile-menu-actions.md` - records this change

**Files modified:**

- `frontend/src/App.jsx` - serve profile and change-password pages, including pending riders and city selection
- `frontend/src/pages/HomePage.jsx` - remove the header Sign out button
- `frontend/src/pages/AdminApplicationsPage.jsx` - remove the header Sign out button
- `frontend/src/pages/RestaurantPages.jsx` - remove the header Sign out button
- `frontend/src/pages/CustomerOrdersPage.jsx` - remove the header Sign out button
- `frontend/src/pages/CheckoutPage.jsx` - remove the header Sign out button
- `frontend/src/routeAccess.js` - allow signed-in access to `/profile` and `/change-password`
- `frontend/src/api.js` - add the change-password client call
- `frontend/src/feedback.js` - show a password-changed confirmation
- `frontend/src/App.test.jsx` - open Sign out from the profile menu
- `frontend/src/RouteAccess.test.jsx` - cover the combined menu and account pages
- `frontend/src/DeliveryWorkflow.test.jsx` - open Sign out from the profile menu
- `backend/app/auth.py` - add `POST /api/auth/change-password`
- `README.md` - document the change-password endpoint
- `docs/PROJECT_CONTEXT.md` - document the profile menu and change-password behavior
- `.cursor/project-history/CHANGE_LOG.md` - index this entry
- `.cursor/project-history/DECISIONS.md` - record the combined profile-menu decision

**Files removed:**

- `frontend/src/pages/SignOutButton.jsx` - Sign out now lives in the profile menu

**Implementation:**

- Replaced the separate header Sign out button with one profile icon on signed-in pages.
- Opening the icon shows the user's name, Profile, Change password, and Sign out.
- Profile shows the signed-in name, email, and role.
- Change password requires the current password, stores a new hash, keeps the current session, and ends other sessions for that account.

**Removed or replaced behavior:**

- The standalone header Sign out button is replaced by the profile menu.

**Alternatives considered:**

- Keep Sign out in the header - rejected because the user asked to combine it with the profile icon
- Send Change password through the email reset flow - rejected because a signed-in user should confirm the current password

**Validation:**

- `npx prettier --write` on changed frontend and docs files - passed
- `npx eslint` on changed frontend files - passed with existing ProfileMenu helper export warnings
- `.venv\Scripts\python.exe -m black` and `ruff check` on changed Python files - passed
- `GET http://127.0.0.1:5000/health` - passed with status ok
- `GET http://localhost:5173/` - passed with HTTP 200
- Browser check of register, city selection, home, profile, change password, My orders, and sign out - passed
- Result: passed

**Tests:**

- `npx vitest run --config frontend/vite.config.js frontend/src/ProfileMenu.test.jsx frontend/src/RouteAccess.test.jsx frontend/src/App.test.jsx frontend/src/DeliveryWorkflow.test.jsx` - 94 passed
- `.venv\Scripts\python.exe -m pytest backend/tests/test_change_password.py backend/tests/test_auth.py -q` - 42 passed

**Commit/push:**

- Commit: not performed, user asked to keep the change local
- Push: not performed

**Follow-up:**

- None
