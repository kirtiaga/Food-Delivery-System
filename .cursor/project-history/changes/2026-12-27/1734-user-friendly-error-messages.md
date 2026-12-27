## 2026-12-27 17:34 +05:30 - Show user-friendly error messages

**Status:** complete

**Requested by:** user

**Category:** bug, frontend

**Reason:**
The sign-in page displayed "The request failed with status 500." The local
`FoodDelivery_Test` database was missing migrations 009–012. The user wanted
errors to explain what happened in plain language.

**Files added:**

- `frontend/src/apiErrors.js` - translates API failures into user-facing messages.
- `frontend/src/apiErrors.test.jsx` - verifies user-facing error behavior.

**Files modified:**

- `frontend/src/api.js` - uses friendly messages for failed requests.
- `frontend/src/context/AppContext.jsx` - improves session restoration messages and clears stale messages after registration and sign-out.
- `frontend/src/ReviewFeedback.test.jsx` - updates expected messages.
- `frontend/src/App.test.jsx` - updates expected unavailable-service messages.
- `frontend/src/DeliveryWorkflow.test.jsx` - updates expected unavailable-service messages.
- `.cursor/project-history/CHANGE_LOG.md` - indexes this change.
- `.cursor/project-history/DECISIONS.md` - records the error-message decision.

**Files removed:**

- None

**Implementation:**

- Incorrect login credentials display "Incorrect email or password. Please check your details and try again."
- Server failures, missing error bodies, malformed JSON, network failures, invalid sessions, and technical validation errors display plain-language messages.
- Useful business validation messages and selected service-unavailable messages are preserved.
- HTTP status codes, error codes, and session refresh behavior remain unchanged.
- Successful registration and sign-out clear previous session messages.

**Removed or replaced behavior:**

- Removed the fallback text "The request failed with status ..." and stopped displaying raw browser network errors and JWT errors.

**Alternatives considered:**

- Displaying an incorrect-password message for every failed login was rejected because server failures would mislead users.
- Revealing whether the email or the password was incorrect was rejected to avoid exposing which accounts exist.
- Changing backend API messages was not needed because the shared frontend client covers all roles.

**Validation:**

- `npm test -- --pool=threads --maxWorkers=1`: initially 101 passed and 3 failed because existing tests expected specific 503 messages. After updating those expectations, all 104 tests passed.
- Targeted rerun of `apiErrors.test.jsx`, `api.test.js`, and `ReviewFeedback.test.jsx` after clearing stale session messages: 57 passed.
- Prettier check and ESLint on changed frontend files: passed.
- `npm run build`: passed before the small session-clearing change.
- Browser checks on an isolated in-memory server: incorrect password, simulated server failure, invalid previous session, unavailable backend, duplicate registration, successful registration, sign-out, and successful sign-in. Rechecked registration and sign-out after clearing stale session messages.

**Tests:**

- Added `frontend/src/apiErrors.test.jsx`.
- Updated `frontend/src/ReviewFeedback.test.jsx`, `frontend/src/App.test.jsx`, and `frontend/src/DeliveryWorkflow.test.jsx`.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- The local database migration is recorded separately in `1737-apply-local-database-migrations.md`.
