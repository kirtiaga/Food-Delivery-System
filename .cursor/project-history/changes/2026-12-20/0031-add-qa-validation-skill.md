## 2026-12-20 00:31 +05:30 - Add QA validation skill

**Status:** complete

**Requested by:** User

**Category:** documentation, test

**Reason:**
Feature and bug work needs consistent senior-QA validation and focused,
behavior-based test cases.

**Files added:**

- `.cursor/skills/qa-validation/SKILL.md` - defines senior-QA validation,
  focused test-case expectations, and truthful test reporting

**Files modified:**

- `.cursor/skills/mandatory-skill/SKILL.md` - routes feature and bug work
  through QA validation and reserves PR review guidance for review tasks
- `.cursor/project-history/CHANGE_LOG.md` - records this guidance

**Implementation:**

- Added risk-based QA workflow and automated/manual test-case expectations
- Included project-specific checks for role access, order/trip flows, delivery
  fees, Saver batching, rider assignment, COD, React states, and SQL Server
- Required honest reporting of validation limits and unresolved risks

**Removed or replaced behavior:**

- Removed the blanket routing of implementation/testing/debugging work through
  the PR-review skill; feature and bug changes now use QA validation instead

**Alternatives considered:**

- Reusing the PR-review skill for all test work - rejected because reviewing a
  change and validating feature behavior are distinct tasks
- Running every project test for every change - rejected in favor of relevant,
  risk-based coverage

**Validation:**

- Reviewed the new skill and mandatory routing for relevance and consistency
- `git diff --check`
- Result: passed

**Tests:**

- No application tests were applicable to this documentation-only change

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- Apply the QA skill to future feature and bug work; adapt commands to the
  implemented test tooling when the application is present
