# 2026-12-26 00:14 +05:30 - Rotate refresh tokens and reject replay

**Status:** complete

**Requested by:** User

**Category:** backend, security, tests, documentation

**Reason:** The auth README listed refresh-token rotation as unfinished. The
refresh endpoint issued a new access token while leaving the presented
seven-day refresh token reusable.

**Files modified:**

- `backend/app/auth.py` - revoke each presented refresh JTI and issue
  replacement access and refresh cookies in one transaction.
- `backend/app/__init__.py` - return a consistent 401 and clear session cookies
  when the blocklist rejects a replayed token.
- `backend/tests/test_auth.py` - verify token replacement, continued use of
  the replacement, and rejection of the original token after replay.
- `README.md` - document refresh rotation and existing server-side logout
  revocation accurately.
- `docs/PROJECT_CONTEXT.md` - record current refresh and logout behavior.
- `.cursor/project-history/OPEN_ISSUES.md` - mark refresh rotation complete.
- `.cursor/project-history/DECISIONS.md` - record rotation as complementary to
  logout revocation.
- `.cursor/project-history/CHANGE_LOG.md` - index this change.

**Implementation:**

- Branch: `feature/refresh-token-rotation`, based on
  `feature/sqlserver-ordering-verification` (PR #7).
- Reuse the existing `RevokedJWT` table; no database migration is needed.
- Reject replay, including concurrent duplicate use through the unique JTI
  key, and clear session cookies when rotation loses a replay race.

**Validation:**

- `.venv\Scripts\python.exe -m pytest -p no:cacheprovider backend/tests/test_auth.py -q` - 26 passed.
- `backend/tests/test_auth.py` includes a focused test that rotates a refresh
  token, uses its replacement, and confirms the original token is rejected.

**Tests:** Authentication tests passed. No frontend or broad project test
suite was run.

**Commit/push:**

- Commit: `d937a90` (`feat(auth): rotate refresh tokens on use`)
- Push: `origin/feature/refresh-token-rotation`
- Pull request: [#9](https://github.com/kirtiaga/Food-Delivery-System/pull/9),
  open against `feature/sqlserver-ordering-verification` and awaiting review.
  Do not merge before the user's approval.

**Follow-up:** Deployment scheduling for expired JWT and auth-rate-limit
cleanup remains in `OPEN_ISSUES.md`.
