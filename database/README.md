# SQL Server database

This folder contains ordered SQL Server schema migrations, a demo-data seed,
and database-level verification checks.

## Apply pending migrations automatically

The migration runner uses `DATABASE_URL` from the environment or `.env`.
It previews pending migrations by default:

```powershell
.venv\Scripts\python.exe -m backend.migrate
.venv\Scripts\python.exe -m backend.migrate --apply --database FoodDelivery_Test
```

Applying migrations requires the expected database name. For an existing
database, the runner creates and verifies a copy-only backup in SQL Server's
default backup directory before changing the schema. Use `--backup-directory`
to choose another directory on the SQL Server host, or `--skip-backup` for a
disposable database or when you have already taken a backup. The runner skips
recorded migrations, supports the legacy cart database, and uses a database
lock to prevent concurrent migration runs. It does not load seed data.

## Apply to a fresh or standard test database

Use this sequence for a fresh database or one whose migration ledger matches
the schema already applied. Do not use this sequence for the legacy cart
schema described below; migration 006 would try to recreate its existing cart
tables.

Run the scripts in order against `FoodDelivery_Test` only:

```powershell
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\migrations\001_initial_schema.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\migrations\002_trip_membership_guard.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\migrations\003_auth_role_approvals.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\migrations\004_remove_restaurant_coordinates.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\migrations\005_auth_rate_limits.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\migrations\006_customer_carts.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\migrations\007_jwt_token_revocation.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\migrations\008_auth_ordering_schema_compatibility.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\migrations\009_customer_reviews_restaurant_index.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\migrations\010_saver_active_capacity.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\migrations\011_rider_single_active_trip.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\migrations\012_account_notifications_payments.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\migrations\013_rider_verification_review_history.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\migrations\014_optional_delivery_coordinates.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\migrations\015_prepared_order_status.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\migrations\016_location_precision_email_outbox_geocoding.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\migrations\017_email_outbox_html_body.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\seeds\001_demo_data.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\seeds\002_indian_state_restaurants.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\seeds\003_indian_capitals_and_major_cities.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\seeds\004_restaurant_incoming_orders.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\tests\001_schema_constraints.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\tests\002_indian_state_restaurants.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\tests\003_indian_capitals_and_major_cities.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\tests\006_customer_carts.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\tests\008_auth_ordering_schema_compatibility.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\tests\009_customer_reviews_restaurant_index.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\tests\010_saver_active_capacity.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\tests\012_account_notifications_payments.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\tests\013_rider_verification_review_history.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\tests\016_location_precision_email_outbox_geocoding.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\tests\017_email_outbox_html_body.sql
```

Replace `<server-instance>` with the SQL Server instance configured on your
machine. `-E` uses Windows authentication and `-b` makes `sqlcmd` return a
failure code for SQL errors. Review the target database name before running a
script. **Do not run the seed against `FoodDelivery_Prod`.**

Migration 001 is transactional and records its version in
`dbo.SchemaMigrations`. Migration 002 adds a trip-membership trigger; migration
003 adds the ADMIN role and account approval status. Each records its version.
Migration 004 removes restaurant latitude/longitude columns and their
constraints; customer address and delivery coordinates are retained. Migration
005 creates the persistent SQL Server table used to rate limit login and
registration attempts across application instances. Migration 006 creates one
persistent, single-restaurant cart per customer and cart items constrained to
that restaurant's menu.

Migration 007 creates the persistent JWT revocation table. Schedule
`flask --app backend.app purge-expired-revoked-jwts` to remove revocation rows
after their tokens expire; the expiry index supports this cleanup query.
Migration 008 is a forward-only compatibility migration for test databases
whose earlier cart migration used version 005. It ensures the authentication
rate-limit and JWT-revocation tables exist, records the current cart/JWT
migrations when their schema is already present, and records version 008. It
does not drop or rewrite customer data. Apply it after migrations 001 through
007, including when those scripts report that a version is already applied.
The matching database check verifies the authentication, cart, order, payment,
and trip tables, the cart foreign keys and uniqueness/quantity constraints,
and the JWT expiry index before exercising customer ordering through the
application.

