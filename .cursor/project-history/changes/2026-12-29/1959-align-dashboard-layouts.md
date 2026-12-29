## 2026-12-29 19:59 +05:30 - Align dashboard layouts

**Status:** complete

**Requested by:** user

**Category:** frontend

**Reason:**
The dashboard greeting did not line up with the content below it, and the user asked for proper alignment across the dashboards.

**Files added:**

- `.cursor/project-history/changes/2026-12-29/1959-align-dashboard-layouts.md` - records this change

**Files modified:**

- `frontend/src/styles.css` - shared width and spacing for dashboard content
- `.cursor/project-history/CHANGE_LOG.md` - index this work item
- `.cursor/project-history/DECISIONS.md` - record the shared dashboard width

**Files removed:**

- None

**Implementation:**

- Give the restaurant, rider, and admin dashboard content the same 1120px width as the header, greeting, and customer catalog.
- Remove the extra side padding on the rider workspace.
- Use the same gap below the greeting on every dashboard.

**Removed or replaced behavior:**

- The differing content widths and top gaps on the role dashboards.

**Alternatives considered:**

- Move only the greeting to match each panel - rejected because the header would stay misaligned

**Validation:**

- Prettier check on `frontend/src/styles.css` and history files
- Result: passed
- Browser measurement of all four role dashboards at 1440px, 800px, and 390px, rendered with sample data
- Result: passed. Header, greeting, and content shared the same edges and gap, with no horizontal overflow. Populated orders, trips, and applications were not checked.

**Tests:**

- Not run. This is a CSS-only layout change, which the unit test environment does not measure.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- None
