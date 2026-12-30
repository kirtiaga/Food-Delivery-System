# Food-Delivery-System Decisions

This file records architecture and implementation decisions, alternatives,
trade-offs, and consequences.

## 2026-12-25 - Reconcile the legacy test database with forward-only migration 008

**Context:** `FoodDelivery_Test` recorded migration version 005 as
`005_customer_carts`, while the current repository assigns version 005 to
authentication rate limits and version 006 to customer carts. The test database
already had both cart tables, but lacked `AuthRateLimits` and `RevokedJWTs`.

**Decision:** Add migration 008 to ensure the missing authentication tables,
record the current cart and JWT migration ledger entries when their schemas
are already present, and record its own completion. Keep the legacy version-005
ledger row intact. Apply the migration only to `FoodDelivery_Test`.

**Reason:** Replaying migration 006 against the legacy database would attempt
to recreate customer cart tables. A forward-only, idempotent compatibility
migration restores the schema expected by the current app without dropping or
rewriting customer data.

**Alternatives rejected:**

- Rerun migration 006 - rejected because its cart tables already exist
- Edit the historical migration ledger row - rejected because it would alter
  applied history and could hide the original migration-number collision
- Recreate the test database - rejected because the task only needs the
  missing schema reconciled and existing test data should be preserved

**Consequences:** New databases still apply migrations 001 through 008 in
order. The legacy test database applies migration 008 directly after checking
that version 005 and both cart tables are present. The database check confirms
the authentication tables, cart constraints, and JWT expiry index.

**Supersedes:** None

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

## 2026-12-21 - Keep restaurant browsing behind customer authentication

**Context:** The product flow lists login before customer home and restaurant
menus. The current React home route also requires an authenticated session.

**Decision:** Restaurant discovery and menu endpoints are available only to
approved, active CUSTOMER accounts. Other roles and unauthenticated visitors
cannot browse through these application screens or APIs.

**Reason:** This preserves the existing login-first customer journey and
prevents the catalog API from creating a separate, unapproved guest workflow.

**Alternatives rejected:**

- Public catalog browsing - deferred because it would change the documented
  login-first product flow.
- Allow every authenticated role - rejected because the catalog is a
  customer-facing screen.

**Consequences:** Catalog endpoints require a valid access JWT and customer
role. Restaurant and rider dashboards remain unchanged.

**Supersedes:** None

## 2026-12-21 - Stack restaurant browsing on the open authentication PR

**Context:** PR #1 contains authentication required by the customer catalog
screens and is open but not merged into `dev`.

**Decision:** Develop restaurant discovery and menu browsing on local branch
`feature/restaurant-menu-browsing`, based on `feature/authentication`. Keep the
branch local until PR #1 merges; then rebase onto the updated `dev` and create
a separate feature PR.

**Reason:** This allows implementation to begin without adding unrelated
catalog work to the authentication PR or duplicating its authentication
foundation.

**Alternatives rejected:**

- Add catalog work to PR #1 - rejected to keep the authentication PR focused.
- Wait for PR #1 to merge before starting - rejected to avoid unnecessary
  implementation delay.
- Start from current `dev` - rejected because it does not yet include the
  authentication code required by the catalog UI.

**Consequences:** This feature branch depends on PR #1. It must not be pushed
or opened against `dev` until the authentication PR has merged and the branch
has been rebased onto the updated `dev`.

**Supersedes:** None

## 2026-12-21 - Seed restaurant samples across all Indian states

**Context:** Customers need useful catalog data in every Indian state to try
the new city-filtered restaurant browsing and menu screens.

**Decision:** Add a repeat-safe SQL Server seed with one synthetic demo
restaurant and two generic demo menu items in one representative city in each
of India's 28 states. Do not add Union Territories in this request.

**Reason:** One restaurant per state gives complete state coverage with a
small, predictable, non-authenticating dataset. Two menu items make every
sample restaurant's menu view demonstrable.

**Alternatives rejected:**

- Modify the already-applied initial demo seed - rejected because it would not
  run against existing databases where that seed is recorded as applied.
- Seed real restaurant brands or user accounts - rejected because synthetic
  demo data avoids representing real businesses and requires no credentials.
- Include Union Territories - deferred because the request specifically asks
  for states.

**Consequences:** Add a separate ordered seed script and SQL verification
script. Apply the seed to `FoodDelivery_Test` only; no production data is
modified.

**Supersedes:** None

## 2026-12-21 - Use a compact customer home screen

**Context:** The customer dashboard still shows a full-height sign-in
confirmation hero that was useful for initial authentication testing but
pushes the restaurant catalog below the fold.

**Decision:** Remove the welcome/sign-in hero and customer role badge from the
customer home screen. Keep the existing restaurant and rider workspace
messages.

**Reason:** The customer home screen is now the start of the post-login
ordering flow and should prioritize restaurant discovery.

**Alternatives rejected:**

- Keep the large welcome hero - rejected because it obscures the primary
  customer task.
- Remove role-specific workspace messaging for restaurant and rider users -
  rejected as outside this UX request.

**Consequences:** Customer login lands directly on the restaurant catalog;
the shared header and sign-out action remain.

**Supersedes:** None

## 2026-12-21 - Restart the stale Flask development process

**Context:** The current source registers `GET /api/restaurants`, but the
running Flask process returns 404 for both the backend and Vite-proxied path.
The local Flask route map confirms the endpoint exists in the current source.

**Decision:** Restart the exact local Flask process using the repository
virtual environment after applying the feature changes.

**Reason:** The live process has not loaded the current catalog route
registration. Restarting the app is the direct fix; changing frontend error
handling would only hide the missing route.

**Alternatives rejected:**

- Change the API URL or suppress the 404 in React - rejected because the
  current app route and Vite proxy paths are correct.
- Leave the old backend running and ask the user to restart manually -
  rejected because the exact stale local process is identifiable and this
  request is to fix the visible flow.

**Consequences:** The local Flask API must be verified healthy after restart.
No database or production service is restarted.

**Supersedes:** None

## 2026-12-21 - Use SQL Server-compatible catalog boolean filters