### Legacy `FoodDelivery_Test` with version-005 carts

Use this path only after confirming that `dbo.SchemaMigrations` records
version 5 as `005_customer_carts` and both `dbo.CustomerCarts` and
`dbo.CustomerCartItems` already exist. Do not run migrations 006 or 007, or
the standard command block above: migration 006 would recreate the existing
cart tables, and migration 007 requires migration version 6 in the ledger.
Migration 008 reconciles those ledger entries and ensures the authentication
and JWT revocation tables exist.

```powershell
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\migrations\008_auth_ordering_schema_compatibility.sql
sqlcmd -S "<server-instance>" -E -d FoodDelivery_Test -b -i database\tests\008_auth_ordering_schema_compatibility.sql
```

Migration 009 adds the nonclustered index `IX_CustomerReviews_RestaurantId`
on `dbo.CustomerReviews (RestaurantId) INCLUDE (Rating)` to support restaurant
rating summaries. Apply it after migration 008. It does not change review data
and skips safely if already applied. Creating the index can lock the reviews
table, so apply it during a low-traffic period on large databases. To reverse
it, drop `IX_CustomerReviews_RestaurantId` from `dbo.CustomerReviews` and delete
version 9 from `dbo.SchemaMigrations` in one transaction.

Apply migrations 010 and 011 before deploying the corresponding application
version.

Migration 010 replaces `TR_TripOrders_ValidateMembership` so trip capacity counts
only orders that are not cancelled. It preserves the other membership rules.
Do not rerun migration 002 afterward, because that would restore the earlier trigger.
To reverse migration 010, restore the trigger from 002 and delete version 10 from
`dbo.SchemaMigrations`.

Migration 011 adds the filtered unique index `UX_DeliveryTrips_Rider_Active`,
which allows each rider at most one `ASSIGNED` or `IN_PROGRESS` trip. If existing
data contains duplicates, the migration stops without changing data. Resolve the
duplicates and rerun it. Apply both migrations during a low-traffic period on
large databases.

Migration 012 adds `Users.CredentialVersion`, `PasswordResetTokens`,
`Notifications`, and `StripePayments`. Password reset tokens are stored only as
hashes. Existing users start with credential version 0, preserving their current
sessions until they reset their password. The migration replaces
`UQ_MenuItems_Restaurant_Name` with the filtered unique index
`UX_MenuItems_Restaurant_Active_Name`, which enforces unique names only among
active menu items of a restaurant. Removed items and historical order snapshots
are retained. Apply migration 012 after 011 and before deploying the corresponding
application version. It is transactional and skips safely if already applied.

Migration 013 adds `RiderVerifications`, `RiderDocuments`, and
`ApplicationReviews`. Apply it after 012 and before deploying the corresponding
application version. It preserves existing accounts and their approval statuses.
Previously reviewed accounts remain visible in the approved and rejected lists,
without a recorded reviewer or review date. The migration is transactional and
skips safely if already applied.

Migration 014 allows customer addresses and orders to have no coordinates when
the customer saves a written address that cannot be located. Apply it after 013.
It preserves existing coordinates, is transactional, and skips safely if already
applied.

Migration 015 adds `PREPARED` to the allowed order statuses and order status
history. It is independent of migration 014 and can be applied after migration
013. Existing orders and their history remain unchanged. Apply it before
deploying the prepared order workflow. It is transactional and skips safely if
already applied.

Migration 016 adds location precision to customer addresses and orders, creates
`EmailOutbox` for persistent notification emails, and creates `GeocodingCache`
and `GeocodingRateLimits` to share OpenStreetMap lookups across backend
processes. Apply it after migrations 014 and 015 and before deploying the
corresponding application. Existing addresses and orders keep their coordinates;
their new precision columns remain NULL.

