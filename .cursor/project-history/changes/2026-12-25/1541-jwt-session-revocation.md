## 2026-12-25 15:41 +05:30 - Add JWT session revocation

**Status:** complete

**Requested by:** User

**Category:** security

**Reason:** Logout only clears browser cookies, so copied access and refresh
JWTs remain usable until expiry.

**Files added:**

- `database/migrations/007_jwt_token_revocation.sql` - persistent SQL Server
  storage for revoked token identifiers.

**Files modified:**

- `backend/app/models.py` - add the revocation model used by Flask-JWT-Extended.
- `backend/app/__init__.py` - reject revoked JWTs through the JWT blocklist.
- `backend/app/auth.py` - revoke current access and refresh JWTs at logout.
- `backend/app/commands.py` - add cleanup for expired revocation records.
- `backend/tests/test_auth.py` - cover access and refresh JWT replay after
  logout, expired-access logout, and revocation cleanup.
- `database/README.md` - document migration 007.
- `.cursor/project-history/DECISIONS.md` - record the selected revocation design.
- `.cursor/project-history/OPEN_ISSUES.md` - close the revocation issue and
  track deployment cleanup scheduling.
- `.cursor/project-history/CHANGE_LOG.md` - index this entry.

**Files removed:**

- None

**Implementation:**

- Persist revoked JTIs and token expiry timestamps in SQL Server; reject
  matching tokens and revoke valid access/refresh cookies during logout.
- Add a CLI cleanup command for expired revocation records.

**Removed or replaced behavior:** None

**Alternatives considered:**

- Refresh-token rotation - not selected because logout should immediately
  invalidate a copied access token too.

**Validation:**

- Ruff: passed.
- Ruff format check: passed.
- Python compile check: passed.
- `git diff --check`: passed.
- Prettier on this entry: passed.
- Black check: hung and was stopped; equivalent Ruff formatter check passed.
- SQL Server migration: not run.

**Tests:**

- `python -m pytest -p no:cacheprovider backend/tests/test_auth.py -q` - 25
  passed.

**Commit/push:**

- Commit: `37e9abf` - `feat(auth): revoke logged-out JWT sessions`
- Push: `origin/feature/jwt-session-revocation`
- Pull request: [#6 - Revoke JWT sessions on logout](https://github.com/kirtiaga/Food-Delivery-System/pull/6)
- Merged into `dev` with merge commit `1b64e31`.

**Follow-up:** Apply migration 007 and schedule the revocation cleanup command
in each deployed environment.
