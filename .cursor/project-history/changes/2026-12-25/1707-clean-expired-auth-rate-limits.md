## 2026-12-25 17:07 +05:30 - Clean expired authentication rate limits

**Status:** complete

**Requested by:** User

**Category:** backend, database, test, documentation

**Reason:** Persistent SQL Server authentication throttle rows remain after
their login or registration windows have expired.

**Files added:**

- `backend/tests/test_auth_commands.py` - cover safe cleanup at the longest
  configured authentication window.

**Files modified:**

- `backend/app/commands.py` - add the persistent rate-limit cleanup command.
- `README.md` - document the CLI command and external schedule.
- `.cursor/project-history/DECISIONS.md` - record the cleanup mechanism.
- `.cursor/project-history/OPEN_ISSUES.md` - separate page extraction and
  production scheduling follow-ups from completed cleanup behavior.
- `.cursor/project-history/CHANGE_LOG.md` - index this change.
- `.cursor/project-history/changes/2026-12-25/1501-schedule-expired-saver-trip-closure.md` - record PR #5's merge.

**Files removed:**

- None

**Implementation:**

- Branch: `feature/auth-rate-limit-cleanup`, based on
  `origin/feature/saver-trip-expiry-scheduler` at `fa9249a`.
- Added `purge-expired-auth-rate-limits`, which deletes rows only after the
  longest configured login or registration window has elapsed.
- Kept cleanup in a repeatable external CLI command, outside authentication
  requests.

**Removed or replaced behavior:** None

**Alternatives considered:**

- Keep expired throttle rows indefinitely - rejected because it grows the
  persistent table without benefit after the longest configured window.
- Delete rows inside login/register requests - rejected because cleanup should
  not add scans to user-facing authentication requests.

**Validation:**

- `.venv\Scripts\python.exe -m pytest -p no:cacheprovider backend/tests/test_auth_commands.py backend/tests/test_auth.py backend/tests/test_scheduler_commands.py -q` - 28 passed.
- Ruff lint and format checks passed.
- Python compile check and `git diff --check` passed.
- Prettier check: passed.

**Tests:** Covers cleanup at the longest configured authentication window and
idempotent empty-table behavior.

**Commit/push:**

- Commit: not performed
- Push: not performed
- Pull request: pending; if opened, wait for the user's merge approval.

**Follow-up:** Define admin page module boundaries and configure the deployed
host to schedule authentication cleanup.
