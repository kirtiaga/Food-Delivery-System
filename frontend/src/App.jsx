import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import {
  BrowserRouter,
  Link,
  Navigate,
  Route,
  Routes,
  useNavigate,
  useParams,
} from 'react-router-dom';
import {
  RestaurantCatalog as CatalogPage,
  RestaurantMenuPage as MenuPage,
} from './pages/RestaurantPages.jsx';
import { AdminApplicationsPage } from './pages/AdminApplicationsPage.jsx';
import { CustomerOrderReviewForm } from './pages/CustomerOrderReviewForm.jsx';
import { ConfirmAction } from './pages/ConfirmAction.jsx';
import { DeliveryPreview, EstimatedDelivery } from './pages/DeliveryPreview.jsx';
import { HistoryPanel } from './pages/HistoryPanel.jsx';
import { RestaurantBatches } from './pages/RestaurantBatches.jsx';

import {
  SESSION_EXPIRED_EVENT,
  checkDeliveryBatch,
  deleteCustomerAddress,
  deleteRestaurantMenuItem,
  updateCustomerAddress,
  updateRestaurantMenuItem,
  updateRestaurantTripStatus,
  clearCustomerCart,
  createCustomerAddress,
  getCustomerAddresses,
  getCustomerCart,
  getCurrentUser,
  getRestaurantOrders,
  getRestaurantMenus,
  login,
  logout,
  placeCustomerOrder,
  removeCartItem,
  register,
  updateCartItem,
  updateRestaurantOrderStatus,
  createRestaurantMenuItem,
  updateRestaurantMenuItemPrice,
  cancelCustomerOrder,
  getCustomerOrder,
  getCustomerOrders,
  acceptRiderTrip,
  deliverRiderOrder,
  getAvailableTrips,
  getCurrentRiderTrip,
  getRiderAvailability,
  pickupRiderTrip,
  setRiderAvailability,
} from './api.js';

const AuthContext = createContext(null);
const CityContext = createContext(null);

function CityProvider({ children }) {
  const [selectedCity, setSelectedCity] = useState(
    () => sessionStorage.getItem('customer-city') || '',
  );
  const chooseCity = useCallback((city) => {
    const normalizedCity = city.trim();
    setSelectedCity(normalizedCity);
    if (normalizedCity) sessionStorage.setItem('customer-city', normalizedCity);
    else sessionStorage.removeItem('customer-city');
  }, []);
  return (
    <CityContext.Provider value={{ selectedCity, chooseCity }}>{children}</CityContext.Provider>
  );
}

function useCity() {
  return useContext(CityContext);
}

