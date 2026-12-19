## 2026-12-19 23:26 +05:30 - Created project governance and review skills

**Status:** complete

**Requested by:** User

**Category:** documentation, security, PR feedback

**Reason:**
The project needed repository-specific AI guidance, explicit Git permission
controls, and a persistent record of implementation work.

**Files added:**

- `.cursor/skills/mandatory-skill/SKILL.md` - requires explicit permission for commits, pushes, and PR actions; routes every task to relevant project skills
- `.cursor/skills/project-change-log/SKILL.md` - defines append-only project history rules
- `.cursor/project-history/CHANGE_LOG.md` - stores dated implementation and change history
- `.cursor/project-history/DECISIONS.md` - stores architecture and trade-off decisions
- `.cursor/project-history/OPEN_ISSUES.md` - stores unresolved bugs, blockers, and deferred work
- `.cursor/skills/pr-review/CHECKLIST.md` - records Python, React, SQL Server, and SSMS review checks
- `.cursor/skills/pr-review/STANDARDS.md` - records project review standards
- `.cursor/skills/pr-review/SKILL.md` - defines the repository PR review workflow

**Files modified:**

- `.cursor/skills/pr-review/SKILL.md` - linked the mandatory and project-change-log skills
- `.cursor/skills/mandatory-skill/SKILL.md` - added project-change-log to mandatory skill routing

**Files removed:**

- `.cursor/skills/repository-workflow/SKILL.md` - renamed to `mandatory-skill/SKILL.md`

**Implementation:**

- Adapted project skills for a Python backend and React frontend
- Replaced .NET and MySQL guidance with Python and SQL Server/SSMS guidance
- Added explicit permission gates for commit, push, PR approval, merge, comment, and thread actions
- Added append-only project history files and entry formats
- Added review scope, severity, testing, security, database, and food-delivery-domain checks

**Removed or replaced behavior:**

- Removed generic project-neutral PR guidance and any .NET/C#/MySQL references
- Replaced the generic repository-workflow name with `mandatory-skill`

**Alternatives considered:**

- One CHANGE_LOG file only - rejected because separate decision and open-issue records make active work easier to review
- External database or issue tracker - deferred until the project implementation exists
- Automatic Git commit or push - rejected; all Git write actions require explicit user permission

**Validation:**

- Inspected all created skill and history files
- Searched skill markdown for `.NET`, `C#`, `MySQL`, EF, and .NET tooling: no matches
- Result: passed

**Tests:**

- No executable tests were applicable because the repository currently contains only project skill and history files

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- Populate framework-specific details once the Python and React source structure exists
- Add initial implementation status and decisions after project code is created
