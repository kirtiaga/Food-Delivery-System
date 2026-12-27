## 2026-12-27 18:00 +05:30 - Add admin review history and rider document verification

**Status:** complete

**Requested by:** user

**Category:** feature

**Reason:**
The administrator needs separate rider and restaurant tabs, previous approval
history, and a document verification process. Riders should sign in and upload
Aadhaar, bike registration, driving license, and a photo for manual review.
The user also requested compact application cards that open a separate view
containing the applicant's full information.

**Files added:**

- `database/migrations/013_rider_verification_review_history.sql` - stores verification documents and review decisions.
- `database/tests/013_rider_verification_review_history.sql` - checks the new database objects.
- `backend/app/rider_verification.py` - restricted document upload and private document access.
- `backend/tests/test_rider_verification.py` - verification, authorization, rejection, and history tests.
- `frontend/src/pages/RiderVerificationPage.jsx` - rider onboarding page.
- `frontend/src/pages/VerificationDocument.jsx` - authenticated document viewing.
- `frontend/src/pages/verificationDocuments.js` - document labels.
- `frontend/src/pages/verification.css` - responsive styles.
- `frontend/src/Verification.test.jsx` - administrator and rider interface tests.

**Files modified:**

- `backend/app/auth.py` - restricted rider sessions, filtered application lists, application details, and recorded decisions.
- `backend/app/models.py` - maps the new tables.
- `backend/app/__init__.py` - registers verification endpoints and allows document uploads up to 5 MB.
- `backend/tests/test_auth.py` - updates expected restricted sign-in behavior.
- `backend/tests/test_sqlserver_integration.py` - runs verification tests on SQL Server.
- `frontend/src/api.js` - adds document and application detail requests.
- `frontend/src/App.jsx` - restricts unapproved riders to verification.
- `frontend/src/context/AppContext.jsx` - reloads the rider after approval.
- `frontend/src/pages/AdminApplicationsPage.jsx` - separate tabs, summary cards, and full details.
- `frontend/src/pages/AuthPages.jsx` - tells new riders to sign in and upload documents.
- `frontend/src/App.test.jsx`, `frontend/src/ReviewFeedback.test.jsx` - update existing approval and registration tests.
- `README.md`, `database/README.md`, `docs/PROJECT_CONTEXT.md` - document the workflow and migration.
- `.cursor/project-history/CHANGE_LOG.md`, `DECISIONS.md`, `OPEN_ISSUES.md` - record the change.

**Files removed:**

- None

**Implementation:**

- Admin page has Riders and Restaurants tabs, each with Pending, Approved, and Rejected views.
- Each card shows basic information. Selecting it opens a separate detail view fetched from the server, with personal details, restaurant or vehicle information, documents, and review history.
- Pending and rejected riders receive restricted sessions. Delivery and other operational endpoints still require approved, active users.
- Motorcycle and scooter riders upload Aadhaar, bike registration, driving license, and photo. Bicycle riders upload Aadhaar and photo.
- Files are checked by signature and limited to 5 MB. Only the owning rider and administrators can read them.
- The administrator must confirm identity verification before approving a rider. Revision checks prevent decisions on outdated submissions.
- Rejected riders can see the reason and resubmit. All new decisions record the administrator and time.
- Existing approved and rejected accounts remain in their corresponding lists.

**Removed or replaced behavior:**

- The single pending-only administrator list and the complete ban on pending rider sign-in.

**Alternatives considered:**

- Showing all documents and actions on every card - replaced at the user's request with a separate detail view.
- External identity verification or file storage - requires additional services and would send sensitive documents outside the application.
- Requiring motor vehicle documents from bicycle riders - unnecessary for bicycle deliveries.

**Validation:**

- `npm test -- --pool=threads --maxWorkers=1`: 110 passed.
- `.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q backend/tests/test_rider_verification.py backend/tests/test_auth.py`: 39 passed.
- SQL Server integration tests on disposable databases: 19 passed; migration 013 applied and reran successfully.
- ESLint, Ruff, Black, Prettier, and `npm run build`: passed.
- Browser: registered a rider, uploaded and submitted four documents, viewed a document as administrator, approved the rider, viewed approved riders and restaurants, rejected a restaurant with a reason, and signed in as the approved rider. Checked the narrow mobile layout.
- Result: passed

**Tests:**

- Added backend and frontend tests for successful verification, invalid uploads, private documents, restricted access, rejection and resubmission, legacy history, tabs, and detail views.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- Back up the local database and apply migration 013 after user approval, then restart the backend.
