## 2026-12-28 00:18 +05:30 - Flexible delivery addresses

**Status:** complete

**Requested by:** user

**Category:** feature

**Reason:**
The customer could not save "Multi Story Gandhi Nagar, Jaipur, Rajasthan" because the address lookup did not find it, and capturing the device location also failed. The user wants customers to save addresses in their own words, place the checkout prompt above a full-width address button, and remove the OpenStreetMap hint.

**Files added:**

- `database/migrations/014_optional_delivery_coordinates.sql` - allows addresses and orders without coordinates
- `.cursor/project-history/changes/2026-12-28/0018-flexible-delivery-addresses.md` - this record

**Files modified:**

- `backend/app/geocoding.py`, `backend/app/google_maps.py` - look up shorter parts of an address and support city fallback before migration
- `backend/app/customer_addresses.py` - save written addresses when lookup fails and preserve missing coordinates on unchanged edits
- `backend/app/models.py`, `backend/app/trip_matching.py`, `backend/app/rider.py` - support missing coordinates without batching unknown locations
- `frontend/src/pages/CheckoutPage.jsx`, `frontend/src/styles.css` - put the prompt above a full-width button when there are no addresses
- `frontend/src/pages/AddressForm.jsx` - remove the OpenStreetMap hint
- `frontend/src/useAddressBook.js`, `frontend/src/api.js` - show address errors only in popups
- `backend/tests/test_address_geocoding.py`, `backend/tests/test_address_updates.py`, `backend/tests/test_google_maps.py`, `frontend/src/DeliveryWorkflow.test.jsx` - update and add tests
- `README.md`, `database/README.md`, `docs/PROJECT_CONTEXT.md` - document behavior and migration
- `.cursor/project-history/CHANGE_LOG.md`, `.cursor/project-history/DECISIONS.md`, `.cursor/project-history/OPEN_ISSUES.md` - record the change

**Files removed:**

- None

**Implementation:**

- Branch `feature/flexible-delivery-addresses`, based on `feature/google-maps-delivery-address`.
- If the full address is not found, up to two shorter locality searches are attempted.
- If no location is found or the service is unavailable, the written address is saved with null coordinates after migration 014.
- Before migration 014, unresolved addresses use the city center when available, so the feature works on the existing database.
- Orders without coordinates get separate trips. Riders can navigate using the written address.
- Required fields, length limits, duplicate labels, explicit invalid coordinates, and ownership checks remain enforced.

**Removed or replaced behavior:**

- Saving no longer fails merely because a typed address cannot be located, after migration 014.
- Removed the OpenStreetMap hint from the address form.
- Removed duplicate inline address errors from the top of checkout.

**Alternatives considered:**

- Require Google Maps API keys - the keys are not configured, so customers would remain blocked.
- Require migration 014 before saving any unresolved address - this would continue blocking the user until the database is updated.
- Store city centers for every unresolved address - this would mislead rider navigation and Saver batching.

**Validation:**

- `.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q`
- Result: passed - 277 passed, 19 skipped
- Address tests on a disposable SQL Server database with migration 014
- Result: passed - 22 passed
- Legacy SQL Server database before migration 014, followed by applying migration 014 twice
- Result: passed - 1 legacy test passed; migration applied twice; 2 order tests passed after migration
- `npm test -- --pool=threads --maxWorkers=1`
- Result: passed - 124 passed
- Black, Ruff, ESLint, Prettier, and `npm run build`
- Result: passed
- Browser verification on an isolated backend with live OpenStreetMap
- Result: passed - checked the full-width button on desktop and narrow screens, location failure popup without inline error, saved the user's Jaipur address, saved and edited an unrecognized address, checked duplicate-label popup, and placed and tracked a Saver order

**Tests:**

- Added backend tests for partial locality lookup, Express and Saver orders without coordinates, and legacy database fallback.
- Added a frontend test for the empty-address layout and saving after a device location failure.

**Commit/push:**

- Commit: intended under the standing feature PR authorization
- Push: intended to `origin/feature/flexible-delivery-addresses`, with a PR targeting `dev`

**Follow-up:**

- Back up and apply migration 014 to local and deployment databases after user approval.
