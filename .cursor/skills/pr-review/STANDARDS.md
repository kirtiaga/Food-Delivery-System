# Food-Delivery-System Review Standards

These standards apply to the Food-Delivery-System Python backend and React
frontend. Use SQL Server for persistence and SSMS for script inspection and
database operations.

## General principles

- Prefer correctness and security over style.
- Preserve existing behavior unless the diff intentionally changes it.
- Follow repository conventions discovered in the current source.
- Use strong types and explicit validation.
- Keep changes small and focused.
- Remove debug code and commented-out production code.
- Do not introduce secrets or environment-specific values into source control.

## Pull request scope

- The PR should describe the user-visible or technical change.
- The implementation should match the description.
- A PR should address one logical concern.
- A large PR should be split if meaningful independent changes can be isolated.
- Merge conflicts and unrelated files should be resolved before review.

## Code structure

- Separate HTTP/UI, application, domain, and persistence concerns when those
  boundaries exist.
- Keep domain rules independent of framework plumbing where practical.
- Reuse existing services, helpers, repositories, and configuration patterns.
- Avoid unnecessary abstractions and premature generalization.
- Make dependencies explicit and use the project's dependency-injection pattern.
- Keep files, functions, and classes focused enough to reason about safely.

## Python backend

- Follow the repository's framework conventions (Django, FastAPI, Flask, or
  another established framework).
- Keep routes/controllers thin; place reusable domain logic in services or
  domain modules.
- Validate request data at API boundaries with Pydantic, Django forms/serializers,
  or the framework's established validation mechanism.
- Avoid mutable default arguments, broad `except Exception` blocks, and resource
  leaks.
- Use ORM methods or parameterized SQL; never concatenate untrusted values into
  SQL.
- Use structured logging and preserve framework request or correlation IDs.
- Use the existing async pattern consistently; do not mix blocking database or
  network calls into async handlers accidentally.
- Match the repository's Python formatter and linter (Black, Ruff, isort, or
  Flake8 where configured).

## React frontend

- Keep components focused and use the established folder, state, and styling
  conventions.
- Use accessible semantic elements and ARIA only where native semantics are
  insufficient.
- Validate and normalize form input in the UI and rely on the backend for
  authoritative validation.
- Handle loading, empty, error, disabled, and retry states for API operations.
- Prevent stale async responses or duplicate submissions from producing
  conflicting UI state.
- Follow React hooks rules and keep hook dependencies complete and intentional.
- Keep API calls in established client/service modules instead of embedding
  URLs and response handling throughout components.
- Match the repository's TypeScript/JavaScript, Prettier, and ESLint settings.
- Test user-visible behavior with React Testing Library and Jest or Vitest.

## Error handling

- Expected validation failures should be distinguishable from server or
  external-service failures.
- Do not silently swallow exceptions.
- Return errors through established contracts.
- Log enough structured context to diagnose failures without secrets or
  sensitive personal data.
- Handle retries, timeouts, cancellation, and partial failures explicitly.

## Security

- Validate authentication and authorization at protected boundaries.
- Do not trust client-provided identifiers or prices unless re-verified.
- Use parameterized queries or the project's supported database API.
- Never commit credentials, tokens, private keys, or real environment values.
- Redact sensitive fields in responses and logs.
- Apply least privilege to database, API, and external-service credentials.

## Data and migrations

- Use SQL Server syntax and SQL Server-compatible migration tooling.
- Prefer Django migrations or Alembic migrations when the project uses those
  frameworks; otherwise use ordered, reviewed SQL scripts.
- Review SQL scripts through SSMS for object names, constraints, indexes,
  transaction behavior, and destructive operations.
- Make schema changes reversible or document irreversible operations.
- Preserve existing data unless deletion or transformation is intentional.
- Use transactions for operations that must succeed or fail together.
- Add indexes only when supported by query patterns.
- Avoid migrations that lock or rewrite large tables without a rollout plan.
- Never place SQL Server credentials or connection strings in source control.

## API and integrations

- Keep routes, status codes, payload names, and response shapes consistent.
- Preserve public API compatibility unless a breaking change is explicitly
  approved.
- Validate external responses at the integration boundary.
- Configure timeouts and retries; do not retry indefinitely.
- Use stable operation or request identifiers for duplicate protection.

## Food delivery domain

Apply stricter review in these areas:

- Order and payment status transitions
- Price calculation and payment totals
- Discounts, taxes, delivery fees, and refunds
- Restaurant availability
- Rider assignment and delivery lifecycle
- Customer and rider address or location changes
- Cancellation, retry, and idempotency behavior

Do not assume that an implementation is correct from a happy-path test alone.

## Testing

- Add focused tests for changed business logic.
- Cover success, validation, and failure paths.
- Cover boundary values and null, empty, and malformed input.
- Make tests deterministic and independent of real external services.
- Match the repository's test framework and conventions.
- Run the smallest relevant test suite before merge.

## Formatting and linting

- Use the repository's existing formatter and linter configuration.
- React and JavaScript/TypeScript code must use Prettier for formatting and
  ESLint for linting when those tools are present.
- Python code must use the project's configured formatter and linter. Prefer
  Black and Ruff, or isort/Flake8, only when they are established or configured.
- Do not introduce a new formatter or linter without repository approval.
- Format changed files before testing and review.
- Run targeted lint and formatting checks for changed files when possible.
- If formatter or lint configuration is missing, inspect existing CI and package
  scripts before choosing a command.
- A formatting-only change should be separated from functional changes unless
  formatting is required to make the functional change reviewable.
- Never claim formatting or lint validation unless the command was run.

## Severity mapping

| Severity     | Use when                                                                                                                   |
| ------------ | -------------------------------------------------------------------------------------------------------------------------- |
| Critical     | The change can cause security impact, data loss, corruption, a production crash, or incorrect externally visible behavior. |
| Suggestion   | The change has maintainability, testability, reliability, compatibility, or recoverability concerns.                       |
| Nice to have | The change has limited style, clarity, or documentation impact.                                                            |

## Validation

The reviewer should identify the repository's available build, lint, and test
commands and run the smallest relevant set. Validation status must distinguish:

- Passed
- Failed
- Not run
- Not applicable
