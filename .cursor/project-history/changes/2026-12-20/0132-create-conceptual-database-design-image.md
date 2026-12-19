## 2026-12-20 01:32 +05:30 - Create conceptual database design image

**Status:** complete

**Requested by:** User

**Category:** documentation

**Reason:**
Provide a visual database design based on the earlier schema review, without
starting SQL or application implementation.

**Files added:**

- `docs/food-delivery-database-design.svg` - conceptual SQL Server ERD image
- `.cursor/project-history/changes/2026-12-20/0132-create-conceptual-database-design-image.md` - records this deliverable

**Files modified:**

- `.cursor/project-history/CHANGE_LOG.md` - indexes this deliverable

**Implementation:**

- Shows identity, city/address, restaurant, menu, order, payment, review, rider,
  trip, trip-order, and order-status-history entities and their relationships.
- Includes order-time address and menu-item snapshots, a unique order-to-trip
  association, and Saver batching rules.
- This is a proposal image only; no SQL schema, migration, or database change
  was created or applied.

**Removed or replaced behavior:**

- None

**Alternatives considered:**

- PDF or raster image - SVG was selected because it remains sharp when zoomed
  and can be opened in a browser without added dependencies.

**Validation:**

- Parsed the SVG as XML and confirmed it contains 14 table cards.
- Browser visual preview was not run because the user denied opening the local
  file in the browser.
- Result: SVG structure passed; visual preview not run

**Tests:**

- Not applicable; this is a design image, not application behavior.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- Review and approve the proposed model before creating SQL Server DDL or
  applying any changes to `FoodDelivery_Test` or `FoodDelivery_Prod`.
