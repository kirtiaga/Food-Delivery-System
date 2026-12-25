## 2026-12-21 12:07 +05:30 - Implement full-stack authentication

**Status:** complete

**Requested by:** User

**Category:** feature, dependency, API, frontend, backend, test, documentation

**Reason:**
Implement the first full-stack authentication feature with customer
registration, login for every supported role, protected session restoration,
and logout.

**Files added:**

- `.cursor/project-history/changes/2026-12-21/1207-implement-authentication.md` - record the feature decisions and validation
- `backend/app/models.py` - map the existing SQL Server user table
- `backend/app/auth.py` - implement authentication endpoints
- `backend/tests/conftest.py` - provide isolated test applications and database
- `backend/tests/test_auth.py` - verify authentication behavior and security
- `frontend/index.html` - provide the Vite application entry point
- `frontend/vite.config.js` - configure React, Vitest, and the same-origin API proxy
- `frontend/src/main.jsx` - mount the React application
- `frontend/src/App.jsx` - implement login, customer signup, session-aware routes, and logout UI
- `frontend/src/api.js` - implement credentialed auth requests and CSRF headers
- `frontend/src/styles.css` - style responsive authentication screens
- `frontend/src/test-setup.js` - configure React Testing Library cleanup and matchers
- `frontend/src/App.test.jsx` - cover user-visible auth flows
- `.env.example` - document required local backend configuration

**Files modified:**

- `requirements.txt` - add Flask-JWT-Extended and python-dotenv
- `package.json` and `package-lock.json` - add React/Vite/router/test tooling and app scripts
- `backend/app/__init__.py` and `backend/app/extensions.py` - initialize JWT
- `backend/tests/test_health.py` - use the shared isolated test fixture and verify auth configuration
- `eslint.config.js` - exclude generated bundles at any folder depth
- `.cursor/project-history/CHANGE_LOG.md` - index this history record
- `.cursor/project-history/DECISIONS.md` - record the approved auth approach
- `.cursor/project-history/OPEN_ISSUES.md` - record deferred token revocation
- `docs/PROJECT_CONTEXT.md` and `README.md` - document API and configuration

**Files removed:**

- None

**Implementation:**

- Working on branch `feature/authentication`, created from the clean latest
  `dev` at `d52d954`.
- User approved Flask-JWT-Extended with 15-minute access and 7-day refresh
  cookies, HttpOnly/SameSite=Lax, Secure by default, persistent cookie expiry,
  and built-in CSRF.
- Registration is limited to CUSTOMER; RESTAURANT and RIDER accounts can log
  in but must be provisioned outside public signup.
- The SQLAlchemy User model maps the existing `dbo.Users` table; no schema
  migration or live database mutation was required.
- Vite proxies `/api` requests to Flask during development to keep cookie auth
  same-origin.
- ESLint ignores generated `dist`/`build` outputs at any directory depth.

**Removed or replaced behavior:**

- None

**Alternatives considered:**

- Flask-JWT-Extended cookie and CSRF helpers - selected by the user.
- Hand-rolled PyJWT cookie/CSRF logic - rejected to avoid custom security
  handling.
- Access-only sessions - rejected because they do not support seamless
  refresh after access-token expiry.

**Validation:**

- `.venv\Scripts\python.exe -m pytest -q` - passed (16 tests)
- `.venv\Scripts\python.exe -m black --check backend\app backend\tests` - passed
- `.venv\Scripts\python.exe -m ruff check backend\app backend\tests` - passed
- `npm test` - passed (7 React tests)
- `npm run build` - passed
- `npm run lint` - passed
- Targeted Prettier check with `--end-of-line auto` - passed
- `npm ls --depth=0` - passed
- `git diff --check` - passed
- Browser smoke test of registration and CSRF-protected logout using Vite and
  an isolated in-memory SQLite backend - passed
- Pylance diagnostics for `backend/app/auth.py` and `backend/app/models.py` -
  no diagnostics. Workspace diagnostics still report the pre-existing unused
  `args` and `kwargs` in `backend/tests/test_health.py`.
- SQL Server integration was not run; tests used isolated SQLite and no
  database migration was introduced.

**Tests:**

- Backend tests cover registration, role restriction, validation, duplicate
  email, password hashing, all-role login, inactive accounts, CSRF, refresh,
  and logout.
- Frontend tests cover all-role login, customer registration, server errors,
  refresh restoration, and CSRF-protected logout.

**Commit/push:**

- Commit: `686768bc3bf92c1e6b45da35673ec1972d276c0e` - feature implementation on `feature/authentication`
- Push: `origin/feature/authentication`
- PR: [#1](https://github.com/kirtiaga/Food-Delivery-System/pull/1) targeting `dev`; open and not merged

**Follow-up:**

- Add server-side JWT revocation or refresh-token rotation in a later security
  change; the current logout removes browser cookies only.
