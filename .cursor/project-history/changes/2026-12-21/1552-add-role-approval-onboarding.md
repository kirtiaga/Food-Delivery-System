## 2026-12-21 15:52 +05:30 - Add admin-approved rider and restaurant onboarding

**Status:** complete

**Requested by:** User

**Category:** feature, database, API, frontend, backend, security, test, documentation

**Reason:**
Allow customers to register immediately and allow riders and restaurant owners
to apply through the UI, with admin approval before their accounts become
operational. Provide an in-app approval experience and a safe way to provision
the initial admin.

**Files added:**

- `.cursor/project-history/changes/2026-12-21/1552-add-role-approval-onboarding.md` - document the approved policy and implementation
- `database/migrations/003_auth_role_approvals.sql` - add ADMIN and approval status to the SQL Server schema

**Files modified:**

- `.cursor/project-history/CHANGE_LOG.md` - index this work item
- `.cursor/project-history/DECISIONS.md` - record the approved signup and admin-provisioning policy
- `docs/PROJECT_CONTEXT.md` and `README.md` - document roles, approval flow, and APIs
- `backend/app/` and `backend/tests/` - implement and verify registration, approval, role authorization, and initial-admin provisioning
- `frontend/src/` - add role-specific applications and admin review UI
- `database/README.md` - document migration order and account approval state

**Files removed:**

- None

**Implementation:**

- The user approved four roles: CUSTOMER, RESTAURANT, RIDER, and ADMIN.
- CUSTOMER accounts activate immediately.
- RESTAURANT and RIDER applications remain pending until an administrator
  approves them; pending users cannot log in.
- The initial admin is provisioned by a trusted operator, never by public
  signup.
- Restaurant applications create an inactive restaurant and OWNER association;
  rider applications create an unavailable rider profile.

**Removed or replaced behavior:**

- Public registration is no longer customer-only; this supersedes the earlier
  authentication decision for signup policy while preserving the common login
  form and JWT cookie/CSRF behavior.

**Alternatives considered:**

- Immediate public activation for restaurant and rider accounts - rejected
  because it enables unreviewed operational access.
- Role selector at login - rejected because it cannot create identities or
  safely establish authorization.
- SSMS-only approval - rejected in favor of the approved in-app admin flow.

**Validation:**

- 27 backend tests and 10 frontend tests passed.
- Ruff, Black, ESLint, Prettier, and the Vite production build passed.
- SQL Server schema checks passed against `FoodDelivery_Test` after migrations
  003 and 004.
- Result: passed; the follow-up changes to typed cities and restaurant
  coordinates are recorded in the superseding 18:41 entry.

**Tests:**

- Covers role signup state, pending-login denial, admin-only approval,
  approve/reject behavior, related profiles, and CLI provisioning.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- JWT revocation/refresh-token rotation remains a tracked follow-up.
