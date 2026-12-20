## 2026-12-20 19:27 +05:30 - Align project skills with approved guides

**Status:** complete

**Requested by:** User

**Category:** documentation

**Reason:**
Make the Clean Code handbook and the food-delivery ecosystem ERD durable
references for future project work, while keeping the documented Python, React,
and SQL Server stack authoritative over conflicting examples in source PDFs.

**Files added:**

- `.cursor/project-history/changes/2026-12-20/1927-align-project-skills-with-approved-guides.md` - records this skill and context update

**Files modified:**

- `.cursor/skills/project-context/SKILL.md` - add the approved source hierarchy and practical Clean Code guidance
- `docs/PROJECT_CONTEXT.md` - identify the current guide PDFs and clarify conceptual versus implemented database design
- `.cursor/project-history/CHANGE_LOG.md` - index this entry

**Files removed:**

- None

**Implementation:**

- Added a source hierarchy distinguishing product/context requirements, code
  quality guidance, the conceptual ERD, and the implemented SQL Server schema.
- Recorded concise Clean Code practices for naming, function and module scope,
  comments, error handling, testing, and configured tools.
- Clarified that existing SQL Server object names must be preserved unless an
  explicitly approved migration changes them.

**Removed or replaced behavior:**

- None

**Alternatives considered:**

- Replacing existing database object names to match a naming example - rejected because it is unrelated to the requested skill update and could require a breaking migration.

**Validation:**

- `npx prettier --check .cursor/skills/project-context/SKILL.md docs/PROJECT_CONTEXT.md .cursor/project-history/CHANGE_LOG.md .cursor/project-history/changes/2026-12-20/1927-align-project-skills-with-approved-guides.md`
  - Result: passed
- `git diff --check`
  - Result: passed

**Tests:**

- No application behavior changed; automated application tests were not
  applicable.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- None
