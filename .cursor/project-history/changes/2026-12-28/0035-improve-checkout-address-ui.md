## 2026-12-28 00:35 +05:30 - Improve checkout address UI

**Status:** complete

**Requested by:** user

**Category:** frontend

**Reason:**
The user shared a screenshot of the checkout delivery address dropdown and its action buttons and asked to work on the UI.

**Files added:**

- `frontend/src/pages/SavedAddresses.jsx` - selectable saved address cards
- `frontend/src/pages/saved-addresses.css` - address card styles for light and dark themes

**Files modified:**

- `frontend/src/pages/CheckoutPage.jsx` - use the saved address cards
- `frontend/src/DeliveryWorkflow.test.jsx` - update address selection tests

**Files removed:**

- None

**Implementation:**

- Saved addresses are displayed as radio-button cards with the label, default badge, street address, city, and state.
- The selected card is highlighted and contains its edit, default, and delete actions.
- The Add address button spans the full width below the cards.
- Address selection is disabled while the address form is open or an action is busy.
- The empty-address layout remains as previously requested.

**Removed or replaced behavior:**

- Replace the native saved address dropdown with selectable cards.

**Alternatives considered:**

- Restyle the native dropdown - browser controls still limit the appearance of its open options.

**Validation:**

- Frontend tests
- Result: passed - 147 passed on the final run. Earlier runs exposed a test mock that shared and mutated its address array and an assertion that read the previous default badge; both test issues were corrected.
- ESLint, Prettier, and production build
- Result: passed
- Browser verification on an isolated backend
- Result: passed - selected addresses, checked city mismatch, set a default address, added and edited an address, cancelled and confirmed deletion, checked dark mode, narrow and desktop layouts, and checked the empty state.

**Tests:**

- Updated `frontend/src/DeliveryWorkflow.test.jsx` to select and verify saved address cards.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- None
