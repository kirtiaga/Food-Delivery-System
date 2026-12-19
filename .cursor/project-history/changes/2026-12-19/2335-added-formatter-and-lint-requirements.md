## 2026-12-19 23:35 +05:30 - Added formatter and lint requirements

**Status:** complete

**Requested by:** User

**Category:** documentation, testing

**Reason:**
The project needed consistent code formatting and lint validation for its
Python backend and React frontend before implementation review and merge.

**Files added:**

- None

**Files modified:**

- `.cursor/skills/pr-review/STANDARDS.md` - added formatter and linter standards
- `.cursor/skills/pr-review/CHECKLIST.md` - added Prettier, ESLint, Python formatter, and Python linter checks
- `.cursor/skills/pr-review/SKILL.md` - added example formatting and lint commands

**Files removed:**

- None

**Implementation:**

- React and JavaScript/TypeScript code use Prettier and ESLint when configured
- Python code uses the repository's established formatter and linter
- Targeted formatting and lint checks are preferred for changed files
- New formatter or linter configuration requires repository approval
- Validation status must be passed, failed, not run, or not applicable

**Removed or replaced behavior:**

- Generic formatting guidance was replaced with explicit Python and React requirements

**Alternatives considered:**

- Formatting the entire repository automatically - rejected unless required; prefer changed-file or relevant-scope checks
- Adding new tools immediately - rejected because existing project configuration must be discovered first

**Validation:**

- Verified Prettier, ESLint, Python formatter, and linter references
- Result: passed

**Tests:**

- No executable tests were applicable

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- Discover actual repository scripts once Python and React source files exist
- Run the smallest formatter, lint, build, and test commands for each change
