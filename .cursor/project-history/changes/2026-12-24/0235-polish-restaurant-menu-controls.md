## 2026-12-24 02:35 +05:30 - Polish restaurant menu controls

**Status:** complete

**Requested by:** User

**Category:** frontend

**Reason:**
The restaurant menu screen placed price labels, inputs, and save buttons into
an incorrect grid. Save buttons stretched across large rows and the add-item
form felt unbalanced.

**Files added:**

- `.cursor/project-history/changes/2026-12-24/0235-polish-restaurant-menu-controls.md`
  - record the UI correction.

**Files modified:**

- `frontend/src/App.jsx` - group each price label and input and show a compact
  per-restaurant item count.
- `frontend/src/styles.css` - lay out add-item fields and price controls in
  compact desktop rows with responsive small-screen layouts.
- `.cursor/project-history/CHANGE_LOG.md` - index this correction.

**Files removed:**

- None

**Implementation:**

- Keep each menu row to item details, a price editor, and a compact save button.
- Use a four-column add-item form on wider screens and two/one columns on
  narrower screens.

**Removed or replaced behavior:**

- Replaced oversized wrapped price-save buttons with compact controls.

**Alternatives considered:**

- None; the existing grid placed four child controls into three columns.

**Validation:**

- Prettier on `frontend/src/App.jsx` and `frontend/src/styles.css` - passed.
- Vite transformed App module and stylesheet requests - both returned 200.
- `git diff --check` - passed.
- Result: complete

**Tests:**

- Not added or run in this pass.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- None
