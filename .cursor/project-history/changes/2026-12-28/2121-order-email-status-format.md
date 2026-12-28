## 2026-12-28 21:21 +05:30 - Consistent order email format

**Status:** complete

**Requested by:** user

**Category:** feature | backend | test

**Reason:**
Preparing, prepared, accepted, assigned, and on-the-way emails were only a
short sentence. The user asked for every customer order email to use the same
formatted template, including food-preparation updates.

**Files added:**

- `.cursor/project-history/changes/2026-12-28/2121-order-email-status-format.md`

**Files modified:**

- `backend/app/email_service.py` - include the order card on every status email
- `backend/app/templates/emails/order_update.html` - status badge, detail, items, totals
- `backend/app/templates/emails/order_update.txt` - matching plain-text format
- `backend/tests/test_email_notifications.py` - assert the shared format on every customer order email
- `backend/tests/test_email_templates.py` - preparing and prepared template coverage
- `.cursor/project-history/CHANGE_LOG.md` - index the change

**Files removed:**

- None

**Implementation:**

- Customer emails for placed, accepted, preparing, prepared, rider assigned,
  on the way, delivered, cancelled, and rejected now share one order template.
- Each message includes a status label, order number, status-specific sentence,
  restaurant, items, delivery fee, total, payment line, and a view-order link.
- Delivery addresses remain omitted.

**Removed or replaced behavior:**

- Accepted, preparing, prepared, assigned, and on-the-way emails no longer
  omit the order summary.

**Alternatives considered:**

- Separate HTML files per status - deferred because one shared order template
  with status-specific copy keeps the same format without duplicated markup

**Validation:**

- `.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q backend/tests/test_email_templates.py backend/tests/test_email_notifications.py backend/tests/test_email_outbox.py`
- Result: passed - 32 passed
- Black and Ruff on changed Python files
- Result: passed

**Tests:**

- Lifecycle emails now assert the status label, item names, and totals on every
  customer update, including preparing and prepared.
- Added a template test for preparing and prepared copy.

**Commit/push:**

- Commit: created on `feature/email-templates` after the user asked to add this
  to the pull request
- Push: `origin/feature/email-templates`

**Follow-up:**

- None
