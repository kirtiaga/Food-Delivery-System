## 2026-12-29 12:24 +05:30 - Add header profile menu

**Status:** in progress

**Requested by:** user

**Category:** frontend

**Reason:**
The signed-in headers showed theme and Sign out, but no account identity. The user asked to add a profile icon and chose a header icon that opens a menu with name, email, and role.

**Files added:**

- `frontend/src/pages/ProfileMenu.jsx` - header profile icon and account details menu
- `frontend/src/pages/profile-menu.css` - profile icon and menu styles
- `frontend/src/ProfileMenu.test.jsx` - menu open, close, and identity tests
- `.cursor/project-history/changes/2026-12-29/1224-add-header-profile-menu.md` - records this change

**Files modified:**

- Signed-in page headers - add the profile icon
- `.cursor/project-history/CHANGE_LOG.md` - index this entry
- `.cursor/project-history/DECISIONS.md` - record the selected profile-menu behavior

**Files removed:**

- None

**Implementation:**

- Add a circular profile icon on signed-in pages.
- Open a menu with the signed-in user's name, email, and role.
- Keep Sign out in the header.

**Removed or replaced behavior:**

- None

**Alternatives considered:**

- Icon only - rejected because the user chose a name/email/role menu
- Full profile page - rejected because the user chose a header menu
- Move Sign out into the menu - rejected because the user chose to keep Sign out in place

**Validation:**

- Not run yet

**Tests:**

- Not run yet

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- Implement, test, and verify the profile menu