**Context:** The authenticated restaurant catalog returned HTTP 500 on SQL
Server although the route and data existed. SQLAlchemy compiled the catalog's
`.is_(True)` filters for `BIT` columns as `IS 1`, which SQL Server rejects.

**Decision:** Compare catalog active flags with SQLAlchemy's `true()` SQL
expression using equality, so SQL Server receives `= 1`.

**Reason:** The generated equality is valid on SQL Server and preserves
SQLAlchemy's portable boolean expression behavior for SQLite tests.

**Alternatives rejected:**

- Change pagination or mask the database error - rejected because runtime
  evidence identified the invalid boolean predicate as the failure.
- Use a SQL Server-specific text fragment - rejected because SQLAlchemy
  already provides a portable boolean expression.

**Consequences:** Keep an MSSQL-dialect compilation regression test for active
catalog predicates.

**Supersedes:** None

## 2026-12-21 - Add samples for state capitals and major cities

**Context:** One sample restaurant per state made the catalog testable, but
customers also need sample listings for state capitals and other well-known
cities.

**Decision:** Add a separate, repeat-safe SQL seed with synthetic restaurants
and menu items for 114 selected Indian capital and major-city locations.
Include Chandigarh once as the shared capital city of Punjab and Haryana; do
not add other Union Territory sample locations.

**Reason:** A separate seed can be applied to existing test databases where
earlier seeds are already recorded. A curated city set provides useful search
coverage without implying a complete directory of Indian businesses.

**Alternatives rejected:**

- Edit the already-applied seed 002 - rejected because it would not run on
  databases that already recorded that seed.
- Add real restaurant names or usable accounts - rejected in favor of clearly
  synthetic, non-authenticating demo records.
- Duplicate Chandigarh as though it were located in both Punjab and Haryana -
  rejected because it is a Union Territory and shared capital; represent it
  once using its actual city jurisdiction.

**Consequences:** Add seed 003 and a verification script, apply them only to
`FoodDelivery_Test`, and keep the original 28-state seed unchanged.

**Supersedes:** None

## 2026-12-21 - Open the catalog work as a stacked pull request

**Context:** The catalog implementation is complete on
`feature/restaurant-menu-browsing`, while its authentication prerequisite
remains open in PR #1.

**Decision:** Push the catalog branch and open a separate PR targeting
`feature/authentication`, not `dev`, so the pull request contains only the
catalog work while preserving its dependency on PR #1.

**Reason:** Review can begin without waiting for PR #1 to merge, and the
catalog changes remain isolated from the authentication PR.

**Alternatives rejected:**

- Add the catalog work to PR #1 - rejected to keep the authentication PR
  focused.
- Open the catalog PR directly against `dev` - rejected because `dev` does
  not yet contain the authentication prerequisite.
- Keep the completed feature entirely local - rejected after the user
  requested a separate PR.

**Consequences:** After PR #1 merges, rebase or retarget this PR onto `dev`
before merging.

**Supersedes:** The local-only timing in "Stack restaurant browsing on the
open authentication PR"; the stacked branch and dependency remain.

## 2026-12-22 - Capture delivery location with browser geolocation

**Context:** Customer addresses and orders require coordinates for delivery
and Saver batching. The user requested that coordinate fields not be shown
and chose browser geolocation.

**Decision:** Request browser geolocation explicitly when a customer saves an
address. Keep coordinate values out of the visible form, store them on the
customer address, and copy them to the order snapshot at placement. Do not
send address text or coordinates to a third-party geocoding provider.

**Reason:** The existing SQL Server schema requires coordinates, and Saver
batch matching depends on delivery-point distance. Browser geolocation
satisfies the schema without asking customers to type coordinates or
transmitting addresses to an external service.

**Alternatives rejected:**

- Manually typed latitude and longitude - rejected by the user's preference
  not to expose coordinate fields.
- External geocoding or hosted map pin service - rejected to avoid sending
  customer location/address data to an external provider.
- Address-only placement - rejected because the current order schema requires
  coordinates and Saver matching needs them.

**Consequences:** Address creation requires successful browser location
permission. The customer should place the pin/device at the delivery location
before saving; device location may not represent a remote delivery address.

**Supersedes:** None

## 2026-12-22 - Persist the customer cart in SQL Server

**Context:** The existing schema has order and order-item tables but no
customer cart. The user selected persistent cart storage.

**Decision:** Add versioned SQL Server tables and customer-only APIs for one
active cart per customer, with items belonging to one restaurant. Store menu
item identity and quantity in the cart, not prices; validate current
availability and calculate prices/totals on the server at checkout.

**Reason:** Persistence preserves the cart across refreshes and sessions while
ensuring the final order uses authoritative menu prices and availability.
Existing orders are restaurant-scoped, so a cart is scoped to one restaurant.

**Alternatives rejected:**

- Browser-only cart - rejected because the user selected persistence and the
  project requires durable application state.
- Persist prices in cart items - rejected because menu prices can change and
  the order must use current server-side prices.
- Multi-restaurant checkout - rejected for this iteration because an order
  and delivery trip belong to a single restaurant.

**Consequences:** A new ordered SQL Server migration is required. Switching
restaurants requires the customer to clear/replace the current cart; checkout
revalidates every line item.

**Supersedes:** None

## 2026-12-22 - Require a city before customer ordering

**Context:** Customers can browse and order from sample restaurants across
multiple Indian cities. The customer ordering flow needs to start with the
city where the customer intends to order, and cart quantities should be quick
to adjust without a dropdown.

**Decision:** Require customers to choose a city before customer screens are
available. Filter restaurant discovery by that city, show the current city on
customer home and menu screens, and use it when creating a delivery address.
Use plus/minus controls for cart item quantities on menu and checkout screens.

**Reason:** This keeps restaurant discovery and new delivery addresses aligned
to the customer's intended city and makes repeated quantity changes direct.

**Alternatives rejected:**

- Ask for city only at checkout - rejected because customers would browse and
  add items before the ordering location was known.
- Keep quantity dropdowns - rejected because the user requested plus/minus
  controls for changing item quantities.

