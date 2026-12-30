# Food Delivery System

A Python backend and React frontend application for managing restaurants,
customers, orders, payments, delivery, and rider operations.

The database platform is Microsoft SQL Server. Database scripts and migrations
should be reviewed and managed using SQL Server Management Studio (SSMS).

## Current project status

This repository contains the SQL Server schema and test data, a Flask API, and
a React application with authentication, administrator-approved rider and
restaurant onboarding, customer ordering, restaurant order and menu operations,
customer reviews, and rider delivery workflows.

## Development tools

### Node.js and frontend tooling

- Node.js 24.12.0
- npm 11.6.2
- Prettier 3.10.3
- ESLint 10.17.0
- React Hooks and React Refresh ESLint plugins
- TypeScript ESLint support

### Python tooling

- Python 3.12.10
- Project virtual environment: `.venv`
- Flask with Flask-SQLAlchemy, SQLAlchemy, Flask-JWT-Extended, and `pyodbc`
- Black 26.12.0
- Ruff 0.17.8

### Database

- Microsoft SQL Server
- SQL Server Management Studio

## Setup

### Prerequisites

- Node.js and npm
- Python 3.12
- Git
- Microsoft SQL Server
- ODBC Driver 17 for SQL Server
- SQL Server Management Studio

### Install JavaScript dependencies

```powershell
npm install
```

### Create the Python environment

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

The Flask backend uses SQLAlchemy ORM with `pyodbc`. In `.env`, set a unique
`JWT_SECRET_KEY` and set `DATABASE_URL` to a SQLAlchemy
`mssql+pyodbc` URL for the `FoodDelivery_Test` database. Do not point
development or tests at `FoodDelivery_Prod`. Keep `JWT_COOKIE_SECURE=false`
only for local HTTP development; use HTTPS and `JWT_COOKIE_SECURE=true` in
deployed environments.

For Windows authentication, URL-encode the ODBC connection string:

```powershell
$odbcConnection = 'DRIVER={ODBC Driver 17 for SQL Server};SERVER=<server>\<instance>;DATABASE=FoodDelivery_Test;Trusted_Connection=yes;'
$encodedOdbcConnection = [System.Uri]::EscapeDataString($odbcConnection)
$env:DATABASE_URL = "mssql+pyodbc:///?odbc_connect=$encodedOdbcConnection"
$env:JWT_SECRET_KEY = '<long random secret stored outside source control>'
$env:JWT_COOKIE_SECURE = 'false'
.venv\Scripts\python.exe -m flask --app backend.app:create_app run --debug
```

The database health endpoint is `GET /health`. It checks database connectivity
with `SELECT 1` and returns `503` if the database is unavailable.

Start the React application in a second terminal:

```powershell
npm run dev
```

Vite serves the frontend on its local development port and proxies `/api`
requests to Flask on `127.0.0.1:5000`, keeping authentication cookies
same-origin during development.

Authentication endpoints:

- `POST /api/auth/register` - create a CUSTOMER account or submit a pending
  RIDER/RESTAURANT application
- `POST /api/auth/login` - sign in an approved CUSTOMER, RESTAURANT, RIDER, or
  ADMIN account
- `GET /api/auth/me` - restore the current access-token session
- `POST /api/auth/refresh` - renew access and rotate the refresh cookie; the
  previous refresh token cannot be reused
- `POST /api/auth/logout` - clear the JWT cookies
- `POST /api/auth/change-password` - change the signed-in user's password after
  confirming the current password; other sessions for that account end and
  unused reset links are cancelled
- `GET /api/auth/applications` - list applications (ADMIN only); optional
  `role` is RIDER or RESTAURANT and `status` is PENDING, APPROVED, or REJECTED
- `GET /api/auth/applications/<userId>` - get full application details and review
  history (ADMIN only)
- `POST /api/auth/applications/<userId>/decision` - approve or reject an
  application (ADMIN only)

Rider verification endpoints:

- `GET /api/verification` - get the signed-in rider's verification status
- `PUT /api/verification/documents/<type>` - upload a document as the raw request
  body with its image or PDF content type
- `POST /api/verification/submit` - submit the Aadhaar name and consent
- `POST /api/verification/reopen` - reopen a rejected rider application
- `GET /api/verification/<userId>/documents/<type>` - view a private document
  (the rider who owns it or an ADMIN)

Customer restaurant discovery endpoints:

- `GET /api/restaurants?limit=20&offset=0&city=Bengaluru` - list active
  restaurants in active cities, with optional case-insensitive exact city
  filtering and pagination (approved CUSTOMER only); optional `q` searches
  restaurant names and active menu items; includes the average
  review rating and review count, with a null average and zero count for
  restaurants without reviews
