import { useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useLocation, useParams } from 'react-router-dom';
import { ForgotPasswordPage, ResetPasswordPage } from './pages/PasswordResetPages.jsx';
import { Notifications } from './pages/Notifications.jsx';
import './account-features.css';
import { RestaurantMenuPage as MenuPage } from './pages/RestaurantPages.jsx';
import { CityProvider, AuthProvider } from './context/AppContext.jsx';
import { useCity, useAuth } from './context/appContexts.js';
import { LoadingState } from './pages/SharedLayout.jsx';
import { LoginPage, RegisterPage } from './pages/AuthPages.jsx';
import { HomePage } from './pages/HomePage.jsx';
import { CheckoutPage } from './pages/CheckoutPage.jsx';
import { CustomerOrdersPage } from './pages/CustomerOrdersPage.jsx';

function CustomerOrdersRoute() {
  const { orderId } = useParams();
  return <CustomerOrdersPage key={orderId || 'list'} />;
}

function AppRoutes() {
  const { user, loading } = useAuth();
  const location = useLocation();
  const sessionLoading = loading;
  const { selectedCity, chooseCity } = useCity();
  const [cityInput, setCityInput] = useState('');

  if (location.pathname === '/reset-password') return <ResetPasswordPage />;
  if (location.pathname === '/forgot-password') return <ForgotPasswordPage />;
  if (sessionLoading) return <LoadingState />;
  if (user?.role === 'CUSTOMER' && !selectedCity) {
    return (
      <main className="dashboard-page">
        <section className="checkout-panel city-selection-panel">
          <p className="eyebrow">Before you order</p>
          <h1>Which city are you ordering in?</h1>
          <p className="intro">
            We’ll show restaurants in your city and use it for your delivery address.
          </p>
          <form
            className="city-selection-form"
            onSubmit={(event) => {
              event.preventDefault();
              if (cityInput.trim()) chooseCity(cityInput);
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
            <button className="primary-button" disabled={!cityInput.trim()} type="submit">
              Continue
            </button>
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
              chooseCity={chooseCity}
            />
          }
        />
        <Route path="/checkout" element={<CheckoutPage />} />
        <Route path="/orders" element={<CustomerOrdersRoute />} />
        <Route path="/orders/:orderId" element={<CustomerOrdersRoute />} />
        <Route path="/" element={<HomePage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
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
          <AppRoutes />
        </BrowserRouter>
      </CityProvider>
    </AuthProvider>
  );
}
