# Food-Delivery-System Open Issues

This file tracks bugs, blockers, deferred work, unknown requirements, and
temporary limitations.

---

## Implement Saver matching in the application service

- Status: open
- Added: 2026-12-20
- Affected area: Python backend, Saver trip creation and order placement
- Reason: The database schema can constrain trip membership and capacity, but
  restaurant/radius matching, the fixed 10-minute join window, and concurrent
  first-order/last-place serialization require a transactional application
  operation.
- Needed next step: Implement the Saver matching service using Haversine
  distance and a restaurant-row lock; add boundary and concurrency tests.
- Workaround: None; the SQL seed data demonstrates valid scenarios only.
