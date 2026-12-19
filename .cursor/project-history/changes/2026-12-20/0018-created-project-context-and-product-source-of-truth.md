## 2026-12-20 00:18 +05:30 - Created project context and product source-of-truth

**Status:** complete

**Requested by:** User

**Category:** documentation, architecture, feature

**Reason:**
The project needed persistent requirements and UX context based on the three
provided PDFs so future implementation would not drift away from the approved
food delivery, restaurant, rider, and smart-batching scope.

**Files added:**

- `docs/PROJECT_CONTEXT.md` - canonical product, architecture, screen, API,
  batching, database, security, and testing context
- `.cursor/skills/project-context/SKILL.md` - mandatory routing and rules for
  applying project context to every task

**Files modified:**

- `.cursor/skills/mandatory-skill/SKILL.md` - routes all project work through
  `project-context`

**Files removed:**

- None

**Implementation:**

- Captured the three-role Customer, Restaurant, and Rider flows
- Captured Express and Saver pricing and estimated behavior
- Captured the 300-meter, 10-minute, four-order, and restaurant-match batching
  rules
- Captured order, trip, cancellation, pickup, delivery, and COD lifecycles
- Captured core SQL Server entities and API families
- Captured concurrency and testing priorities
- Made Python, React, and SQL Server the active technology stack

**Removed or replaced behavior:**

- PDF PostgreSQL/Node.js references are not considered active project choices
- Prototype in-memory behavior is excluded from production requirements

**Alternatives considered:**

- Using only the PDF text as scattered context - rejected because it can drift
- Copying prototype state into the backend - rejected because production state
  must be persisted and server-authoritative
- Recreating PostgreSQL/Node.js from one PDF section - rejected because the
  user's Python/React/SQL Server stack supersedes it

**Validation:**

- Reviewed all three provided PDF contents
- Verified the project context and skill files
- Prettier formatting check passed
- ESLint check passed

**Tests:**

- No executable tests were applicable

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- Create a framework-specific implementation plan after framework decisions
- Resolve Django, FastAPI, or Flask
- Resolve React setup and routing conventions
- Add SQL Server connection and migration conventions
