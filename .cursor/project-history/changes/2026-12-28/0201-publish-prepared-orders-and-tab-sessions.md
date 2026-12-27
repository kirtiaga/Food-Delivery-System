## 2026-12-28 02:01 +05:30 - Publish prepared orders and tab sessions

**Status:** complete

**Requested by:** user

**Category:** documentation

**Reason:** The user requested publishing all current work and opening a pull request.

**Files added:**

- `.cursor/project-history/changes/2026-12-28/0201-publish-prepared-orders-and-tab-sessions.md` - record publication checks and branch.

**Files modified:**

- `.cursor/project-history/CHANGE_LOG.md` - index this record.

**Files removed:** None

**Implementation:**

- Prepare branch `feature/prepared-order-workflow` from `feature/flexible-delivery-addresses` (PR #20), which contains the earlier unmerged work required by these changes.
- Publish to `origin` and open a pull request targeting `dev`.
- Include the prepared order workflow, independent tab sessions, checkout address cards, city-change cancellation, order and menu UI improvements, and unpublished project history.
- Exclude files with only line-ending changes and ignored credential files `.env` and `Password`.

**Removed or replaced behavior:** None

**Alternatives considered:**

- Start from `dev` - would require separating changes that depend on earlier unmerged features.
- Update PR #20 - the user requested raising a new pull request.

**Validation:**

- Backend pytest: passed, 291 passed, 19 skipped.
- Frontend tests: passed, 160 passed in 14 files.
- Frontend build, ESLint, Black, and Ruff: passed.
- Prettier: passed except for mixed line endings in the working copy of `frontend/src/styles.css`; the content matches the formatted output, and Git normalizes committed line endings.
- Reviewed the final changes and checked for credentials: no secrets found.

**Tests:** Full backend and frontend test suites.

**Commit/push:**

- Commit: this record is included in the publication commit.
- Push: authorized by the user to `origin/feature/prepared-order-workflow`.

**Follow-up:**

- Apply migration 015 to other deployment databases.
- Migration 014 remains unapplied to local `FoodDelivery_Test`.
- Do not merge without user approval.
