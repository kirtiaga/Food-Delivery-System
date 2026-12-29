## 2026-12-29 19:33 +05:30 - Show the user's first-letter initial

**Status:** complete

**Requested by:** user

**Category:** frontend

**Reason:**
The user asked to add the initial, like a welcome, using the first letter of the signed-in user's name.

**Files added:**

- `.cursor/project-history/changes/2026-12-29/1933-show-user-first-letter-initial.md` - records this change

**Files modified:**

- `frontend/src/pages/ProfileMenu.jsx` - use the first letter and show a welcome initial in the menu
- `frontend/src/pages/profile-menu.css` - style the welcome initial
- `frontend/src/ProfileMenu.test.jsx` - expect the first letter and welcome text
- `docs/PROJECT_CONTEXT.md` - describe the first-letter profile icon
- `.cursor/project-history/CHANGE_LOG.md` - index this entry
- `.cursor/project-history/DECISIONS.md` - record the first-letter initial decision

**Files removed:**

- None

**Implementation:**

- Show the first letter of the user's name on the profile icon.
- Show that same initial with a welcome message in the account menu.

**Removed or replaced behavior:**

- The profile icon no longer uses two letters from the first and last name.

**Alternatives considered:**

- Keep two-letter initials - rejected because the user asked for the first letter

**Validation:**

- `npx prettier --write` on changed files - passed
- `npx eslint` on changed frontend files - passed with existing ProfileMenu helper export warnings
- Browser check of the home and My orders headers - profile icon showed `P` for Profile Menu User, and the menu showed Welcome
- Result: passed

**Tests:**

- `npx vitest run --config frontend/vite.config.js frontend/src/ProfileMenu.test.jsx frontend/src/RouteAccess.test.jsx` - 46 passed

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- None
