---
name: project-context
description: >-
  Keeps all Food-Delivery-System implementation aligned with the approved
  product requirements, three-role UX, smart batching rules, SQL Server
  persistence, Python backend, React frontend, APIs, security, and testing.
  Use before every planning or implementation task for this project.
---

# Food-Delivery-System Project Context

Use this skill for every planning, design, implementation, review, bug fix,
and testing task for the Food-Delivery-System project.

Read [PROJECT_CONTEXT.md](../../docs/PROJECT_CONTEXT.md) before making any
technical or product decision. If it conflicts with a later approved decision,
update this context through `project-change-log` and `DECISIONS.md`; do not
silently choose one version.

## Starting the project

When the user says **"start the project"** or asks to run the application:

1. Inspect the current project scripts and configured environment; do not
   assume a service is already running.
2. Start every required local application service that is configured for this
   workspace, including the Flask API and React/Vite frontend. Start them as
   long-lived processes so they remain available after the response.
3. Ensure the configured SQL Server database is reachable. If its local
   Windows service is stopped, start only the configured SQL Server instance
   when permitted; never substitute production or an in-memory database for
   normal application use.
4. Use the repository virtual environment, npm scripts, and local `.env`
   configuration. Never print, expose, or commit secrets. If required
   configuration is missing, ask for the missing value rather than inventing
   credentials or claiming the application is running.
5. Verify the frontend HTTP response and the backend health endpoint, which
   checks its configured database connection. Report the local URLs and any
   service that could not start or connect.
6. Leave the app services running for the user. Stop them only when asked or
   when they were temporary test helpers for a completed validation.

## Approved sources and conflict handling

Use the current approved materials according to their scope:

- `C:\Users\kirti.agarwal\Downloads\Clean_Code_Guide_Book.pdf` defines the
  code-quality practices to apply across Python, React, and SQL work.
- `C:\Users\kirti.agarwal\Downloads\Food Delivery Order Ecosystem-2026-12-15-103120.pdf`
  is the conceptual database ERD and describes the intended entities and
  relationships.
- `docs/PROJECT_CONTEXT.md`, `DECISIONS.md`, and the current versioned SQL
  migrations record the project-approved behavior and implemented physical
  database model.

The Clean Code guide and ERD do not change the approved Flask, React, and
Microsoft SQL Server stack. Treat the ERD as a conceptual model: use the
versioned SQL migrations and database documentation for actual SQL Server
object names and constraints. Do not rename or reshape existing database
objects just to match a naming example in a guide. If approved product
requirements, an ERD, and the implemented schema materially conflict, stop
before making an incompatible change and resolve it through the project
decision and change-log workflow.

## Clean Code practices

Apply these practices to every code change:

- Choose precise names and keep functions, methods, and components focused on
  one clear responsibility.
- Prefer straightforward control flow and cohesive modules; avoid duplication,
  unnecessary indirection, and premature abstractions.
- Keep comments for intent, constraints, or non-obvious decisions; do not
  narrate code that is already clear.
- Validate inputs at boundaries, handle failures explicitly, release resources
  reliably, and avoid silent fallbacks or broad exception handling.
- Keep business rules in the appropriate backend/domain layer, not solely in
  React or persistence plumbing.
- Add focused, behavior-oriented tests for changed logic and relevant edge
  cases; keep changes and cleanup limited to the requested scope.
- Follow the repository's configured formatters and linters: Black/Ruff for
  Python and Prettier/ESLint for JavaScript and React. Do not add tooling
  without an established need and approval.
- Preserve existing conventions in touched code. Use Python `snake_case` and
  `UPPER_CASE` constants, React component `PascalCase` and JavaScript
  `camelCase`; follow the current SQL schema's naming for existing objects.

## Purpose

Build a backend-driven food delivery application with:

- Customer ordering and tracking
- Restaurant operations
- Rider delivery operations
- Express and Saver delivery
- Smart batching of nearby Saver orders
- Cash on delivery and optional online payments through Stripe
- Email password recovery and in-app order notifications
- Role-based authentication and authorization
- Relational SQL Server persistence
- Flask REST APIs
- React web applications
- SQLAlchemy ORM through Flask-SQLAlchemy and the `pyodbc` SQL Server driver

