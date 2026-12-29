## 2026-12-29 20:05 +05:30 - Raise profile menu pull request

**Status:** complete

**Requested by:** user

**Category:** feature

**Reason:**
The user asked to raise a pull request against `dev` for the profile menu, change password, and dashboard welcome work.

**Files added:**

- `.cursor/project-history/changes/2026-12-29/2005-raise-profile-menu-pr.md` - records this change

**Files modified:**

- `.cursor/project-history/CHANGE_LOG.md` - index this entry

**Files removed:**

- None

**Implementation:**

- Created `feature/profile-menu` from `dev` for the account menu, password change, dashboard greeting, and aligned dashboards.
- Left unrelated local migration and 2026-12-28 history changes out of the commit.
- The earlier in-progress 12:24 entry was completed by the later entries from the same day.

**Removed or replaced behavior:**

- None

**Alternatives considered:**

- Include all local changes - rejected because the migration work is unrelated

**Validation:**

- ESLint passed with two fast-refresh warnings; Prettier, Ruff, Black, and the frontend build passed
- Result: passed

**Tests:**

- `pytest backend/tests/test_change_password.py backend/tests/test_auth.py`: 42 passed
- Full frontend suite: 192 of 197 passed under parallel load; the five failures were timeouts
- Serial rerun of the four affected files: 55 passed

**Commit/push:**

- Commit: included in the commit on `feature/profile-menu` at the user's request
- Push: `origin/feature/profile-menu` for a pull request into `dev`

**Follow-up:**

- None
