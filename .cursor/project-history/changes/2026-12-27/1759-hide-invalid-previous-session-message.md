## 2026-12-27 17:59 +05:30 - Hide invalid previous session message

**Status:** complete

**Requested by:** user

**Category:** frontend

**Reason:**
The sign-in page displayed "Your previous session has ended. Please sign in again."
when the browser had an invalid previous session. The user asked to remove this text.

**Files added:**

- None

**Files modified:**

- `frontend/src/context/AppContext.jsx` - silently treats an invalid previous session as signed out.
- `frontend/src/apiErrors.test.jsx` - updates session restoration tests.
- `.cursor/project-history/CHANGE_LOG.md` - indexes this change.

**Files removed:**

- None

**Implementation:**

- Initial session restoration errors with status 401 or 422 show the normal sign-in page.
- Other restoration errors and expiration during an active session still show a message.

**Removed or replaced behavior:**

- The initial invalid-session message.

**Alternatives considered:**

- Removing all session messages would hide useful information when a session expires during use.

**Validation:**

- `npm test -- --pool=threads --maxWorkers=1`: 110 frontend tests passed.
- Browser: the isolated test site returned 422 for an old session cookie and displayed the sign-in and registration pages without the message.
- Result: passed

**Tests:**

- Added checks for invalid previous sessions on `/login` and `/register`.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- None