Migration 017 adds nullable `HtmlBody` to `EmailOutbox` so HTML can be retried
without storing JSON in `Body`. Older senders can still email the plain `Body`.
Apply it after migration 016.

Migration 006 is required by the customer APIs under `/api/customer`: address
list/create/update/deactivate, persistent cart read/add/update/remove/clear,
and `POST /api/orders` for Express or Saver COD placement. Prices, delivery
fees, payment state, order snapshots, and trip membership are calculated or
validated by Flask at placement time.
The seed is transactional and records completion in `dbo.SeedHistory`; it skips
safely if already applied.
Seed 002 adds one synthetic restaurant and two non-authenticating sample menu
items in a representative city for each of India's 28 states. It is separate
from seed 001 so existing databases can receive the new rows, and it also
records completion in `dbo.SeedHistory`. The state sample test checks complete
coverage and the presence of active menu items.
Seed 003 adds one synthetic restaurant and two menu items in 114 selected
capital and well-known city locations. It includes Chandigarh once as the
shared capital city for Punjab and Haryana, and adds no other Union Territory
sample locations. The matching test checks all 28 state capitals and the
restaurant/menu-item counts. This seed can be applied to existing test
databases without rerunning seeds 001 or 002.
Seed 004 adds one PLACED Express order for each active restaurant that has an
approved restaurant account and an active customer address in the same city.
It adds a demo menu item when that restaurant has no available item, then
creates the order item, pending COD payment, closed Express trip, trip
membership, and initial status history. It can be run on an existing test
database after migration 005 and seed 001; it records completion in
`dbo.SeedHistory` and safely skips on later runs.

The trusted operator provisions the initial administrator through the Flask
CLI (`flask create-admin`); public registration cannot create ADMIN accounts.
Customer accounts activate immediately. Rider and restaurant applications
remain pending until approved by an administrator. Pending riders can sign in
only to submit verification documents; pending restaurants cannot sign in.

## Schema overview

The domain tables are:

- `Cities`, `Users`, `CustomerAddresses`
- `Restaurants`, `RestaurantUsers`, `RiderProfiles`, `MenuItems`
- `Orders`, `OrderItems`, `Payments`, `OrderStatusHistory`, `CustomerReviews`
- `DeliveryTrips`, `TripOrders`
- `PasswordResetTokens`, `Notifications`, `StripePayments`
- `RiderVerifications`, `RiderDocuments`, `ApplicationReviews`
- `EmailOutbox`, `GeocodingCache`, `GeocodingRateLimits`

`CustomerReviews` stores one rating and optional comment per order. The schema
enforces order/customer/restaurant ownership and the 1–5 rating range; the
application permits review creation only after the customer's order is
delivered.

The migrations add primary/foreign keys, unique constraints, status and
delivery-coordinate checks, indexes, computed totals, order-time address/item
snapshots, and a trip-membership guard. `TripOrders` constraints ensure each
order belongs to at most one trip and that a trip cannot mix restaurants or
delivery types. The trigger rejects more than four non-cancelled Saver orders or more than
one Express order per trip, and rejects adding to expired or closed trips.

Saver matching by restaurant, Haversine distance, and the fixed 10-minute
window, plus serializing batch creation/joining with a restaurant-row lock,
must be implemented in the application service. The database guard does not
replace those matching rules.

## Demo records

The sample seed creates:

- Four cities, four restaurants, five customer addresses, five menu items
- Five customers, two restaurant staff users, and two rider users
- Four nearby Saver orders in a full trip, plus a separate distant open Saver
  trip
- Four completed Express orders, each in its own trip, with COD payments and
  customer reviews
- Matching order items, payments, and order-status history

All seed emails use the reserved `.test` domain. Password values are explicit
non-authenticating placeholders, not usable credentials.

The ERD image omits the operational metadata tables `SchemaMigrations` and
`SeedHistory`.
