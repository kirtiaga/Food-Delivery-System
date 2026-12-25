## 2026-12-24 23:06 +05:30 - Resolve authentication PR review feedback

**Status:** complete

**Requested by:** User

**Category:** PR feedback, backend, frontend, security, database, test,
documentation

**Reason:** Resolve actionable review comments on PR #1 and make the admin
application queue and authentication behavior reliable under expiry, retries,
concurrent decisions, and reapplication.

**Files added:**

- `backend/app/validation.py` - shared email validation for HTTP registration
  and the administrator CLI.
- `database/migrations/005_auth_rate_limits.sql` - persist authentication
  throttling counters in SQL Server.

**Files modified:**

- `backend/app/__init__.py` - reject the example or short JWT signing secret.
- `backend/app/auth.py` - rate limit login/registration, support rejected
  application resubmission, keep new cities inactive pending approval, lock
  application decisions, allow CSRF-protected logout after access-token expiry,
  and return paginated application data.
- `backend/app/commands.py` - reuse shared email validation.
- `backend/app/models.py` - map persistent auth rate-limit rows.
- `backend/tests/test_auth.py` - cover rate limits, logout after expiry,
  reapplication, and city activation after restaurant approval.
- `frontend/src/api.js` - retry protected requests once after shared refresh and
  accept pagination parameters for admin applications.
- `frontend/src/App.jsx` - remove duplicate admin queue fetch and support loading
  additional application pages.
- `frontend/src/App.test.jsx` - match the paginated application endpoint.
- `database/README.md`, `database/seeds/001_demo_data.sql`, and
  `database/tests/001_schema_constraints.sql` - document and verify migration
  005 and require all migrations before seeding.
- `.cursor/project-history/CHANGE_LOG.md`, `DECISIONS.md`, and `OPEN_ISSUES.md`
  - record the work, selected behavior, and follow-up items.

**Files removed:**

- None

**Implementation:**

- A SQL Server-backed fixed-window limiter returns HTTP 429 and `Retry-After`.
- Rejected riders and restaurant owners can reapply with updated details while
  retaining their user identity and related profile.
- Newly created cities remain inactive until a restaurant application is
  approved; existing inactive cities can receive applications.
- Admin decisions take a SQL Server update lock before checking pending state.
- The API client performs a single-flight refresh and one retry for protected
  API requests after HTTP 401.
- Logout verifies the double-submit CSRF token and a session cookie without
  requiring an unexpired access token.
- The administrator queue returns `hasMore` and supports 50-item pages.

**Removed or replaced behavior:**

- Admin applications are fetched once on initial page load instead of by two
  competing requests.
- New typed cities are not visible as active cities before restaurant approval.
- Rejected pending-role accounts can re-enter onboarding instead of being
  permanently blocked by their email.

**Alternatives considered:**

- Per-process throttling - rejected because it would multiply the allowed
  requests across workers.
- Permanent rejection of applicant identity - rejected because it prevents
  corrections after a reviewer rejection.
- App-wide page decomposition - deferred to a follow-up because it is a broad
  structural change and is not required to resolve the correctness findings.

**Validation:**

- `python -m pytest backend/tests -q -p no:cacheprovider` - passed, 30 tests.
- `ruff check backend/app backend/tests/test_auth.py` - passed.
- `npm run lint` - passed.
- `npm test -- --run` - passed, 10 tests.
- `npm run build` - passed.
- Black check on changed Python files - passed.
- Prettier check on changed React/API files - passed.
- `git diff --check` - passed.
- Result: passed.

**Tests:**

- Added tests for login throttling, CSRF logout after access-token expiry, rider
  reapplication after rejection, and city activation after restaurant approval.
- Existing backend suite covers the rest of authentication and admin behavior.

**Commit/push:**

- Commit: `a3e0b77` on `feature/authentication`.
- Push: `origin/feature/authentication`; merged into `dev` as `cc3bd47ab139e3d5b46dfdd151fd70529ce39d24`.

**Follow-up:**

- Expired rate-limit row cleanup and further decomposition of `App.jsx` remain
  tracked as follow-up work.
