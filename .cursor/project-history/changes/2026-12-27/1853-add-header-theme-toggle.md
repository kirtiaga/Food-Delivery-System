## 2026-12-27 18:53 +05:30 - Add header theme toggle

**Status:** complete

**Requested by:** user

**Category:** frontend

**Reason:**
The user wanted a toggle and a better theme control aligned with the other header buttons. The user selected the sun/moon button option.

**Files added:**

- None

**Files modified:**

- `frontend/src/pages/ThemeSelector.jsx` - Replace the dropdown with an accessible sun/moon button and keep global system theme watching.
- `frontend/src/App.jsx` - Mount the global watcher and add the toggle to rider verification and city selection.
- `frontend/src/pages/SharedLayout.jsx` - Add the toggle beside the brand on authentication pages.
- `frontend/src/pages/HomePage.jsx`, `frontend/src/pages/AdminApplicationsPage.jsx`, `frontend/src/pages/CheckoutPage.jsx`, `frontend/src/pages/CustomerOrdersPage.jsx`, `frontend/src/pages/RestaurantPages.jsx` - Place the toggle among existing header actions.
- `frontend/src/dark-theme.css` - Match the toggle size to header buttons on desktop and mobile.
- `frontend/src/ThemeSelector.test.jsx` - Test the toggle button.
- `.cursor/project-history/CHANGE_LOG.md` and `.cursor/project-history/DECISIONS.md` - Record the change.

**Files removed:**

- None

**Implementation:**

- The button shows a moon in light mode and a sun in dark mode, with a matching tooltip and accessible label.
- The system theme remains the default until the user chooses a theme. Manual choices are saved.

**Removed or replaced behavior:**

- Removed the separate top toolbar and theme dropdown.

**Alternatives considered:**

- Segmented Light/Dark control and a Dark mode switch - the user selected the icon button.

**Validation:**

- `npm test -- --pool=threads --maxWorkers=1` - passed, 118 tests.
- ESLint and Prettier - passed.
- Production build - passed before the final mobile sizing adjustment.
- Browser checks - passed for sign-in, customer city selection, home, restaurant menu, checkout, orders, restaurant, rider, and admin pages. Desktop measurements confirmed equal height and alignment with neighboring buttons.
- Browser inspection found an initially undersized icon; explicit icon dimensions fixed it. Mobile sizing was adjusted to match the 42px header buttons.
- Default system detection and manual switching were verified in the browser.
- Backend tests were not run because this is a frontend change.

**Tests:**

- Updated `frontend/src/ThemeSelector.test.jsx`.

**Commit/push:**

- Commit: not performed
- Push: not performed

**Follow-up:**

- None
