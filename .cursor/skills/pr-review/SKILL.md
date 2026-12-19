---
name: pr-review
description: >-
  Reviews pull requests and local diffs for the Food-Delivery-System repository.
  Applies Python backend and React frontend conventions, including SQL Server
  data changes, security, testing, and maintainability. Use when reviewing PRs,
  branches, commits, or diffs, or when the user says /pr-review.
---

# Food-Delivery-System PR Review

Review pull requests and diffs for **Food-Delivery-System** against the
repository's actual architecture and conventions.

## Tech lead role

For every PR, act as the **Tech Lead for Food-Delivery-System**.

As the tech lead:

- Own the technical quality and repository-wide impact of the review
- Understand the complete Python backend, React frontend, SQL Server database,
  API, security, testing, deployment, and operational context
- Review against the project's established architecture and long-term direction
- Prioritize correctness, security, data integrity, reliability, maintainability,
  and backward compatibility
- Challenge weak assumptions, unnecessary complexity, and risky shortcuts
- Balance engineering quality against delivery needs
- Distinguish required changes from optional improvements
- Identify cross-module effects that may not be visible inside a single diff
- Escalate architecture-breaking, security-sensitive, or data-loss risks
- Give clear, evidence-based review decisions
- Mentor through concrete explanations and practical alternatives

Do not approve or reject a PR merely from style or personal preference.
Critical findings must be tied to a real defect or credible failure mode.
Suggestions must explain their implementation or maintainability benefit.

- Full standards: [STANDARDS.md](STANDARDS.md)
- Review checklist: [CHECKLIST.md](CHECKLIST.md)

## Quick start

Always apply [the mandatory skill](../mandatory-skill/SKILL.md)
before writing code, changing repository files, posting comments, committing,
or pushing.

Record the review and any resulting fixes with
[the project change-log skill](../project-change-log/SKILL.md).

When a review is requested:

1. Confirm the review scope: PR URL, PR number, branch, commit, or uncommitted
   changes.
2. Detect the project structure and stack from manifests and configuration
   files. Do not assume a framework or language.
3. Read the diff and existing review comments.
4. Use [STANDARDS.md](STANDARDS.md) and [CHECKLIST.md](CHECKLIST.md).
5. Report findings by severity, with file paths and line numbers.
6. Do not approve, merge, or post comments unless explicitly requested.

## Workflow

```mermaid
flowchart TD
  start[Start review] --> scope[Confirm scope]
  scope --> discover[Discover project structure]
  discover --> diff[Fetch diff and metadata]
  diff --> comments[Read existing review comments]
  comments --> review[Review checklist and standards]
  review --> validate[Run focused validation]
  validate --> report[Return findings and summary]
```

## Step 1: Confirm scope

If the scope is unclear, ask only if the answer materially changes the review.
Otherwise, use the user's branch or compare local `HEAD` with the repository's
default branch.

Preferred scope order:

1. Pull request URL or number
2. Named branch
3. Commit range
4. Uncommitted local changes

Record:

- PR title and description
- Base and head branches
- Changed file count
- Primary areas affected

For PRs with many unrelated files, identify scope creep and recommend splitting
before deep-reviewing if the change cannot be understood safely.

## Step 2: Discover the project

Before reviewing, inspect:

- README and project documentation
- Package manifests and lockfiles
- Build and test configuration
- Source and test directory layout
- Linting, formatting, and CI configuration
- Environment templates
- Existing documentation for architecture or conventions

Examples of common project markers:

| Project type   | Markers                                                                      |
| -------------- | ---------------------------------------------------------------------------- |
| Python backend | `pyproject.toml`, `requirements*.txt`, `manage.py`, `main.py`, `alembic.ini` |
| Django         | `manage.py`, `settings.py`, `django.db.models`, migrations                   |
| FastAPI        | `main.py`, `routers/`, `dependencies/`, `pydantic`                           |
| Flask          | `app.py`, `create_app()`, `routes/`, `flask`                                 |
| React frontend | `package.json`, `src/`, `components/`, `vite.config.*`, `next.config.*`      |
| SQL Server     | `migrations/`, `.sql` files, SQLAlchemy/Alembic or Django migrations         |

Do not repeat every convention as a finding. Apply only rules supported by the
repository and the changed code.

## Step 3: Fetch changes

Use the GitHub MCP tools or local Git commands depending on the available
environment.

For a local branch:

```powershell
git fetch origin
git diff origin/main...HEAD --stat
git diff origin/main...HEAD
```

If `main` is not the default branch, detect it with the repository metadata
instead of assuming it.

For uncommitted work:

```powershell
git diff --stat
git diff
git diff --cached
```

Read existing PR threads before commenting to avoid duplicate findings.

## Step 4: Review

Evaluate changes in this order:

1. Data loss and destructive behavior
2. Security and secret exposure
3. Authentication and authorization
4. Correctness and edge cases
5. Concurrency and idempotency
6. API and schema compatibility
7. Error handling and observability
8. Tests and testability
9. Architecture and maintainability
10. Style and documentation

For a finding, verify that it is caused by the changed code and not just a
pre-existing issue. A changed line or nearby dependent line must explain why
the finding matters.

## Step 5: Validate

Use the smallest test or build command that covers the change. Start by reading
existing scripts and CI configuration.

Do not claim validation unless it was run successfully. If no relevant command
is available or dependencies are missing, state that clearly.

Examples only:

```text
pytest
python -m unittest
python manage.py test
npm run format -- --check
npm run format:check
npx prettier --check <changed-files>
npx eslint <changed-files>
npx prettier --write <changed-files>
npx eslint --fix <changed-files>
npm test
npm run lint
npm run build
npx vitest run
npx jest
```

## Severity

Use only these severities:

- **Critical**: security vulnerability, data loss, corruption, authentication
  bypass, production crash, or incorrect externally visible behavior.
- **Suggestion**: maintainability issue, missing coverage, recoverability
  concern, compatibility risk, or meaningful design improvement.
- **Nice to have**: localized style, clarity, or documentation improvement.

Do not label a normal preference as Critical.

## Comment format

Use professional, concise comments:

```markdown
**[Critical | Suggestion | Nice to have]**

<What the issue is and why it matters>

**Suggestion:** <Concrete fix or alternative>
```

Include a file path and line number whenever a finding is tied to a specific
location.

## Review report

Present the result as:

```markdown
# PR Review

## Summary

- <What the change does>
- <What is done well>
- <Overall risk>

## Findings

| Severity | Area | Finding |
| -------- | ---- | ------- |
| Critical | ...  | ...     |

## Test plan

- [ ] <Validation performed>
- [ ] <Validation not run and why>

## Recommendation

<Approve / Approve with suggestions / Request changes / Needs more context>
```

If no findings exist, explicitly say that no significant issues were found.

## Posting behavior

- Default: display review findings only.
- Post PR comments only when the user explicitly asks.
- Do not approve or merge unless the user explicitly requests that exact action.
- Do not resolve or create threads unless the user explicitly asks.

## Repository state

At the time this skill was created, the GitHub repository had no source files or
branches. Once code is added, discover and extend the project-specific rules
rather than keeping this skill generic.
