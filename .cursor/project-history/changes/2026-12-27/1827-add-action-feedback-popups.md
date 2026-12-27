## 2026-12-27 18:27 +05:30 - Add action feedback popups

**Status:** complete

**Requested by:** user

**Category:** feature

**Reason:**
The user wants popup feedback after button actions, such as a successful request or a failed sign-in.

**Files added:**

- `frontend/src/feedback.js` - creates success and failure messages for user actions.
- `frontend/src/pages/ActionPopups.jsx` - displays dismissible popups and captures local validation errors.
- `frontend/src/pages/action-popups.css` - responsive popup styles.
- `frontend/src/ActionPopups.test.jsx` - tests popup behavior.

**Files modified:**

- `frontend/src/api.js` - reports the final result of each request after any token refresh.
- `frontend/src/App.jsx` - mounts popups across all pages.
- `.cursor/project-history/CHANGE_LOG.md`, `DECISIONS.md` - records the change.

**Files removed:**

- None

**Implementation:**

- Show green success popups and red failure popups at the top right.
- Cover sign-in, registration, approvals, uploads, cart, addresses, orders, menus, deliveries, and manual refreshes.
- Show local validation errors that appear after a user action.
- Keep background polling and automatic token refreshes quiet.
- Automatically hide popups after 4.5 seconds for success and 7 seconds for errors, pausing while hovered or focused.
- Remove previous error popups when a subsequent action succeeds.

**Removed or replaced behavior:**

- None. Existing inline messages remain.

**Alternatives considered:**

- Blocking modal dialogs would interrupt the user after every action.
- A popup for every navigation and tab button would create unnecessary messages.

**Validation:**

- `npm test -- --pool=threads --maxWorkers=1`: 114 passed.
- ESLint, Prettier, and `npm run build`: passed.
- Browser: checked required-field validation, failed and successful sign-in, admin approval, refresh, sign-out, duplicate registration, and customer cart updates. Checked mobile appearance and desktop popup position.
- Result: passed

**Tests:**

- Added four frontend tests for failures, success across navigation, dismissal, background requests, token refresh, validation, and automatic hiding.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- None
