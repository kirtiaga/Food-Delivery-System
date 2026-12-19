# Food-Delivery-System Decisions

This file records architecture and implementation decisions, alternatives,
trade-offs, and consequences.

---

## 2026-12-19 - Use a Python and React project stack

**Context:** The project is a food delivery system, and the repository is empty.
The user's requested stack supersedes earlier generic and .NET/MySQL guidance.

**Decision:** Review and implementation work will target Python for the backend
and React for the frontend. SQL Server is the database platform, with SSMS used
for database and script review.

**Reason:** This matches the user's explicit project requirements.

**Alternatives rejected:**

- .NET/C# backend - rejected because the user specified Python
- MySQL - rejected because the user specified SQL Server
- Framework-specific assumptions - deferred until project manifests and source
  files establish Django, FastAPI, Flask, or another framework

**Consequences:**

- Skills include Python, React, SQL Server, and SSMS checks
- Framework details must be discovered from manifests and source
- Database migrations and scripts must use SQL Server-compatible behavior

**Supersedes:** None

## 2026-12-20 - Use the provided product PDFs as the project source of truth

**Context:** Three product PDFs define the roles, screens, APIs, statuses,
batching, and delivery behavior for the Food-Delivery-System.

**Decision:** Use these PDF requirements as the canonical product context,
documented in `docs/PROJECT_CONTEXT.md`, with implementation routed through
the `project-context` skill.

**Reason:** This keeps future work aligned with the same customer, restaurant,
rider, Express, Saver, and smart-batching requirements.

**Alternatives rejected:**

- Implementing from memory or chat summaries - rejected
- Treating prototype-only behavior as production requirements - rejected
- Following PostgreSQL/Node.js text in the PDF over the approved Python,
  React, and SQL Server stack - rejected

**Consequences:**

- Feature, bug, review, test, and architecture work must check product context
- Source details remain in the repository instead of only chat history
- Product conflicts require a recorded decision before implementation

**Supersedes:** None

## 2026-12-19 - Use structured decision and brainstorming

**Context:** The project can make many architecture and implementation
choices across Python, React, SQL Server, security, UX, and delivery workflows.

**Decision:** Use the `decision-brainstorming` skill before meaningful or
ambiguous decisions. Present options and trade-offs, obtain explicit approval
for high-impact choices, and record approved decisions in project history.

**Reason:** This keeps decisions evidence-based, avoids hidden assumptions,
preserves user control, and prevents repeated brainstorming on resolved topics.

**Alternatives rejected:**

- Selecting approaches without presenting trade-offs - rejected
- Implementing every discovered option - rejected
- Using an external decision system - deferred until the repository requires it

**Consequences:**

- Ambiguous implementation choices may pause for clarification or approval
- Approved decisions become persistent project standards
- The project history can distinguish resolved decisions from open issues

**Supersedes:** None
