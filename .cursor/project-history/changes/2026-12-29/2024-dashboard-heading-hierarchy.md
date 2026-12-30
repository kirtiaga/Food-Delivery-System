## 2026-12-29 20:24 +05:30 - Make dashboard headings smaller than the greeting

**Status:** complete

**Requested by:** user

**Category:** frontend

**Reason:**
The user asked for the welcome greeting to be the main dashboard heading and for every heading below it to look like a subheading.

**Files added:**

- `.cursor/project-history/changes/2026-12-29/2024-dashboard-heading-hierarchy.md` - records this change

**Files modified:**

- `frontend/src/pages/RestaurantOrdersWorkspace.jsx`, `RiderWorkspace.jsx`, `AdminApplicationsPage.jsx` - change the section title from `h1` to `h2`
- `frontend/src/styles.css` - set a smaller size scale for headings below the greeting
- `frontend/src/dark-theme.css` - follow the changed heading tag
- `frontend/src/RouteAccess.test.jsx` - check that the greeting is the only main heading
- `.cursor/project-history/CHANGE_LOG.md` - index this work item
- `.cursor/project-history/DECISIONS.md` - record the heading hierarchy

**Files removed:**

- None

**Implementation:**

- The greeting is 30-40px and the only `h1` on each role dashboard.
- Section headings are `h2` elements at 22-28px.
- Card and empty-state headings are capped at 20px.

**Removed or replaced behavior:**

- Section titles that were `h1` elements nearly as large as the greeting.

**Alternatives considered:**

- Enlarge only the greeting - rejected because long names would take too much space

**Validation:**

- Prettier and ESLint checks on the changed files
- Result: passed
- Browser measurement of heading sizes on all four dashboards at 1280px and 390px with sample data
- Result: passed. Populated orders, trips, and applications were not checked.

**Tests:**

- Added `makes the greeting the only main heading on the %s dashboard` for each role
- `vitest run src/RouteAccess.test.jsx`: 45 passed

**Commit/push:**

- Commit: included in the commit on `feature/profile-menu` at the user's request
- Push: `origin/feature/profile-menu` for pull request 24

**Follow-up:**

- None
