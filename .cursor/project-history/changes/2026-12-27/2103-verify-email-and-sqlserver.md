## 2026-12-27 21:03 +05:30 - Verify email and SQL Server integration

**Status:** complete

**Requested by:** user

**Category:** test

**Reason:**
Run the remaining email delivery and SQL Server tests after the user configured email.

**Files added:**

- `.cursor/project-history/changes/2026-12-27/2103-verify-email-and-sqlserver.md` - test record

**Files modified:**

- `.cursor/project-history/CHANGE_LOG.md` - index this record
- `.cursor/project-history/OPEN_ISSUES.md` - record live email test result

**Files removed:**

- None

**Implementation:**

- Created disposable SQL Server databases, applied migrations, ran tests, and removed those databases.
- Generated application emails using isolated test data and attempted to send them only to the configured sender mailbox.

**Removed or replaced behavior:**

- None

**Validation:**

- SQL Server migrations, seed data, and 10 SQL test scripts
- Result: passed
- SQL Server API integration tests
- Result: passed - 19 passed
- Email notification tests on SQL Server
- Result: passed - 17 passed
- GitHub CI for commit `4e8728a`
- Result: passed - backend, SQL Server, and frontend
- Live email delivery through configured Gmail SMTP
- Result: failed - 0 of 16 emails accepted; `SMTPServerDisconnected`. Connection, STARTTLS, and EHLO succeeded without authentication.

**Tests:**

- Existing SQL Server and email notification tests.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- Resolve the Gmail SMTP disconnection and retry live delivery.
- Restart the local backend, which started before the email feature and SMTP configuration were added.