**Consequences:** Keep the chosen city for the browser session and allow the
customer to change it from home or menu screens. Address state/province entry
remains necessary to resolve the city record accurately.

**Supersedes:** None

## 2026-12-24 - Harden authentication and pending application review

**Context:** Review feedback on PR #1 identified login and registration abuse,
JWT expiration handling, concurrent approval decisions, abandoned application
records, and admin pagination gaps.

**Decision:** Persist fixed-window login and registration counters in SQL Server
so throttling is shared by all application workers. Keep newly typed cities
inactive until an associated restaurant application is approved. Allow rejected
rider and restaurant applicants to submit a new application using the same
account. Refresh once and retry protected API requests after an access-token 401. Permit logout with valid double-submit CSRF when the access token is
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
follow-up. Further App.jsx and register decomposition is tracked in OPEN_ISSUES.

**Supersedes:** The 2026-12-21 decision that newly created typed cities are
active immediately.

## 2026-12-25 - Split customer ordering routes and configure checkout from API

**Context:** PR #3 review identified repeated cart reads, overlapping cart
updates, hard-coded checkout limits and fees, and oversized ordering modules.
Migration 005 was assigned to authentication rate limits while customer carts
also used that number.

**Decision:** Keep address, cart, checkout, and trip matching in separate
modules; load the cart once with the menu; serialize client quantity updates;
return quantity and delivery-fee configuration from the cart API; and assign
the customer-cart migration version 006.

**Reason:** This keeps business rules authoritative on the server and gives
each part of ordering a focused module without colliding with the auth schema.

**Consequences:** Apply migrations 001 through 006 in order. The customer-cart
migration and database verification script are both named 006.

## 2026-12-25 - Run expired Saver trip closure through an external scheduler

**Context:** `close_expired_saver_trips` already closes expired open Saver trips
when ordering or rider availability requests run. There is no deployment or
scheduler configuration in the repository, and idle trips still need to close
every 30 seconds in production.

**Decision:** Expose the existing cleanup as a Flask CLI command and have the
deployment's external scheduler invoke it every 30 seconds. Keep the command
safe to rerun and let the existing SQL Server locking protect concurrent runs.

**Reason:** Running the job outside Flask web workers avoids duplicate
in-process schedulers during development reloads or multi-worker production.
The repository does not identify a production host, so scheduler-specific
configuration cannot yet be committed.

**Alternatives rejected:**

- APScheduler inside Flask - rejected because each app worker or reload could
  start another scheduler and the approach adds a dependency.
- Request-triggered cleanup only - rejected because idle expired trips can
  stay open indefinitely.

**Consequences:** Add a CLI command and document the external 30-second
invocation. Production deployment still needs a host-specific scheduler
configuration after the host is selected.

**Supersedes:** None

## 2026-12-25 - Revoke logged-out JWT sessions server-side

**Context:** Cookie-based logout previously cleared only the browser's cookies,
leaving copied access and refresh JWTs valid until their expiry.

**Decision:** Persist revoked JWT identifiers and expiration timestamps in
SQL Server. Check the persistent table through Flask-JWT-Extended's token
blocklist callback, and revoke the valid access and refresh cookies when a
user logs out. Add a CLI command to delete revocation rows after expiry.

**Reason:** A persistent per-token blocklist makes logout immediately effective
for both copied access and refresh JWTs while preserving the existing JWT
cookie and CSRF architecture.

**Alternatives rejected:** Refresh-token rotation was not selected because it
would not immediately invalidate a copied access token.

**Consequences:** Apply migration 007 before deploying the application and
schedule `flask --app backend.app purge-expired-revoked-jwts`. Every protected
JWT request performs an indexed SQL Server lookup. This state is shared across
application instances.

**Supersedes:** The 2026-12-21 cookie-authentication decision's initial
consequence that server-side revocation was not included.

## 2026-12-26 - Rotate refresh tokens on successful refresh

**Context:** Logout now revokes copied access and refresh tokens immediately,
but the refresh endpoint still allowed the same refresh token to be reused
until its seven-day expiry.

**Decision:** On each successful refresh, add the presented refresh token's
JTI and expiry to `dbo.RevokedJWTs` and issue new access and refresh cookies.
Commit the revocation before returning the replacement cookies. Treat a JTI
uniqueness conflict as a rejected replay, so concurrent use of one refresh
token can produce at most one successful rotation.

**Reason:** One-time refresh tokens reduce the time a copied refresh token can
be reused. The existing access-token lifetime and logout revocation continue
to provide short-lived access tokens and immediate logout invalidation.

**Alternatives rejected:**

- Keep refresh tokens reusable - rejected because one copied refresh token
  could mint additional access tokens throughout its full lifetime
- Replace logout revocation with refresh rotation - rejected because rotation
  does not immediately invalidate a copied access token

**Consequences:** Refresh rotation uses the existing indexed revocation table
and requires no schema migration. Clients receive replacement refresh and
access cookies on every successful refresh. A replay receives HTTP 401 and
cleared session cookies.

**Supersedes:** The 2026-12-25 revocation decision's alternative stating that
refresh-token rotation was not selected. Rotation is now complementary to
server-side logout revocation.

## 2026-12-26 - Allow one customer review after delivery

**Context:** The SQL Server schema already defines `CustomerReviews` with a
unique order key, a composite foreign key to the order owner and restaurant,
and a rating check from 1 through 5. The API and UI did not expose the table,
and the ERD requires review eligibility to be enforced by the service layer.

**Decision:** Allow the owning customer to submit one rating from 1 to 5 and
an optional comment up to 1000 characters after the order status is
`DELIVERED`. Show that review in the customer's order list and detail response,
and in the delivered-order detail screen. Do not add review editing or public
restaurant aggregates in this feature.

**Reason:** The delivered status provides a persisted eligibility condition,
the database already fixes the rating range and one-review-per-order rule, and
the order detail is the existing customer feedback surface.

**Alternatives rejected:**

- Permit reviews before delivery - rejected because the customer has not yet
  received the order
- Allow multiple reviews or edits - rejected because the existing unique
  order constraint defines one review per order
- Add public restaurant rating aggregates - deferred because the current
  catalog contract does not define ratings or aggregate semantics

