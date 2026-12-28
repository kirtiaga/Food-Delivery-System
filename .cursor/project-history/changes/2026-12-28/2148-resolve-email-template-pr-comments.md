## 2026-12-28 21:48 +05:30 - Resolve email template PR comments

**Status:** complete

**Requested by:** user

**Category:** bug | backend | database | PR feedback | test

**Reason:**
PR 23 review asked to keep the order card off restaurant and rider emails, store
HTML in a dedicated column instead of JSON in `Body`, and fix related copy and
template issues.

**Files added:**

- `backend/app/templates/emails/macros.html` - shared badge and amount-row macros
- `database/migrations/017_email_outbox_html_body.sql` - add nullable HtmlBody
- `database/tests/017_email_outbox_html_body.sql` - verify the column
- `.cursor/project-history/changes/2026-12-28/2148-resolve-email-template-pr-comments.md`

**Files modified:**

- `backend/app/email_service.py` - customer-only order card, rejected flag, shared copy
- `backend/app/email_outbox.py` - persist HTML in HtmlBody
- `backend/app/models.py` - HtmlBody column
- `backend/app/password_reset.py` - pass token lifetime minutes into the template
- `backend/app/templates/emails/*` - shared paragraphs, danger badges, amount-row macro
- `backend/tests/test_email_notifications.py` - restaurant/rider must not receive items
- `backend/tests/test_email_templates.py` - matching copy and danger colour
- `backend/tests/test_email_outbox.py` - Body stays plain text
- `backend/tests/test_migrations.py` - include migration 017
- `database/README.md`, `.cursor/project-history/OPEN_ISSUES.md`,
  `.cursor/project-history/DECISIONS.md`, `.cursor/project-history/CHANGE_LOG.md`

**Files removed:**

- None

**Implementation:**

- Order item cards and payment lines are sent only to the customer.
- `rejected_by_restaurant` chooses the Rejected label instead of scanning copy.
- HTML and plain-text bodies share the same `paragraphs` list.
- Cancelled and rejected badges use the same red styling as application rejection.
- Password-reset copy uses `RESET_TOKEN_LIFETIME`.
- `EmailOutbox.HtmlBody` holds HTML; `Body` remains plain text.

**Removed or replaced behavior:**

- JSON envelopes in `EmailOutbox.Body` are no longer written. `unpack_bodies`
  still reads any leftover envelope.

**Alternatives considered:**

- Keep the JSON envelope and document drain-before-rollback - rejected because
  a nullable `HtmlBody` column lets older senders still email the plain `Body`

**Validation:**

- `.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q backend/tests/test_email_templates.py backend/tests/test_email_notifications.py backend/tests/test_email_outbox.py backend/tests/test_migrations.py backend/tests/test_account_notifications_payments.py`
- Result: passed - 66 passed
- Ruff on changed Python files
- Result: passed
- Apply migration 017 to local SQL Server
- Result: not run - documented as an open deployment step

**Tests:**

- Restaurant and rider order emails no longer include item names.
- HTML and plain-text application copy match.
- Cancelled badges use the danger colour.
- Failed outbox rows keep plain `Body` plus HTML in `HtmlBody`.

**Commit/push:**

- Commit: created on `feature/email-templates` after the user asked to resolve
  the comments, commit, and push
- Push: `origin/feature/email-templates`

**Follow-up:**

- Apply migration 017 to SQL Server databases before release
