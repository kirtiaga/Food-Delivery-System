# Food Delivery System Project Context

## Product summary

The application is a backend-driven food delivery system for three operational
roles and one administrator role:

- Customer
- Restaurant
- Rider
- Administrator

It supports restaurant browsing, menus, carts, order placement and tracking,
restaurant fulfilment, rider trips, cash on delivery, and smart batching for
Saver orders.

## Confirmed technology

- Backend: Flask (Python)
- Frontend: React
- Database: Microsoft SQL Server
- Database review: SQL Server Management Studio
- Authentication: JWT
- API style: REST
- Persistence: SQLAlchemy ORM through Flask-SQLAlchemy and `pyodbc`
- Architecture: routes/controllers, services, repositories or their established
  equivalents
- Testing: Python backend tests and React frontend tests

The source PDFs mention a PostgreSQL/Node.js example. That is not the active
project stack. This project uses Python, React, and SQL Server unless a later
approved architecture decision says otherwise.

## Delivery types

| Type    | Fee | Trip behavior                                          |
| ------- | --- | ------------------------------------------------------ |
| Express | ₹40 | One order in its own trip                              |
| Saver   | ₹20 | May join an open nearby batch from the same restaurant |

The server calculates item totals, delivery fees, grand totals, and estimates.
Saver fee remains ₹20 when the order is placed even if nobody joins.

## Smart batching

A Saver order joins an existing open batch when:

1. It uses the same restaurant.
2. Its drop point is within 300 meters of the batch's first-order anchor.
3. The batch has been open less than 10 minutes.
4. The batch has fewer than 4 orders.

The batch closes after 10 minutes or at 4 orders. Store `closes_at` on the
batch and let the server close expired batches with a scheduled job. The demo
may use a shorter configurable timer. Never reset the timer for new orders.

Joining or creating a batch must lock the restaurant row in a transaction.
This prevents duplicate batches, last-place races, and overfilled batches.

Use Haversine distance for approximate straight-line matching between
customer drop coordinates stored on addresses and orders. Restaurant identity
still constrains batch matching.

## Order lifecycle

```text
PLACED -> ACCEPTED -> PREPARING -> PREPARED -> OUT_FOR_DELIVERY -> DELIVERED
PLACED -> CANCELLED
PLACED -> CANCELLED (restaurant rejection)
```

Role permissions:

- System creates `PLACED`
- Customer cancels eligible `PLACED` orders
- Restaurant accepts, rejects, starts preparing, or marks orders prepared
- Rider performs pickup and delivery handover transitions

A closed trip becomes available to riders only when every active order in the
trip is `PREPARED`. The rider cannot mark pickup until every active order is
`PREPARED`. Pickup moves all active trip orders to `OUT_FOR_DELIVERY`.

## Trip lifecycle

```text
OPEN -> CLOSED -> ASSIGNED -> COMPLETED
                     -> CANCELLED
```

The trip/batch status applies to Express and Saver:

- Express trip closes immediately and contains one order.
- Saver trip closes by timer or 4 orders.
- Rider assignment uses a single successful atomic update.
- Delivered drops are visited nearest-first.
- COD payment becomes PAID for the delivered order.
- The trip completes after the last drop.

## Customer screens

1. Login
2. Home
3. Restaurant menu
4. Checkout
5. Order tracking
6. My orders
7. Review a delivered order

Tracking updates order status and, for Saver, batch countdown and order count.
The cancel action appears only while cancellation is allowed. Customers can
leave one 1–5 rating and optional comment after an order is delivered, and can
see their review in that order's details.

## Restaurant screens

1. Login
2. Incoming and active orders
3. Batch/trip status
4. Menu management

The restaurant can accept or reject placed orders, mark accepted orders
preparing, and mark preparing orders prepared. The restaurant can move all batch orders one stage as a convenience
operation only when each individual transition is valid.

The restaurant workspace reads active orders through
`GET /api/restaurant/orders`. Restaurant status changes use
`PATCH /api/orders/:id/status`, with ownership and lifecycle transitions
validated by the server. Rejecting a placed order cancels its pending payment.
Restaurant users can list, add, and change prices for active menu items in
their own restaurant memberships through the `/api/restaurant/menu` endpoints.
Menu price changes affect future orders; placed-order item snapshots remain
unchanged.

## Rider screens

1. Login
2. Available trips
3. Trip details
4. Pickup handover
5. Ordered drops
6. Completion

The rider workspace allows an approved rider to go available, accept one
closed trip with prepared orders, confirm pickup once every active order is prepared, and complete
nearest-first drops. Completing a COD drop marks its order delivered and its
payment paid. A rider must opt in again after completing a trip.

