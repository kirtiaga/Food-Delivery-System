## 2026-12-27 19:04 +05:30 - Add popup countdown line

**Status:** complete

**Requested by:** user

**Category:** frontend

**Reason:**
The user wants a moving line on popups to show when they will disappear.

**Files added:**

- None

**Files modified:**

- `frontend/src/pages/ActionPopups.jsx` - Add a countdown line to each popup.
- `frontend/src/pages/action-popups.css` - Animate the line over 10 seconds and style success, error, light, and dark variants.
- `frontend/src/ActionPopups.test.jsx` - Check that the countdown line is present.
- `.cursor/project-history/CHANGE_LOG.md` - Link this entry.

**Files removed:**

- None

**Implementation:**

- Each popup has an independent line along its bottom edge that shrinks from full width to zero over 10 seconds.
- The line is hidden from assistive technology.
- With reduced motion, the line updates in one-second steps.
- Popups remain overlays and are removed after 10 seconds or by manual dismissal.

**Removed or replaced behavior:**

- None

**Alternatives considered:**

- Numeric countdown - the moving line is less distracting and matches the requested visual.

**Validation:**

- `npm test -- --pool=threads --maxWorkers=1` - passed, 118 tests.
- ESLint, Prettier, and production build - passed.
- Browser checks - passed for error and success popups, light and dark themes, independent stacked countdowns, mobile and desktop widths, reduced motion, manual dismissal, and automatic removal.
- Backend tests were not run because this is a frontend change.

**Tests:**

- Updated the automatic dismissal test in `frontend/src/ActionPopups.test.jsx`.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- None