- `GET /api/restaurants/<restaurantId>/menu` - list active menu items and their
  availability for an active restaurant (approved CUSTOMER only)

Customer order tracking endpoints:

- `GET /api/orders?limit=20&offset=0` - list the signed-in customer's orders,
  newest first; the web application shows 20 orders per page
- `GET /api/orders/<orderId>` - view status history, items, payment, and trip
  details for an owned order
- `POST /api/orders/<orderId>/review` - leave a one-time 1–5 rating and optional
  comment after an owned order is delivered
- `POST /api/orders/<orderId>/cancel` - cancel an eligible placed order;
  Saver cancellation is allowed only while its trip remains open

Rider delivery endpoints:

- `GET /api/rider/availability` and `PUT /api/rider/availability` - view or
  change the approved rider's availability
- `GET /api/trips/available` - list closed trips whose active orders are all
  prepared while the rider is available and has no current trip
- `POST /api/trips/<tripId>/accept` - atomically claim a closed trip
- `GET /api/trips/current` and `GET /api/trips/<tripId>` - view the assigned
  trip and its nearest-first drops
- `POST /api/trips/<tripId>/pickup` - move all prepared trip orders to
  out-for-delivery
- `POST /api/trips/<tripId>/deliver` - deliver the next drop and mark its COD
  payment paid, or complete a prepaid online order without collecting cash
- `GET /api/rider/trips/history` - list the rider's 50 most recent completed trips

Expired Saver trip scheduler:

- Run `.venv\Scripts\python.exe -m flask --app backend.app close-expired-saver-trips`
  from the repository root to close all expired, open Saver trips.
- Configure the production host's external scheduler to invoke the command
  every 30 seconds. Use the deployed virtual environment and the same database
  environment variables as the Flask application. A demo may use a different
  interval.
- The command is safe to rerun; it only closes trips that are still open and
  whose persisted `ClosesAt` time has passed.

Authentication rate-limit cleanup:

- Run `.venv\Scripts\python.exe -m flask --app backend.app purge-expired-auth-rate-limits`
  from the repository root to remove expired login and registration throttle
  rows.
- Schedule the command periodically on the deployment host. It retains rows
  until the longest configured authentication window has elapsed; with the
  default settings, that window is one hour.
- The command is safe to rerun and does not run during authentication requests.

## Maintenance worker

Run one maintenance worker instead of scheduling the individual commands:

```powershell
.venv\Scripts\python.exe -m backend.scheduler
```

The worker closes expired Saver trips, cancels expired unpaid online orders,
retries refunds for cancelled orders, and retries notification emails every
30 seconds. Every hour it removes expired JWT revocations, authentication
rate-limit rows, expired address cache entries, and completed notification
emails older than 30 days. It reads the repository's `.env` file without
overriding existing environment variables. Use `--once` to run all tasks once,
or `--interval` and `--cleanup-interval` to change the intervals in seconds.
Use `--require-database FoodDelivery_Test` to restrict the worker to a specific
database.

Install and start the worker for the current Windows user:

```powershell
.\deploy\windows\install-scheduler.ps1 -RequiredDatabase FoodDelivery_Test -Start
```

The Windows task starts when that user signs in and writes logs to
`%LOCALAPPDATA%\FoodDeliverySystem\scheduler.log`. Omit `-RequiredDatabase` for
another deployment database. Remove the task with
`.\deploy\windows\install-scheduler.ps1 -Uninstall`.

On Linux, copy `deploy/linux/food-delivery-scheduler.service` to
`/etc/systemd/system/`, adjust the user and paths, and run
`sudo systemctl enable --now food-delivery-scheduler`.

### Unpaid online orders

The worker cancels a placed online order when payment is still pending after
30 minutes. Set `ONLINE_PAYMENT_TIMEOUT_MINUTES` to change this period. Before
cancelling, the worker checks Stripe and expires the checkout session. A
completed payment is preserved. If Stripe is unavailable, the order remains
unchanged and the worker retries later. Cash-on-delivery orders do not expire.

### Notification email retries

Notification emails are saved in the same database transaction as the event
that created them. Failed deliveries are retried up to eight times with
increasing delays. The message body is cleared after delivery or final failure.

### Delivery location precision

Addresses and orders record `EXACT`, `APPROXIMATE`, or `NONE` in
`locationPrecision`. Approximate and missing locations are excluded from Saver
batching. Riders use the written address when the location is approximate.
Customers can select **Look up address again** to refresh a saved address.
Older addresses retain their previous behavior until the customer refreshes
or changes their location. OpenStreetMap cache entries and request limits are
shared through the database across backend processes.

