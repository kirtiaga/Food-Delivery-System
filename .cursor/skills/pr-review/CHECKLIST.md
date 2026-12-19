# Food-Delivery-System PR Review Checklist

Use alongside [STANDARDS.md](STANDARDS.md). Apply only checks relevant to the
detected project stack and changed areas.

## Review scope

- [ ] The default/base branch was identified
- [ ] The PR title and description match the actual diff
- [ ] Existing review threads were checked
- [ ] The PR is focused; large mixed changes are flagged
- [ ] Project manifest and test commands were discovered
- [ ] No unrelated or drive-by changes are included

## Correctness

- [ ] Normal and edge-case inputs are handled
- [ ] Validation matches the domain and API contract
- [ ] State transitions are valid
- [ ] Orders, deliveries, users, restaurants, and payments use stable identifiers
- [ ] Concurrent updates do not create duplicate or conflicting actions
- [ ] Idempotency is considered for retried operations
- [ ] Time, timezone, currency, rounding, and locale behavior are correct
- [ ] Pagination and filtering preserve deterministic ordering

## API and integration

- [ ] Routes, HTTP methods, status codes, and response shapes are consistent
- [ ] Request and response validation are appropriate
- [ ] Internal and external error contracts are not confused
- [ ] External API failures are handled safely
- [ ] Sensitive external response data is not logged
- [ ] Retries and timeouts are bounded
- [ ] Backward compatibility is preserved for public contracts

## Database and persistence

- [ ] Schema changes use SQL Server migrations or versioned SQL scripts
- [ ] Migration order and rollback/down behavior are safe
- [ ] Migrations do not silently lose or corrupt data
- [ ] SQL Server foreign keys, constraints, and indexes are appropriate
- [ ] SQL Server data types and precision match domain requirements
- [ ] Transactions protect multi-record changes
- [ ] Tenant or customer data isolation is enforced
- [ ] Database credentials and connection strings are not committed
- [ ] Parameterized queries or ORM APIs prevent SQL injection
- [ ] N+1 queries and large unbounded reads were checked
- [ ] SSMS scripts are reviewed for destructive updates/deletes and missing `WHERE` clauses

## Security

- [ ] Authentication is required for protected operations
- [ ] Authorization checks ownership or role, not only login
- [ ] Secrets are never committed or logged
- [ ] Inputs are parameterized and escaped as required
- [ ] File uploads are restricted and validated
- [ ] External URLs, redirects, and paths are validated
- [ ] Error responses do not expose secrets or implementation details
- [ ] Dependencies have not introduced an unnecessary vulnerability

## Food delivery domain

- [ ] Order pricing, discounts, taxes, fees, and totals are consistent
- [ ] Canceled, refunded, completed, and in-progress states are handled
- [ ] Payment and order state changes cannot be duplicated
- [ ] Restaurant availability and delivery eligibility are enforced
- [ ] Delivery assignment does not double-allocate riders or orders
- [ ] Location, distance, ETA, and address data are validated
- [ ] User-facing status changes are accurate

## Architecture

- [ ] Responsibilities are separated clearly
- [ ] Python modules use clear packages and avoid circular imports
- [ ] React components have a focused responsibility
- [ ] React state is placed at the correct level and shared state is intentional
- [ ] API calls are isolated behind established client or service modules
- [ ] Public modules use interfaces or established abstractions
- [ ] Domain rules are not buried in UI or HTTP handlers
- [ ] Existing repository patterns are reused
- [ ] Circular dependencies and unnecessary coupling are avoided
- [ ] Configuration is externalized and validated
- [ ] Environment-specific values are not hardcoded

## Testing

- [ ] Changed behavior has focused tests
- [ ] Python tests use pytest or the repository's established test framework
- [ ] React tests cover user-visible behavior, loading, and error states
- [ ] React Testing Library queries remain accessible and behavior-focused
- [ ] Success and failure paths are covered
- [ ] Boundary, null, empty, and invalid inputs are covered
- [ ] External dependencies are mocked or isolated consistently
- [ ] Tests are deterministic and do not depend on external services
- [ ] Test names explain behavior
- [ ] Existing tests still pass

## Code quality

- [ ] Names match existing conventions
- [ ] Changed React and JavaScript/TypeScript files are formatted with Prettier
- [ ] Changed React and JavaScript/TypeScript files pass ESLint
- [ ] Changed Python files use the configured Python formatter
- [ ] Changed Python files pass the configured Python linter
- [ ] Formatting checks cover changed files or the smallest relevant scope
- [ ] Formatting or lint configuration was not added without approval
- [ ] Python formatting and lint rules pass (for example Black, Ruff, isort, or Flake8)
- [ ] React formatting and lint rules pass (for example Prettier and ESLint)
- [ ] React hooks follow dependency and rules-of-hooks conventions
- [ ] Python async code, exception handling, and resource cleanup are correct
- [ ] Debug logging and commented-out code are removed
- [ ] Unused imports, parameters, and dependencies are removed
- [ ] Functions and classes remain reasonably focused
- [ ] Error handling does not silently swallow failures
- [ ] Logs avoid secrets and excessive sensitive personal data

## Operations and documentation

- [ ] Environment variables are documented
- [ ] Configuration examples do not contain real secrets
- [ ] README or API documentation is updated when behavior changes
- [ ] Database migrations are documented if operational steps are required
- [ ] Metrics or structured logs cover important failures
- [ ] Backward compatibility and deployment order are considered

## Anti-patterns

Review for:

- Hardcoded credentials or API keys
- SQL text built by concatenating untrusted input
- React state updates after unmounted components or stale async responses
- Python mutable defaults or broad exception handling
- Missing loading, disabled, or retry handling for React mutations
- Prop drilling or global state introduced without a clear need
- Silent fallback success after an external failure
- Catching broad exceptions without handling or logging
- Repeated domain logic across layers
- Business rules embedded only in UI code
- New global mutable state
- Unbounded retries, loops, queries, or list operations
- Unnecessary schema changes or breaking API changes
- Tests that assert implementation details instead of behavior
