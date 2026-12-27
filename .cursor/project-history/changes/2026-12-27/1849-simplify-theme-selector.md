## 2026-12-27 18:49 +05:30 - Simplify theme selector

**Status:** complete

**Requested by:** user

**Category:** frontend

**Reason:**
The user wants to remove the System option while keeping the system theme as the default.

**Files added:**

- None

**Files modified:**

- `frontend/src/pages/ThemeSelector.jsx` - Show only Light and Dark, displaying the currently active theme.
- `frontend/src/theme.js` - Expose the resolved theme for the selector.
- `frontend/src/ThemeSelector.test.jsx` - Verify the two options and default system behavior.
- `.cursor/project-history/CHANGE_LOG.md` - Link this entry.
- `.cursor/project-history/DECISIONS.md` - Record the updated selector behavior.

**Files removed:**

- None

**Implementation:**

- Until the user selects Light or Dark, the application follows the system theme and updates the displayed selection when the system changes.
- Manual choices remain saved in the browser.
- Previously saved System preferences continue to follow the system.

**Removed or replaced behavior:**

- Removed the System option from the dropdown.

**Alternatives considered:**

- Remove the entire selector - would prevent users from manually choosing Light or Dark.

**Validation:**

- `npm test -- --pool=threads --maxWorkers=1` - passed, 118 tests.
- ESLint, Prettier, and production build - passed.
- Browser check on isolated servers - passed. The dropdown showed only Light and Dark, followed a system change from dark to light, and allowed manual dark and light selection on sign-in and password recovery pages.
- Backend tests were not run because only frontend presentation changed.

**Tests:**

- Updated `frontend/src/ThemeSelector.test.jsx`.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- None