## Customer and restaurant workflows

The customer home screen lists restaurants and links to each menu. Customers
can open My orders from the home page, track status and Saver batch timing, and
cancel eligible orders. Unavailable
items remain visible with their availability status; inactive menu items and
restaurants are not exposed. Browsing requires an approved customer session.
Menu prices are returned as decimal strings to preserve SQL Server precision.

Customer ordering endpoints (approved CUSTOMER session required):

- `GET /api/customer/addresses` - list the customer's active saved addresses
- `POST /api/customer/addresses` - save an address; omit latitude and longitude
  to look up the typed address, or provide both browser-captured coordinates
- `PUT /api/customer/addresses/<addressId>` - update an owned address; omit
  coordinates to retain the saved location when the address itself is unchanged,
  or to look up the new location when the address changes
- `DELETE /api/customer/addresses/<addressId>` - deactivate an owned address
- `GET /api/customer/cart` - read the persistent single-restaurant cart
- `POST /api/customer/cart/items` - add a currently available menu item
- `PUT /api/customer/cart/items/<menuItemId>` - update item quantity
- `DELETE /api/customer/cart/items/<menuItemId>` - remove a cart item
- `DELETE /api/customer/cart` - clear the cart
- `POST /api/batches/check` - preview Saver batching and server-calculated
  delivery estimates for an owned address
- `POST /api/orders` - place an Express or Saver order, using COD by default or
  optional online payment; the delivery address
  must be in the restaurant's city. If optional `expectedTotal` differs from
  the current total, the server returns 409 so the customer can review the change

Delivery estimates assume 30–45 minutes for Express delivery. Saver estimates
allow up to 10 additional minutes for the batch to close.

Restaurant order operations (approved RESTAURANT session with an active
restaurant membership required):

- `GET /api/restaurant/orders` - list incoming and active orders for the
  restaurant memberships owned by the signed-in user, including item
  snapshots, delivery details, and totals
- `PATCH /api/orders/<orderId>/status` - accept (`PLACED` to `ACCEPTED`),
  reject (`PLACED` to `CANCELLED`), start preparation (`ACCEPTED` to
  `PREPARING`), or mark prepared (`PREPARING` to `PREPARED`); rejection cancels
  the pending COD payment. Apply `database/migrations/015_prepared_order_status.sql`
  before using the prepared status
- `PATCH /api/restaurant/trips/<tripId>/status` - atomically accept, start
  preparing, or mark as prepared all active orders in an owned trip
- `GET /api/restaurant/orders/history` - list the restaurant's 50 most recent
  out-for-delivery, delivered, or cancelled orders

The restaurant workspace refreshes automatically every 10 seconds and also
provides a manual refresh action.

Restaurant menu management (approved RESTAURANT session with an active
restaurant membership required):

- `GET /api/restaurant/menu` - list active menu items for the user's
  restaurant memberships
- `POST /api/restaurant/menu` - add a named menu item, optional description,
  and price to an associated restaurant
- `PUT /api/restaurant/menu-items/<menuItemId>` - update an active menu item's
  name, description, price, or availability for an associated restaurant;
  `PUT /api/menu-items/<menuItemId>` provides the same operation
- `DELETE /api/restaurant/menu-items/<menuItemId>` - remove a menu item while
  preserving existing order records; its name can be reused by a new or renamed
  active item

Menu prices are validated and stored by Flask. Price changes apply to future
orders; existing orders keep their saved item-price snapshots.

If `GET /api/restaurant/orders` returns 404 after updating the code, restart
the Flask backend so it registers the new blueprint. For sample incoming
orders on each eligible restaurant account, apply
`database/seeds/004_restaurant_incoming_orders.sql` to `FoodDelivery_Test`
after migrations 001–005 and seed 001.

The browser requests location only when a customer chooses to use their current
location for a delivery address or a rider asks to show their location.
Coordinates are not shown as editable fields. When a customer saves a new or
changed address without device coordinates, the backend sends that address to
the configured geocoding service. Rider navigation stays local unless the rider
chooses to open an external map. Riders can view a
local diagram of delivery locations, copy the next address, and optionally
calculate distance and direction from their current location. If a rider chooses
to open Google Maps and confirms, that destination is shared with Google. The
server validates address ownership and current menu availability, calculates
the order total and delivery fee, stores order-time snapshots and payment
state, and creates an Express trip or joins/opens an eligible Saver trip.
Applying `database/migrations/006_customer_carts.sql` is required before using
the cart endpoints.

