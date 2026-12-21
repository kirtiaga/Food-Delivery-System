## 2026-12-21 08:41 +05:30 - Review backend foundation and define feature PR workflow

**Status:** complete

**Requested by:** User

**Category:** backend, documentation

**Reason:**
Review the initial Flask backend changes and record the user's standing
authorization to open a PR for each future completed feature.

**Files added:**

- `.cursor/project-history/changes/2026-12-21/0841-review-backend-and-automate-feature-prs.md` - records review results and the approved workflow

**Files modified:**

- `.cursor/project-history/CHANGE_LOG.md` - index this entry
- `.cursor/project-history/DECISIONS.md` - record the feature PR workflow
- `.cursor/skills/mandatory-skill/SKILL.md` - define standing commit/push/PR scope
- `.cursor/skills/branch-naming/SKILL.md` - document the feature-to-PR promotion flow
- `README.md` - document the repository's feature PR workflow

**Files removed:**

- None

**Implementation:**

- Reviewed the uncommitted Flask backend foundation and found no significant
  correctness or security issues.
- Recorded standing authorization for future completed features to be
  committed on their feature branch, pushed to `origin`, and opened as a PR
  targeting `dev` after applicable checks and review pass.
- Explicitly excluded the current `feature/flask-backend-foundation` changes
  from this standing authorization because the user specified "from next time".
- The authorization does not cover direct pushes to `dev` or `main`, merging,
  force-pushing, or unrelated GitHub actions.
- Added the decision at the end of `DECISIONS.md` to preserve chronological
  history ordering.

**Removed or replaced behavior:**

- Future completed feature PRs no longer require a separate confirmation for
  the authorized feature-branch commit, push, and PR creation steps.

**Alternatives considered:**

- Ask for permission before every future feature commit, push, and PR - not
  selected after the user explicitly authorized those steps as a standing
  workflow.
- Automatically merge PRs or push directly to `dev` - not authorized.

**Validation:**

- Backend review: no significant findings
- `.venv\Scripts\python.exe -m pytest -q` - passed (3 tests)
- `npm run python:format:check` - passed
- `npm run python:lint` - passed
- Flask `GET /health` against `FoodDelivery_Test` - passed (HTTP 200)
- Targeted Prettier checks - passed
- `npm run format:check` - failed on 25 pre-existing Markdown files outside the
  reviewed change set; all changed Markdown files pass targeted Prettier checks
- `git diff --check` - passed

**Tests:**

- No application code changed in this workflow update.

**Commit/push:**

- Commit: `fef980f` - created on `feature/flask-backend-foundation`
- Push: `dev` pushed to `origin/dev` by fast-forward under separate explicit
  user instruction for this current branch
- Current backend foundation branch was excluded from the standing future
  feature authorization; its promotion was separately requested.

**Follow-up:**

- Apply the new automatic feature PR workflow to the next completed feature.