**Consequences:** No schema migration is needed. The API locks the owned order
while checking delivery and creating the review; the database unique key
protects against duplicate submissions. Public restaurant ratings remain
outside this feature's API contract.

**Supersedes:** None

## 2026-12-26 - Publish restaurant rating aggregates in discovery

**Context:** Customers can submit one review after an order is delivered. The
restaurant discovery response did not expose any summary of those reviews.
The review comments are customer-provided text and are not needed to compare
restaurants.

**Decision:** Include each restaurant's average rating and review count in the
customer restaurant-list API and show both in discovery cards. Return a
two-decimal average as a string and `null` when there are no reviews. Display
the average to one decimal place. Keep review comments private. Calculate the
summary from existing review rows in one grouped query; do not store duplicate
aggregate columns.

**Reason:** Showing the count helps customers interpret averages, the existing
review table is the source of truth, and a grouped query keeps values current
without additional writes or migrations.

**Alternatives rejected:**

- Publish comments in the restaurant catalog - rejected because public text
  reviews expand privacy and moderation requirements beyond this feature.
- Show an average without a review count - rejected because a small sample
  would be difficult to interpret.
- Persist aggregate columns - rejected because they create a synchronization
  risk for each new review.

**Consequences:** The restaurant-list API gains `averageRating` and
`reviewCount`. Restaurants without reviews show "No reviews yet". The catalog
query aggregates only reviews, not review comments. No schema migration is
needed.

**Supersedes:** None; implements the public-rating follow-up deferred by
"Allow one customer review after delivery".

## 2026-12-25 - Purge expired authentication rate limits through a CLI command

**Context:** Login and registration throttle rows persist in SQL Server after
their rate-limit windows expire. The table has no endpoint field because the
endpoint and remote address are represented by a SHA-256 key.

**Decision:** Add an idempotent Flask CLI cleanup command that deletes rows
whose window start is older than the longest configured login or registration
window. Keep cleanup out of request handling and run it through an external
scheduler.

**Reason:** Using the longest configured window is safe for both endpoint types
without exposing or storing client addresses. The external command follows the
existing Saver trip cleanup pattern and avoids table scans on login/register.

**Alternatives rejected:** Delete rows during authentication requests was
rejected because it adds unrelated database work to user-facing requests.

**Consequences:** The command needs periodic deployment scheduling. It uses no
schema migration; the existing `WindowStartedAt` column is sufficient.

**Supersedes:** None

## 2026-12-27 - Revoke refresh token families and cap session lifetime

**Context:** PR #9 review identified that replaying a rotated refresh token did
not invalidate descendant tokens, and concurrent refreshes could log users out.

**Decision:** The user approved linking all tokens from one login with a session
family ID. Logout or refresh-token reuse more than 10 seconds after rotation
revokes the whole family. A duplicate within 10 seconds is rejected without
revoking the family or clearing cookies. Each session ends 7 days after the
original sign-in.

**Reason:** Family revocation limits the impact of a stolen refresh token, while
the short grace period preserves legitimate concurrent refreshes across tabs.

**Alternatives rejected:** Immediate family revocation on every reuse would log
users out during concurrent tab refreshes. Rejecting only the replayed token
would leave descendant tokens available to an attacker.

**Consequences:** The existing `dbo.RevokedJWTs` table stores family revocations
and short-lived grace markers; no migration is required. Users sign in again
after 7 days. Tokens issued before this change lack family claims and require
a new sign-in.

**Supersedes:** The replay response behavior in "Rotate refresh tokens on
successful refresh" (2026-12-26).

## 2026-12-27 - Index customer reviews by restaurant for rating summaries

**Context:** Restaurant discovery groups and averages `CustomerReviews` by
restaurant, and the table previously had only its primary key and unique order
index.

**Decision:** Add migration 009 with a nonclustered index on
`CustomerReviews (RestaurantId) INCLUDE (Rating)`, as requested in PR #11.

**Reason:** The index supports reading the columns used by the rating aggregate
while keeping ratings calculated from current review data.

**Alternatives rejected:** Stored aggregate columns would require
synchronization; leaving the table without an index would require full scans.

**Consequences:** Migration 009 must be applied during deployment. Review writes
maintain one additional index. The index can be dropped to reverse the change.

**Supersedes:** The earlier PR #11 decision that no schema migration was needed,
only with respect to this index.

## 2026-12-27 - Improve delivery workflow consistency and checkout validation

**Context:** The user authorized the assistant to choose and implement the fixes
and improvements identified during the project review.

**Decision:** Count only non-cancelled orders toward Saver capacity, cancel a
trip and release its rider when every order is cancelled, and enforce one active
trip per rider with SQL Server locks and a filtered unique index. Restrict
delivery to the restaurant's city. Reject checkout when the submitted expected
total differs from the current server total. Require the original password when
resubmitting a rejected application. Soft-delete menu items and addresses to
preserve order history.

**Reason:** These rules keep application behavior consistent with SQL Server,
prevent riders from becoming stuck, and protect customers from unexpected
charges or deliveries to the wrong city.

**Alternatives rejected:** Changing only the frontend would leave the API and
database inconsistent. Hard deletion would break historical order references.
Sending coordinates to an external mapping service would conflict with the
project's location privacy rule.

**Consequences:** Apply migrations 010 and 011 before deploying this version.
Delivery estimates are server-provided ranges because restaurants do not store
coordinates. Riders see pickup addresses without third-party navigation links.

**Supersedes:** None

## 2026-12-27 - Run maintenance tasks in a standalone worker

**Context:** Saver expiry, revoked JWT cleanup, and authentication rate-limit
cleanup each required separate scheduling.

**Decision:** Provide `python -m backend.scheduler`, which closes expired Saver
trips every 30 seconds and runs authentication cleanup hourly. Retain the
individual Flask commands.

**Reason:** One worker simplifies deployment and keeps maintenance independent
of web requests.

**Alternatives rejected:** Running a scheduler inside every web process could
duplicate work across multiple workers.

**Consequences:** The deployment host must run the worker under a service
manager.

**Supersedes:** None

