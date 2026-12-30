## 2026-12-30 21:11 +05:30 - Resolve PR 24 review comments

**Status:** complete

**Requested by:** user

**Category:** PR feedback

**Reason:**
The user asked to fix, commit, reply to, and resolve the review comments on pull request 24.

**Files added:**

- `frontend/src/password.js` - shared password length limits and message
- `.cursor/project-history/changes/2026-12-30/2111-resolve-pr24-review-comments.md` - records this change

**Files modified:**

- `backend/app/auth.py` - cancel unused reset links and share the password rule
- `backend/app/password_reset.py` - use the shared password rule
- `backend/tests/test_change_password.py` - cover cancelled reset links
- `frontend/src/pages/AccountPages.jsx` - remove the unused profile page and share password limits
- `frontend/src/pages/ProfileMenu.jsx` - disclosure panel, `getDisplayName`, and `getProfileInitial`
- `frontend/src/pages/DashboardWelcome.jsx` - use the shared display name
- `frontend/src/pages/AuthPages.jsx` and `frontend/src/pages/PasswordResetPages.jsx` - shared password limits
- `frontend/src/routeAccess.js` - `allowPendingRider` on routes a pending rider may open
- `frontend/src/App.jsx` - keep change password on one route and let pending riders and customers without a city open it
- `frontend/src/ProfileMenu.test.jsx`, `frontend/src/RouteAccess.test.jsx`, `frontend/src/App.test.jsx`, `frontend/src/DeliveryWorkflow.test.jsx` - match the disclosure panel and remaining account routes
- `docs/PROJECT_CONTEXT.md` and `README.md` - record that password change cancels unused reset links
- `.cursor/project-history/CHANGE_LOG.md` and `DECISIONS.md`

**Files removed:**

- `ProfilePage` and the `/profile` route - the account menu already shows those details

**Implementation:**

- Mark unused `PasswordResetToken` rows as used in the same commit as the password change.
- Share `password_error()` in register, change password, and reset password.
- Share `PASSWORD_MIN_LENGTH` and `PASSWORD_MAX_LENGTH` in the React password forms.
- Remove the unused profile page and keep `/change-password` only in the route table.
- Drop incomplete `menu`/`menuitem` roles and use a disclosure panel with `aria-expanded` and `aria-controls`.
- Rename the initial helper to `getProfileInitial` and share `getDisplayName`.
- Flag `/` and `/change-password` with `allowPendingRider`.

**Removed or replaced behavior:**

- The unused profile page and `/profile` route.
- Menu roles on the account panel.

**Alternatives considered:**

- Link the profile page from the menu - rejected because the menu already shows the same details

**Validation:**

- `ruff check` and `black --check` on changed Python files - passed
- `prettier --check` on changed frontend files - passed
- `eslint` on changed frontend files - 0 errors, 3 existing fast-refresh warnings in `ProfileMenu.jsx`
- Browser: signed-out `/change-password` redirects to login; `/profile` is missing; signed-in account menu is a disclosure panel with name, email, role, Change password, and Sign out; change password is reachable without a city and has Back to home; dashboard greeting still shows the full name
- Result: passed

**Tests:**

- Added `test_change_password_cancels_unused_reset_links`
- `pytest backend/tests/test_change_password.py backend/tests/test_auth.py` - 43 passed
- Password-reset cases in `test_account_notifications_payments.py` - 4 passed
- Vitest `ProfileMenu`, `RouteAccess`, `App`, and `DeliveryWorkflow` - 101 passed

**Commit/push:**

- Commit: `35ea201` on `feature/profile-menu`
- Push: `origin/feature/profile-menu`

**Follow-up:**

- None. All 10 review threads were answered and resolved on pull request 24.
