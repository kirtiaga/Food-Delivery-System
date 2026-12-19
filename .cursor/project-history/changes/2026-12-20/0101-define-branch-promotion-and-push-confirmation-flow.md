## 2026-12-20 01:01 +05:30 - Define branch promotion and push confirmation flow

**Status:** complete

**Requested by:** User

**Category:** documentation

**Reason:**
The user wants feature and bug changes promoted through feature/bugfix, dev,
and main branches, with the destination branch confirmed before each push.

**Files added:**

- `.cursor/project-history/changes/2026-12-20/0101-define-branch-promotion-and-push-confirmation-flow.md`
  - records the workflow change

**Files modified:**

- `.cursor/skills/mandatory-skill/SKILL.md` - require destination branch
  confirmation before each push and define validation gates for promotion
- `.cursor/skills/branch-naming/SKILL.md` - document the `feature/*` or
  `bugfix/*` -> `dev` -> `main` workflow
- `.cursor/project-history/CHANGE_LOG.md` - link this dated record

**Implementation:**

- Require explicit destination branch confirmation before each push unless
  named in the current request
- Define feature/bugfix -> dev -> main promotion with QA, test, and release
  validation gates
- Prevent automatic branch promotion when checks pass

**Removed or replaced behavior:**

- Replaced relying only on the current upstream/branch to select push targets
  with user-confirmed destination selection

**Validation:**

- Reviewed both Git workflow skills for consistent branch/permission rules
- Result: passed

**Tests:**

- No application tests were applicable to this documentation-only change

**Commit/push:**

- Commit: not performed
- Push: not performed