## 2026-12-27 - Add account recovery, notifications, online payments, and rider navigation

**Context:** The user requested the remaining improvements from the project review.

**Decision:** Use configurable SMTP for password resets, persistent in-app
notifications, and optional Stripe Checkout. Keep cash on delivery as the
default. Show riders a local delivery diagram and share a destination with
Google Maps only after explicit confirmation. Enforce menu name uniqueness only
among active items.

**Reason:** These choices add the requested features while preserving existing
cash-on-delivery orders, historical menu data, and default location privacy.

**Alternatives rejected:** Requiring external providers for core ordering would
prevent unconfigured deployments from working. Automatically sending locations
to mapping services would disclose customer addresses without confirmation.

**Consequences:** Deploy migration 012 before the application. Configure SMTP
and Stripe to enable those optional features.

**Supersedes:** Previous cash-on-delivery-only payment behavior, partially.

## 2026-12-27 - Show user-friendly API error messages

**Context:** The frontend displayed technical errors such as "The request failed with status 500."

**Decision:** Translate errors in the shared frontend API client into plain-language messages, preserve useful business validation messages, and keep server failures distinct from incorrect credentials.

**Reason:** All roles share this client, and the backend API contract and technical server logs remain unchanged.

**Alternatives rejected:** Showing an incorrect-password message for all login failures would mislead users. Separate messages for unknown emails and incorrect passwords would reveal which accounts exist.

**Consequences:** All frontend pages using the shared client display consistent messages.

**Supersedes:** None

## 2026-12-27 - Verify riders with private documents before approval

**Context:** The user requested separate administrator tabs, previous approvals, rider document verification, and compact cards that open full applicant details.

**Decision:** Allow unapproved riders to sign in only for document verification. Store documents privately in SQL Server. Require manual administrator confirmation of the Aadhaar name, photo, and documents. Show separate rider and restaurant tabs with pending, approved, and rejected lists, and open full details from a summary card.

**Reason:** The administrator can review identity before enabling deliveries, and existing access checks continue to protect operational endpoints.

**Alternatives rejected:** External identity verification and external file storage would add services and transfer sensitive data. Displaying every detail in the list makes the list difficult to scan.

**Consequences:** Migration 013 is required before deploying this version. Bicycle riders need only Aadhaar and a photo. Restaurants retain their existing approval process. Identity documents require protection of the database and its backups.

**Supersedes:** Previous restriction preventing all rider applicants from signing in, partially.

## 2026-12-27 - Show non-blocking popups for action results

**Context:** The user requested popups showing whether actions succeeded or failed.

**Decision:** Use shared, dismissible toast popups driven by the frontend API client and local validation errors.

**Reason:** One shared implementation covers all roles and preserves inline messages.

**Alternatives rejected:** Blocking dialogs interrupt the workflow. Popups for every navigation and tab click add unnecessary messages.

**Consequences:** User actions and manual refreshes display feedback. Background polling remains quiet.

**Supersedes:** None

## 2026-12-27 - Reserve space for popups and dismiss them after 10 seconds

**Context:** Action popups covered the header, and the user requested a consistent display duration.

**Decision:** Show action popups in a dedicated top bar, move page content below it, and automatically remove every popup after 10 seconds.

**Reason:** Page content remains visible, and all messages have a predictable duration.

**Alternatives rejected:** Moving the overlay to another corner still covers content.

**Consequences:** Page content shifts while popups are visible and returns when they disappear. Manual dismissal remains available.

**Supersedes:** Previous action popup placement and timing.

## 2026-12-27 - Follow the system theme with a saved manual choice

**Context:** The user requested a dark theme that also checks the user's system theme.

**Decision:** Follow the system theme by default and provide System, Light, and Dark options on every page. Save the choice in browser local storage.

**Reason:** The application adapts automatically while allowing users to choose their preferred appearance.

**Alternatives rejected:** Always using dark mode ignores system preferences. Supporting only system detection prevents manual selection.

**Consequences:** No database or backend changes are required. The preference is specific to the browser.

**Supersedes:** None

## 2026-12-27 - Show only Light and Dark theme options

**Context:** The user requested removing the System option while retaining the system theme as the default.

**Decision:** Show only Light and Dark in the theme selector. Follow the system theme until the user makes a manual choice.

**Reason:** The selector is simpler and the initial appearance still matches the user's system.

**Alternatives rejected:** Keeping the System option conflicts with the user's request.

**Consequences:** A saved manual choice continues to override the system theme.

**Supersedes:** The selector options in "2026-12-27 - Follow the system theme with a saved manual choice".

## 2026-12-27 - Use a sun and moon button in page headers

**Context:** The user wanted a toggle aligned with other header buttons and selected the sun/moon button design.

**Decision:** Place a sun/moon toggle button in each page header or authentication card.

**Reason:** One click changes the theme, and removing the separate toolbar saves vertical space.

**Alternatives rejected:** A segmented Light/Dark control and a Dark mode switch take more horizontal space.

**Consequences:** The system theme remains the default, and manual choices remain saved.

**Supersedes:** The dropdown control described in previous theme decisions.

## 2026-12-27 - Show action popups as overlays

**Context:** Reserving space for popups shifted the page whenever a popup appeared or disappeared.

**Decision:** Display action popups as floating overlays at the top right, retaining automatic dismissal after 10 seconds.

**Reason:** The user requested a stable page layout with overlapping popups.

**Alternatives rejected:** Reserving space shifts the page.

**Consequences:** Popups temporarily cover the content beneath them.

**Supersedes:** The layout portion of "2026-12-27 - Reserve space for popups and dismiss them after 10 seconds".

## 2026-12-27 - Dismiss action popups after 7 seconds

**Context:** The user requested a shorter popup duration.

**Decision:** Automatically remove action popups after 7 seconds and match the countdown line to that duration.

**Reason:** Follow the user's requested timing.

**Alternatives rejected:** Retaining the 10-second duration.

**Consequences:** All action popups use the same 7-second duration.

**Supersedes:** Previous 10-second popup duration.

## 2026-12-27 - Send account and order notification emails

