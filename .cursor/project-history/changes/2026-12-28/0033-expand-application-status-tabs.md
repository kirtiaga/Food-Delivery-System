## 2026-12-28 00:33 +05:30 - Expand application status tabs

**Status:** complete

**Requested by:** user

**Category:** frontend

**Reason:**
The user shared the administrator Applications page and requested that the controls cover the whole space. The Pending, Approved, and Rejected tabs only occupied part of the row on desktop screens.

**Files added:**

- `.cursor/project-history/changes/2026-12-28/0033-expand-application-status-tabs.md` - record this change

**Files modified:**

- `frontend/src/pages/verification.css` - make the status tabs share the full row equally
- `.cursor/project-history/CHANGE_LOG.md` - index this record

**Files removed:**

- None

**Implementation:**

- Changed the status tabs from content-sized buttons to three equal-width buttons spanning the row. Applied on the current branch alongside existing uncommitted work.

**Removed or replaced behavior:**

- Before: desktop status tabs were sized to their content and aligned to the left.
- After: the three status tabs fill the available width on desktop and mobile.

**Alternatives considered:**

- None.

**Validation:**

- `npx prettier --check frontend/src/pages/verification.css`
- Result: passed
- Browser preview of the actual administrator component with mocked empty application data, at 1280px and 375px widths. The tabs filled the row equally, with no horizontal overflow on mobile. Switched between Riders and Restaurants and selected Approved and Rejected.
- Result: passed
- Live administrator page: not verified because sign-in was rate limited.

**Tests:**

- Manual browser verification. No automated test added for this CSS-only change.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- None
