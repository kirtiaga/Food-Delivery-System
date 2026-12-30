## 2026-12-29 19:50 +05:30 - Simplify dashboard welcome text

**Status:** complete

**Requested by:** user

**Category:** frontend

**Reason:**
The user asked for the dashboard greeting to be just "Welcome <name>".

**Files added:**

- `.cursor/project-history/changes/2026-12-29/1950-simplify-dashboard-welcome.md` - records this change

**Files modified:**

- `frontend/src/pages/DashboardWelcome.jsx` - single greeting without the label or comma
- `frontend/src/styles.css` - center the greeting beside the initial
- `frontend/src/RouteAccess.test.jsx` - expect the simplified greeting
- `.cursor/project-history/CHANGE_LOG.md` - index this work item
- `.cursor/project-history/DECISIONS.md` - record the greeting format

**Files removed:**

- None

**Implementation:**

- Show one heading, `Welcome <name>`, beside the first-letter initial.

**Removed or replaced behavior:**

- The separate "Welcome" label and the comma in `Welcome, <name>`.

**Alternatives considered:**

- Force uppercase text - rejected because the user writes in capitals for emphasis and the heading keeps the dashboard's existing style

**Validation:**

- `npx prettier --check` and `npx eslint` on the changed files
- Result: passed
- Browser check of the customer dashboard at 390px and 1280px widths, including opening the account menu
- Result: passed. Other roles were not checked in the browser.

**Tests:**

- Updated `shows the dashboard welcome with the user first letter`
- `npx vitest run --config frontend/vite.config.js frontend/src/RouteAccess.test.jsx`
- Result: passed, 41 tests

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- None
