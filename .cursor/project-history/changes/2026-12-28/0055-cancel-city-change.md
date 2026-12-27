## 2026-12-28 00:55 +05:30 - Cancel city change

**Status:** complete

**Requested by:** user

**Category:** feature

**Reason:**
Customers who already selected a city should be able to cancel changing it and keep their previous city. The initial city selection should remain unchanged.

**Files added:**

- `frontend/src/CitySelection.test.jsx` - regression tests for initial selection, cancellation, and confirmed changes.

**Files modified:**

- `frontend/src/context/AppContext.jsx` - track whether the customer is changing cities while retaining the selected city.
- `frontend/src/App.jsx` - show the city form while changing and display Cancel when a city already exists.
- `frontend/src/pages/HomePage.jsx` - open city changing from the home page.
- `frontend/src/pages/RestaurantPages.jsx` - open city changing from the restaurant menu.
- `frontend/src/styles.css` - arrange Continue and Cancel in equal-width columns.
- `.cursor/project-history/CHANGE_LOG.md` and `.cursor/project-history/DECISIONS.md` - record this change and decision.

**Files removed:**

- Temporary browser preview files `frontend/city-preview.html` and `frontend/src/city-preview.jsx` were created and removed after verification.

**Implementation:**

- Clicking Change on the home page or restaurant menu sets `isChangingCity` and preserves the selected city in state and session storage.
- Cancel is a non-submit button, so it works even when the city input is empty. It clears the input and returns to the same page with the previous city.
- Continue saves the new city, closes the city form, and clears the input.
- The initial city screen still shows only a full-width Continue button.

**Removed or replaced behavior:**

- Change previously cleared the selected city immediately.

**Alternatives considered:**

- Save the previous city in a separate variable when clearing it - retaining the current city is simpler and preserves the saved value if the page is reloaded.

**Validation:**

- `npm test -- frontend/src/CitySelection.test.jsx frontend/src/App.test.jsx frontend/src/RouteAccess.test.jsx`
- Result: passed, 54 tests in 3 files.
- Prettier check and ESLint on changed frontend files.
- Result: passed.
- Browser verification using a temporary preview with mocked API data: initial selection without Cancel; canceling after typing another city kept Bengaluru; canceling with an empty input from the restaurant menu returned to that menu; confirming Jaipur saved the new city. Checked desktop and a 375px mobile viewport.
- Result: passed.
- Full test suite and production build were not run because the change is limited to customer city selection.

**Tests:**

- Added two integration tests in `frontend/src/CitySelection.test.jsx`.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- None
