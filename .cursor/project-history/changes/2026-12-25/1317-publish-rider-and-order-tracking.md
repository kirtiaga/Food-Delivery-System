## 2026-12-25 13:17 +05:30 - Publish rider operations and order tracking

**Status:** in progress

**Requested by:** User

**Category:** feature, API, backend, frontend, test, documentation

**Reason:**
Promote the local rider delivery operations and customer order tracking work
to `dev`, while publishing the related project-history corrections and keeping
ignored local files out of the commit.

**Files added:**

- `backend/app/customer_orders.py` - customer order history, detail, and cancellation routes
- `backend/app/rider.py` - rider availability, trip acceptance, pickup, and delivery endpoints
- `backend/tests/test_rider.py` - rider dispatch and delivery lifecycle coverage

**Files modified:**

- `backend/app/__init__.py` - register rider routes
- `backend/app/authorization.py` - use typed role decorators for customer routes
- `backend/app/auth.py` - remove an unused SQLAlchemy import during lint cleanup
- `backend/app/models.py` - persist COD payment completion time
- `backend/app/order_support.py` - clean imports identified by Ruff
- `backend/app/ordering.py` - preserve the latest extracted address, cart, and checkout blueprints
- `backend/tests/test_ordering.py` - tracking and cancellation coverage
- `frontend/src/App.jsx` - customer tracking and rider workflows
- `frontend/src/App.test.jsx` - customer tracking and rider UI coverage
- `frontend/src/pages/RestaurantPages.jsx` - retain the latest extracted restaurant catalog and menu pages
- `frontend/src/api.js` - customer and rider API calls
- `frontend/src/styles.css` - customer tracking and rider layouts
- `README.md` - document customer and rider endpoints
- `docs/PROJECT_CONTEXT.md` - document implemented role workflows
- `frontend/src/pages/RestaurantPages.jsx` - retain the latest extracted restaurant catalog and menu pages
- `.cursor/project-history/CHANGE_LOG.md` - index feature and review history
- `.cursor/project-history/OPEN_ISSUES.md` - reconcile current follow-ups
- `.cursor/project-history/changes/2026-12-24/0510-rider-delivery-operations.md` - reconcile rider implementation status
- `.cursor/project-history/changes/2026-12-24/1823-customer-order-tracking.md` - reconcile tracking implementation status

**Files removed:**

- None

**Implementation:**

- Review the working tree, test and format the customer and rider workflows,
  then integrate them with the extracted checkout and restaurant pages from
  the latest `origin/dev` history.
- Stage only named source, test, documentation, and history files. Exclude
  `.env`, dependency directories, build output, caches, and other ignored data.

**Removed or replaced behavior:**

- None

**Alternatives considered:**

- Stage all worktree contents - rejected because ignored local configuration,
  dependencies, caches, and build output must remain unpublished.

**Validation:**

- `.venv\Scripts\python.exe -m pytest -p no:cacheprovider backend/tests` - 78 passed.
- `npm test -- --pool=forks --maxWorkers=1` - 21 passed when run in isolation.
- `npm run build` - passed.
- `npm run lint` - passed.
- Ruff on `backend/app` and `backend/tests` - passed.
- Prettier check on the changed frontend and project-history files - passed.
- `git diff --check` - passed.
- Black check did not finish; a single-file verbose check stalled after identifying the file. The user directed promotion to continue with the other checks passing.

**Tests:**

- Backend suite: 78 passed.
- Frontend suite: 21 passed.

**Commit/push:**

- Commit: `56c0b71` on `feature/rider-delivery-operations`; merge commit pending
- Push: pending to `origin/dev` after validation and review.

**Follow-up:**

- Black validation remains blocked by a local checker hang. Promotion proceeds
  under the user's explicit direction; no other follow-up remains.
