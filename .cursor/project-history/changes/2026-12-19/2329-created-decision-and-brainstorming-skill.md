## 2026-12-19 23:29 +05:30 - Created decision and brainstorming skill

**Status:** complete

**Requested by:** User

**Category:** documentation, architecture

**Reason:**
The project needed a repeatable process for clarifying requirements,
brainstorming options, comparing trade-offs, obtaining approval, and recording
decisions before implementation.

**Files added:**

- `.cursor/skills/decision-brainstorming/SKILL.md` - defines structured decision framing, brainstorming, option comparison, recommendations, approval, and history recording

**Files modified:**

- `.cursor/skills/mandatory-skill/SKILL.md` - routes architecture, requirements, feature, library, UX, and trade-off decisions to the new skill
- `.cursor/skills/project-change-log/SKILL.md` - requires decision work to update project decision and change history

**Files removed:**

- None

**Implementation:**

- Added explicit must/should/could/will-not requirements
- Added constraint discovery and non-promise option generation
- Added a decision matrix and structured recommendation format
- Added approval gates for architecture, security, destructive, and
  requirements-sensitive choices
- Added rules for recording decisions and resuming unfinished decisions

**Removed or replaced behavior:**

- None

**Alternatives considered:**

- A single informal brainstorming response - rejected because it can lose requirements and repeat unresolved decisions
- Implementing immediately after presenting options - rejected because it does not preserve user approval

**Validation:**

- Verified the skill file and mandatory routing references
- Result: passed

**Tests:**

- No executable tests were applicable because this is project guidance documentation

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- Use this skill whenever requirements or implementation approaches are ambiguous
