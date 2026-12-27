## 2026-12-27 22:55 +05:30 - Geocode typed delivery addresses

**Status:** complete

**Requested by:** user

**Category:** feature

**Reason:**
Customers ordering for someone else need to save a delivery address without sharing their own current location.

**Files added:**

- `backend/app/geocoding.py` - OpenStreetMap Nominatim address lookup
- `backend/tests/test_address_geocoding.py` - backend tests for typed address lookup
- `.cursor/project-history/changes/2026-12-27/2255-geocode-typed-delivery-addresses.md` - this record

**Files modified:**

- `backend/app/__init__.py` - configurable `GEOCODING_URL`
- `backend/app/customer_addresses.py` - geocode new and changed addresses submitted without coordinates
- `backend/app/order_support.py` - allow omitted coordinates when the backend will look up the address
- `backend/tests/conftest.py`, `backend/tests/test_sqlserver_integration.py` - disable external lookup in automated tests by default
- `backend/tests/test_address_updates.py` - verify a failed lookup preserves the existing address
- `frontend/src/useAddressBook.js` - save typed addresses and clear captured location when the address changes
- `frontend/src/pages/AddressForm.jsx`, `frontend/src/pages/CheckoutPage.jsx` - enable saving typed addresses and keep device location optional
- `frontend/src/apiErrors.js` - show a friendly message when address lookup is unavailable
- `frontend/src/DeliveryWorkflow.test.jsx` - cover typed address creation, editing, and errors
- `README.md`, `.env.example`, `docs/PROJECT_CONTEXT.md` - document address lookup and configuration
- `.cursor/project-history/CHANGE_LOG.md`, `.cursor/project-history/DECISIONS.md`, `.cursor/project-history/OPEN_ISSUES.md` - record the change, approved decision, and service limitations

**Files removed:**

- None

**Implementation:**

- Branch `feature/typed-address-location`, based on `feature/email-notifications`.
- Address creation and updates look up the typed address only when both coordinates are omitted. Partial coordinates remain invalid.
- The database transaction is released during the external lookup, and ownership or duplicate labels are checked again afterward.
- Lookup results must match the city and state. Broad results such as an entire city are rejected. If needed, the lookup retries without leading comma-separated details, up to three attempts.
- Requests occur only on save, with an identifying User-Agent, a limit of one request per second per process, and a 24-hour cache.
- Editing only the label or default setting keeps the saved coordinates.
- The form explains that OpenStreetMap looks up the address and includes attribution. Customers can switch from a captured device location back to the typed address.
- No database migration is required.

**Removed or replaced behavior:**

- Saving a new or changed delivery address no longer requires browser geolocation.

**Alternatives considered:**

- Require browser geolocation - previous behavior, unsuitable when ordering for someone else.
- Automatic OpenStreetMap lookup with optional current location - selected by the user.

**Validation:**

- `.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q`
- Result: passed - 267 passed, 19 skipped
- Address geocoding and address update tests on a disposable SQL Server database
- Result: passed - 12 passed; disposable database removed
- Black and Ruff on changed Python files
- Result: passed
- `npm test -- --pool=threads --maxWorkers=1`
- Result: passed - 119 passed, after correcting an outdated assertion in the address editing test
- Prettier, ESLint, and `npm run build`
- Result: passed
- Browser verification on an isolated in-memory backend using live OpenStreetMap lookup
- Result: passed - saved a friend's typed address without device location; an unknown address showed an error and preserved the saved address; captured a simulated device location and switched back to the typed address; saved a corrected address; placed a COD order, which recorded the friend's address

**Tests:**

- Added backend tests for creation, caching, fallback, unknown and broad results, mismatched locations, invalid coordinates, service failure, authentication, ownership, and editing.
- Updated and added frontend delivery workflow tests.

**Commit/push:**

- Commit: intended under the standing feature PR authorization
- Push: intended to `origin/feature/typed-address-location`, with a PR targeting `dev`

**Follow-up:**

- Configure a dedicated geocoding service before production use, as recorded in `OPEN_ISSUES.md`.
