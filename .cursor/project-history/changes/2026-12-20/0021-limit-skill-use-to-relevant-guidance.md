## 2026-12-20 00:21 +05:30 - Limit skill use to relevant guidance

**Status:** complete

**Requested by:** User

**Category:** documentation

**Reason:**
The user requested that only skills required for the current task be used.

**Files modified:**

- `.cursor/skills/mandatory-skill/SKILL.md` - explicitly prohibits loading,
  invoking, or applying unrelated skills and requires reassessment if scope changes
- `.cursor/project-history/CHANGE_LOG.md` - recorded this guidance change

**Before/after behavior:**

- Before: skill routing selected applicable project skills but did not
  explicitly prohibit use of unrelated skills
- After: only task-relevant skills are to be used

**Validation:**

- Reviewed the updated routing instructions and change-log entry
- Result: passed

**Commit/push:**

- Commit: not performed
- Push: not performed