Before opening customer ordering screens, customers choose their ordering
city. Restaurant discovery starts filtered to that city, and customers can
change it from home or a restaurant menu. Menu and checkout cart quantities
use plus/minus controls.

The browser sends the CSRF cookie value in `X-CSRF-TOKEN` for refresh and
logout. Customer registration activates immediately. Rider and restaurant
registration creates a pending application that requires administrator
approval; applicants resubmitting a rejected application must use their original
password. Restaurant applicants type a city and state/province, and new Indian
cities are added automatically. Restaurant coordinates are not collected or
stored. Rider applicants must choose a vehicle type. Admin accounts are
provisioned by a trusted operator with the Flask `create-admin` command and are
not publicly registered. Logout revokes all access and refresh tokens issued
for that login session.
Each successful refresh also rotates the refresh token; a previously used
refresh token cannot be replayed. A duplicate refresh within 10 seconds of
rotation is rejected without changing cookies or revoking the replacement
session. Reuse after that period revokes the entire login session. Every
session ends 7 days after the original sign-in. Tokens issued before session
families were introduced are rejected, so existing users must sign in again
after this change is deployed.

Run backend tests with:

```powershell
.venv\Scripts\python.exe -m pytest
```

## Rider verification and application history

Apply `database/migrations/013_rider_verification_review_history.sql` before
deploying this feature. Pending riders can sign in with a restricted session to
upload their documents. Motorcycle and scooter riders upload an Aadhaar card,
bike registration, driving license, and photo. Bicycle riders upload an Aadhaar
card and photo. Files must be JPG, PNG, or PDF, up to 5 MB each; photos must be
images. Riders are advised to upload a masked Aadhaar card.

Documents are stored privately in SQL Server and are accessible only to the
rider and administrators. An administrator compares the Aadhaar name and photo
with the submitted documents and confirms verification before approval. This is
a manual review and does not contact an identity verification service. Rejected
riders can update and resubmit their documents. Existing approved riders remain
approved. The administrator page separates rider and restaurant applications
into pending, approved, and rejected lists, and opens full details when an
application is selected.

## Delivery address lookup

### Google Maps

Set `GOOGLE_MAPS_SERVER_API_KEY` and `GOOGLE_MAPS_BROWSER_API_KEY` to enable
Google Maps address suggestions and a movable delivery pin. In a Google Cloud
project with billing enabled, enable **Places API (New)**, **Geocoding API**, and
**Maps JavaScript API**.

- Restrict the server key to Places API (New) and Geocoding API, and restrict it
  by server IP address where possible. Keep this key on the server.
- Restrict the browser key to Maps JavaScript API and to the websites that serve
  this application, such as `http://localhost:5173/*` and
  `http://127.0.0.1:5173/*`. This key is sent to signed-in customers' browsers.
Customers can select a suggestion while typing, drag the pin, or click the map
to choose a delivery location, or save the address as they wrote it. Restart the
backend after changing these settings.

### OpenStreetMap

When Google Maps is not configured, the following address lookup is used.

Customers can save a typed delivery address for themselves or another person
without sharing their current location. When an address is saved without
coordinates, the backend sends the street address, city, and state to
OpenStreetMap Nominatim to find its location in India. Customers can optionally
use their current device location instead.

