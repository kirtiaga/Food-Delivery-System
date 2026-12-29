## 2026-12-29 19:56 +05:30 - Remove dashboard welcome initial

**Status:** complete

**Requested by:** user

**Category:** removal

**Reason:**
The user asked to remove the first-letter initial from the dashboard greeting.

**Files added:**

- `.cursor/project-history/changes/2026-12-29/1956-remove-dashboard-welcome-initial.md` - records this change

**Files modified:**

- `frontend/src/pages/DashboardWelcome.jsx` - remove the initial
- `frontend/src/styles.css` - remove initial and flex layout styles
- `frontend/src/dark-theme.css` - remove the initial's dark style
- `frontend/src/RouteAccess.test.jsx` - expect only the greeting text
- `docs/PROJECT_CONTEXT.md` - describe the greeting without an initial
- `.cursor/project-history/CHANGE_LOG.md` - index this work item
- `.cursor/project-history/DECISIONS.md` - record the decision

**Files removed:**

- None

**Implementation:**

- Show only the `Welcome <name>` heading on signed-in dashboards.

**Removed or replaced behavior:**

- The first-letter initial beside the dashboard greeting.

**Alternatives considered:**

- Also remove the letter from the header profile icon - rejected because the request concerned the dashboard greeting

**Validation:**

- Prettier and ESLint checks on the changed files
- Result: passed
- Browser check of the customer dashboard at 1280px and at 390px in dark mode
- Result: passed. Other roles were not checked in the browser.

**Tests:**

- Updated the greeting test to `shows only the welcome greeting on the dashboard`
- `vitest run --config frontend/vite.config.js frontend/src/RouteAccess.test.jsx`
- Result: passed, 41 tests

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- None
