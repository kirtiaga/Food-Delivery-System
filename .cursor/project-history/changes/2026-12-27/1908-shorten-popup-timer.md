## 2026-12-27 19:08 +05:30 - Shorten popup timer

**Status:** complete

**Requested by:** user

**Category:** frontend

**Reason:**
The user wants popups to remain visible for 7 seconds.

**Files added:**

- None

**Files modified:**

- `frontend/src/pages/ActionPopups.jsx` - Remove popups after 7 seconds.
- `frontend/src/pages/action-popups.css` - Match the countdown animation to 7 seconds, including reduced motion.
- `frontend/src/ActionPopups.test.jsx` - Verify the 7-second boundary.
- `.cursor/project-history/CHANGE_LOG.md` and `.cursor/project-history/DECISIONS.md` - Record the change.

**Files removed:**

- None

**Implementation:**

- Success and error popups and their countdown lines now last 7 seconds.

**Removed or replaced behavior:**

- Replaced the previous 10-second duration.

**Alternatives considered:**

- None; the user specified 7 seconds.

**Validation:**

- Popup tests - passed, 4 tests.
- ESLint and Prettier - passed.
- Browser checks - passed. An error popup disappeared after 7.012 seconds and a success popup after 7.009 seconds; the countdown animation was 7 seconds.
- Full frontend suite and backend tests were not run because this was a focused timer change.

**Tests:**

- Updated the automatic dismissal test.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- None
