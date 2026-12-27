import { NewAccountTab } from './pages/NewAccountTab.jsx';
import { useState } from 'react';
import {
  BrowserRouter,
  Navigate,
  Route,
  Routes,
  useLocation,
  useNavigate,
  useParams,
} from 'react-router-dom';
import { ForgotPasswordPage, ResetPasswordPage } from './pages/PasswordResetPages.jsx';
import { Notifications } from './pages/Notifications.jsx';
import { ActionPopups } from './pages/ActionPopups.jsx';
import { ThemeSelector, ThemeWatcher } from './pages/ThemeSelector.jsx';
import './account-features.css';
import { RestaurantMenuPage as MenuPage } from './pages/RestaurantPages.jsx';
import { CityProvider, AuthProvider } from './context/AppContext.jsx';
import { useCity, useAuth } from './context/appContexts.js';
import { LoadingState } from './pages/SharedLayout.jsx';
import { LoginPage, RegisterPage } from './pages/AuthPages.jsx';
import { HomePage } from './pages/HomePage.jsx';
import { RiderVerificationPage } from './pages/RiderVerificationPage.jsx';
import './pages/verification.css';
import { CheckoutPage } from './pages/CheckoutPage.jsx';
import { CustomerOrdersPage } from './pages/CustomerOrdersPage.jsx';
import { getRouteAccessMessage, getRouteRedirect } from './routeAccess.js';

function CustomerOrdersRoute() {
  const { orderId } = useParams();
  return <CustomerOrdersPage key={orderId || 'list'} />;
}

function RiderApplicantLayout({ user, signOut, onApproved }) {
  const [error, setError] = useState('');
  const navigate = useNavigate();

  async function handleSignOut() {
    try {
      await signOut();
      navigate('/login', { replace: true });
    } catch (failure) {
      setError(failure.message);
    }
  }

  return (
    <main className="dashboard-page">
      <header className="dashboard-header">
        <div className="dashboard-brand">
          <span className="brand-mark" aria-hidden="true">
            FD
          </span>
          <span>Food Delivery</span>
        </div>
        <div className="header-actions">
          <NewAccountTab />
          <ThemeSelector />
          <button className="secondary-button" type="button" onClick={handleSignOut}>
            Sign out
          </button>
        </div>
      </header>
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      <RiderVerificationPage user={user} onApproved={onApproved} />
    </main>
  );
}

function AppRoutes() {
  const { user, loading, signOut, reloadUser } = useAuth();
  const location = useLocation();
  const sessionLoading = loading;
  const { selectedCity, chooseCity, isChangingCity, startChangingCity, cancelChangingCity } =
    useCity();
  const [cityInput, setCityInput] = useState('');

  if (location.pathname === '/reset-password') return <ResetPasswordPage />;
  if (location.pathname === '/forgot-password') return <ForgotPasswordPage />;
  if (sessionLoading) return <LoadingState />;
  const routeRedirect = getRouteRedirect(location.pathname, user);
  if (routeRedirect) {
    return <Navigate to="/login" replace state={routeRedirect} />;
  }
  const showRedirectedLogin =
    location.pathname === '/login' && Boolean(getRouteAccessMessage(location.state));
  if (showRedirectedLogin) {
    return <LoginPage />;
  }
  if (
    user?.role === 'RIDER' &&
    (user.approvalStatus === 'PENDING' || user.approvalStatus === 'REJECTED')
  ) {
    return (
      <RiderApplicantLayout key={user.id} user={user} signOut={signOut} onApproved={reloadUser} />
    );
  }
  if (user?.role === 'CUSTOMER' && (!selectedCity || isChangingCity)) {
    return (
      <main className="dashboard-page">
        <section className="checkout-panel city-selection-panel">
          <div className="theme-toggle-row">
            <NewAccountTab />
            <ThemeSelector />
          </div>
          <p className="eyebrow">Before you order</p>
          <h1>Which city are you ordering in?</h1>
          <p className="intro">
            We’ll show restaurants in your city and use it for your delivery address.
          </p>
          <form
            className="city-selection-form"
            onSubmit={(event) => {
              event.preventDefault();
              if (cityInput.trim()) {
                chooseCity(cityInput);
                setCityInput('');
              }
            }}
          >
            <label htmlFor="customer-city">Your city</label>
            <input
              autoComplete="address-level2"
              autoFocus
              id="customer-city"
              maxLength="100"
              onChange={(event) => setCityInput(event.target.value)}
              placeholder="Enter your city"
              required
              value={cityInput}
            />
            <div className="city-selection-actions">
              <button className="primary-button" disabled={!cityInput.trim()} type="submit">
                Continue
              </button>
              {selectedCity && (
                <button
                  className="secondary-button"
                  type="button"
                  onClick={() => {
                    setCityInput('');
                    cancelChangingCity();
                  }}
                >
                  Cancel
                </button>
              )}
            </div>
          </form>
        </section>
      </main>
    );
  }
  return (
    <>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route
          path="/restaurants/:restaurantId"
          element={
            <MenuPage
              user={user}
              sessionLoading={loading}
              selectedCity={selectedCity}
              onChangeCity={startChangingCity}
            />
          }
        />
        <Route path="/checkout" element={<CheckoutPage />} />
        <Route path="/orders" element={<CustomerOrdersRoute />} />
        <Route path="/orders/:orderId" element={<CustomerOrdersRoute />} />
        <Route path="/" element={<HomePage />} />
        <Route
          path="*"
          element={<Navigate to="/login" replace state={{ routeAccessIssue: 'unknown' }} />}
        />
      </Routes>
      {user && <Notifications key={user.id} user={user} />}
    </>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <CityProvider>
        <BrowserRouter>
          <ThemeWatcher />
          <AppRoutes />
          <ActionPopups />
        </BrowserRouter>
      </CityProvider>
    </AuthProvider>
  );
}
