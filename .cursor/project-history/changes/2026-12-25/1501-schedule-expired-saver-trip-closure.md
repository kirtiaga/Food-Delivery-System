## 2026-12-25 15:01 +05:30 - Schedule expired Saver trip closure

**Status:** complete

**Requested by:** User

**Category:** feature, backend, test, documentation, decision

**Reason:**
Expired Saver trips currently close when order placement or rider availability
requests invoke the existing cleanup helper. A trip can remain open if both
workflows are idle, so an external scheduler needs a safe command to close it.

**Files added:**

- `backend/tests/test_scheduler_commands.py` - verify scheduled closure,
  filtering, and repeat-run behavior.

**Files modified:**

- `backend/app/commands.py` - add the externally schedulable Flask CLI command.
- `README.md` - document the command and 30-second production schedule.
- `.cursor/project-history/DECISIONS.md` - record the approved scheduler
  architecture.
- `.cursor/project-history/OPEN_ISSUES.md` - track any host-specific scheduler
  deployment configuration that is outside this repository.
- `.cursor/project-history/CHANGE_LOG.md` - index this feature.

**Files removed:**

- None

**Implementation:**

- Branch: `feature/saver-trip-expiry-scheduler`, based on `origin/dev` at
  `8f962ee`.
- Added a Flask CLI command that invokes the existing SQL Server-locked,
  idempotent `close_expired_saver_trips` helper and commits its transaction.
- Document an external scheduler invocation every 30 seconds. Keep
  host-specific service configuration out of scope because the repository has
  no deployment target or scheduler configuration.

**Removed or replaced behavior:**

- None

**Alternatives considered:**

- Run APScheduler inside Flask - rejected because application reloads and
  multiple web workers can start duplicate in-process schedulers, and this
  would add a runtime dependency.
- Keep request-triggered cleanup only - rejected because idle expired trips
  can stay open indefinitely.

**Validation:**

- `.venv\Scripts\python.exe -m pytest -p no:cacheprovider backend/tests/test_scheduler_commands.py backend/tests/test_ordering.py backend/tests/test_rider.py` - 26 passed.
- `.venv\Scripts\python.exe -m ruff check backend/app/commands.py backend/app/trip_matching.py backend/tests/test_scheduler_commands.py` - passed.
- `.venv\Scripts\python.exe -m black --check --workers 1 backend/app/commands.py backend/tests/test_scheduler_commands.py` - passed.
- Prettier check on README and project-history files - passed.
- `git diff --check` - passed.
- Frontend build and tests - not run; no frontend code changed.

**Tests:**

- Added and ran tests for expired Saver closure, unaffected future or non-Saver
  trips, and an idempotent second run.

**Commit/push:**

- Commit: `510d936` - implement the external scheduler CLI command and tests.
- Push: `origin/feature/saver-trip-expiry-scheduler`.
- Pull request: [#5](https://github.com/kirtiaga/Food-Delivery-System/pull/5),
  merged into `dev` with merge commit `9aff6dc`.

**Follow-up:**

- Configure the production host's scheduler to invoke the documented command
  every 30 seconds when the deployment target is selected.