## Mandatory project alignment

Before implementing a feature:

1. Read the current product context.
2. Identify the relevant customer, restaurant, or rider screen.
3. Identify the relevant API and database entities.
4. Identify the roles allowed to perform the action.
5. Identify the order, batch, trip, payment, and cancellation effects.
6. Read relevant existing code and tests.
7. Apply `decision-brainstorming` for meaningful unresolved choices.
8. Apply `project-change-log` to every repository change.

Do not:

- Replace this domain with a generic marketplace or delivery template
- Add unrelated product features
- Implement checkout, cancellation, or status changes in UI-only code
- Put delivery pricing or authoritative validation only in the React frontend
- Skip role checks
- Use local or simulated state as the source of truth
- Infer an order is complete without persisted status and payment updates
- Treat the prototype as production behavior

## Three roles

### Customer

Can register and log in, save addresses, browse restaurants and menus, select
delivery type, place and track orders, cancel eligible orders, and view history.

### Restaurant

Can manage its profile and menu, accept or reject placed orders, mark orders
preparing or prepared, and mark menu items available or sold out.

### Rider

Can view available trips, accept one trip once, view nearest-first drops,
pickup the food only after all active trip orders are prepared, deliver drops,
and collect cash.

## Core screens

Keep the implementation aligned with these screen groups:

### Customer

- Login
- Home
- Restaurant menu
- Checkout
- Order tracking
- My orders

### Restaurant

- Login
- Incoming and active orders
- Batch/trip grouping
- Menu availability

### Rider

- Login
- Available trips
- Accepted trip details
- Pickup handover
- Drop delivery
- Trip completion

Do not introduce a separate concept that duplicates a batch/trip. One trip
may contain Express or Saver orders; in this project, every delivery trip is
represented by the batch entity/trip model and an Express order has its own
one-order trip.

## Express and Saver

| Rule           | Express                 | Saver                                                                |
| -------------- | ----------------------- | -------------------------------------------------------------------- |
| Fee            | ₹40                     | ₹20                                                                  |
| Behavior       | Own trip                | May join a nearby same-restaurant batch                              |
| Estimated time | Preparation plus travel | Longer batch/preparation component plus travel and earlier-drop time |

The server calculates all prices and ETA values. React displays them only.
Saver fee is fixed at placement, even if the order remains the only order.

## Smart batching rules

A Saver order joins an open batch only when all these conditions are true:

- Same restaurant
- Delivery point within 300 meters of the batch anchor/first order
- Batch opened less than 10 minutes ago
- Batch has fewer than 4 orders
- Batch is open and has not expired

Use the Haversine formula for the straight-line distance.

The batch closes when:

- 10 minutes expire
- It reaches 4 orders

Closing must be based on persisted `closes_at` server time. A scheduled job
should run every 30 seconds in production; a configurable demo interval may be
used for demonstrations. New orders must not reset `closes_at`.

Joining or creating a batch must lock the restaurant row inside a transaction
for concurrency-safe matching. Two first orders and two competing orders for
the last place must not create duplicates or overfill a batch.

## Order lifecycle

```text
PLACED -> ACCEPTED -> PREPARING -> PREPARED -> OUT_FOR_DELIVERY -> DELIVERED
```

Terminal alternative:

```text
PLACED -> CANCELLED
PLACED -> ACCEPTED? restaurant rejection
```

Only the correct role may perform a transition:

- System: create `PLACED`
- Customer: cancel eligible `PLACED`
- Restaurant: accept, reject, or prepare
- Rider: move to `OUT_FOR_DELIVERY` and `DELIVERED`

Customer cancellation is allowed only while the order is `PLACED` and, for
Saver, while the batch remains open. Restaurant rejection is allowed only for
`PLACED`. Payment is PENDING on order creation. COD becomes PAID on successful
delivery; online payment must be verified as PAID before the restaurant accepts
the order. Cancelled or rejected orders have pending payments cancelled and
paid online payments refunded.