function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [sessionError, setSessionError] = useState('');

  useEffect(() => {
    let active = true;
    getCurrentUser()
      .then((currentUser) => {
        if (active) {
          setUser(currentUser);
        }
      })
      .catch((error) => {
        if (active) {
          setUser(null);
          setSessionError(error.message);
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    function expireSession() {
      setUser(null);
      setSessionError('Your session has expired. Please sign in again.');
    }
    window.addEventListener(SESSION_EXPIRED_EVENT, expireSession);
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, expireSession);
  }, []);

  async function signIn(credentials) {
    const response = await login(credentials);
    setSessionError('');
    setUser(response.user);
  }

  async function signUp(details) {
    const response = await register(details);
    if (response.user) {
      setUser(response.user);
    }
    return response;
  }

  async function signOut() {
    await logout();
    setUser(null);
  }

  return (
    <AuthContext.Provider value={{ user, loading, sessionError, signIn, signUp, signOut }}>
      {children}
    </AuthContext.Provider>
  );
}

function useAuth() {
  return useContext(AuthContext);
}

function LoadingState({ message }) {
  if (message) {
    return (
      <div className="loading-state loading-state-inline" role="status">
        {message}
      </div>
    );
  }
  return (
    <main className="loading-state" aria-live="polite">
      Restoring your session...
    </main>
  );
}

function AuthLayout({ children, eyebrow, title, description }) {
  return (
    <main className="auth-page">
      <section className="auth-card">
        <div className="brand-mark" aria-hidden="true">
          FD
        </div>
        <p className="eyebrow">{eyebrow}</p>
        <h1>{title}</h1>
        <p className="intro">{description}</p>
        {children}
      </section>
      <aside className="auth-aside">
        <div>
          <p className="eyebrow">Good food, closer</p>
          <h2>One platform for every part of the journey.</h2>
          <p>Customers, restaurants, and riders can sign in to their workspace.</p>
        </div>
        <span className="aside-orbit orbit-one" />
        <span className="aside-orbit orbit-two" />
      </aside>
    </main>
  );
}

function LoginPage() {
  const { user, loading, sessionError, signIn } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  if (loading) {
    return <LoadingState />;
  }
  if (user) {
    return <Navigate to="/" replace />;
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError('');
    setSubmitting(true);
    const form = event.currentTarget;
    try {
      await signIn({
        email: form.elements.namedItem('email').value,
        password: form.elements.namedItem('password').value,
      });
      navigate('/');
    } catch (submitError) {
      setError(submitError.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout
      eyebrow="Welcome back"
      title="Sign in"
      description="Use your account email and password to continue."
    >
      <form className="auth-form" onSubmit={handleSubmit}>
        {sessionError && (
          <p className="form-error" role="alert">
            {sessionError === 'Your session has expired. Please sign in again.'
              ? sessionError
              : `Could not restore your previous session: ${sessionError}`}
          </p>
        )}
        <label htmlFor="login-email">Email address</label>
        <input
          autoComplete="email"
          id="login-email"
          name="email"
          placeholder="you@example.com"
          required
          type="email"
        />
        <label htmlFor="login-password">Password</label>
        <input
          autoComplete="current-password"
          id="login-password"
          name="password"
          placeholder="Enter your password"
          required
          type="password"
        />
        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
        <button className="primary-button" disabled={submitting} type="submit">
          {submitting ? 'Signing in...' : 'Sign in'}
        </button>
      </form>
      <p className="auth-switch">
        New to Food Delivery? <Link to="/register">Create an account</Link>
      </p>
    </AuthLayout>
  );
}

function RegisterPage() {
  const { user, loading, sessionError, signUp } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [role, setRole] = useState('CUSTOMER');
  const [applicationSubmitted, setApplicationSubmitted] = useState(false);

  if (loading) {
    return <LoadingState />;
  }
  if (user) {
    return <Navigate to="/" replace />;
  }
  if (applicationSubmitted) {
    return (
      <AuthLayout
        eyebrow="Application submitted"
        title="Thanks for applying"
        description="An administrator will review your application. You can sign in after it is approved."
      >
        <p className="pending-notice" role="status">
          Your {role.toLowerCase()} application is pending approval.
        </p>
        <Link className="primary-button button-link" to="/login">
          Return to sign in
        </Link>
      </AuthLayout>
    );
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError('');
    setSubmitting(true);
    const form = event.currentTarget;
    const details = {
      fullName: form.elements.namedItem('fullName').value,
      email: form.elements.namedItem('email').value,
      phone: form.elements.namedItem('phone').value || null,
      password: form.elements.namedItem('password').value,
      role,
    };
    if (role === 'RIDER') {
      details.vehicleType = form.elements.namedItem('vehicleType').value;
    } else if (role === 'RESTAURANT') {
      details.restaurantName = form.elements.namedItem('restaurantName').value;
      details.city = form.elements.namedItem('city').value;
      details.stateProvince = form.elements.namedItem('stateProvince').value;
      details.addressText = form.elements.namedItem('addressText').value;
    }
    try {
      const response = await signUp(details);
      if (response.status === 'PENDING') {
        setApplicationSubmitted(true);
      } else {
        navigate('/');
      }
    } catch (submitError) {
      setError(submitError.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout
      eyebrow="Get started"
      title="Create your account"
      description="Choose an account type. Rider and restaurant applications need administrator approval."
    >
      <form className="auth-form" onSubmit={handleSubmit}>
        {sessionError && (
          <p className="form-error" role="alert">
            {sessionError === 'Your session has expired. Please sign in again.'
              ? sessionError
              : `Could not restore your previous session: ${sessionError}`}
          </p>
        )}
        <label htmlFor="register-name">Full name</label>
        <input
          autoComplete="name"
          id="register-name"
          maxLength="120"
          name="fullName"
          placeholder="Your name"
          required
        />
        <label htmlFor="register-role">Register as</label>
        <select
          id="register-role"
          name="role"
          onChange={(event) => setRole(event.target.value)}
          value={role}
        >
          <option value="CUSTOMER">Customer</option>
          <option value="RIDER">Rider</option>
          <option value="RESTAURANT">Restaurant owner</option>
        </select>
        <label htmlFor="register-email">Email address</label>
        <input
          autoComplete="email"
          id="register-email"
          maxLength="254"
          name="email"
          placeholder="you@example.com"
          required
          type="email"
        />
        <label htmlFor="register-phone">
          Phone number <span>{role === 'CUSTOMER' ? '(optional)' : '(required)'}</span>
        </label>
        <input
          autoComplete="tel"
          id="register-phone"
          maxLength="20"
          name="phone"
          placeholder="+91 98765 43210"
          required={role !== 'CUSTOMER'}
          type="tel"
        />
        {role === 'RIDER' && (
          <>
            <label htmlFor="register-vehicle">Vehicle type</label>
            <select id="register-vehicle" name="vehicleType" required>
              <option value="">Select a vehicle</option>
              <option value="MOTORCYCLE">Motorcycle</option>
              <option value="SCOOTER">Scooter</option>
              <option value="BICYCLE">Bicycle</option>
            </select>
          </>
        )}
        {role === 'RESTAURANT' && (
          <>
            <label htmlFor="register-restaurant-name">Restaurant name</label>
            <input id="register-restaurant-name" maxLength="150" name="restaurantName" required />
            <label htmlFor="register-city">City</label>
            <input
              autoComplete="address-level2"
              id="register-city"
              maxLength="100"
              name="city"
              placeholder="Type a city name"
              required
            />
            <label htmlFor="register-state">State / Province</label>
            <input
              autoComplete="address-level1"
              id="register-state"
              maxLength="100"
              name="stateProvince"
              placeholder="Type a state or province"
              required
            />
            <p className="field-hint">New cities are added to the application in India.</p>
            <label htmlFor="register-address">Restaurant address</label>
            <input id="register-address" maxLength="500" name="addressText" required />
          </>
        )}
        <label htmlFor="register-password">Password</label>
        <input
          autoComplete="new-password"
          id="register-password"
          maxLength="128"
          minLength="8"
          name="password"
          placeholder="At least 8 characters"
          required
          type="password"
        />
        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
        <button className="primary-button" disabled={submitting} type="submit">
          {submitting
            ? role === 'CUSTOMER'
              ? 'Creating account...'
              : 'Submitting application...'
            : role === 'CUSTOMER'
              ? 'Create account'
              : 'Submit application'}
        </button>
      </form>
      <p className="auth-switch">
        Already have an account? <Link to="/login">Sign in</Link>
      </p>
    </AuthLayout>
  );
}

function HomePage() {
  const { user, loading, signOut } = useAuth();
  const { selectedCity, chooseCity } = useCity();
  const navigate = useNavigate();
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  if (loading) {
    return <LoadingState />;
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  if (user.role === 'ADMIN') {
    return <AdminApplicationsPage signOut={signOut} />;
  }

  async function handleSignOut() {
    setError('');
    setSubmitting(true);
    try {
      await signOut();
      navigate('/login');
    } catch (signOutError) {
      setError(signOutError.message);
    } finally {
      setSubmitting(false);
    }
  }

  const descriptions = {
    RIDER: 'Your rider workspace is ready for delivery trips.',
  };

  return (
    <main className="dashboard-page">
      <header className="dashboard-header">
        <Link aria-label="Food Delivery home" className="dashboard-brand" to="/">
          <span className="brand-mark" aria-hidden="true">
            FD
          </span>
          <span>Food Delivery</span>
        </Link>
        <div className="header-actions">
          {user.role === 'CUSTOMER' && (
            <>
              <button className="secondary-button" onClick={() => chooseCity('')} type="button">
                City: {selectedCity} · Change
              </button>
              <Link className="secondary-button button-link" to="/checkout">
                Cart and checkout
              </Link>
              <Link className="secondary-button button-link" to="/orders">
                My orders
              </Link>
            </>
          )}
          <button className="secondary-button" disabled={submitting} onClick={handleSignOut}>
            {submitting ? 'Signing out...' : 'Sign out'}
          </button>
        </div>
      </header>
      {error && (
        <p className="form-error dashboard-error" role="alert">
          {error}
        </p>
      )}
      {user.role === 'CUSTOMER' ? (
        <CatalogPage selectedCity={selectedCity} />
      ) : user.role === 'RESTAURANT' ? (
        <>
          <RestaurantOrdersWorkspace />
          <HistoryPanel role="RESTAURANT" />
          <RestaurantMenuWorkspace />
        </>
      ) : user.role === 'RIDER' ? (
        <RiderWorkspace />
      ) : (
        <section className="welcome-panel">
          <div className="welcome-icon" aria-hidden="true">
            ✓
          </div>
          <p className="eyebrow">You are signed in</p>
          <h1>Welcome, {user.fullName}</h1>
          <p className="intro">{descriptions[user.role]}</p>
          <span className="role-badge">{user.role}</span>
        </section>
      )}
    </main>
  );
}

function RiderWorkspace() {
  const [available, setAvailable] = useState(false);
  const [trips, setTrips] = useState([]);
  const [currentTrip, setCurrentTrip] = useState(null);
  const [loading, setLoading] = useState(true);
  const [updating, setUpdating] = useState(false);
  const [error, setError] = useState('');
  const [actionError, setActionError] = useState('');
  const [completedTrip, setCompletedTrip] = useState(null);
  const loadRequestId = useRef(0);

  const loadTrips = useCallback(async () => {
    const requestId = ++loadRequestId.current;
    setError('');
    try {
      const [availability, availableResponse, currentResponse] = await Promise.all([
        getRiderAvailability(),
        getAvailableTrips(),
        getCurrentRiderTrip(),
      ]);
      if (requestId !== loadRequestId.current) return;
      setAvailable(availability.available);
      setTrips(availableResponse.trips);
      setCurrentTrip(currentResponse.trip);
    } catch {
      if (requestId !== loadRequestId.current) return;
      setError('We couldn’t load your delivery trips. Please try again.');
    } finally {
      if (requestId === loadRequestId.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    const initialLoad = window.setTimeout(loadTrips, 0);
    const interval = window.setInterval(loadTrips, 10000);
    return () => {
      window.clearTimeout(initialLoad);
      window.clearInterval(interval);
    };
  }, [loadTrips]);

  async function runAction(action) {
    setUpdating(true);
    setError('');
    setActionError('');
    try {
      await action();
      await loadTrips();
    } catch (updateError) {
      setActionError(
        updateError instanceof Error && updateError.message
          ? updateError.message
          : 'We couldn’t update this delivery. Refresh and try again.',
      );
    } finally {
      setUpdating(false);
    }
  }

  function deliverNextDrop() {
    const trip = currentTrip;
    const drop = pendingDrop;
    return runAction(async () => {
      const response = await deliverRiderOrder(trip.id, drop.id);
      const remaining = trip.orders.filter(
        (order) => order.status === 'OUT_FOR_DELIVERY' && order.id !== drop.id,
      );
      if (response?.trip?.status === 'COMPLETED' || remaining.length === 0) {
        const delivered = trip.orders.filter(
          (order) => order.status === 'DELIVERED' || order.id === drop.id,
        );
        setCompletedTrip({
          id: trip.id,
          restaurant: trip.restaurant,
          count: delivered.length,
          cash: delivered.reduce((sum, order) => sum + Number(order.grandTotal), 0).toFixed(2),
        });
      }
    });
  }

  const pendingDrop = currentTrip?.orders.find((order) => order.status === 'OUT_FOR_DELIVERY');
  const pickupReady =
    currentTrip?.status === 'ASSIGNED' &&
    currentTrip.orders.some((order) => order.status === 'PREPARING') &&
    currentTrip.orders.every((order) => ['PREPARING', 'CANCELLED'].includes(order.status));

  return (
    <section aria-labelledby="rider-workspace-title" className="rider-workspace">
      <div className="rider-workspace-heading">
        <div>
          <p className="eyebrow">Rider workspace</p>
          <h1 id="rider-workspace-title">Your delivery trips</h1>
          <p className="intro">Go available to see closed trips and deliver orders.</p>
        </div>
        <button
          aria-pressed={available}
          className={available ? 'secondary-button' : 'primary-button'}
          disabled={loading || updating || Boolean(currentTrip)}
          onClick={() => {
            setCompletedTrip(null);
            runAction(() => setRiderAvailability(!available));
          }}
          type="button"
        >
          {available ? 'Go offline' : 'Go available'}
        </button>
      </div>
      {actionError && (
        <div className="rider-feedback" role="alert">
          <p>{actionError}</p>
          <button className="secondary-button" onClick={() => setActionError('')} type="button">
            Dismiss
          </button>
        </div>
      )}
      {completedTrip && (
        <section className="rider-trip-card trip-completion" aria-label="Trip completed">
          <h2>Trip #{completedTrip.id} completed</h2>
          <p>
            {completedTrip.count} {completedTrip.count === 1 ? 'order' : 'orders'} delivered from{' '}
            {completedTrip.restaurant}. Cash collected: ₹{completedTrip.cash}.
          </p>
          <p>Go available when you are ready for another delivery.</p>
        </section>
      )}
      {error && (
        <div className="rider-feedback" role="alert">
          <p>{error}</p>
          <button className="secondary-button" onClick={loadTrips} type="button">
            Try again
          </button>
        </div>
      )}
      {loading ? (
        <LoadingState message="Loading delivery trips..." />
      ) : currentTrip ? (
        <article className="rider-trip-card">
          <header className="rider-trip-header">
            <div>
              <p className="eyebrow">{currentTrip.deliveryType} delivery</p>
              <h2>{currentTrip.restaurant}</h2>
              {currentTrip.restaurantAddress && (
                <p className="restaurant-order-meta">
                  Pickup: {currentTrip.restaurantAddress}
                  {currentTrip.restaurantCity ? `, ${currentTrip.restaurantCity}` : ''}
                </p>
              )}
              <p className="restaurant-order-meta">Trip #{currentTrip.id}</p>
            </div>
            <span className={`order-status status-${currentTrip.status.toLowerCase()}`}>
              {currentTrip.status === 'IN_PROGRESS' ? 'On the way' : 'Assigned'}
            </span>
          </header>
          <ol className="rider-drop-list">
            {currentTrip.orders.map((order, index) => (
              <li className="rider-drop" key={order.id}>
                <span aria-hidden="true" className="rider-drop-number">
                  {index + 1}
                </span>
                <div className="rider-drop-content">
                  <strong>Order {order.orderNumber}</strong>
                  <span>
                    {order.deliveryAddress}, {order.deliveryCity}
                  </span>
                  <small>{order.status.replaceAll('_', ' ')}</small>
                </div>
                <strong>₹{order.grandTotal}</strong>
              </li>
            ))}
          </ol>
          <div className="rider-trip-actions">
            {currentTrip.status === 'ASSIGNED' && (
              <button
                className="primary-button"
                disabled={!pickupReady || updating}
                onClick={() => runAction(() => pickupRiderTrip(currentTrip.id))}
                type="button"
              >
                {pickupReady ? 'Confirm pickup' : 'Waiting for restaurant to prepare all orders'}
              </button>
            )}
            {currentTrip.status === 'IN_PROGRESS' && pendingDrop && (
              <ConfirmAction
                key={pendingDrop.id}
                className="primary-button"
                disabled={updating}
                message={`Confirm delivery of order ${pendingDrop.orderNumber} and collection of ₹${pendingDrop.grandTotal} in cash?`}
                confirmLabel="Confirm delivery and cash"
                onConfirm={deliverNextDrop}
              >
                Deliver next order · collect ₹{pendingDrop.grandTotal}
              </ConfirmAction>
            )}
          </div>
        </article>
      ) : trips.length ? (
        <div className="rider-trip-list">
          {trips.map((trip) => (
            <article className="rider-trip-card" key={trip.id}>
              <header className="rider-trip-header">
                <div>
                  <p className="eyebrow">
                    {trip.deliveryType} delivery ·{' '}
                    {trip.orders.filter((order) => order.status !== 'CANCELLED').length}{' '}
                    {trip.orders.filter((order) => order.status !== 'CANCELLED').length === 1
                      ? 'drop'
                      : 'drops'}
                  </p>
                  <h2>{trip.restaurant}</h2>
                  {trip.restaurantAddress && (
                    <p className="restaurant-order-meta">
                      Pickup: {trip.restaurantAddress}
                      {trip.restaurantCity ? `, ${trip.restaurantCity}` : ''}
                    </p>
                  )}
                </div>
                <button
                  className="primary-button"
                  disabled={!available || updating}
                  onClick={() => runAction(() => acceptRiderTrip(trip.id))}
                  type="button"
                >
                  Accept trip
                </button>
              </header>
              <ul className="rider-trip-preview">
                {trip.orders
                  .filter((order) => order.status !== 'CANCELLED')
                  .map((order) => (
                    <li key={order.id}>
                      <span>
                        {order.deliveryAddress}, {order.deliveryCity}
                      </span>
                      <span>₹{order.grandTotal}</span>
                    </li>
                  ))}
              </ul>
            </article>
          ))}
        </div>
      ) : (
        <div className="restaurant-orders-empty">
          <h2>{available ? 'No trips available right now' : 'You are offline'}</h2>
          <p>
            {available
              ? 'Closed trips will appear here when restaurants have orders ready.'
              : 'Go available when you are ready to accept deliveries.'}
          </p>
        </div>
      )}
      <HistoryPanel role="RIDER" />
    </section>
  );
}

function RestaurantOrdersWorkspace() {
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [actionError, setActionError] = useState('');
  const [updatingId, setUpdatingId] = useState(null);
  const loadRequestId = useRef(0);

  const loadOrders = useCallback(async () => {
    const requestId = ++loadRequestId.current;
    setError('');
    try {
      const response = await getRestaurantOrders();
      if (requestId !== loadRequestId.current) return;
      setOrders(response.orders);
    } catch {
      if (requestId !== loadRequestId.current) return;
      setError('We couldn’t load orders right now. Please try again.');
    } finally {
      if (requestId === loadRequestId.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    const initialLoad = window.setTimeout(loadOrders, 0);
    const interval = window.setInterval(loadOrders, 10000);
    return () => {
      window.clearTimeout(initialLoad);
      window.clearInterval(interval);
    };
  }, [loadOrders]);

  async function changeStatus(orderId, status) {
    setUpdatingId(orderId);
    setError('');
    setActionError('');
    try {
      await updateRestaurantOrderStatus(orderId, status);
      await loadOrders();
    } catch (updateError) {
      setActionError(
        updateError?.message || 'We couldn’t update this order. Please refresh and try again.',
      );
    } finally {
      setUpdatingId(null);
    }
  }

  async function changeTripStatus(tripId, status) {
    setUpdatingId(`trip-${tripId}`);
    setActionError('');
    try {
      await updateRestaurantTripStatus(tripId, status);
      await loadOrders();
    } catch (updateError) {
      setActionError(
        updateError?.message || 'We couldn’t update this batch. Please refresh and try again.',
      );
    } finally {
      setUpdatingId(null);
    }
  }

  return (
    <section aria-labelledby="restaurant-orders-title" className="restaurant-orders-panel">
      <div className="restaurant-orders-heading">
        <div>
          <p className="eyebrow">Restaurant workspace</p>
          <h1 id="restaurant-orders-title">Incoming and active orders</h1>
          <p className="intro">
            Review new orders and keep customers up to date as you prepare them.
          </p>
        </div>
        <button className="secondary-button" disabled={loading} onClick={loadOrders} type="button">
          Refresh orders
        </button>
      </div>
      {actionError && (
        <div className="form-error" role="alert">
          <p>{actionError}</p>
          <button className="secondary-button" onClick={() => setActionError('')} type="button">
            Dismiss
          </button>
        </div>
      )}
      {error && orders.length > 0 && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      {!loading && (
        <RestaurantBatches orders={orders} updatingId={updatingId} onChange={changeTripStatus} />
      )}
      {loading ? (
        <LoadingState message="Loading orders..." />
      ) : error && orders.length === 0 ? (
        <div className="restaurant-orders-empty" role="alert">
          <h2>Orders couldn’t load</h2>
          <p>{error}</p>
          <button className="secondary-button" onClick={loadOrders} type="button">
            Try again
          </button>
        </div>
      ) : orders.length === 0 ? (
        <div className="restaurant-orders-empty">
          <h2>No active orders</h2>
          <p>New orders will appear here when customers check out.</p>
        </div>
      ) : (
        <div className="restaurant-orders-list">
          {orders.map((order) => (
            <article className="restaurant-order-card" key={order.id}>
              <header className="restaurant-order-header">
                <div>
                  <p className="eyebrow">{order.restaurant}</p>
                  <h2>Order {order.orderNumber}</h2>
                  <p className="restaurant-order-meta">
                    {order.deliveryType} · {order.deliveryCity} ·{' '}
                    {new Date(order.placedAt).toLocaleString()}
                  </p>
                </div>
                <span className={`order-status status-${order.status.toLowerCase()}`}>
                  {order.status === 'CANCELLED' ? 'Rejected' : order.status}
                </span>
              </header>
              <ul className="restaurant-order-items">
                {order.items.map((item, index) => (
                  <li key={`${order.id}-${index}`}>
                    <span>
                      {item.quantity} × {item.name}
                    </span>
                    <span>₹{item.lineTotal}</span>
                  </li>
                ))}
              </ul>
              <p className="restaurant-order-address">Deliver to: {order.deliveryAddress}</p>
              <div className="restaurant-order-footer">
                <strong>Total ₹{order.grandTotal} · Cash on delivery</strong>
                <div className="restaurant-order-actions">
                  {order.status === 'PLACED' && (
                    <>
                      <ConfirmAction
                        className="secondary-button reject-button"
                        disabled={updatingId === order.id}
                        message={`Reject order ${order.orderNumber}? The customer’s order will be cancelled.`}
                        confirmLabel="Confirm rejection"
                        onConfirm={() => changeStatus(order.id, 'CANCELLED')}
                      >
                        Reject
                      </ConfirmAction>
                      <button
                        className="primary-button"
                        disabled={updatingId === order.id}
                        onClick={() => changeStatus(order.id, 'ACCEPTED')}
                        type="button"
                      >
                        Accept order
                      </button>
                    </>
                  )}
                  {order.status === 'ACCEPTED' && (
                    <button
                      className="primary-button"
                      disabled={updatingId === order.id}
                      onClick={() => changeStatus(order.id, 'PREPARING')}
                      type="button"
                    >
                      Start preparing
                    </button>
                  )}
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}

function RestaurantMenuWorkspace() {
  const [restaurants, setRestaurants] = useState([]);
  const [restaurantId, setRestaurantId] = useState('');
  const [prices, setPrices] = useState({});
  const savedPrices = useRef({});
  const [editingItem, setEditingItem] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [saving, setSaving] = useState(false);

  const loadMenus = useCallback(async (savedItemId = null) => {
    setError('');
    try {
      const response = await getRestaurantMenus();
      setRestaurants(response.restaurants);
      const previous = savedPrices.current;
      const items = response.restaurants.flatMap((restaurant) => restaurant.items);
      setPrices((current) =>
        Object.fromEntries(
          items.map((item) => {
            const hasDraft =
              item.id !== savedItemId &&
              current[item.id] !== undefined &&
              previous[item.id] !== undefined &&
              String(current[item.id]) !== String(previous[item.id]);
            return [item.id, hasDraft ? current[item.id] : item.price];
          }),
        ),
      );
      savedPrices.current = Object.fromEntries(items.map((item) => [item.id, item.price]));
      setRestaurantId((current) => current || String(response.restaurants[0]?.id || ''));
    } catch {
      setError('We couldn’t load your menu. Please try again.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const initialLoad = window.setTimeout(loadMenus, 0);
    return () => window.clearTimeout(initialLoad);
  }, [loadMenus]);

  async function addMenuItem(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const formData = new FormData(form);
    setSaving(true);
    setError('');
    setNotice('');
    try {
      await createRestaurantMenuItem(Number(restaurantId), {
        name: String(formData.get('name')).trim(),
        description: String(formData.get('description')).trim(),
        price: String(formData.get('price')),
      });
      form.reset();
      setNotice('Menu item added.');
      await loadMenus();
    } catch (saveError) {
      setError(
        saveError instanceof Error ? saveError.message : 'The menu item could not be added.',
      );
    } finally {
      setSaving(false);
    }
  }

  async function savePrice(menuItemId) {
    setSaving(true);
    setError('');
    setNotice('');
    try {
      await updateRestaurantMenuItemPrice(menuItemId, prices[menuItemId]);
      setNotice('Menu price updated.');
      await loadMenus(menuItemId);
    } catch (saveError) {
      setError(
        saveError instanceof Error ? saveError.message : 'The menu price could not be updated.',
      );
    } finally {
      setSaving(false);
    }
  }

  async function changeMenuItem(action, successMessage, closeEditorFor = null) {
    setSaving(true);
    setError('');
    setNotice('');
    try {
      await action();
      setNotice(successMessage);
      if (closeEditorFor !== null) {
        setEditingItem((current) => (current?.id === closeEditorFor ? null : current));
      }
      await loadMenus();
    } catch (saveError) {
      setError(
        saveError instanceof Error ? saveError.message : 'We couldn’t update this menu item.',
      );
    } finally {
      setSaving(false);
    }
  }

  function saveItemDetails(event) {
    event.preventDefault();
    changeMenuItem(
      () =>
        updateRestaurantMenuItem(editingItem.id, {
          name: editingItem.name.trim(),
          description: editingItem.description.trim(),
        }),
      'Menu item updated.',
      editingItem.id,
    );
  }

  return (
    <section aria-labelledby="restaurant-menu-title" className="restaurant-menu-workspace">
      <div className="restaurant-menu-heading">
        <div>
          <p className="eyebrow">Manage your menu</p>
          <h2 id="restaurant-menu-title">Menu items and prices</h2>
        </div>
        <button className="secondary-button" disabled={loading} onClick={loadMenus} type="button">
          Refresh menu
        </button>
      </div>
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      {notice && (
        <p className="restaurant-menu-notice" role="status">
          {notice}
        </p>
      )}
      {loading ? (
        <LoadingState message="Loading menu..." />
      ) : (
        <>
          <form className="restaurant-menu-add-form" onSubmit={addMenuItem}>
            <h3>Add a menu item</h3>
            <label>
              Restaurant
              <select
                onChange={(event) => setRestaurantId(event.target.value)}
                required
                value={restaurantId}
              >
                {restaurants.map((restaurant) => (
                  <option key={restaurant.id} value={restaurant.id}>
                    {restaurant.name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Item name
              <input maxLength="150" name="name" required />
            </label>
            <label>
              Description
              <input maxLength="500" name="description" />
            </label>
            <label>
              Price (₹)
              <input max="99999999.99" min="0" name="price" required step="0.01" type="number" />
            </label>
            <button className="primary-button" disabled={saving || !restaurantId} type="submit">
              {saving ? 'Saving…' : 'Add item'}
            </button>
          </form>
          {restaurants.map((restaurant) => (
            <article className="restaurant-menu-card" key={restaurant.id}>
              <div className="restaurant-menu-card-heading">
                <h3>{restaurant.name}</h3>
                <span className="restaurant-menu-count">
                  {restaurant.items.length} {restaurant.items.length === 1 ? 'item' : 'items'}
                </span>
              </div>
              {restaurant.items.length === 0 ? (
                <p className="restaurant-menu-empty">No items yet. Add the first item above.</p>
              ) : (
                <ul className="restaurant-managed-menu">
                  {restaurant.items.map((item) => (
                    <li key={item.id}>
                      <div className="restaurant-managed-menu-details">
                        <strong>{item.name}</strong>
                        {item.description && <span>{item.description}</span>}
                        {item.available === false && (
                          <span className="unavailable-label">Currently unavailable</span>
                        )}
                        {editingItem?.id === item.id && (
                          <form className="menu-item-edit-form" onSubmit={saveItemDetails}>
                            <label>
                              Item name
                              <input
                                maxLength="150"
                                required
                                value={editingItem.name}
                                onChange={(event) =>
                                  setEditingItem({ ...editingItem, name: event.target.value })
                                }
                              />
                            </label>
                            <label>
                              Description
                              <input
                                maxLength="500"
                                value={editingItem.description}
                                onChange={(event) =>
                                  setEditingItem({
                                    ...editingItem,
                                    description: event.target.value,
                                  })
                                }
                              />
                            </label>
                            <div className="inline-actions">
                              <button className="primary-button" disabled={saving} type="submit">
                                Save details
                              </button>
                              <button
                                className="secondary-button"
                                disabled={saving}
                                onClick={() => setEditingItem(null)}
                                type="button"
                              >
                                Cancel editing
                              </button>
                            </div>
                          </form>
                        )}
                        <div className="inline-actions menu-item-actions">
                          <button
                            className="secondary-button"
                            disabled={saving}
                            aria-label={`${item.available === false ? 'Mark available' : 'Mark sold out'}: ${item.name}`}
                            onClick={() =>
                              changeMenuItem(
                                () =>
                                  updateRestaurantMenuItem(item.id, {
                                    available: item.available === false,
                                  }),
                                item.available === false
                                  ? 'Menu item marked available.'
                                  : 'Menu item marked sold out.',
                              )
                            }
                            type="button"
                          >
                            {item.available === false ? 'Mark available' : 'Mark sold out'}
                          </button>
                          <button
                            className="secondary-button"
                            disabled={saving}
                            aria-label={`Edit details: ${item.name}`}
                            onClick={() =>
                              setEditingItem({
                                id: item.id,
                                name: item.name,
                                description: item.description || '',
                              })
                            }
                            type="button"
                          >
                            Edit details
                          </button>
                          <ConfirmAction
                            className="secondary-button reject-button"
                            disabled={saving}
                            ariaLabel={`Remove: ${item.name}`}
                            message={`Remove ${item.name} from the menu?`}
                            confirmLabel="Remove item"
                            onConfirm={() =>
                              changeMenuItem(
                                () => deleteRestaurantMenuItem(item.id),
                                'Menu item removed.',
                                item.id,
                              )
                            }
                          >
                            Remove
                          </ConfirmAction>
                        </div>
                      </div>
                      <div className="restaurant-menu-price-editor">
                        <label htmlFor={`menu-price-${item.id}`}>Price</label>
                        <div className="restaurant-menu-price-input">
                          <span aria-hidden="true">₹</span>
                          <input
                            id={`menu-price-${item.id}`}
                            max="99999999.99"
                            min="0"
                            onChange={(event) =>
                              setPrices((current) => ({
                                ...current,
                                [item.id]: event.target.value,
                              }))
                            }
                            step="0.01"
                            type="number"
                            value={prices[item.id] ?? item.price}
                          />
                        </div>
                      </div>
                      <button
                        aria-label={`Save price: ${item.name}`}
                        className="secondary-button save-menu-price-button"
                        disabled={saving || String(prices[item.id] ?? item.price) === item.price}
                        onClick={() => savePrice(item.id)}
                        type="button"
                      >
                        Save price
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </article>
          ))}
        </>
      )}
    </section>
  );
}

function sameCity(address, restaurant) {
  const normalize = (value) =>
    String(value || '')
      .trim()
      .toLowerCase();
  if (normalize(address.city) !== normalize(restaurant.city)) return false;
  if (address.stateProvince && restaurant.stateProvince) {
    return normalize(address.stateProvince) === normalize(restaurant.stateProvince);
  }
  return true;
}

const EMPTY_ADDRESS_FORM = { label: '', addressText: '', city: '', stateProvince: '' };

function CheckoutPage() {
  const { user, loading: sessionLoading } = useAuth();
  const { selectedCity } = useCity();
  const navigate = useNavigate();
  const [cart, setCart] = useState(null);
  const [addresses, setAddresses] = useState([]);
  const [addressId, setAddressId] = useState('');
  const [deliveryType, setDeliveryType] = useState('EXPRESS');
  const [form, setForm] = useState({ label: '', addressText: '', stateProvince: '' });
  const [location, setLocation] = useState(null);
  const [isAddressFormOpen, setIsAddressFormOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [order, setOrder] = useState(null);
  const [configuration, setConfiguration] = useState(null);
  const [loadError, setLoadError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);
  const [editingAddressId, setEditingAddressId] = useState(null);
  const [priceNotice, setPriceNotice] = useState('');
  const [batchPreview, setBatchPreview] = useState(null);
  const [placingOrder, setPlacingOrder] = useState(false);
  const cartUpdateRef = useRef(false);
  const maxItemQuantity = configuration?.maxItemQuantity ?? 99;
  const deliveryFees = configuration?.deliveryFees ?? { EXPRESS: '40.00', SAVER: '20.00' };

  useEffect(() => {
    if (user?.role !== 'CUSTOMER') return undefined;

    let active = true;
    Promise.all([getCustomerCart(), getCustomerAddresses()])
      .then(([cartResponse, addressResponse]) => {
        if (!active) return;
        setCart(cartResponse.cart);
        setConfiguration(cartResponse.configuration || cartResponse.cart?.configuration || null);
        setAddresses(addressResponse.addresses);
        setLoadError('');
        setAddressId((current) => {
          if (current && addressResponse.addresses.some((a) => String(a.id) === current)) {
            return current;
          }
          const restaurant = cartResponse.cart?.restaurant;
          const matching = restaurant
            ? addressResponse.addresses.filter((address) => sameCity(address, restaurant))
            : addressResponse.addresses;
          const candidates = matching.length > 0 ? matching : addressResponse.addresses;
          return String(
            candidates.find((address) => address.isDefault)?.id || candidates[0]?.id || '',
          );
        });
      })
      .catch((failure) => {
        if (active) setLoadError(failure.message || 'We couldn’t load your checkout.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [user, reloadKey]);

  const selectedAddress = addresses.find((address) => String(address.id) === String(addressId));
  const cityMismatch = Boolean(
    cart && selectedAddress && cart.restaurant.city && !sameCity(selectedAddress, cart.restaurant),
  );
  const hasUnavailableItems = Boolean(cart?.items.some((item) => item.available === false));
  const cartId = cart?.restaurant?.id;
  const editingAddress = addresses.find((address) => address.id === editingAddressId);
  const editingLocationChanged = Boolean(
    editingAddress &&
    (form.addressText.trim() !== editingAddress.addressText ||
      (form.city || '').trim() !== editingAddress.city ||
      form.stateProvince.trim() !== (editingAddress.stateProvince || '')),
  );

  useEffect(() => {
    if (user?.role !== 'CUSTOMER' || !cartId || !addressId || cityMismatch) return undefined;
    let active = true;
    const timer = window.setTimeout(() => {
      checkDeliveryBatch(Number(addressId))
        .then((response) => {
          if (active) setBatchPreview({ addressId, data: response });
        })
        .catch(() => {
          if (active) setBatchPreview({ addressId, error: true });
        });
    }, 0);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [user, cartId, addressId, cityMismatch, selectedAddress]);

  if (sessionLoading) return <LoadingState />;
  if (!user) return <Navigate to="/login" replace />;
  if (user.role !== 'CUSTOMER') return <Navigate to="/" replace />;

  function captureLocation() {
    setError('');
    if (!navigator.geolocation) {
      setError('This browser cannot capture a delivery location.');
      return;
    }
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => setLocation({ latitude: coords.latitude, longitude: coords.longitude }),
      () =>
        setError(
          'Location access is needed to save a delivery address. Allow location access and try again.',
        ),
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 },
    );
  }

  function closeAddressForm() {
    setIsAddressFormOpen(false);
    setEditingAddressId(null);
    setForm(EMPTY_ADDRESS_FORM);
    setLocation(null);
  }

  function openNewAddress() {
    setEditingAddressId(null);
    setForm({
      ...EMPTY_ADDRESS_FORM,
      city: cart?.restaurant?.city || selectedCity,
      stateProvince: cart?.restaurant?.stateProvince || '',
    });
    setLocation(null);
    setIsAddressFormOpen(true);
  }

  function editAddress(address) {
    setEditingAddressId(address.id);
    setForm({
      label: address.label,
      addressText: address.addressText,
      city: address.city,
      stateProvince: address.stateProvince || '',
    });
    setLocation(null);
    setIsAddressFormOpen(true);
    setError('');
  }

  async function refreshAddresses(preferredId) {
    const response = await getCustomerAddresses();
    setAddresses(response.addresses);
    const preferred = response.addresses.find(
      (address) => String(address.id) === String(preferredId),
    );
    setAddressId(
      String(
        preferred?.id ||
          response.addresses.find((address) => address.isDefault)?.id ||
          response.addresses[0]?.id ||
          '',
      ),
    );
  }

  async function saveAddress(event) {
    event.preventDefault();
    const editing = addresses.find((address) => address.id === editingAddressId);
    const locationChanged =
      editing &&
      (form.addressText.trim() !== editing.addressText ||
        form.city.trim() !== editing.city ||
        form.stateProvince.trim() !== (editing.stateProvince || ''));
    if (!location && (!editing || locationChanged)) {
      setError('Capture your delivery location before saving the address.');
      return;
    }
    setBusy(true);
    try {
      const payload = {
        ...form,
        city: form.city || cart?.restaurant?.city || selectedCity,
        ...(location || {}),
        isDefault: editing ? Boolean(editing.isDefault) : addresses.length === 0,
      };
      const response = editing
        ? await updateCustomerAddress(editing.id, payload)
        : await createCustomerAddress(payload);
      setAddresses((current) =>
        editing
          ? current.map((address) => (address.id === editing.id ? response.address : address))
          : [...current, response.address],
      );
      setAddressId(String(response.address.id));
      closeAddressForm();
      setError('');
    } catch (saveError) {
      setError(saveError.message);
    } finally {
      setBusy(false);
    }
  }

  async function removeAddress(address) {
    setBusy(true);
    setError('');
    try {
      await deleteCustomerAddress(address.id);
      await refreshAddresses(null);
      if (editingAddressId === address.id) closeAddressForm();
    } catch (removeError) {
      setError(removeError.message);
    } finally {
      setBusy(false);
    }
  }

  async function makeDefaultAddress(address) {
    setBusy(true);
    setError('');
    try {
      await updateCustomerAddress(address.id, {
        label: address.label,
        addressText: address.addressText,
        city: address.city,
        stateProvince: address.stateProvince,
        isDefault: true,
      });
      await refreshAddresses(address.id);
    } catch (defaultError) {
      setError(defaultError.message);
    } finally {
      setBusy(false);
    }
  }

  async function checkout() {
    setBusy(true);
    setPlacingOrder(true);
    setError('');
    setPriceNotice('');
    try {
      const expectedTotal = (Number(cart.subtotal) + fee).toFixed(2);
      const response = await placeCustomerOrder(Number(addressId), deliveryType, expectedTotal);
      setOrder(response.order);
      setCart(null);
    } catch (checkoutError) {
      setError(checkoutError.message);
      if (checkoutError?.status === 409) {
        try {
          const refreshed = await getCustomerCart();
          if (refreshed.configuration) setConfiguration(refreshed.configuration);
          if (refreshed.cart) {
            const oldTotal = Number(cart.subtotal) + fee;
            const newFees = refreshed.configuration?.deliveryFees || deliveryFees;
            const newTotal = Number(refreshed.cart.subtotal) + Number(newFees[deliveryType]);
            if (Math.abs(oldTotal - newTotal) >= 0.005) {
              setPriceNotice(
                `The total changed from ₹${oldTotal.toFixed(2)} to ₹${newTotal.toFixed(2)}. Review the updated total and place your order again.`,
              );
            }
          }
          setCart(refreshed.cart);
        } catch {
          // Keep the original checkout error visible.
        }
      }
    } finally {
      setBusy(false);
      setPlacingOrder(false);
    }
  }

  async function clearCart() {
    setBusy(true);
    setError('');
    try {
      await clearCustomerCart();
      setCart(null);
      setAddressId('');
    } catch (clearError) {
      setError(clearError.message);
    } finally {
      setBusy(false);
    }
  }

  const fee = Number(deliveryFees[deliveryType]);
  async function changeCartItem(menuItemId, quantity) {
    if (cartUpdateRef.current) return;
    cartUpdateRef.current = true;
    setBusy(true);
    setError('');
    try {
      const response =
        quantity === 0
          ? await removeCartItem(menuItemId)
          : await updateCartItem(menuItemId, quantity);
      setCart(response.cart);
    } catch (updateError) {
      setError(updateError.message);
    } finally {
      cartUpdateRef.current = false;
      setBusy(false);
    }
  }
  return (
    <main className="dashboard-page">
      <header className="dashboard-header">
        <Link aria-label="Food Delivery home" className="dashboard-brand" to="/">
          <span className="brand-mark" aria-hidden="true">
            FD
          </span>
          <span>Food Delivery</span>
        </Link>
        <Link className="secondary-button button-link" to="/">
          Continue browsing
        </Link>
      </header>
      <section className="checkout-panel">
        <p className="eyebrow">Your order</p>
        <h1>Cart and checkout</h1>
        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
        {loading ? (
          <p role="status">Loading your cart...</p>
        ) : order ? (
          <div className="order-confirmation">
            <h2>Order placed</h2>
            <p>
              Order {order.orderNumber} at {order.restaurant}
            </p>
            <p>
              {order.deliveryType} · ₹{order.grandTotal} · Cash on delivery
            </p>
            <p>Status: {order.status}</p>
            <EstimatedDelivery order={order} />
            <Link className="primary-button button-link" to={`/orders/${order.id}`}>
              Track this order
            </Link>
            <button className="primary-button" onClick={() => navigate('/')}>
              Back to restaurants
            </button>
          </div>
        ) : loadError ? (
          <div className="restaurant-orders-empty">
            <h2>Checkout couldn’t load</h2>
            <p className="form-error" role="alert">
              {loadError}
            </p>
            <button
              className="secondary-button"
              onClick={() => {
                setLoading(true);
                setLoadError('');
                setReloadKey((key) => key + 1);
              }}
              type="button"
            >
              Try again
            </button>
          </div>
        ) : !cart ? (
          <p className="empty-state">
            Your cart is empty. Choose items from a restaurant menu to get started.
          </p>
        ) : (
          <>
            <div className="restaurant-orders-heading">
              <h2>{cart.restaurant.name}</h2>
              <ConfirmAction
                confirmLabel="Yes, clear cart"
                disabled={busy}
                message="Remove all items from your cart?"
                onConfirm={clearCart}
              >
                Clear cart
              </ConfirmAction>
            </div>
            <div className="checkout-cart-items">
              {cart.items.map((item) => (
                <div className="checkout-cart-item" key={item.menuItemId}>
                  <div>
                    <strong>{item.name}</strong>
                    <span>₹{item.price} each</span>
                    {item.available === false && (
                      <>
                        <span className="unavailable-label">Currently unavailable</span>
                        <button
                          aria-label={`Remove ${item.name} from cart`}
                          className="secondary-button"
                          disabled={busy}
                          onClick={() => changeCartItem(item.menuItemId, 0)}
                          type="button"
                        >
                          Remove item
                        </button>
                      </>
                    )}
                  </div>
                  <div className="quantity-control" aria-label={`${item.name} quantity`}>
                    <button
                      aria-label={`Decrease ${item.name} quantity`}
                      disabled={busy}
                      onClick={() => changeCartItem(item.menuItemId, item.quantity - 1)}
                      type="button"
                    >
                      −
                    </button>
                    <span aria-live="polite">{item.quantity}</span>
                    <button
                      aria-label={`Increase ${item.name} quantity`}
                      disabled={
                        busy || item.quantity >= maxItemQuantity || item.available === false
                      }
                      onClick={() => changeCartItem(item.menuItemId, item.quantity + 1)}
                      type="button"
                    >
                      +
                    </button>
                  </div>
                </div>
              ))}
            </div>
            <fieldset className="delivery-choice">
              <legend>Delivery speed</legend>
              <label>
                <input
                  checked={deliveryType === 'EXPRESS'}
                  onChange={() => setDeliveryType('EXPRESS')}
                  type="radio"
                  value="EXPRESS"
                />{' '}
                Express · ₹{Number(deliveryFees.EXPRESS).toFixed(2)}
              </label>
              <label>
                <input
                  checked={deliveryType === 'SAVER'}
                  onChange={() => setDeliveryType('SAVER')}
                  type="radio"
                  value="SAVER"
                />{' '}
                Saver · ₹{Number(deliveryFees.SAVER).toFixed(2)}
              </label>
            </fieldset>
            {hasUnavailableItems && (
              <p className="form-error" role="alert">
                Some items are no longer available. Remove them before placing your order.
              </p>
            )}
            {priceNotice && (
              <p className="checkout-notice" role="status">
                {priceNotice}
              </p>
            )}
            <DeliveryPreview
              deliveryType={deliveryType}
              preview={!cityMismatch && batchPreview?.addressId === addressId ? batchPreview : null}
              estimates={configuration?.deliveryEstimates}
            />
            <h2>Delivery address</h2>
            {addresses.length > 0 && (
              <label className="checkout-address-select">
                Saved address
                <select
                  aria-label="Saved address"
                  disabled={busy || isAddressFormOpen}
                  onChange={(event) => setAddressId(event.target.value)}
                  value={addressId}
                >
                  {addresses.map((address) => (
                    <option key={address.id} value={address.id}>
                      {address.label}: {address.addressText}, {address.city}
                    </option>
                  ))}
                </select>
              </label>
            )}
            {cityMismatch && (
              <p className="form-error" role="alert">
                This restaurant only delivers within {cart.restaurant.city}. Choose or add a
                delivery address in that city.
              </p>
            )}
            <div className="address-actions">
              <button
                className="secondary-button"
                disabled={busy}
                onClick={isAddressFormOpen ? closeAddressForm : openNewAddress}
                type="button"
              >
                {isAddressFormOpen
                  ? editingAddressId !== null
                    ? 'Cancel editing address'
                    : 'Cancel adding address'
                  : 'Add address'}
              </button>
              {selectedAddress && !isAddressFormOpen && (
                <>
                  <button
                    aria-label={`Edit ${selectedAddress.label} address`}
                    className="secondary-button"
                    disabled={busy}
                    onClick={() => editAddress(selectedAddress)}
                    type="button"
                  >
                    Edit address
                  </button>
                  {selectedAddress.isDefault ? (
                    <span className="field-hint">Default address</span>
                  ) : (
                    <button
                      className="secondary-button"
                      disabled={busy}
                      onClick={() => makeDefaultAddress(selectedAddress)}
                      type="button"
                    >
                      Set as default
                    </button>
                  )}
                  <ConfirmAction
                    ariaLabel={`Delete ${selectedAddress.label} address`}
                    className="secondary-button reject-button"
                    confirmLabel="Yes, delete address"
                    disabled={busy}
                    key={selectedAddress.id}
                    message={`Delete the ${selectedAddress.label} address?`}
                    onConfirm={() => removeAddress(selectedAddress)}
                  >
                    Delete address
                  </ConfirmAction>
                </>
              )}
              {addresses.length === 0 && (
                <p className="field-hint">Add a delivery address to place your order.</p>
              )}
            </div>
            {isAddressFormOpen && (
              <form className="address-form" onSubmit={saveAddress}>
                <h3>
                  {editingAddressId !== null ? 'Edit delivery address' : 'Add a delivery address'}
                </h3>
                <label htmlFor="address-label">Label</label>
                <input
                  id="address-label"
                  maxLength="50"
                  onChange={(event) => setForm({ ...form, label: event.target.value })}
                  placeholder="Home"
                  required
                  value={form.label}
                />
                <label htmlFor="address-text">Street address</label>
                <input
                  id="address-text"
                  maxLength="500"
                  onChange={(event) => setForm({ ...form, addressText: event.target.value })}
                  required
                  value={form.addressText}
                />
                <label htmlFor="address-city">City</label>
                <input
                  autoComplete="address-level2"
                  id="address-city"
                  maxLength="100"
                  onChange={(event) => setForm({ ...form, city: event.target.value })}
                  required
                  value={form.city || ''}
                />
                <label htmlFor="address-state">State / province</label>
                <input
                  id="address-state"
                  maxLength="100"
                  onChange={(event) => setForm({ ...form, stateProvince: event.target.value })}
                  required
                  value={form.stateProvince}
                />
                {editingAddressId !== null && !location && (
                  <p className="field-hint">
                    {editingLocationChanged
                      ? 'Capture a new delivery location because the address changed.'
                      : 'Your previously saved delivery location will be kept unless you capture a new one.'}
                  </p>
                )}
                <button
                  className="secondary-button"
                  disabled={busy}
                  onClick={captureLocation}
                  type="button"
                >
                  {location ? 'Delivery location captured' : 'Use my delivery location'}
                </button>
                <button
                  className="secondary-button"
                  disabled={
                    busy || (!location && (editingAddressId === null || editingLocationChanged))
                  }
                  type="submit"
                >
                  {busy ? 'Saving address...' : 'Save address'}
                </button>
              </form>
            )}
            <div className="checkout-total">
              <p>
                Subtotal <strong>₹{cart.subtotal}</strong>
              </p>
              <p>
                Delivery fee <strong>₹{fee.toFixed(2)}</strong>
              </p>
              <p className="grand-total">
                Total <strong>₹{(Number(cart.subtotal) + fee).toFixed(2)}</strong>
              </p>
              <button
                className="primary-button"
                disabled={
                  busy ||
                  !selectedAddress ||
                  cityMismatch ||
                  hasUnavailableItems ||
                  cart.items.length === 0 ||
                  isAddressFormOpen
                }
                onClick={checkout}
                type="button"
              >
                {placingOrder ? 'Placing order...' : 'Place COD order'}
              </button>
            </div>
          </>
        )}
      </section>
    </main>
  );
}

const CUSTOMER_ORDERS_PAGE_SIZE = 20;

function CustomerOrdersPage() {
  const { orderId } = useParams();
  const { user, loading: sessionLoading } = useAuth();
  const [orders, setOrders] = useState([]);
  const [order, setOrder] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [now, setNow] = useState(0);
  const [loadedView, setLoadedView] = useState(null);
  const [orderOffset, setOrderOffset] = useState(0);
  const [hasMoreOrders, setHasMoreOrders] = useState(false);
  const [cancelError, setCancelError] = useState('');
  const loadRequestId = useRef(0);
  const currentView = orderId || `list-${orderOffset}`;

  const load = useCallback(async () => {
    const requestId = ++loadRequestId.current;
    setError('');
    try {
      if (orderId) {
        const response = await getCustomerOrder(orderId);
        if (requestId !== loadRequestId.current) return;
        setOrder(response.order);
      } else {
        const response = await getCustomerOrders({
          limit: CUSTOMER_ORDERS_PAGE_SIZE,
          offset: orderOffset,
        });
        if (requestId !== loadRequestId.current) return;
        setOrders(response.orders);
        setHasMoreOrders(Boolean(response.pagination?.hasMore));
      }
      setLoadedView(orderId || `list-${orderOffset}`);
    } catch {
      if (requestId !== loadRequestId.current) return;
      setError(
        orderId
          ? 'We couldn’t load this order. It may not belong to your account.'
          : 'We couldn’t load your orders right now.',
      );
    } finally {
      if (requestId === loadRequestId.current) setLoading(false);
    }
  }, [orderId, orderOffset]);

  useEffect(() => {
    const initialLoad = window.setTimeout(() => {
      setLoading(true);
      load();
    }, 0);
    const interval = window.setInterval(load, orderId ? 7000 : 15000);
    return () => {
      window.clearTimeout(initialLoad);
      window.clearInterval(interval);
    };
  }, [load, orderId]);

  useEffect(() => {
    const initialTick = window.setTimeout(() => setNow(Date.now()), 0);
    const interval = window.setInterval(() => setNow(Date.now()), 1000);
    return () => {
      window.clearTimeout(initialTick);
      window.clearInterval(interval);
    };
  }, []);

  if (sessionLoading) return <LoadingState />;
  if (!user) return <Navigate to="/login" replace />;
  if (user.role !== 'CUSTOMER') return <Navigate to="/" replace />;

  async function cancelOrder() {
    if (!order) return;
    setBusy(true);
    setCancelError('');
    try {
      await cancelCustomerOrder(order.id);
      await load();
    } catch {
      setCancelError('This order can no longer be cancelled. Refresh its status and try again.');
    } finally {
      setBusy(false);
    }
  }

  function changeOrderPage(nextOffset) {
    setLoading(true);
    setError('');
    setOrderOffset(nextOffset);
  }

  function tripCountdown() {
    if (!order?.trip || order.trip.status !== 'OPEN') return null;
    const remainingSeconds = Math.max(
      0,
      Math.ceil((new Date(order.trip.closesAt).getTime() - now) / 1000),
    );
    return `${Math.floor(remainingSeconds / 60)}:${String(remainingSeconds % 60).padStart(2, '0')}`;
  }

  return (
    <main className="dashboard-page">
      <header className="dashboard-header">
        <Link aria-label="Food Delivery home" className="dashboard-brand" to="/">
          <span className="brand-mark" aria-hidden="true">
            FD
          </span>
          <span>Food Delivery</span>
        </Link>
        <div className="header-actions">
          <Link className="secondary-button button-link" to="/orders">
            My orders
          </Link>
          <Link className="secondary-button button-link" to="/">
            Back to restaurants
          </Link>
        </div>
      </header>
      <section className="customer-orders-panel">
        <p className="eyebrow">Your order</p>
        <h1>{orderId ? 'Order tracking' : 'My orders'}</h1>
        <button className="secondary-button" onClick={load} type="button">
          Refresh {orderId ? 'order' : 'orders'}
        </button>
        {error && (
          <>
            <p className="form-error" role="alert">
              {error}
            </p>
            {!loading && loadedView === currentView && (
              <button className="secondary-button" onClick={load} type="button">
                Try again
              </button>
            )}
          </>
        )}
        {orderId && cancelError && (
          <p className="form-error" role="alert">
            {cancelError}
          </p>
        )}
        {loading ? (
          <LoadingState message="Loading orders..." />
        ) : error && loadedView !== currentView ? (
          <div className="restaurant-orders-empty">
            <h2>Orders couldn’t load</h2>
            <button className="secondary-button" onClick={load} type="button">
              Try again
            </button>
          </div>
        ) : orderId ? (
          order ? (
            <article className="customer-order-card">
              <header className="customer-order-heading">
                <div>
                  <p className="eyebrow">
                    {order.restaurant} · {order.deliveryType}
                  </p>
                  <h2>Order {order.orderNumber}</h2>
                  <p className="restaurant-order-meta">
                    Placed {new Date(order.placedAt).toLocaleString()}
                  </p>
                </div>
                <span className={`order-status status-${order.status.toLowerCase()}`}>
                  {order.status.replaceAll('_', ' ')}
                </span>
              </header>
              <EstimatedDelivery order={order} />
              <ol aria-label="Order status history" className="customer-order-timeline">
                {order.history.map((entry, index) => (
                  <li key={`${entry.changedAt}-${index}`}>
                    <span aria-hidden="true" className="timeline-marker" />
                    <div>
                      <strong>{entry.status.replaceAll('_', ' ')}</strong>
                      <time dateTime={entry.changedAt}>
                        {new Date(entry.changedAt).toLocaleString()}
                      </time>
                      {entry.note && <p>{entry.note}</p>}
                    </div>
                  </li>
                ))}
              </ol>
              {order.deliveryType === 'SAVER' && order.trip && (
                <section className="customer-trip-summary" aria-label="Saver trip status">
                  <div>
                    <p className="eyebrow">Saver trip</p>
                    <strong>{order.trip.status.replaceAll('_', ' ')}</strong>
                  </div>
                  <div>
                    <span>Orders in trip</span>
                    <strong>{order.trip.orderCount} of 4</strong>
                  </div>
                  {tripCountdown() !== null && (
                    <div>
                      <span>Batch closes in</span>
                      <strong aria-live="off">{tripCountdown()}</strong>
                    </div>
                  )}
                </section>
              )}
              <div className="customer-order-info">
                <div>
                  <h3>Delivery address</h3>
                  <p>
                    {order.deliveryAddress}, {order.deliveryCity}
                  </p>
                </div>
                <div>
                  <h3>Payment</h3>
                  <p>
                    {order.paymentMethod} · {order.paymentStatus}
                  </p>
                </div>
              </div>
              <ul className="customer-order-items">
                {order.items.map((item, index) => (
                  <li key={`${item.name}-${index}`}>
                    <span>
                      {item.quantity} × {item.name}
                    </span>
                    <strong>₹{item.lineTotal}</strong>
                  </li>
                ))}
              </ul>
              <p className="customer-order-total">
                Total <strong>₹{order.grandTotal}</strong>
              </p>
              {order.status === 'DELIVERED' && (
                <CustomerOrderReviewForm
                  key={order.id}
                  onSubmitted={load}
                  orderId={order.id}
                  review={order.review}
                />
              )}
              <div className="customer-order-actions">
                <Link className="secondary-button button-link" to="/orders">
                  All orders
                </Link>
                {order.cancellationAllowed && (
                  <ConfirmAction
                    className="secondary-button reject-button"
                    confirmLabel="Yes, cancel order"
                    disabled={busy}
                    key={order.id}
                    message="Cancel this order? This cannot be undone."
                    onConfirm={cancelOrder}
                  >
                    {busy ? 'Cancelling...' : 'Cancel order'}
                  </ConfirmAction>
                )}
              </div>
            </article>
          ) : (
            <div className="restaurant-orders-empty">
              <h2>Order not found</h2>
            </div>
          )
        ) : orders.length ? (
          <div className="customer-orders-list">
            {orders.map((entry) => (
              <Link className="customer-order-list-card" key={entry.id} to={`/orders/${entry.id}`}>
                <span className="customer-order-list-icon" aria-hidden="true">
                  ↗
                </span>
                <span className="customer-order-list-main">
                  <strong>{entry.restaurant}</strong>
                  <small>
                    Order {entry.orderNumber} · {entry.deliveryType}
                  </small>
                  {entry.placedAt && <small>{new Date(entry.placedAt).toLocaleString()}</small>}
                </span>
                <span className={`order-status status-${entry.status.toLowerCase()}`}>
                  {entry.status.replaceAll('_', ' ')}
                </span>
                <strong>₹{entry.grandTotal}</strong>
              </Link>
            ))}
          </div>
        ) : (
          <div className="restaurant-orders-empty">
            <h2>{orderOffset > 0 ? 'No more orders' : 'No orders yet'}</h2>
            <p>Your orders will appear here after checkout.</p>
            <Link className="primary-button button-link" to="/">
              Explore restaurants
            </Link>
          </div>
        )}
        {!orderId &&
          !loading &&
          loadedView === currentView &&
          (orderOffset > 0 || hasMoreOrders) && (
            <nav className="pagination-controls" aria-label="Order history pages">
              <button
                className="secondary-button"
                disabled={orderOffset === 0}
                onClick={() =>
                  changeOrderPage(Math.max(0, orderOffset - CUSTOMER_ORDERS_PAGE_SIZE))
                }
                type="button"
              >
                Newer orders
              </button>
              <span>Page {Math.floor(orderOffset / CUSTOMER_ORDERS_PAGE_SIZE) + 1}</span>
              <button
                className="secondary-button"
                disabled={!hasMoreOrders}
                onClick={() => changeOrderPage(orderOffset + CUSTOMER_ORDERS_PAGE_SIZE)}
                type="button"
              >
                Older orders
              </button>
            </nav>
          )}
        {!orderId && !loading && error && loadedView !== currentView && orderOffset > 0 && (
          <button className="secondary-button" onClick={() => changeOrderPage(0)} type="button">
            Back to newest orders
          </button>
        )}
      </section>
    </main>
  );
}

function AppRoutes() {
  const { user, loading } = useAuth();
  const sessionLoading = loading;
  const { selectedCity, chooseCity } = useCity();
  const [cityInput, setCityInput] = useState('');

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
      <Route path="/orders" element={<CustomerOrdersPage />} />
      <Route path="/orders/:orderId" element={<CustomerOrdersPage />} />
      <Route path="/" element={<HomePage />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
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