`GEOCODING_URL` defaults to `https://nominatim.openstreetmap.org/search`. Set it
to another compatible Nominatim search endpoint, or leave it empty to disable
lookup. Results are cached for 24 hours, and requests are limited to one per
second within each backend process. For multiple backend workers or production
traffic, use a self-hosted service or another provider and follow the
[Nominatim usage policy](https://operations.osmfoundation.org/policies/nominatim/).
If the full address is not found, the lookup can fall back to the remaining
comma-separated parts or words, such as the street or nearby locality. The saved
address text remains unchanged. If no suitable location is found or the lookup
service is unavailable, the address is still saved without coordinates after
applying `database/migrations/014_optional_delivery_coordinates.sql`. The rider
delivers to the written address, and Saver orders without coordinates are placed
in separate trips. Before that migration, an unresolved address uses the city
center if the city can be found. Address data © OpenStreetMap contributors.

## Password reset, notifications, and online payments

Apply `database/migrations/012_account_notifications_payments.sql` before
deploying these features.

### Password reset

Set `SMTP_HOST` and `SMTP_FROM` to enable password reset emails. `SMTP_PORT`
defaults to `587`. Set both `SMTP_USERNAME` and `SMTP_PASSWORD` when the mail
server requires authentication. `SMTP_SECURITY` defaults to `starttls`; use
`ssl` for implicit TLS, or explicitly set `none` only for a trusted local mail
server. `FRONTEND_URL` defaults to `http://localhost:5173` and determines the
base of password reset and payment return links.

- `POST /api/auth/forgot-password` with `{"email": "..."}` returns the same
  message whether or not the account exists, or 503 if email is not configured.
- `POST /api/auth/reset-password` with `{"token": "...", "password": "..."}`
  consumes a single-use token that expires after 30 minutes and signs out all
  existing sessions for that user. The email link is
  `FRONTEND_URL/reset-password#token=...`.

Both password reset endpoints are rate limited.

### Email notifications

The same SMTP settings enable email notifications. Emails are sent in the background
after the corresponding database transaction commits. Each message is a multipart
HTML and plain-text email rendered from `backend/app/templates/emails`.

- Customers, restaurants, and riders receive an email after registration.
  Rider and restaurant applicants also receive an email when an administrator
  approves or rejects their application.
- Customers receive emails when an order is placed, accepted, prepared, assigned
  to a rider, picked up, delivered, cancelled, or rejected.
- Restaurants receive emails for new orders and customer cancellations.
- Riders receive emails when they are assigned an order and when an assigned
  order is cancelled.

If SMTP is not configured or sending fails, registration, application decisions,
and orders still succeed, and in-app notifications remain available.

### Notifications

The backend stores notifications for the customer, restaurant staff, and assigned
rider when an order changes status or a rider is assigned.

- `GET /api/notifications` returns the signed-in user's 30 newest notifications
  and unread count.
- `POST /api/notifications/<id>/read` marks one owned notification as read.
- `POST /api/notifications/read-all` marks all of the user's notifications as read.

### Online payments

Cash on delivery remains the default. Set both `STRIPE_SECRET_KEY` and
`STRIPE_WEBHOOK_SECRET` to enable Stripe Checkout in INR.
`GET /api/customer/cart` then returns
`configuration.onlinePaymentsEnabled: true`, and `POST /api/orders` accepts
`paymentMethod` as `COD` or `ONLINE`.

- `POST /api/orders/<orderId>/payment` creates or reuses a Stripe Checkout
  Session for the customer's unpaid online order and returns its `url`.
- `POST /api/payments/stripe/webhook` receives signed Stripe events. Configure
  a Stripe webhook for `checkout.session.completed` and
  `checkout.session.async_payment_succeeded`.

Only a verified webhook or a server-side Stripe check during cancellation
confirms an online payment; browser redirects do not. Restaurants and riders
cannot proceed with unpaid online orders. Cancelling or rejecting an order
expires its unpaid checkout or refunds its paid online payment. If Stripe is
unavailable during cancellation, the request returns 503 and the order remains
unchanged so the request can be retried.

## Available npm commands

```powershell
npm run dev
npm run build
npm test
npm run lint
npm run format
npm run format:check
npm run lint:fix
npm run python:format
npm run python:format:check
npm run python:lint
```

## Project standards

Project decisions and work history are maintained in the `.cursor` directory:

- `.cursor/skills/mandatory-skill/SKILL.md`
- `.cursor/skills/pr-review/SKILL.md`
- `.cursor/skills/project-change-log/SKILL.md`
- `.cursor/skills/decision-brainstorming/SKILL.md`
- `.cursor/project-history/CHANGE_LOG.md`
- `.cursor/project-history/DECISIONS.md`
- `.cursor/project-history/OPEN_ISSUES.md`

## Git workflow

Implement all features and bug fixes directly on `dev`. After applicable tests,
formatting, lint, build, UI sanity checks, and review pass, commit on `dev` and
push to `origin/dev`. Pushing to `main` and force-pushing are not authorized by
this workflow.

## Continuous integration

GitHub Actions runs backend and frontend checks for pull requests and for pushes
to `dev` and `main`. The workflow is defined in `.github/workflows/ci.yml`.
The default backend tests use an isolated SQLite database. A separate SQL Server
job starts a disposable SQL Server container, applies all migrations, loads demo
data, runs the database checks, and runs API integration tests.

To run the API integration tests locally, apply every migration to a dedicated
database whose name starts with `FoodDelivery_CI`, set `SQLSERVER_TEST_URL` to its
SQLAlchemy connection URL, and run:

```powershell
.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q backend/tests/test_sqlserver_integration.py
```

These tests delete all application data in that dedicated database before and
after each test. They are skipped when `SQLSERVER_TEST_URL` is unset.

`backend/tests/test_full_order_lifecycle.py` verifies Express and Saver orders
from customer checkout through restaurant preparation, rider delivery, cash
payment, and customer review.
