## 2026-12-27 18:34 +05:30 - Reserve space for action popups

**Status:** complete

**Requested by:** user

**Category:** frontend

**Reason:**
The user wants popups to avoid covering page content and to disappear automatically after 10 seconds.

**Files added:**

- None

**Files modified:**

- `frontend/src/pages/ActionPopups.jsx` - Reserve space for popups and remove all popups after 10 seconds.
- `frontend/src/pages/action-popups.css` - Display popups in a dedicated top bar.
- `frontend/src/ActionPopups.test.jsx` - Check the 10-second dismissal boundary.
- `.cursor/project-history/CHANGE_LOG.md` - Link this entry.
- `.cursor/project-history/DECISIONS.md` - Record the popup layout and timing decision.

**Files removed:**

- None

**Implementation:**

- Popups appear in a full-width bar at the top of the viewport. The application root receives top padding equal to the bar's measured height.
- A layout effect, resize observer, and resize listener update the reserved space when popups appear, change size, or disappear.
- The bar is limited to 40% of the viewport height and scrolls if multiple popups need more room.
- Every success and error popup is removed 10 seconds after it appears. Users can still close a popup manually.
- Removing the last popup restores the original layout.

**Removed or replaced behavior:**

- Replaced the top-right overlay that covered the header and the previous dismissal timing, including pausing timers.

**Alternatives considered:**

- Move the overlay to another corner - it would still cover other content.
- Place popups directly in normal document flow - they could scroll out of view on long pages.

**Validation:**

- `node node_modules/prettier/bin/prettier.cjs --write frontend/src/pages/ActionPopups.jsx frontend/src/pages/action-popups.css frontend/src/ActionPopups.test.jsx` - passed.
- `node node_modules/eslint/bin/eslint.js frontend/src` - passed.
- `npm test -- --pool=threads --maxWorkers=1` - passed, 114 tests.
- `npm run build` - passed.
- Browser check on isolated test servers - passed. A failed sign-in on a 374px mobile viewport showed an error below which the page content moved, including when the page was scrolled. A successful sign-in on a 1280px desktop viewport moved the admin header below the popup. Both popups disappeared after 10 seconds and restored the layout. Stacked refresh popups increased the reserved space, and manual dismissal restored it.
- The desktop screenshot under emulation was cropped, but layout measurements confirmed the content was below the popup. Mobile screenshots showed the full layout.
- Backend tests were not run because this change only affects frontend presentation.

**Tests:**

- Updated `automatically hides a success popup` to verify the popup remains before 10 seconds and is removed at 10 seconds.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- None