Only one rider may accept a trip. Pickup is unavailable until all active orders are
prepared. Delivered appears for one nearest-first drop at a time.

## Core entities

- `users`
- `restaurants`
- `menu_items`
- `addresses`
- `batches` / trips
- `orders`
- `order_items`
- `payments`
- `customer_reviews`

Use SQL Server migrations or ordered versioned SQL scripts. Apply constraints,
indexes, transactions, and foreign keys that preserve business rules.
The checked-in ordered SQL scripts remain authoritative for schema changes;
SQLAlchemy models do not create or migrate database tables.

## API families

- `POST /api/auth/register`
- `POST /api/auth/login`
- `GET /api/auth/me`
- `POST /api/auth/refresh`
- `POST /api/auth/logout`
- `POST /api/auth/change-password`
- `GET /api/auth/applications`
- `GET /api/auth/applications/:userId`
- `POST /api/auth/applications/:userId/decision`
- `GET /api/verification`
- `PUT /api/verification/documents/:type`
- `POST /api/verification/submit`
- `POST /api/verification/reopen`
- `GET /api/verification/:userId/documents/:type`
- `GET /api/restaurants?limit=20&offset=0&city=:city`
- `GET /api/restaurants/:id/menu`
- `POST /api/batches/check`
- `POST /api/orders`
- `GET /api/orders`
- `GET /api/orders/:id`
- `POST /api/orders/:id/review`
- `PATCH /api/orders/:id/status`
- `GET /api/trips/available`
- `POST /api/trips/:id/accept`
- `GET /api/trips/:id`
- `POST /api/trips/:id/pickup`
- `PUT /api/menu-items/:id`

The API list is a product baseline. Final routes must remain documented and
consistent, and implementation details must not change without an approved
architecture or API decision.

Restaurant browsing and menu reads require an approved, active CUSTOMER
session. The restaurant list includes active restaurants in active cities,
supports pagination and an optional case-insensitive exact city filter, and
returns active menu items with availability; unavailable items remain visible
to customers. Restaurant list results include a two-decimal average review
rating and review count. Restaurants without reviews have a null average and
zero count. Discovery cards show the average to one decimal place or "No
reviews yet". Review comments are not included in the public catalog.

Customers can list and view only their own orders. Order detail includes the
persisted status timeline, order item snapshots, COD payment status, and Saver
trip status/countdown. Customers may cancel an order while it is `PLACED`; a
Saver order can be cancelled only while its trip remains open. A customer may
create one review for an owned order after its persisted status becomes
`DELIVERED`; the review includes a rating from 1 to 5 and an optional comment.

## Roles and security

Supported roles:

- `CUSTOMER`
- `RESTAURANT`
- `RIDER`
- `ADMIN`

Requirements:

- JWT authentication
- Password hashing
- Role and ownership authorization
- Customer address ownership
- Restaurant menu and order ownership
- No rider status changes for another rider
- Parameterized SQL
- Server-authoritative totals and status transitions
- Secret-free logs and environment configuration
- Four roles: `CUSTOMER`, `RESTAURANT`, `RIDER`, and provisioned-only `ADMIN`
- Customers may self-register and become active immediately
- Rider and Restaurant applicants may self-register and cannot perform role
  actions until an ADMIN approves them. Restaurant applicants cannot sign in
  before approval. Pending and rejected riders may sign in only to upload
  verification documents, view their application status, and resubmit
- Riders submit their Aadhaar name and the required documents: Aadhaar card,
  bike registration, driving license, and photo. Bicycle riders submit an
  Aadhaar card and photo. Documents are private to the rider and administrators.
  Rider approval requires an administrator to confirm identity and document
  verification
- Administrators review rider and restaurant applications in separate tabs,
  see previous approvals and rejections, and open an application to view its
  full details
- Restaurant applications require business name, a typed city and
  state/province, and street address. New city records use country code `IN`;
  approval activates the restaurant and creates an OWNER association
- Restaurant profile coordinates are not collected, exposed by the API, or
  stored in the `Restaurants` table; customer delivery and trip coordinates
  remain
- Rider applications require a vehicle type and create an unavailable rider
  profile until approval
- ADMIN accounts are never self-registered; a trusted operator provisions the
  initial admin using the local Flask CLI command
- Access and refresh JWTs in HttpOnly, SameSite=Lax cookies with double-submit
  CSRF protection for unsafe requests
- Each browser tab has an independent login session. Reloading a tab preserves
  its session, while a new tab starts signed out. Refreshing or signing out
  affects only that tab
