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

## 2026-12-20 - Implement the initial SQL Server database schema

**Context:** The approved conceptual ERD is ready to become a working schema.
The project has separate `FoodDelivery_Test` and `FoodDelivery_Prod` databases;
the application code is not yet implemented.

**Decision:** Implement the ERD as ordered, versioned SQL Server scripts,
separate schema creation from demo seeding, and apply both only to
`FoodDelivery_Test`. Model delivery trips for Express and Saver, preserve
order-time address and item snapshots, and constrain trip/order relationships.

**Reason:** Versioned scripts are reviewable, reproducible, testable in SSMS,
and keep database changes aligned with source control. Demo records belong in
the isolated test database, never in the application/demo database.

**Alternatives rejected:**

- Manual SSMS-only changes - rejected because they would not be reproducible or
  tracked in source control
- Applying dummy records to `FoodDelivery_Prod` - rejected to keep test data
  isolated
- PostgreSQL or MySQL scripts - rejected because the approved database is
  Microsoft SQL Server

**Consequences:** The schema will enforce keys, status/value domains,
address/order ownership, same-restaurant/same-delivery-type trip membership,
one trip per order, and trip capacity. Matching Saver orders by the 300-meter
radius and fixed 10-minute deadline, and serializing batch creation/joining,
remain application-service responsibilities.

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

## 2026-12-20 - Use Flask for the Python backend

**Context:** The project selected Python for the backend, but deferred choosing
its web framework.

**Decision:** Use Flask to implement the Python REST API.

**Reason:** The user explicitly selected Flask.

**Alternatives rejected:**

- Django - not selected
- FastAPI - not selected

**Consequences:**

- New backend HTTP endpoints will use Flask.
- The database driver or ORM, request-validation library, and Flask application
  structure remain to be selected based on implementation needs.
- No Flask code or dependencies are added by this decision alone.

**Supersedes:** The framework deferral in "Use a Python and React project stack" (2026-12-19)

## 2026-12-20 - Use SQLAlchemy ORM for Flask persistence

**Context:** Flask is selected for the Python REST API, and the database is
Microsoft SQL Server with an existing set of ordered SQL schema scripts.

**Decision:** Use Flask-SQLAlchemy with SQLAlchemy 2.x ORM and the `pyodbc`
SQL Server driver. Keep the existing ordered SQL scripts as the authority for
schema creation and changes; do not generate or apply ORM-managed migrations.

**Reason:** The user selected SQLAlchemy ORM. Flask-SQLAlchemy integrates
SQLAlchemy session lifecycle with Flask application contexts while preserving
the project's existing SQL Server scripts.

**Alternatives rejected:**

- Direct `pyodbc` query handling - rejected because the user selected ORM
  persistence.
- ORM-generated migrations - rejected because the project already uses
  reviewed, versioned SQL Server scripts.

**Consequences:**

- Backend database access uses SQLAlchemy sessions and parameterized ORM/query
  APIs.
- The SQL Server connection is configured through the `DATABASE_URL`
  environment variable and uses `pyodbc`.
- SQL Server ODBC driver installation remains an environment prerequisite.

**Supersedes:** None

## 2026-12-21 - Automatically open PRs for completed features

**Context:** The user wants completed feature work reviewed and raised as a pull
request instead of stopping at uncommitted local changes.

**Decision:** For future completed features only, after applicable checks pass
and the final diff is reviewed, create a commit on the feature branch, push
that branch to `origin`, and open a PR targeting `dev` without asking again for
those specific actions.

**Reason:** This gives completed feature work a consistent review path while
keeping development isolated from the shared integration branch until review.

**Alternatives rejected:**

- Ask for permission for each feature commit, push, and PR - rejected by the
  user's standing authorization.
- Push directly to `dev` or merge PRs automatically - not authorized.

**Consequences:**

- Use the latest `dev` as the base for new feature branches.
- Run applicable tests, formatters, linters, builds, and review before creating
  the commit and PR.
- If a relevant required check fails or cannot run, stop and ask the user how
  to proceed; do not represent the feature as ready.
- Push only the feature branch to `origin` and open its PR with base `dev`.
- Do not merge the PR, push to `dev` or `main`, force-push, or perform other
  GitHub actions without separate approval.
- This standing authorization does not apply to the already active
  `feature/flask-backend-foundation` work; the user said "from next time".

## 2026-12-21 - Implement cookie-based authentication with Flask-JWT-Extended

**Context:** The first full-stack feature is authentication for a Flask API and
a Vite/React application. The existing SQL Server `dbo.Users` table stores
customer, restaurant, and rider accounts; only customers may self-register.

**Decision:** Implement authentication on `feature/authentication` using
Flask-JWT-Extended access and refresh JWT cookies. Use a 15-minute access
token and a 7-day refresh token. Keep token cookies HttpOnly, SameSite=Lax,
and Secure in production; enable the library's double-submit CSRF protection
for unsafe cookie-authenticated requests. Use the existing Werkzeug password
hashing functions. The React app will use a Vite same-origin `/api` proxy to
Flask and React Router for login, customer registration, and authenticated
session restoration/logout.

**Reason:** The user approved cookie-based JWTs with CSRF protection and
selected Flask-JWT-Extended after reviewing the library and session-lifetime
choice. Its cookie and CSRF helpers avoid bespoke security-sensitive token
handling. Same-origin development avoids unnecessary CORS configuration.

