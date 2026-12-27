## 2026-12-27 18:59 +05:30 - Show overlay action popups

**Status:** complete

**Requested by:** user

**Category:** frontend

**Reason:**
The user wants popups to overlap the page so the page layout remains stable.

**Files added:**

- None

**Files modified:**

- `frontend/src/pages/ActionPopups.jsx` - Remove reserved page space and its measurement logic.
- `frontend/src/pages/action-popups.css` - Show floating popups at the top right.
- `frontend/src/dark-theme.css` - Remove unused dark styles for the previous popup bar.
- `.cursor/project-history/CHANGE_LOG.md` and `.cursor/project-history/DECISIONS.md` - Record the change.

**Files removed:**

- None

**Implementation:**

- Popups are fixed overlays and do not change page padding.
- Popups still disappear after 10 seconds and can be closed manually.

**Removed or replaced behavior:**

- Removed the full-width popup bar that moved page content down.

**Alternatives considered:**

- Keep the reserved-space bar - conflicts with the user's latest request for a stable layout.

**Validation:**

- ESLint, Prettier, and production build - passed.
- `npm test -- --pool=threads --maxWorkers=1` - passed, 118 tests.
- Browser checks - passed. A failed sign-in on a narrow viewport and a successful sign-in on desktop displayed overlay popups while the page stayed in place. The error popup disappeared after 10 seconds. Stacked popups, dark theme, and manual dismissal were also checked.
- Backend tests were not run because this is a frontend change.

**Tests:**

- Ran existing popup and frontend tests.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- None
