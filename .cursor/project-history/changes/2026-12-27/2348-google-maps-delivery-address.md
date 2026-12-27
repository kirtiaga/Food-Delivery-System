## 2026-12-27 23:48 +05:30 - Google Maps delivery address selection

**Status:** complete

**Requested by:** user

**Category:** feature

**Reason:**
OpenStreetMap could not find "Multi Story Gandhi Nagar, Jaipur, Rajasthan". The user approved Google Maps search suggestions and a movable map pin.

**Files added:**

- `backend/app/google_maps.py` - Google Maps configuration, suggestions, place details, geocoding, and map location endpoints
- `backend/tests/test_google_maps.py` - backend tests with mocked Google responses
- `frontend/src/googleMaps.js` - Google Maps JavaScript loader and search session tokens
- `frontend/src/pages/DeliveryMap.jsx` - interactive map with a draggable, keyboard-movable pin
- `frontend/src/pages/address-map.css` - light, dark, and narrow-screen styles
- `.cursor/project-history/changes/2026-12-27/2348-google-maps-delivery-address.md` - this record

**Files modified:**

- `backend/app/__init__.py` - register Google Maps settings and blueprint
- `backend/app/geocoding.py` - use Google Maps for typed addresses when configured
- `backend/tests/conftest.py`, `backend/tests/test_sqlserver_integration.py` - disable Google Maps in default tests
- `frontend/src/api.js` - Google Maps API requests
- `frontend/src/feedback.js` - show map search errors inline without repeated popups
- `frontend/src/useAddressBook.js` - store selected places and map pins
- `frontend/src/pages/AddressForm.jsx`, `frontend/src/pages/CheckoutPage.jsx` - address suggestions and map selection at checkout
- `frontend/src/DeliveryWorkflow.test.jsx` - frontend tests for suggestions, pins, editing, and errors
- `README.md`, `.env.example`, `docs/PROJECT_CONTEXT.md` - document configuration and behavior
- `.cursor/project-history/CHANGE_LOG.md`, `.cursor/project-history/DECISIONS.md`, `.cursor/project-history/OPEN_ISSUES.md` - record the change, decision, and pending configuration

**Files removed:**

- None

**Implementation:**

- Branch `feature/google-maps-delivery-address`, based on `feature/typed-address-location`.
- The backend keeps the server key private and sends only the browser key to approved customers.
- Suggestions are debounced and restricted to India. Selecting a suggestion fills the address and displays a pin.
- Customers can drag the pin or click the map. If saving cannot locate a typed address, the map opens automatically.
- Editing an existing address can display its saved pin. The location endpoint checks address ownership.
- Search endpoints require an approved customer and are rate-limited per customer.
- Added empty Google Maps key fields to the local ignored `.env` file for the user to complete.
- No database migration is required.

**Removed or replaced behavior:**

- Google Maps becomes the primary address lookup service when both keys are configured. OpenStreetMap remains available when Google Maps is not configured.

**Alternatives considered:**

- Keep OpenStreetMap and add a map pin - not selected by the user.
- Google Maps search suggestions and a movable map pin - selected by the user.

**Validation:**

- `.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q`
- Result: passed - 273 passed, 19 skipped
- Google Maps tests on a disposable SQL Server database
- Result: passed - 6 passed; disposable database removed
- Black and Ruff
- Result: passed after fixing a long line
- Frontend tests
- Result: passed - 123 passed on rerun. Earlier runs had timeout failures while the machine was under load and one longitude floating-point assertion, which was fixed.
- Prettier, ESLint, and frontend production build
- Result: passed
- Browser verification with simulated Google services on an isolated backend
- Result: passed - selected a suggestion, dragged the pin, saved the address, viewed the saved pin when editing, recovered from an unknown address by placing a pin, checked dark mode on a narrow screen, and placed an order

**Tests:**

- Added 6 backend tests and 4 frontend tests.

**Commit/push:**

- Commit: intended under the standing feature PR authorization
- Push: intended to `origin/feature/google-maps-delivery-address`, with a PR targeting `dev`

**Follow-up:**

- Add Google Maps API keys and verify the live Google service.