**Alternatives rejected:**

- Hand-rolled JWT and CSRF handling with PyJWT - rejected to avoid duplicating
  security-sensitive cookie and CSRF logic.
- Access-only tokens - rejected because they would end the session whenever
  the short-lived access token expired.

**Consequences:** Restaurant and rider accounts can log in but cannot be
created through public registration. The secret key and production cookie
security setting must be supplied through environment configuration. Logout
clears the browser's JWT cookies; server-side token revocation is not included
in this initial feature.

**Supersedes:** None

## 2026-12-21 - Require admin approval for rider and restaurant onboarding

**Context:** The authentication feature allows customers to self-register,
while rider and restaurant accounts are currently provisioned outside the app.
The user wants role-aware signup and an admin approval workflow.

**Decision:** Support four roles: CUSTOMER, RIDER, RESTAURANT, and ADMIN.
Customer registration activates immediately. Rider and restaurant applicants
are stored as pending and cannot log in or use protected APIs until an admin
approves them. Restaurant applications create an inactive restaurant profile
and OWNER association; rider applications create an unavailable rider profile.
ADMIN accounts cannot self-register; the first admin is provisioned by a
trusted operator using a secure local Flask CLI command. Admins review and
approve or reject pending applications in the application.

**Reason:** The user approved immediate customer signup and admin approval for
rider and restaurant applicants, and confirmed manual provisioning for initial
admin access. Server-side approval state prevents a client from granting itself
an operational role.

**Alternatives rejected:**

- Let all role applicants become active immediately - rejected because anyone
  could claim restaurant or rider access without review.
- Add role choices only to login - rejected because a login selector cannot
  create accounts or safely determine authorization.
- Approve accounts manually in SSMS only - rejected because the user selected
  an in-app approval workflow.

**Consequences:** Add an ADMIN role and explicit approval status to the SQL
Server schema with a versioned migration. Restaurant applications need a
registered city and validated restaurant details; rider applications need a
vehicle type. The existing public demo seed remains non-authenticating.

**Supersedes:** The account-creation policy in "Implement cookie-based
authentication with Flask-JWT-Extended" that limited public registration to
customers; login and JWT security decisions remain unchanged.

**Supersedes:** The per-action commit, feature-branch push, and PR-creation
confirmation requirement for future completed feature PRs in the repository
workflow.

## 2026-12-21 - Use typed Indian cities and remove restaurant coordinates

**Context:** The restaurant application used a city dropdown and required
latitude/longitude fields. The user requested a typeable city, automatic
creation of new cities, and removal of restaurant latitude/longitude from the
API and database schema.

**Decision:** Restaurant applicants enter a city and state/province as text.
Use an existing matching Indian city when present; otherwise create an active
`Cities` record with country code `IN`. Remove restaurant latitude/longitude
from the application contract, UI, model, SQL Server `Restaurants` table, seed,
and ERD. Retain customer-address, order-drop, and trip-anchor coordinates used
by delivery and batching behavior.

**Reason:** The user confirmed automatic city creation, state/province entry,
India as the country, and removal of restaurant coordinates through the
database schema.

**Alternatives rejected:**

- Keep a city dropdown - rejected because the user requested typed city entry.
- Keep restaurant coordinates in the API or schema - rejected because the user
  explicitly requested their removal from everywhere.
- Remove all customer and delivery coordinates - rejected as outside the
  requested restaurant onboarding change and would break delivery location and
  batching behavior.

**Consequences:** Add a versioned SQL Server migration that drops the
restaurant coordinate constraints and columns. Apply it only to
`FoodDelivery_Test`; existing restaurant coordinate data in that database is
removed. New city and state/province names are stored in the shared city table
as Indian cities.

**Supersedes:** The restaurant-coordinate requirement and registered-city
dropdown behavior in "Require admin approval for rider and restaurant
onboarding".

## 2026-12-24 - Harden authentication and pending application review

**Context:** Review feedback on PR #1 identified login and registration abuse,
JWT expiration handling, concurrent approval decisions, abandoned application
records, and admin pagination gaps.

**Decision:** Persist fixed-window login and registration counters in SQL Server
so throttling is shared by all application workers. Keep newly typed cities
inactive until an associated restaurant application is approved. Allow rejected
rider and restaurant applicants to submit a new application using the same
account. Refresh once and retry protected API requests after an access-token
401. Permit logout with valid double-submit CSRF when the access token is
expired, while requiring an access or refresh session cookie. Serialize admin
decisions on the applicant row and only decide pending applications. Page admin
applications in batches of 50.

**Reason:** These changes address abuse, stale session, race, and discoverability
issues raised directly in PR review while using the existing SQL Server and
JWT-cookie architecture.

**Alternatives considered:**

- Process-local rate limits - rejected because separate workers would each
  receive an independent allowance.
- Leave rejected applications permanently blocked - rejected because reviewers
  explicitly identified the inability to correct and reapply.
- Keep inactive new cities active immediately - rejected because a city should
  become available to customers only after an associated restaurant is approved.

**Consequences:** Add migration 005 for persistent rate-limit rows and update
the demo seed prerequisite to require migrations 001 through 005. Rate-limit
rows use hashed endpoint/IP keys; operational cleanup of expired rows remains a
follow-up. Existing non-review-auth UI decomposition feedback is deferred.

**Supersedes:** The 2026-12-21 decision that newly created typed cities are
active immediately.
