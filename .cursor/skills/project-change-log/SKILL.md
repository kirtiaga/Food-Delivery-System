---
name: project-change-log
description: >-
  Maintains a persistent, detailed record of every implementation, bug fix,
  feature, removal, decision, test, and validation performed in
  Food-Delivery-System. Use for every project task.
---

# Food-Delivery-System Project Change Log

Follow this skill for every change made to the repository until the project is
finished.

The persistent records are stored in:

- [CHANGE_LOG.md](../../project-history/CHANGE_LOG.md) - navigation index
- `../../project-history/changes/YYYY-MM-DD/HHMM-short-title.md` - one detailed
  record per work item
- [DECISIONS.md](../../project-history/DECISIONS.md)
- [OPEN_ISSUES.md](../../project-history/OPEN_ISSUES.md)

Keep detailed change records in separate files grouped by date. Name each
record `HHMM-short-title.md` using the project's local time and a concise
lowercase hyphenated title. Update `CHANGE_LOG.md` with a link under the
matching date; do not put full change details in the index.

## Mandatory behavior

Apply `decision-brainstorming` before a non-trivial or ambiguous architecture,
requirements, feature, library, API, UX, database, security, or trade-off
decision. Record the approved result in `DECISIONS.md` and the task history in
the relevant dated change-entry file.

Before making a change:

1. Read the existing project history files.
2. Create or update the work item's dated entry file before implementation
   when the change is more than a trivial read-only task.
3. Record the reason for the change and the affected files.
4. Use the relevant project skills, standards, and checklists.

After making a change:

1. Complete the work item's entry file and update the index for every added,
   modified, removed, renamed, or restored file or behavior.
2. Record the reason, implementation summary, alternatives considered, tests,
   validation, limitations, and follow-up work.
3. Update `DECISIONS.md` for architecture, framework, API, database, security,
   dependency, UX, or trade-off decisions.
4. Update `OPEN_ISSUES.md` for bugs, blockers, deferred work, and temporary
   limitations.
5. Reconcile the entry if implementation changes during the task.

Never delete historical entries. Corrections must be added as superseding
entries with a clear explanation.

## Scope

Record changes of all sizes, including:

- Features
- Bug fixes
- Refactors
- File additions
- File removals
- Renames and moves
- Dependency additions or removals
- Database schema and migration changes
- API contract changes
- Python backend changes
- React frontend changes
- SQL Server and SSMS scripts
- Configuration and environment template changes
- Tests and test removals
- Documentation updates
- Build, lint, or CI changes
- PR comment resolutions
- Security fixes
- Performance fixes
- Reverted work
- Temporary workarounds
- External package or service decisions

## Entry-file format

Use this structure in each dated entry file:

```markdown
## YYYY-MM-DD HH:MM TZ - <short title>

**Status:** planned | in progress | complete | blocked | reverted

**Requested by:** <user or source>

**Category:** feature | bug | refactor | removal | dependency | database | API |
frontend | backend | test | documentation | security | performance | PR feedback

**Reason:**
<Why the change is needed>

**Files added:**

- `<path>` - <why it exists>

**Files modified:**

- `<path>` - <what changed and why>

**Files removed:**

- `<path>` - <why it was removed>

**Implementation:**

- <Small and large implementation details>

**Removed or replaced behavior:**

- <What no longer exists and why>, or `None`

**Alternatives considered:**

- <Alternative> - <why accepted or rejected>

**Validation:**

- <Command or manual check>
- Result: passed | failed | not run | not applicable

**Tests:**

- <Test added, changed, removed, or run>

**Commit/push:**

- Commit: not performed | commit hash and reason
- Push: not performed | remote and branch

**Follow-up:**

- <Remaining work or deferred item>, or `None`
```

For a one-line edit, use a shorter entry, but still record the file, reason,
before/after behavior, validation, and commit/push status. Never append
detailed work entries to `CHANGE_LOG.md`; it is only an index.

## Decision format

Add decisions to `DECISIONS.md`:

```markdown
## YYYY-MM-DD - <decision title>

**Context:** <Situation and constraints>

**Decision:** <What was selected>

**Reason:** <Why>

**Alternatives rejected:** <Options and reasons>

**Consequences:** <Benefits, risks, and follow-up>

**Supersedes:** <Previous decision entry>, or `None`
```

## Open-issue format

Add unresolved items to `OPEN_ISSUES.md`:

```markdown
## <issue title>

- Status: open | blocked | deferred
- Added: YYYY-MM-DD
- Affected area:
- Reason:
- Needed next step:
- Workaround: None or description
```

## Synchronization

Keep the history synchronized with the code. If a change is reverted:

- Add a new reverted entry.
- Explain why it was reverted.
- Identify whether follow-up work remains.
- Do not erase the original entry.

If code and history conflict, inspect the repository diff and add a corrective
entry rather than silently changing or deleting previous history.