**Context:** Email was previously used only for password reset. The user selected emails for registration, rider and restaurant approvals and rejections, and order updates including delivery.

**Decision:** Reuse SMTP and send emails in the background after database commits. Customers receive every order update. Restaurants receive new-order and customer-cancellation emails. Riders receive assignment emails and cancellation emails for assigned orders.

**Reason:** The user approved these events, and targeted operational emails limit unnecessary messages.

**Alternatives rejected:** A persistent email outbox provides retries but requires a database migration. Emailing every participant about every status change creates more email volume.

**Consequences:** No database migration is required. Emails remain optional until SMTP is configured. Failed or interrupted background emails are not retried.

**Supersedes:** None

## 2026-12-27 - Look up typed delivery addresses with OpenStreetMap

**Context:** Customers ordering for someone else could not save the recipient's address without capturing their own device location.

**Decision:** When a customer saves a new or changed address without coordinates, the backend looks up the typed address through OpenStreetMap Nominatim. Browser geolocation remains optional.

**Reason:** The user selected automatic OpenStreetMap lookup while keeping current location optional.

**Alternatives rejected:** Requiring browser geolocation prevents convenient ordering for another person. Manual coordinate entry was previously rejected.

**Consequences:** The typed street address, city, and state are sent to OpenStreetMap when saving. The form discloses this and shows attribution. Lookups are cached and rate-limited, and GEOCODING_URL is configurable. Existing saved addresses retain their coordinates.

**Supersedes:** 2026-12-22 - Capture delivery location with browser geolocation, regarding the requirement to use browser location and the restriction on geocoding providers.

## 2026-12-27 - Use Google Maps suggestions and a movable delivery pin

**Context:** OpenStreetMap could not find a customer's typed address, "Multi Story Gandhi Nagar, Jaipur, Rajasthan". The user wants an address experience similar to food delivery apps such as Zomato.

**Decision:** Use Google Maps for address suggestions, address lookup, and a movable delivery pin. Keep the server API key on the backend and expose only a separate browser key. Retain OpenStreetMap when Google Maps is not configured.

**Reason:** The user selected Google Maps search suggestions and a movable map pin.

**Alternatives rejected:** Keeping only OpenStreetMap and adding a map pin would still provide less effective address search.

**Consequences:** Google Maps requires API keys and a Google Cloud billing account. Address searches are sent to Google. No database migration is required.

**Supersedes:** 2026-12-27 - Look up typed delivery addresses with OpenStreetMap, as the primary provider when Google Maps is configured.

## 2026-12-28 - Save written delivery addresses without requiring a map location

**Context:** Customers could not save addresses that the map service did not recognize, and Google Maps API keys are not configured.

**Decision:** Accept valid written delivery addresses even when lookup fails. Try shorter locality searches first. With migration 014, store no coordinates if the address remains unresolved. Before migration, use the city center if available. Show address errors only in popups and remove the OpenStreetMap hint from the form.

**Reason:** The user wants customers to add addresses according to their convenience.

**Alternatives rejected:** Requiring Google Maps keys or a map pin would continue to block customers. Always storing city centers would make rider navigation and Saver batching inaccurate.

**Consequences:** Riders use the written address when coordinates are missing. Orders without coordinates are delivered in separate trips. Partial locality matches remain approximate.

**Supersedes:** Earlier address lookup decisions regarding rejection of addresses that cannot be located and disclosure of OpenStreetMap in the address form.

## 2026-12-28 - Count only unsuccessful sign-ins toward the login limit

**Context:** The per-IP login limit counted every login request, including successful ones, blocking users who signed out and tried to sign in again.

**Decision:** Keep the limit of five unsuccessful sign-ins per IP address per 15 minutes. Successful sign-ins release only their own reserved attempt and preserve earlier failures.

**Reason:** The user approved allowing repeated normal sign-ins while retaining protection against password guessing.

**Alternatives rejected:** Clearing all failures after a successful sign-in would allow someone with a valid account to reset the shared IP counter. Recording failures only after checking credentials would allow concurrent requests to exceed the limit.

**Consequences:** Users can repeatedly sign in and sign out successfully. Existing database schema and other authentication endpoint limits remain unchanged. Existing counters expire normally.

**Supersedes:** The 2026-12-24 authentication decision only with respect to counting successful login requests.

## 2026-12-28 - Redirect invalid and unauthorized frontend URLs to login

**Context:** Signed-in users who entered unknown or unauthorized URLs were previously redirected to their home page.

**Decision:** Check every frontend URL centrally after session restoration. Redirect unknown URLs, unauthenticated protected-page visits, and role violations to `/login`. Keep public authentication and password recovery pages accessible. Show signed-in redirected users the login page with an explanation and a link to their home page, preserving their session.

**Reason:** The user requested login redirects for wrong or unpermitted URLs. Preserving the session avoids signing users out because of a mistyped URL.

**Alternatives rejected:** Automatically signing out the user was unnecessary for displaying the login page. Redirecting to the home page did not meet the requested behavior.

**Consequences:** New frontend routes must also be added to `frontend/src/routeAccess.js`. Backend APIs continue to enforce authorization and resource ownership.

**Supersedes:** Previous frontend behavior that redirected signed-in users from unknown or unauthorized URLs to `/`.

## 2026-12-28 - Display saved checkout addresses as cards

**Context:** The user asked to improve the UI of the checkout delivery address section.

**Decision:** Display saved addresses as selectable cards, with actions inside the selected card and a full-width Add address button below.

**Reason:** Cards show the complete address and make the selected delivery address clear.

**Alternatives rejected:** Restyling the native dropdown leaves the open option list controlled by the browser.

**Consequences:** Customers with many saved addresses will scroll further on the checkout page.

**Supersedes:** None

## 2026-12-28 - Allow customers to cancel a city change

**Context:** The user asked to let customers abandon a city change after they have already selected a city.

**Decision:** Show Cancel beside Continue only when the customer already has a selected city. Retain the existing city until the customer submits a new one.

**Reason:** Customers can return to their previous page and city without re-entering it, while the initial city selection remains required.

**Alternatives rejected:** Clearing the city and storing a separate backup value adds state and loses the saved city if the page reloads.

