## 2026-12-27 18:43 +05:30 - Add system-aware dark theme

**Status:** complete

**Requested by:** user

**Category:** feature

**Reason:**
The user wants a dark theme and wants the application to follow the user's system theme.

**Files added:**

- `frontend/src/theme.js` - Read, save, apply, and watch theme preferences.
- `frontend/src/pages/ThemeSelector.jsx` - Provide a theme selector on every page.
- `frontend/src/dark-theme.css` - Dark styles for all application screens and theme toolbar styles.
- `frontend/public/theme-init.js` - Apply the initial theme before rendering to avoid a flash.
- `frontend/src/ThemeSelector.test.jsx` - Test system, manual, persisted, and unavailable-storage behavior.

**Files modified:**

- `frontend/src/App.jsx` - Mount the shared theme selector.
- `frontend/index.html` - Load the initial theme script.
- `.cursor/project-history/CHANGE_LOG.md` - Link this entry.
- `.cursor/project-history/DECISIONS.md` - Record the theme behavior.

**Files removed:**

- None

**Implementation:**

- Created `feature/dark-theme` from `feature/rider-verification-and-feedback`.
- Default preference is System, which follows live changes to `prefers-color-scheme`.
- Users can choose System, Light, or Dark. The choice is stored in browser local storage and synchronized across tabs.
- If storage is unavailable, the selected theme still applies to the current page.
- The selector is in normal page flow so it does not cover content.

**Removed or replaced behavior:**

- The application previously used only the light theme.

**Alternatives considered:**

- System detection only - users could not choose a different theme.
- Always enable dark theme - would ignore users who prefer the light theme.

**Validation:**

- `npm test -- --pool=threads --maxWorkers=1` - passed, 118 tests.
- ESLint and Prettier checks - passed.
- `npm run build` - passed.
- Browser checks on isolated servers - passed. System dark and light preferences changed the page automatically. Manual light and dark choices worked, and the manual choice persisted after reload.
- Checked customer city selection, restaurants, menu, checkout, orders, notifications, restaurant workspace, rider workspace, and admin application details. No bright backgrounds, low-contrast text, or horizontal overflow were detected by the page audit.
- Desktop screenshot was cropped by the browser, but desktop layout measurements showed no overflow.
- Backend tests were not run because this change only affects frontend presentation.

**Tests:**

- Added four tests in `frontend/src/ThemeSelector.test.jsx`.

**Commit/push:**

- Commit: authorized under the standing feature workflow for the commit containing this entry.
- Push: authorized to `origin/feature/dark-theme`, followed by a pull request targeting `dev`.

**Follow-up:**

- None
