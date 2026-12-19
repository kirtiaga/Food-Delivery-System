## 2026-12-20 00:15 +05:30 - Created branch-naming skill

**Status:** complete

**Requested by:** User

**Category:** documentation, repository setup

**Reason:**
Feature and bug work needed consistent, descriptive Git branch names.

**Files added:**

- `.cursor/skills/branch-naming/SKILL.md` - defines `feature/` and `bugfix/` branch conventions

**Files modified:**

- `.cursor/skills/mandatory-skill/SKILL.md` - routes Git branch creation and renaming through the branch-naming skill

**Files removed:**

- None

**Implementation:**

- Added `feature/<descriptive-slug>` for feature work
- Added `bugfix/<descriptive-slug>` for bug fixes
- Defined lowercase hyphenated slug rules
- Defined creation from `dev` unless another base is approved
- Added no-delete, no-push, and no-merge rules

**Removed or replaced behavior:**

- Replaced undefined branch naming with explicit feature and bug conventions

**Alternatives considered:**

- Prefixing bug branches with `fix/` - rejected because the user requested the same descriptive naming pattern for bugs
- Including ticket numbers automatically - deferred because ticket context may not exist

**Validation:**

- Verified skill routing and branch naming examples
- Result: passed

**Tests:**

- No executable tests were applicable

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- Use `feature/<slug>` or `bugfix/<slug>` for future feature and bug work