**Consequences:** Both the home page and restaurant menu support canceling a city change.

**Supersedes:** Previous behavior that cleared the selected city when the customer clicked Change.

## 2026-12-28 - Require prepared orders before rider pickup

**Context:** The user requested a restaurant flow of accepted, preparing, and prepared, with riders confirming pickup only after the food is prepared.

**Decision:** Add `PREPARED` between `PREPARING` and `OUT_FOR_DELIVERY`. Riders can see and accept closed trips only when every active order is prepared. Customers see a progress tracker from Accepted through Delivered.

**Reason:** The user specified this sequence and said delivery should see the order and confirm pickup only after preparation.

**Alternatives rejected:** Allowing riders to accept trips before preparation would expose orders earlier than requested. Reusing `PREPARING` would not distinguish food that is ready.

**Consequences:** Migration 015 is required. Existing orders remain unchanged and restaurants must mark currently preparing orders as prepared. Previously assigned riders retain their trips and can confirm pickup after preparation.

**Supersedes:** Previous lifecycle in which riders could accept trips before preparation and confirm pickup when all active orders were `PREPARING`.

## 2026-12-28 - Independent login sessions for browser tabs

**Context:** The user needs to demonstrate different accounts in different tabs of the same browser.

**Decision:** Give each tab its own identifier in session storage and store its authentication tokens in separate HttpOnly cookies scoped to that tab's API path.

**Reason:** Different roles can remain signed in simultaneously while retaining HttpOnly cookies and CSRF protection.

**Alternatives rejected:** Storing JWTs in browser storage would expose tokens to JavaScript. Sharing one set of cookies limits the browser to one signed-in account.

**Consequences:** New tabs start signed out. Reloading preserves the current tab's session. No database migration is required.

**Supersedes:** Previous behavior where all tabs in a browser shared one login session.

## 2026-12-28 - Persist delivery maintenance and location precision

**Context:** The user requested completing the remaining delivery work and putting all migrations, backend, and frontend changes into `dev`.

**Decision:** Store notification emails transactionally in SQL Server and retry them up to eight times. Share OpenStreetMap caching and rate limits through SQL Server. Record location precision and exclude approximate or missing locations from Saver batching. Cancel unpaid online orders after 30 minutes by default, after checking Stripe. Provide a migration runner that previews changes by default and creates a verified backup before upgrading an existing database. Provide Windows and Linux scheduler deployment files.

**Reason:** These changes preserve data across restarts, prevent unreliable locations from being grouped, and release Saver batches blocked by abandoned orders.

**Alternatives rejected:** In-memory queues lose work on restart. Automatically refunding every expired order could cancel a payment that completed before its webhook arrived. Marking all legacy addresses as approximate would unnecessarily change existing deliveries.

**Consequences:** Migration 016 must be applied before deploying this version. Customers can refresh legacy addresses. Email delivery is at least once if a process stops after SMTP accepts a message and before the database records success.

**Supersedes:** None

## 2026-12-28 - Work and publish changes directly on dev

**Context:** The user requested that sanity checks run on `dev` in the main project folder and that all future code go directly into `dev` after proper testing and sanity checks.

**Decision:** Implement all features and fixes directly on `dev`. After tests, formatting, lint, build, applicable UI sanity checks, and review pass, commit on `dev` and push to `origin/dev`.

**Reason:** The user wants one development branch and wants the main project folder to run that branch.

**Alternatives rejected:** Creating feature branches and pull requests for every change conflicts with the user's latest instruction.

**Consequences:** `main` still requires separate release approval. Force pushes remain prohibited. Failed checks prevent publishing.

**Supersedes:** Previous default workflow requiring feature or bug-fix branches and pull requests for changes to `dev`.

## 2026-12-28 - Remove the Open another account button

**Context:** The user said the Open another account button in the signed-in header is not required.

**Decision:** Remove the button from every page and keep independent browser tab sessions.

**Reason:** The request concerns only the button, and tab sessions still allow separate accounts in manually opened tabs.

**Alternatives rejected:** Returning to one shared browser session would change login behavior beyond the request.

**Consequences:** Users who want another account can still open a new browser tab themselves.

**Supersedes:** None

## 2026-12-28 - Store branded email copy in Jinja templates

**Context:** Registration, application, order, and password-reset emails were assembled as inline plain-text strings in Python. The user asked for better templates for every email the application sends.

**Decision:** Keep subjects and template selection in Python. Render matching HTML and plain-text Jinja templates from `backend/app/templates/emails`, send multipart messages, and persist both parts in the existing `EmailOutbox.Body` column as a versioned JSON envelope so retries keep the HTML without a schema migration. Legacy plain-text outbox rows still send, wrapped in the shared HTML layout.

**Reason:** Flask already includes Jinja2, email clients that cannot display HTML still receive the original information, and a new SQL Server column is unnecessary while the outbox already stores the full message body.

**Alternatives rejected:**

- Keep inline Python strings - rejected because copy and branding cannot be edited as templates
- HTML-only messages - rejected because some clients display the plain-text part
- Add an `HtmlBody` column in a new migration - deferred because the current body column can carry both parts without blocking this change

**Consequences:** Changing email wording is done in the template files. Pending outbox rows created after this change contain JSON until they are sent. User-supplied names, item names, and rejection reasons are HTML-escaped.

**Supersedes:** None

## 2026-12-28 - Store HTML email bodies in HtmlBody

**Context:** PR 23 review found that packing HTML into `EmailOutbox.Body` as JSON would send raw JSON if an older process sent the row, and that the order card was reaching restaurants and riders.

**Decision:** Add nullable `HtmlBody` in migration 017. Keep plain text in `Body` so older senders still email readable text. Send the customer order card only to the customer.

**Reason:** A dedicated column is backward compatible and matches how the outbox already stores the message.

**Alternatives rejected:** Keep the JSON envelope and drain pending rows before rollback - rejected because mixed versions could still email JSON.

**Consequences:** SQL Server databases must apply migration 017 before this version sends HTML notifications. SQLite tests create the column from the model.

**Supersedes:** The 2026-12-28 decision to persist HTML in a JSON envelope in `Body`

