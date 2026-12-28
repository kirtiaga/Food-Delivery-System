## 2026-12-28 21:10 +05:30 - HTML email templates

**Status:** complete

**Requested by:** user

**Category:** feature | backend | test | documentation

**Reason:**
Notification and password-reset emails were assembled as inline plain-text
strings. The user asked for a new branch from `dev` and better templates for
every email the application sends.

**Files added:**

- `backend/app/email_templates.py` - Jinja renderer, multipart message builder, and outbox body envelope
- `backend/app/templates/emails/layout.html` - shared branded HTML wrapper
- `backend/app/templates/emails/layout.txt` - shared plain-text wrapper
- `backend/app/templates/emails/welcome.html` / `welcome.txt` - customer registration
- `backend/app/templates/emails/application_received.html` / `application_received.txt` - rider and restaurant applications
- `backend/app/templates/emails/application_decision.html` / `application_decision.txt` - approval and rejection
- `backend/app/templates/emails/order_update.html` / `order_update.txt` - order lifecycle emails
- `backend/app/templates/emails/password_reset.html` / `password_reset.txt` - password recovery
- `backend/tests/test_email_templates.py` - template, escaping, envelope, and multipart tests
- `.cursor/project-history/changes/2026-12-28/2110-html-email-templates.md` - this record

**Files modified:**

- `backend/app/email_service.py` - render notification emails from templates
- `backend/app/email_outbox.py` - persist and send HTML plus plain text
- `backend/app/password_reset.py` - render the password-reset template
- `backend/tests/test_email_notifications.py` - assert HTML and plain-text parts
- `backend/tests/test_account_notifications_payments.py` - assert reset email HTML
- `docs/PROJECT_CONTEXT.md`, `README.md` - document template location
- `.cursor/project-history/CHANGE_LOG.md`, `.cursor/project-history/DECISIONS.md` - record the change

**Files removed:**

- None

**Implementation:**

- Created `feature/email-templates` from latest `origin/dev`.
- Every outbound email is multipart/alternative: a Jinja HTML body and a matching
  plain-text body, using the app's green branding.
- Templates cover customer welcome, rider and restaurant application received,
  approved, and rejected, order updates including summaries, and password reset.
- HTML escapes user-supplied names, item names, and rejection reasons.
- The outbox still uses `EmailOutbox.Body`. When HTML is present it stores a
  versioned JSON envelope so retries keep both parts. Legacy plain-text rows are
  wrapped in the shared layout at send time.
- No SQL Server migration was added.

**Removed or replaced behavior:**

- Inline Python paragraph strings for email bodies were replaced by templates.
  Subjects, recipients, and when emails are sent are unchanged.

**Alternatives considered:**

- Keep inline Python strings - rejected because copy cannot be edited as templates
- HTML-only messages - rejected because some clients display the plain-text part
- Add an `HtmlBody` column - deferred; the existing body column can carry both parts

**Validation:**

- `.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q backend/tests/test_email_templates.py backend/tests/test_email_notifications.py backend/tests/test_email_outbox.py backend/tests/test_account_notifications_payments.py::test_smtp_transport_security`
- Result: passed - 34 passed
- `.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q`
- Result: passed - 357 passed, 31 skipped
- `.venv\Scripts\python.exe -m black` and `ruff check` on changed Python files
- Result: passed
- Browser UI check
- Result: not applicable - emails are sent by the backend, not rendered in the app

**Tests:**

- Added template rendering, HTML escaping, outbox envelope, and multipart tests.
- Updated notification and password-reset tests to read the plain-text part and
  confirm HTML branding, order details, and reset links.

**Commit/push:**

- Commit: created on `feature/email-templates` for the pull request targeting
  `dev`, after the user asked to open the PR
- Push: `origin/feature/email-templates`

**Follow-up:**

- Merge the pull request into `dev` after review if the user requests it
