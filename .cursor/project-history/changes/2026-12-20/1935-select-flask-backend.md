## 2026-12-20 19:35 +05:30 - Select Flask backend

**Status:** complete

**Requested by:** User

**Category:** architecture

**Reason:**
Resolve the previously deferred Python backend framework choice.

**Files added:**

- `.cursor/project-history/changes/2026-12-20/1935-select-flask-backend.md` - records this decision

**Files modified:**

- `.cursor/project-history/DECISIONS.md` - record Flask as the approved backend framework
- `.cursor/project-history/CHANGE_LOG.md` - index this entry
- `.cursor/skills/project-context/SKILL.md` - apply Flask-specific project context
- `.cursor/skills/pr-review/SKILL.md` - guide reviews to expect Flask
- `.cursor/skills/pr-review/STANDARDS.md` - apply Flask and SQL Server script conventions
- `docs/PROJECT_CONTEXT.md` - identify Flask as the backend framework
- `README.md` - update backend setup status and next steps

**Files removed:**

- None

**Implementation:**

- Selected Flask for the Python REST API backend.
- Updated current project guidance and setup documentation. No application
  scaffolding or dependencies were added.

**Removed or replaced behavior:**

- The backend framework is no longer undecided.

**Alternatives considered:**

- Django and FastAPI - not selected; Flask was explicitly chosen by the user.

**Validation:**

- Prettier check for changed Markdown files - passed
- `git diff --check` - passed

**Tests:**

- No application behavior changed; automated application tests were not applicable.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- Add Flask dependencies and application structure when backend implementation begins.