## 2026-12-29 - Show signed-in identity in a header profile menu

**Context:** Signed-in headers had no profile control. The user asked to add a profile icon and chose a header icon with a name, email, and role menu.

**Decision:** Add a circular profile icon on every signed-in page. Opening it shows the current user's name, email, and role. Keep the existing Sign out button in the header.

**Reason:** This identifies the signed-in account without adding a profile-edit page or changing the current sign-out flow.

**Alternatives rejected:** Icon only, a full profile page, and moving Sign out into the menu.

**Consequences:** Users can confirm which account is signed in from any signed-in header. Account editing remains out of scope.

**Supersedes:** None

## 2026-12-29 - Combine header Sign out into the profile menu

**Context:** A profile icon had been added beside Sign out. The user then asked to combine those controls so one click shows the name, Profile, Change password, and Sign out. They asked to keep the work local and not change Git.

**Decision:** Replace the header Sign out button with the profile icon. Opening it shows the signed-in name, a Profile page, a signed-in Change password form, and Sign out. Change password requires the current password through `POST /api/auth/change-password`, then keeps the current session and ends other sessions for that account.

**Reason:** This matches the requested header behavior and lets a signed-in user change a password without using the email reset flow.

**Alternatives rejected:** Keep Sign out in the header; send Change password through forgot-password email; sign the user out after a successful password change.

**Consequences:** Signed-in headers use one account control. Profile is read-only. Password changes need the current password and CSRF-protected authentication.

**Supersedes:** 2026-12-29 - Show signed-in identity in a header profile menu

## 2026-12-29 - Show profile details in the account menu

**Context:** The combined profile menu included a Profile button that opened a separate page. The user asked to display the account details in the menu instead, followed by Change password and Sign out.

**Decision:** Opening the profile icon shows the signed-in name, email, and role as text, then Change password and Sign out. The menu has no Profile button.

**Reason:** This matches the requested menu layout and keeps account details visible without an extra click.

**Alternatives rejected:** Keep a Profile button that opens a separate page.

**Consequences:** Account details appear in the header menu. Change password and Sign out remain the only menu actions.

**Supersedes:** The Profile-button portion of 2026-12-29 - Combine header Sign out into the profile menu

## 2026-12-29 - Show the user's first-letter initial

**Context:** The profile icon used two letters from the first and last name. The user asked to add the initial, like a welcome, using the first letter of the signed-in user's name.

**Decision:** Show the first letter of the user's name on the profile icon and again with a Welcome label in the account menu.

**Reason:** This matches the requested first-letter welcome initial.

**Alternatives rejected:** Keep two-letter initials from the first and last name.

**Consequences:** The profile icon and menu welcome use one letter from the start of the user's name.

**Supersedes:** None

## 2026-12-29 - Show the first-letter welcome on the dashboard

**Context:** The first-letter welcome was added to the profile menu. The user clarified that they wanted it on the dashboard.

**Decision:** Show a dashboard welcome with the user's first-letter initial and name. Remove the welcome block from the profile menu.

**Reason:** This matches the requested dashboard placement.

**Alternatives rejected:** Keep the welcome inside the profile menu.

**Consequences:** Signed-in home dashboards greet the user with their first letter. The profile menu stays limited to account details and actions.

**Supersedes:** The menu-welcome portion of 2026-12-29 - Show the user's first-letter initial

## 2026-12-29 - Use a single dashboard welcome line

**Context:** The dashboard showed a "Welcome" label above `Welcome, <name>`. The user asked for just "Welcome <name>".

**Decision:** Show one heading in the form `Welcome <name>` beside the first-letter initial.

**Reason:** This removes the repeated word and matches the requested wording.

**Alternatives rejected:** Forcing uppercase text, because the user's capitals read as emphasis.

**Consequences:** All signed-in dashboards use the shorter greeting.

**Supersedes:** None

## 2026-12-29 - Remove the initial from the dashboard welcome

**Context:** The dashboard greeting showed a first-letter initial beside `Welcome <name>`. The user asked to remove it.

**Decision:** Show only the `Welcome <name>` heading on signed-in dashboards.

**Reason:** This matches the user's request.

**Alternatives rejected:** Also removing the letter from the header profile icon, which was outside the greeting being discussed.

**Consequences:** The dashboard greeting is text only. The header profile icon keeps its letter.

**Supersedes:** The initial portion of 2026-12-29 - Show the first-letter welcome on the dashboard and 2026-12-29 - Use a single dashboard welcome line

## 2026-12-29 - Share one content width across dashboards

**Context:** The greeting and header used a 1120px column while restaurant, rider, and admin content was narrower.

**Decision:** Align the header, greeting, and content of every role dashboard to the same 1120px column with consistent spacing.

**Reason:** One shared edge keeps each dashboard aligned. The restaurant dashboard was included because the user's screenshot showed it.

**Alternatives rejected:** Shifting only the greeting, which would leave the header out of line.

**Consequences:** Restaurant, rider, and admin content is slightly wider on large screens.

**Supersedes:** None

## 2026-12-29 - Make the greeting the main dashboard heading

**Context:** Section titles below the dashboard greeting were about the same size as the greeting.

**Decision:** Keep the greeting as the only `h1`, use `h2` for section titles, and size every heading below the greeting smaller.

**Reason:** The user asked for a clear main heading and subheadings.

**Alternatives rejected:** Enlarging only the greeting, which would take too much space for long names.

**Consequences:** All role dashboards share one heading scale.

**Supersedes:** None

## 2026-12-30 - Resolve the profile-menu review comments

**Context:** Pull request 24 review asked to cancel unused reset links, share the password rule, and simplify the account pages and menu.

**Decision:** Cancel unused reset links on password change, share one password rule, remove the unused profile page, and make the account panel a disclosure instead of an incomplete menu.

**Reason:** These changes match the review and the earlier request to show account details in the menu.

**Alternatives rejected:** Linking the unused profile page from the menu.

**Consequences:** A password change also invalidates outstanding reset links.

**Supersedes:** The unused profile-page portion of 2026-12-29 - Combine header Sign out into the profile menu
