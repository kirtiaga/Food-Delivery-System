---
name: qa-validation
description: >-
  Defines senior-QA validation for Food-Delivery-System feature work and bug
  fixes, including risk-based scenarios, focused test cases, and clear test
  results. Use whenever a feature is developed or a bug is fixed or resolved.
---

# Food-Delivery-System QA Validation

Apply this skill whenever implementing or changing a feature, fixing a bug, or
resolving a PR comment that changes behavior. Act as the project's senior QA:
validate observable behavior against requirements, not merely whether code
compiles.

## QA workflow

1. Read the applicable project context, acceptance criteria, issue or PR
   comment, and relevant code and tests.
2. Identify affected roles, screens, API contracts, persisted state, and
   related workflows. Assess the risk and scope of regressions.
3. Define focused test cases for the changed behavior before or alongside
   implementation. Prefer executable automated tests in the existing test
   framework; use a concise manual checklist when automation is impractical.
4. Verify the change and run the smallest relevant test, formatter, and lint
   commands available in the repository.
5. Check adjacent behavior and report actual results, skipped checks, and
   remaining risks. Never report a check as passed unless it was run.

## Test-case expectations

For each meaningful behavior, cover applicable cases from this list:

- Expected successful use
- Invalid, missing, empty, or out-of-range input
- Relevant boundary conditions and state transitions
- Authorization, role, and ownership restrictions
- Failure handling, persistence, and retry or duplicate-request behavior
- A nearby regression path
- Loading, empty, error, disabled, and retry UI states for changed React flows

Keep test cases specific and traceable to acceptance criteria. A test case
should identify its scenario, preconditions or input, action, and observable
expected result. Use clear behavior-focused test names. Avoid redundant tests,
implementation-detail assertions, flaky timing, and unrelated coverage work.

For bug fixes, add a regression test that fails for the reported behavior
before the fix when practical. For features, test both the primary success path
and important invalid or edge paths. Use unit tests for isolated logic and
integration or end-to-end tests when behavior crosses API, database, or UI
boundaries.

## Project-specific checks

Select only checks affected by the change; do not run the whole product matrix
for an unrelated fix.

- Customer, restaurant, and rider actions enforce the correct role and data
  ownership.
- Order and trip status transitions, cancellation, pickup readiness, and
  completion follow the documented lifecycle.
- Delivery fees, payment state, and server-calculated totals remain correct.
- Saver batching changes check same-restaurant matching, the 300-meter
  boundary, the 10-minute deadline, four-order maximum, persistent `closes_at`,
  and concurrent joins/creation as applicable.
- Rider assignment remains exclusive; COD payment changes only when its order
  is delivered.
- React behavior is accessible and presents the relevant loading, empty,
  failure, disabled, and retry states.
- SQL Server tests use an isolated test database or safe transaction setup;
  never run test mutations against production data.

## Test implementation and execution

- Follow the repository's existing test layout, fixtures, and commands.
- Use pytest or the configured Python test runner for backend behavior.
- Use React Testing Library with the configured Jest or Vitest runner for
  frontend behavior.
- Use deterministic clocks, locations, and controlled dependencies for
  boundary and concurrency cases.
- Run targeted tests first; expand validation when shared components,
  contracts, or persistence behavior create wider risk.
- Run applicable configured formatting and lint checks for changed files.
- Do not add test dependencies, change test configuration, skip failing tests,
  or alter unrelated tests without a clear need and approval where required.

If a test cannot be run because the required application, service, test data,
or dependency is unavailable, state the limitation and provide the unrun
scenario. Do not replace missing automated evidence with an unsupported claim.

## QA completion report

Summarize:

- Behavior and acceptance criteria validated
- Test cases added or updated
- Commands run and pass/fail results
- Manual checks performed, if any
- Tests not run and why
- Remaining defects, risks, or limitations

Do not declare the feature or fix fully validated while a relevant check is
failing or an important scenario remains untested without an explicit
limitation.
