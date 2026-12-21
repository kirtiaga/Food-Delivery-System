## 2026-12-20 19:45 +05:30 - Create Flask backend foundation

**Status:** complete

**Requested by:** User

**Category:** backend, test, documentation

**Reason:**
Start application development after the SQL Server schema and Flask framework
were selected, using the user's approved SQLAlchemy ORM preference.

**Branch:** `feature/flask-backend-foundation`, based on `dev`

**Files added:**

- `backend/app/__init__.py` - Flask application factory and configuration
- `backend/app/extensions.py` - Flask-SQLAlchemy extension
- `backend/app/health.py` - database-backed health endpoint
- `backend/tests/test_health.py` - health endpoint and configuration tests
- `requirements.txt` - backend runtime dependencies

**Files modified:**

- `.gitignore` - exclude local environment files
- `.cursor/project-history/DECISIONS.md` - record the approved SQLAlchemy persistence approach
- `.cursor/project-history/CHANGE_LOG.md` - index this work
- `.cursor/skills/project-context/SKILL.md` - record the approved persistence convention
- `README.md` and `docs/PROJECT_CONTEXT.md` - document backend setup and persistence
- `requirements-dev.txt` - include runtime and test dependencies
- `pyproject.toml` - configure focused Python test discovery

**Files removed:**

- None

**Implementation:**

- Added a Flask application factory that requires `DATABASE_URL`, initializes
  Flask-SQLAlchemy, and registers a database health endpoint.
- Added `GET /health`, which probes the configured database with `SELECT 1`
  and returns a generic `503` response with sanitized logging on failure.
- Added SQL Server runtime dependencies and pytest configuration. Tests use
  in-memory SQLite and do not mutate either SQL Server database.
- Documented a Windows-authenticated SQL Server ODBC connection example that
  targets `FoodDelivery_Test`.

**Removed or replaced behavior:**

- None

**Alternatives considered:**

- Direct `pyodbc` query handling - not selected; the user chose SQLAlchemy ORM.
- ORM-generated schema migrations - not selected; versioned SQL Server scripts
  remain authoritative for schema changes.

**Validation:**

- `.venv\Scripts\python.exe -m pytest -q` - passed (3 tests)
- `npm run python:format:check` - passed
- `npm run python:lint` - passed
- Flask `GET /health` against `FoodDelivery_Test` - passed (HTTP 200)
- Prettier check for changed Markdown files - passed
- `git diff --check` - passed

**Tests:**

- Three tests cover missing database configuration, healthy database
  connectivity, and a database failure response.
- SQL Server integration check confirmed the endpoint connects to the isolated
  `FoodDelivery_Test` database and returns HTTP 200.

**Commit/push:**

- Commit: `fef980f` - Flask backend foundation and related project guidance
- Push: promoted to `origin/dev` by fast-forward under the user's explicit
  instruction for this current branch

**Follow-up:**

- Implement the Saver matching service after the backend foundation is in place.
