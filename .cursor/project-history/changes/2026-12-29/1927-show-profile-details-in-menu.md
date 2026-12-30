## 2026-12-29 19:27 +05:30 - Show profile details in the account menu

**Status:** complete

**Requested by:** user

**Category:** frontend

**Reason:**
The user asked that the profile menu should not contain a Profile button. Opening the icon should display the account details, then Change password and Sign out.

**Files added:**

- `.cursor/project-history/changes/2026-12-29/1927-show-profile-details-in-menu.md` - records this change

**Files modified:**

- `frontend/src/pages/ProfileMenu.jsx` - show name, email, and role; remove the Profile button
- `frontend/src/pages/profile-menu.css` - style the displayed account details
- `frontend/src/ProfileMenu.test.jsx` - assert details are shown and Profile is absent
- `frontend/src/RouteAccess.test.jsx` - assert the menu shows details without a Profile action
- `docs/PROJECT_CONTEXT.md` - describe the updated menu contents
- `.cursor/project-history/CHANGE_LOG.md` - index this entry
- `.cursor/project-history/DECISIONS.md` - record the menu layout decision

**Files removed:**

- None

**Implementation:**

- Display the signed-in name, email, and role in the profile menu.
- Remove the Profile menu button.
- Keep Change password and Sign out below the account details.

**Removed or replaced behavior:**

- The Profile menu item that opened a separate profile page.

**Alternatives considered:**

- Keep a Profile button that opens a page - rejected because the user asked to display the details in the menu

**Validation:**

- `npx prettier --write` on changed files - passed
- `npx eslint` on changed frontend files - passed with existing ProfileMenu helper export warnings
- Browser check of home, My orders, and Change password from the menu - passed
- Result: passed

**Tests:**

- `npx vitest run --config frontend/vite.config.js frontend/src/ProfileMenu.test.jsx frontend/src/RouteAccess.test.jsx` - 46 passed

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- None