- Access JWT lifetime is 15 minutes; refresh JWT lifetime is 7 days
- Secure cookies are enabled by default; local HTTP development must explicitly
  set `JWT_COOKIE_SECURE=false`
- Login allows five unsuccessful attempts per IP address in a fixed 15-minute
  window. Successful sign-ins do not count toward this limit and do not clear
  previous unsuccessful attempts
- Logout clears browser cookies and revokes all access and refresh tokens
  issued for that login session
- Each successful refresh rotates the refresh token, and replayed refresh
  tokens are rejected
- Replaying a rotated refresh token more than 10 seconds after rotation revokes
  the entire login session; an earlier duplicate is rejected without revoking
  the replacement session
- A login session ends 7 days after the original sign-in, regardless of refreshes
- Frontend URLs are checked after the session loads. Unknown URLs, signed-out
  visits to protected pages, and pages not permitted for the user's role redirect
  to `/login`. Login, registration, and password recovery remain public.
  A redirected signed-in user sees an explanation and remains signed in, with
  options to return to their home page or sign in with another account

## Account recovery, notifications, payments, and navigation

- Users can request a single-use password reset email through configured SMTP.
  Resetting a password revokes existing sessions for that account.
- Signed-in dashboards greet the user with `Welcome <name>`.
  The header profile icon uses the first letter of the name. Opening the profile menu
  shows the name, email, and role, then lets the user change their password or
  sign out. Changing a password requires the current password and ends other
  sessions for that account and cancels unused password-reset links.
- Signed-in users receive persistent in-app notifications for order updates.
- When SMTP is configured, users receive emails for registration, rider and
  restaurant approval or rejection, and order updates including delivery.
  Emails are sent after the database transaction commits. Each message uses the
  HTML and plain-text templates in `backend/app/templates/emails`.
- Cash on delivery remains the default. When Stripe is configured, customers
  can pay online before restaurant acceptance. Cancelling or rejecting a paid
  online order initiates a refund. Riders collect no cash for prepaid orders.
- Customers can save a typed delivery address for themselves or another person.
  When Google Maps is configured, customers can select address suggestions and
  move a pin on the map, and the backend uses Google Maps to look up typed
  addresses. Otherwise, the backend uses the configured OpenStreetMap Nominatim
  service. Browser geolocation is optional. Customers can save any valid written
  address even if its map location cannot be found or the lookup service is
  unavailable. With migration 014, such addresses and their orders have no
  coordinates; riders use the written address, and these Saver orders are not
  batched with other orders.
- Riders have a local delivery-location diagram and can copy the next address.
  Google Maps receives a destination only after the rider explicitly confirms.
- Menu item names are unique among active items of the same restaurant.
  Removing an item allows its name to be reused while preserving order history.

## Testing

Required coverage includes:

- Express and Saver placement
- 300-meter batching boundary
- Same-restaurant matching
- 10-minute expiry
- Four-order close
- Fixed Saver fee
- Last-place concurrency
- Concurrent first-order batching
- Duplicate rider acceptance
- Cancellation and restaurant rejection
- Handover waiting and pickup
- Nearest-first deliveries
- COD payment status
- Role authorization
- Invalid menu items and addresses
- Authentication registration, role handling, password hashing, cookie/CSRF
  behavior, refresh, and logout

Use deterministic timers and locations in tests.

## Prototype exclusions

The clickable prototype is a UX reference only. Do not copy its in-memory
behavior into production. The real system must:

- Persist all state
- Use server timers
- Validate orders and addresses
- Store prices and totals
- Refresh or stream live status
- Use SQL Server transactions

## Source material

- `Food Delivery System Screens and End-to-End Flow.pdf`
- `Food_Delivery_Smart_Batching_System.pdf`
- `Food_Delivery_Screens_and_Flow.pdf`
- `C:\Users\kirti.agarwal\Downloads\Food Delivery Order Ecosystem-2026-12-15-103120.pdf` - approved conceptual database ERD
- `C:\Users\kirti.agarwal\Downloads\Clean_Code_Guide_Book.pdf` - approved code-quality guide for Python, React, and SQL

The source PDFs are under `C:\Users\kirti.agarwal\Downloads` unless moved into
the project. The ecosystem ERD describes the conceptual data model; the
versioned SQL scripts under `database\migrations` and [the database README](../database/README.md)
define the implemented SQL Server schema. The Clean Code guide provides
implementation principles and does not override the approved Flask, React, and
SQL Server stack. Follow [the project-context skill](../.cursor/skills/project-context/SKILL.md)
for the practical code-quality rules and conflict workflow.
