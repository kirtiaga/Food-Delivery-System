## 2026-12-27 17:51 +05:30 - Align checkout order summary

**Status:** complete

**Requested by:** user

**Category:** frontend

**Reason:**
The checkout subtotal, delivery fee, total, and order button were confined to a
narrow block on the right side of the page. The user also asked why a new
address could not be saved; the form did not explain that capturing the delivery
location was required.

**Files added:**

- None

**Files modified:**

- `frontend/src/pages/CheckoutPage.jsx` - adds a labelled order summary section.
- `frontend/src/styles.css` - makes the summary a full-width card.
- `frontend/src/pages/AddressForm.jsx` - explains that a new address requires capturing the delivery location.
- `frontend/src/DeliveryWorkflow.test.jsx` - checks the summary totals and address location guidance.
- `.cursor/project-history/CHANGE_LOG.md` - indexes this change.

**Files removed:**

- None

**Implementation:**

- The order summary spans the checkout content width, with labels on the left and amounts on the right.
- The total is emphasized, and the order button spans the summary card.
- New address forms explain how to enable **Save address**. The hint disappears after capturing a location.
- Existing pricing, address validation, and location requirements are unchanged.

**Removed or replaced behavior:**

- Replaced the right-aligned summary limited to 380 pixels.

**Alternatives considered:**

- A two-column desktop checkout layout would require a larger rearrangement.
- Allowing addresses without coordinates would affect delivery batching and would require another way to obtain location data.

**Validation:**

- Initial `npm test -- --pool=threads --maxWorkers=1 src/App.test.jsx src/DeliveryWorkflow.test.jsx src/AccountFeatures.test.jsx`: 49 passed.
- After adding assertions, `npm test -- --pool=threads --maxWorkers=1 src/DeliveryWorkflow.test.jsx`: 13 passed.
- Prettier, ESLint, and `npm run build`: passed.
- Browser verification on an isolated in-memory server: changed quantity and delivery speed, checked desktop and 375-pixel mobile alignment, viewed the new-address hint, captured a simulated location, saved an address, opened address editing, and placed a COD order.

**Tests:**

- Updated two tests in `frontend/src/DeliveryWorkflow.test.jsx`.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- None