## Fulfilment lifecycle

- Restaurant need not wait for batch closure to prepare an order.
- Rider trip becomes visible only after it is closed and every active order is prepared.
- Only one rider can accept a closed trip.
- Pickup remains unavailable until every active order in the trip is `PREPARED`.
- Rider pickup moves every active trip order to `OUT_FOR_DELIVERY` together.
- Delivery drops are nearest-first.
- A drop marks its order delivered and COD payment paid.
- Trip completes after every drop is delivered.

## Database rules

Use Microsoft SQL Server. Do not implement PostgreSQL or Node/Express guidance
from the source PDFs if it conflicts with this project's approved Python,
React, and SQL Server stack.

Core entities:

- users
- restaurants
- menu_items
- addresses
- batches/trips
- orders
- order_items
- payments

Use:

- SQLAlchemy ORM APIs or parameterized SQL for database access
- Foreign keys and indexes
- Transactions for batching and cancellation
- SQL Server row locks or transaction isolation appropriate to the operation
- Migrations or ordered versioned SQL scripts
- Environment variables for credentials
- SSMS for database script review

The ordered scripts under `database/migrations` remain the schema source of
truth. Do not use ORM-generated migrations unless a later approved decision
changes this policy.

Do not hardcode secrets or put sample credentials in source code.

## API alignment

Preserve these API families unless a newer approved decision changes them:

```text
POST /api/auth/login
POST /api/auth/register
GET  /api/restaurants
GET  /api/restaurants/:id/menu
PUT  /api/menu-items/:id
POST /api/batches/check
POST /api/orders
GET  /api/orders
GET  /api/orders/:id
PATCH /api/orders/:id/status
GET  /api/trips/available
POST /api/trips/:id/accept
GET  /api/trips/:id
POST /api/trips/:id/pickup
```

Use standard HTTP methods, role authorization, structured validation errors,
and consistent response shapes.

## Security and authorization

- JWT authentication for protected endpoints
- Role values CUSTOMER, RESTAURANT, and RIDER
- Customer data isolation
- Address ownership validation
- Restaurant ownership validation
- Rider cannot act on another rider's operations
- Server-authoritative prices and status transitions
- Password hashing
- Secret-free logs and configuration
- Parameterized SQL

## React rules

- Build separate user journeys for Customer, Restaurant, and Rider
- Match the documented screens and status flows
- Use loading, empty, error, disabled, and retry states
- Poll order/trip status every few seconds or use a project-approved live mechanism
- Never determine payment, pricing, ETA, batching, or status authorization only
  in React
- Keep API calls in service/client modules
- Test behavior with React Testing Library and Jest or Vitest
- Use accessible controls and semantic HTML

## Testing priorities

Test:

- Express placement
- Saver placement
- Same restaurant matching
- 300-meter boundary behavior
- 10-minute expiry
- Full four-order batch
- Fixed Saver fee
- Batch timer persistence
- Last-place concurrency
- Simultaneous first-order concurrency
- Duplicate rider acceptance
- Cancellation and rejection
- Handover readiness
- Nearest-first drop sequence
- COD payment transitions
- Role authorization
- Invalid addresses and menu items
- REST API contracts

Use deterministic tests for timer and location behavior. Include integration
and concurrency tests when database access is involved.

## Success measures

The system should demonstrate about 50 sample orders and compare:

- Number of trips with batching disabled versus enabled
- Route distance from restaurant to drops
- Express and Saver behavior
- Correct status transitions
- One-rider acceptance
- Correct price and COD payment totals

## Source PDFs

The source requirements were derived from:

- `C:\Users\kirti.agarwal\Downloads\Food Delivery System Screens and End-to-End Flow.pdf`
- `C:\Users\kirti.agarwal\Downloads\Food_Delivery_Smart_Batching_System.pdf`
- `C:\Users\kirti.agarwal\Downloads\Food_Delivery_Screens_and_Flow.pdf`

Treat the PDFs as product source material, not executable dependencies. Changes
require approval and must be recorded in project history.
