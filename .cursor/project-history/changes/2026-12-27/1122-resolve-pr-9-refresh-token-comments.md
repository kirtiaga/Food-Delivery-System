## 2026-12-27 11:22 +05:30 - Resolve PR 9 refresh token review comments

**Status:** complete

**Requested by:** User

**Category:** PR feedback, security, backend, frontend, test

**Reason:** PR #9 has four review comments about concurrent refreshes, reuse detection across a token family, duplicated cookie handling, and coverage of the concurrent revocation conflict.

**Files added:**

- `frontend/src/api.test.js` - frontend tests for shared and cross-tab refreshes.
- `.cursor/project-history/changes/2026-12-27/1122-resolve-pr-9-refresh-token-comments.md` - track this work.

**Files modified:**

- `backend/app/auth.py` - add session families, reuse detection, absolute lifetime, and shared cookie helpers.
- `backend/app/__init__.py` - check session families and preserve cookies on rejected tokens.
- `backend/tests/test_auth.py` - cover concurrent conflicts, replay, logout, and expiration.
- `frontend/src/api.js` - share refreshes across session restoration, requests, and tabs.
- `README.md`, `docs/PROJECT_CONTEXT.md` - document the session behavior.
- `.cursor/project-history/DECISIONS.md`, `.cursor/project-history/CHANGE_LOG.md` - record the approved decision and this work.

**Files removed:**

- None

**Implementation:**

- Access and refresh tokens carry a session ID and the original session deadline.
- Logout and refresh-token reuse after 10 seconds revoke the entire session family.
- A duplicate refresh within 10 seconds returns 401 without issuing tokens or clearing cookies.
- Existing `dbo.RevokedJWTs` stores family revocations and grace markers.
- Frontend session restoration and protected requests share one refresh, coordinated across tabs with Web Locks when available.

**Removed or replaced behavior:**

- Refreshing no longer extends a session indefinitely.
- Rejected replayed tokens no longer clear browser cookies.
- Tokens without session-family claims require the user to sign in again.

**Alternatives considered:**

- Revoke immediately on any reuse - rejected because concurrent tabs could log the user out.
- Keep rejecting only the replayed token - rejected because descendant tokens would remain valid.

**Validation:**

- `.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q` - 90 passed.
- `npm test -- --pool=threads --maxWorkers=1` - 26 passed.
- `npm run build` - passed.
- Black and Ruff on changed Python files - passed.
- ESLint and Prettier on changed frontend files - passed.
- Browser check with an isolated SQLite backend: registration, token rotation, session restoration, orders page, sign-out, and sign-in passed.
- SQL Server end-to-end check - not run.

**Tests:**

- Added backend coverage for grace-period duplicates, both commit-conflict cases, family revocation, independent sessions, logout, absolute expiration, and legacy tokens.
- Added frontend coverage for shared refreshes, cross-tab recovery, failed refreshes, and logout during refresh.

**Commit/push:**

- Commit: recorded in the commit containing this entry, `fix(auth): address PR 9 refresh token feedback`
- Push: authorized by the user for `origin/feature/refresh-token-rotation`

**Follow-up:**

- Wait for user approval before starting PR #10. Do not merge without approval.
