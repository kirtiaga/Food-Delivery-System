## 2026-12-21 14:49 +05:30 - Document project startup workflow

**Status:** complete

**Requested by:** User

**Category:** documentation

**Reason:**
The user expects "start the project" to start all required local services,
verify them, and leave them running for use.

**Files added:**

- `.cursor/project-history/changes/2026-12-21/1449-start-project-workflow.md` - record the requested startup workflow and validation
- `.env` - local ignored development configuration with a generated JWT signing secret and Windows-auth SQL Server test connection; not committed

**Files modified:**

- `.cursor/skills/project-context/SKILL.md` - define the start, verify, and keep-running workflow
- `.cursor/project-history/CHANGE_LOG.md` - index this change

**Files removed:**

- None

**Implementation:**

- When asked to start the project, inspect configuration, start the configured
  Flask and React/Vite services, ensure the configured SQL Server is reachable,
  verify frontend and database-backed health responses, and leave services
  running.
- Do not invent missing credentials, expose secrets, substitute production or
  in-memory databases, or claim startup succeeded when checks fail.

**Removed or replaced behavior:**

- None

**Alternatives considered:**

- Start only the frontend - rejected because the auth UI depends on Flask and
  the configured SQL Server database.
- Start the app with an ephemeral test database when normal config is missing
  - rejected because that would not be the configured development project.

**Validation:**

- Confirmed `MSSQL$SQLEXPRESS` was already running.
- Confirmed the repository virtual environment and installed frontend
  dependencies were available.
- Started Flask as a detached long-lived process on `127.0.0.1:5000`.
- Started Vite as a detached long-lived process on `127.0.0.1:5173`.
- `GET http://127.0.0.1:5173/` - HTTP 200; Food Delivery HTML title present.
- `GET http://127.0.0.1:5000/health` - HTTP 200; SQL Server health check
  returned `{"status":"ok"}`.
- Confirmed both application ports are listening.
- `git check-ignore .env` - confirmed local configuration is ignored.

**Tests:**

- Not applicable; this is a startup workflow documentation change.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- Keep the detached application services running for the user.
