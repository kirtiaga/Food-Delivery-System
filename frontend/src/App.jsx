import { createContext, useCallback, useContext, useEffect, useState } from 'react';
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
  decideApplication,
  addCartItem,
  createCustomerAddress,
  getCustomerAddresses,
  getApplications,
  getCustomerCart,
  getCurrentUser,
  getRestaurantMenu,
  getRestaurants,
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

  async function signIn(credentials) {
    const response = await login(credentials);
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

function LoadingState() {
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
            Could not restore your previous session: {sessionError}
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
            Could not restore your previous session: {sessionError}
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
    return <AdminDashboard />;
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
        <RestaurantCatalog selectedCity={selectedCity} />
      ) : user.role === 'RESTAURANT' ? (
        <RestaurantOrdersWorkspace />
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

  const loadTrips = useCallback(async () => {
    setError('');
    try {
      const [availability, availableResponse, currentResponse] = await Promise.all([
        getRiderAvailability(),
        getAvailableTrips(),
        getCurrentRiderTrip(),
      ]);
      setAvailable(availability.available);
      setTrips(availableResponse.trips);
      setCurrentTrip(currentResponse.trip);
    } catch {
      setError('We couldn’t load your delivery trips. Please try again.');
    } finally {
      setLoading(false);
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
    try {
      await action();
      await loadTrips();
    } catch {
      setError('We couldn’t update this delivery. Refresh and try again.');
    } finally {
      setUpdating(false);
    }
  }

  const pendingDrop = currentTrip?.orders.find((order) => order.status === 'OUT_FOR_DELIVERY');
  const pickupReady =
    currentTrip?.status === 'ASSIGNED' &&
    currentTrip.orders.length > 0 &&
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
          onClick={() => runAction(() => setRiderAvailability(!available))}
          type="button"
        >
          {available ? 'Go offline' : 'Go available'}
        </button>
      </div>
      {error && (
        <div className="rider-feedback" role="alert">
          <p>{error}</p>
          <button className="secondary-button" onClick={loadTrips} type="button">
            Try again
          </button>
        </div>
      )}
      {loading ? (
        <LoadingState />
      ) : currentTrip ? (
        <article className="rider-trip-card">
          <header className="rider-trip-header">
            <div>
              <p className="eyebrow">{currentTrip.deliveryType} delivery</p>
              <h2>{currentTrip.restaurant}</h2>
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
              <button
                className="primary-button"
                disabled={updating}
                onClick={() => runAction(() => deliverRiderOrder(currentTrip.id, pendingDrop.id))}
                type="button"
              >
                Deliver next order · collect ₹{pendingDrop.grandTotal}
              </button>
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
                    {trip.deliveryType} delivery · {trip.orders.length} drops
                  </p>
                  <h2>{trip.restaurant}</h2>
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
                {trip.orders.map((order) => (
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
    </section>
  );
}

function RestaurantOrdersWorkspace() {
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [updatingId, setUpdatingId] = useState(null);

  const loadOrders = useCallback(async () => {
    setError('');
    try {
      const response = await getRestaurantOrders();
      setOrders(response.orders);
    } catch {
      setError('We couldn’t load orders right now. Please try again.');
    } finally {
      setLoading(false);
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
    try {
      await updateRestaurantOrderStatus(orderId, status);
      await loadOrders();
    } catch {
      setError('We couldn’t update this order. Please refresh and try again.');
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
      {loading ? (
        <LoadingState />
      ) : error ? (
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
                      <button
                        className="secondary-button reject-button"
                        disabled={updatingId === order.id}
                        onClick={() => changeStatus(order.id, 'CANCELLED')}
                        type="button"
                      >
                        Reject
                      </button>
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
      <RestaurantMenuWorkspace />
    </section>
  );
}

function RestaurantMenuWorkspace() {
  const [restaurants, setRestaurants] = useState([]);
  const [restaurantId, setRestaurantId] = useState('');
  const [prices, setPrices] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [saving, setSaving] = useState(false);

  const loadMenus = useCallback(async () => {
    setError('');
    try {
      const response = await getRestaurantMenus();
      setRestaurants(response.restaurants);
      setPrices(
        Object.fromEntries(
          response.restaurants.flatMap((restaurant) =>
            restaurant.items.map((item) => [item.id, item.price]),
          ),
        ),
      );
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
      await loadMenus();
    } catch (saveError) {
      setError(
        saveError instanceof Error ? saveError.message : 'The menu price could not be updated.',
      );
    } finally {
      setSaving(false);
    }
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
        <LoadingState />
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

function RestaurantCatalog({ selectedCity }) {
  const [restaurants, setRestaurants] = useState([]);
  const [cityFilter, setCityFilter] = useState(selectedCity);
  const [appliedCity, setAppliedCity] = useState(selectedCity);
  const [offset, setOffset] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState('');

  const applyRestaurantPage = useCallback((response, nextOffset) => {
    setRestaurants((current) =>
      nextOffset > 0 ? [...current, ...response.restaurants] : response.restaurants,
    );
    setOffset(nextOffset + response.restaurants.length);
    setHasMore(response.pagination.hasMore);
  }, []);

  const loadRestaurants = useCallback(
    async (nextOffset = 0, city = '') => {
      const append = nextOffset > 0;
      setLoading(!append);
      setLoadingMore(append);
      setError('');
      try {
        const response = await getRestaurants({ limit: 20, offset: nextOffset, city });
        applyRestaurantPage(response, nextOffset);
      } catch (loadError) {
        setError(loadError.message);
      } finally {
        setLoading(false);
        setLoadingMore(false);
      }
    },
    [applyRestaurantPage],
  );

  useEffect(() => {
    let active = true;
    getRestaurants({ limit: 20, offset: 0, city: selectedCity })
      .then((response) => {
        if (active) {
          applyRestaurantPage(response, 0);
        }
      })
      .catch((loadError) => {
        if (active) {
          setError(loadError.message);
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
  }, [applyRestaurantPage, selectedCity]);

  return (
    <section aria-labelledby="restaurant-catalog-heading" className="catalog-section">
      <div className="catalog-heading">
        <div>
          <p className="eyebrow">Discover</p>
          <h2 id="restaurant-catalog-heading">Explore restaurants</h2>
        </div>
      </div>
      {error && (
        <div className="catalog-error">
          <p className="form-error" role="alert">
            {error}
          </p>
          <button
            className="secondary-button"
            disabled={loading || loadingMore}
            onClick={() => loadRestaurants(offset, appliedCity)}
            type="button"
          >
            Retry
          </button>
        </div>
      )}
      <form
        className="catalog-filter"
        onSubmit={(event) => {
          event.preventDefault();
          const city = cityFilter.trim();
          setAppliedCity(city);
          setRestaurants([]);
          setOffset(0);
          setHasMore(false);
          loadRestaurants(0, city);
        }}
      >
        <label htmlFor="restaurant-city-filter">Filter by city</label>
        <input
          autoComplete="address-level2"
          id="restaurant-city-filter"
          maxLength="100"
          onChange={(event) => setCityFilter(event.target.value)}
          placeholder="Type a city name"
          value={cityFilter}
        />
        <button className="secondary-button" disabled={loading || loadingMore} type="submit">
          Search
        </button>
        {(cityFilter || appliedCity) && (
          <button
            className="secondary-button"
            disabled={loading || loadingMore}
            onClick={() => {
              setCityFilter('');
              setAppliedCity('');
              setRestaurants([]);
              setOffset(0);
              setHasMore(false);
              loadRestaurants(0, '');
            }}
            type="button"
          >
            Clear
          </button>
        )}
      </form>
      {appliedCity && <p className="catalog-result-context">Restaurants in {appliedCity}</p>}
      {loading ? (
        <p className="catalog-status" role="status">
          Loading restaurants...
        </p>
      ) : restaurants.length === 0 && !error ? (
        <p className="empty-state">No restaurants are currently available.</p>
      ) : (
        <>
          <div className="restaurant-grid">
            {restaurants.map((restaurant) => (
              <article className="restaurant-card" key={restaurant.id}>
                <p className="restaurant-location">
                  {restaurant.city}, {restaurant.stateProvince}
                </p>
                <h3>{restaurant.name}</h3>
                <p className="restaurant-address">{restaurant.address}</p>
                <Link className="menu-link" to={`/restaurants/${restaurant.id}`}>
                  View menu
                </Link>
              </article>
            ))}
          </div>
          {hasMore && (
            <button
              className="secondary-button load-more-button"
              disabled={loadingMore}
              onClick={() => loadRestaurants(offset, appliedCity)}
              type="button"
            >
              {loadingMore ? 'Loading...' : 'Load more restaurants'}
            </button>
          )}
        </>
      )}
    </section>
  );
}

function RestaurantMenuPage() {
  const { user, loading: sessionLoading } = useAuth();
  const { selectedCity, chooseCity } = useCity();
  const { restaurantId } = useParams();
  const [menu, setMenu] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!user || user.role !== 'CUSTOMER') {
      return undefined;
    }

    let active = true;
    getRestaurantMenu(restaurantId)
      .then((response) => {
        if (active) {
          setMenu(response);
          setError('');
        }
      })
      .catch((loadError) => {
        if (active) {
          setError(loadError.message);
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
  }, [restaurantId, user]);

  async function retryMenu() {
    setLoading(true);
    setError('');
    try {
      setMenu(await getRestaurantMenu(restaurantId));
    } catch (loadError) {
      setError(loadError.message);
    } finally {
      setLoading(false);
    }
  }

  if (sessionLoading) {
    return <LoadingState />;
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  if (user.role !== 'CUSTOMER') {
    return <Navigate to="/" replace />;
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
          <button className="secondary-button" onClick={() => chooseCity('')} type="button">
            City: {selectedCity} · Change
          </button>
          <Link className="secondary-button button-link" to="/checkout">
            Cart and checkout
          </Link>
          <Link className="secondary-button button-link" to="/">
            All restaurants
          </Link>
        </div>
      </header>
      <section aria-labelledby="restaurant-menu-heading" className="menu-panel">
        {loading ? (
          <p className="catalog-status" role="status">
            Loading menu...
          </p>
        ) : error ? (
          <div className="catalog-error">
            <p className="form-error" role="alert">
              {error}
            </p>
            <button className="secondary-button" onClick={retryMenu} type="button">
              Retry
            </button>
          </div>
        ) : (
          <>
            <p className="eyebrow">
              {menu.restaurant.city}, {menu.restaurant.stateProvince}
            </p>
            <h1 id="restaurant-menu-heading">{menu.restaurant.name}</h1>
            <p className="restaurant-address">{menu.restaurant.address}</p>
            <h2>Menu</h2>
            {menu.items.length === 0 ? (
              <p className="empty-state">This restaurant has no menu items available yet.</p>
            ) : (
              <div className="menu-list">
                {menu.items.map((item) => (
                  <article className="menu-item-card" key={item.id}>
                    <div>
                      <h3>{item.name}</h3>
                      {item.description && <p>{item.description}</p>}
                    </div>
                    <div className="menu-item-details">
                      <strong>
                        {new Intl.NumberFormat('en-IN', {
                          style: 'currency',
                          currency: 'INR',
                        }).format(Number(item.price))}
                      </strong>
                      <span className={item.available ? 'availability available' : 'availability'}>
                        {item.available ? 'Available' : 'Currently unavailable'}
                      </span>
                      {item.available && (
                        <AddToCartButton restaurantId={menu.restaurant.id} menuItemId={item.id} />
                      )}
                    </div>
                  </article>
                ))}
              </div>
            )}
          </>
        )}
      </section>
    </main>
  );
}

function AddToCartButton({ restaurantId, menuItemId }) {
  const [busy, setBusy] = useState(false);
  const [quantity, setQuantity] = useState(0);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    getCustomerCart()
      .then(({ cart }) => {
        if (active) {
          setQuantity(
            cart?.restaurant.id === restaurantId
              ? cart.items.find((item) => item.menuItemId === menuItemId)?.quantity || 0
              : 0,
          );
        }
      })
      .catch((loadError) => {
        if (active) setError(loadError.message);
      });
    return () => {
      active = false;
    };
  }, [menuItemId, restaurantId]);

  async function addItem() {
    setBusy(true);
    setError('');
    try {
      const response = await addCartItem(restaurantId, menuItemId);
      setQuantity(
        response.cart.items.find((item) => item.menuItemId === menuItemId)?.quantity || 0,
      );
    } catch (addError) {
      setError(addError.message);
    } finally {
      setBusy(false);
    }
  }

  async function decreaseItem() {
    if (quantity <= 0) return;
    setBusy(true);
    setError('');
    try {
      if (quantity === 1) {
        await removeCartItem(menuItemId);
        setQuantity(0);
      } else {
        const response = await updateCartItem(menuItemId, quantity - 1);
        setQuantity(
          response.cart.items.find((item) => item.menuItemId === menuItemId)?.quantity || 0,
        );
      }
    } catch (updateError) {
      setError(updateError.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="cart-add-control">
      {quantity === 0 ? (
        <button className="secondary-button" disabled={busy} onClick={addItem} type="button">
          {busy ? 'Adding...' : 'Add to cart'}
        </button>
      ) : (
        <div className="quantity-control" aria-label={`Menu item quantity ${quantity}`}>
          <button
            aria-label="Decrease item quantity"
            disabled={busy || quantity <= 0}
            onClick={decreaseItem}
            type="button"
          >
            −
          </button>
          <span aria-live="polite">{quantity}</span>
          <button
            aria-label="Increase item quantity"
            disabled={busy || quantity >= 99}
            onClick={addItem}
            type="button"
          >
            +
          </button>
        </div>
      )}
      {error && (
        <span className="cart-error" role="alert">
          {error}
        </span>
      )}
    </div>
  );
}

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

  useEffect(() => {
    if (user?.role !== 'CUSTOMER') return undefined;

    let active = true;
    Promise.all([getCustomerCart(), getCustomerAddresses()])
      .then(([cartResponse, addressResponse]) => {
        if (!active) return;
        setCart(cartResponse.cart);
        setAddresses(addressResponse.addresses);
        setAddressId(
          (current) =>
            current ||
            String(
              addressResponse.addresses.find((address) => address.isDefault)?.id ||
                addressResponse.addresses[0]?.id ||
                '',
            ),
        );
      })
      .catch((loadError) => {
        if (active) setError(loadError.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [user]);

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

  async function saveAddress(event) {
    event.preventDefault();
    if (!location) {
      setError('Capture your delivery location before saving the address.');
      return;
    }
    setBusy(true);
    try {
      const response = await createCustomerAddress({
        ...form,
        city: selectedCity,
        ...location,
        isDefault: addresses.length === 0,
      });
      setAddresses((current) => [...current, response.address]);
      setAddressId(String(response.address.id));
      setForm({ label: '', addressText: '', stateProvince: '' });
      setLocation(null);
      setIsAddressFormOpen(false);
      setError('');
    } catch (saveError) {
      setError(saveError.message);
    } finally {
      setBusy(false);
    }
  }

  async function checkout() {
    setBusy(true);
    setError('');
    try {
      const response = await placeCustomerOrder(Number(addressId), deliveryType);
      setOrder(response.order);
      setCart(null);
    } catch (checkoutError) {
      setError(checkoutError.message);
    } finally {
      setBusy(false);
    }
  }

  const fee = deliveryType === 'EXPRESS' ? 40 : 20;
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
            <Link className="primary-button button-link" to={`/orders/${order.id}`}>
              Track this order
            </Link>
            <button className="primary-button" onClick={() => navigate('/')}>
              Back to restaurants
            </button>
          </div>
        ) : !cart ? (
          <p className="empty-state">
            Your cart is empty. Choose items from a restaurant menu to get started.
          </p>
        ) : (
          <>
            <h2>{cart.restaurant.name}</h2>
            <div className="checkout-cart-items">
              {cart.items.map((item) => (
                <div className="checkout-cart-item" key={item.menuItemId}>
                  <div>
                    <strong>{item.name}</strong>
                    <span>₹{item.price} each</span>
                  </div>
                  <div className="quantity-control" aria-label={`${item.name} quantity`}>
                    <button
                      aria-label={`Decrease ${item.name} quantity`}
                      disabled={busy}
                      onClick={async () => {
                        try {
                          const response =
                            item.quantity === 1
                              ? await removeCartItem(item.menuItemId)
                              : await updateCartItem(item.menuItemId, item.quantity - 1);
                          setCart(response.cart);
                        } catch (updateError) {
                          setError(updateError.message);
                        }
                      }}
                      type="button"
                    >
                      −
                    </button>
                    <span aria-live="polite">{item.quantity}</span>
                    <button
                      aria-label={`Increase ${item.name} quantity`}
                      disabled={busy || item.quantity >= 99}
                      onClick={async () => {
                        try {
                          setCart((await updateCartItem(item.menuItemId, item.quantity + 1)).cart);
                        } catch (updateError) {
                          setError(updateError.message);
                        }
                      }}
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
                Express · ₹40
              </label>
              <label>
                <input
                  checked={deliveryType === 'SAVER'}
                  onChange={() => setDeliveryType('SAVER')}
                  type="radio"
                  value="SAVER"
                />{' '}
                Saver · ₹20
              </label>
            </fieldset>
            <h2>Delivery address</h2>
            {addresses.length > 0 && (
              <label className="checkout-address-select">
                Saved address
                <select
                  aria-label="Saved address"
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
            <div className="address-actions">
              <button
                className="secondary-button"
                onClick={() => setIsAddressFormOpen((open) => !open)}
                type="button"
              >
                {isAddressFormOpen ? 'Cancel adding address' : 'Add address'}
              </button>
              {addresses.length === 0 && (
                <p className="field-hint">Add a delivery address to place your order.</p>
              )}
            </div>
            {isAddressFormOpen && (
              <form className="address-form" onSubmit={saveAddress}>
                <h3>Add a delivery address</h3>
                <p>
                  City: <strong>{selectedCity}</strong>
                </p>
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
                <label htmlFor="address-state">State / province</label>
                <input
                  id="address-state"
                  maxLength="100"
                  onChange={(event) => setForm({ ...form, stateProvince: event.target.value })}
                  required
                  value={form.stateProvince}
                />
                <button className="secondary-button" onClick={captureLocation} type="button">
                  {location ? 'Delivery location captured' : 'Use my delivery location'}
                </button>
                <button className="secondary-button" disabled={busy || !location} type="submit">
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
              <button className="primary-button" disabled={busy || !addressId} onClick={checkout}>
                {busy ? 'Placing order...' : 'Place COD order'}
              </button>
            </div>
          </>
        )}
      </section>
    </main>
  );
}

function CustomerOrdersPage() {
  const { orderId } = useParams();
  const { user, loading: sessionLoading } = useAuth();
  const [orders, setOrders] = useState([]);
  const [order, setOrder] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [now, setNow] = useState(0);

  const load = useCallback(async () => {
    setError('');
    try {
      if (orderId) {
        const response = await getCustomerOrder(orderId);
        setOrder(response.order);
      } else {
        const response = await getCustomerOrders();
        setOrders(response.orders);
      }
    } catch {
      setError(
        orderId
          ? 'We couldn’t load this order. It may not belong to your account.'
          : 'We couldn’t load your orders right now.',
      );
    } finally {
      setLoading(false);
    }
  }, [orderId]);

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
    setError('');
    try {
      await cancelCustomerOrder(order.id);
      await load();
    } catch {
      setError('This order can no longer be cancelled. Refresh its status and try again.');
    } finally {
      setBusy(false);
    }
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
        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
        {loading ? (
          <LoadingState />
        ) : error ? (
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
              <div className="customer-order-actions">
                <Link className="secondary-button button-link" to="/orders">
                  All orders
                </Link>
                {order.cancellationAllowed && (
                  <button
                    className="secondary-button reject-button"
                    disabled={busy}
                    onClick={cancelOrder}
                    type="button"
                  >
                    {busy ? 'Cancelling...' : 'Cancel order'}
                  </button>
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
            <h2>No orders yet</h2>
            <p>Your orders will appear here after checkout.</p>
            <Link className="primary-button button-link" to="/">
              Explore restaurants
            </Link>
          </div>
        )}
      </section>
    </main>
  );
}

function AdminDashboard() {
  const { signOut } = useAuth();
  const navigate = useNavigate();
  const [applications, setApplications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reviewingId, setReviewingId] = useState(null);

  const loadApplications = useCallback(async () => {
    setLoading(true);
    try {
      const response = await getApplications();
      setApplications(response.applications);
      setError('');
    } catch (loadError) {
      setError(loadError.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    getApplications()
      .then((response) => {
        if (active) {
          setApplications(response.applications);
          setError('');
        }
      })
      .catch((loadError) => {
        if (active) {
          setError(loadError.message);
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

  async function reviewApplication(userId, decision) {
    setReviewingId(userId);
    setError('');
    try {
      await decideApplication(userId, decision);
      setApplications((current) => current.filter((application) => application.user.id !== userId));
    } catch (reviewError) {
      setError(reviewError.message);
    } finally {
      setReviewingId(null);
    }
  }

  async function handleSignOut() {
    try {
      await signOut();
      navigate('/login');
    } catch (signOutError) {
      setError(signOutError.message);
    }
  }

  return (
    <main className="dashboard-page">
      <header className="dashboard-header">
        <div className="dashboard-brand">
          <span className="brand-mark" aria-hidden="true">
            FD
          </span>
          <span>Administrator review</span>
        </div>
        <button className="secondary-button" onClick={handleSignOut}>
          Sign out
        </button>
      </header>
      <section className="admin-panel">
        <p className="eyebrow">Onboarding</p>
        <h1>Pending applications</h1>
        <p className="intro">Review rider and restaurant applications before enabling access.</p>
        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
        {loading ? (
          <p role="status">Loading applications...</p>
        ) : applications.length === 0 ? (
          <p className="empty-state">There are no pending applications.</p>
        ) : (
          <div className="application-list">
            {applications.map((application) => (
              <article className="application-card" key={application.user.id}>
                <div>
                  <span className="role-badge">{application.user.role}</span>
                  <h2>{application.user.fullName}</h2>
                  <p>{application.user.email}</p>
                  <p>{application.user.phone}</p>
                  {application.vehicleType && <p>Vehicle: {application.vehicleType}</p>}
                  {application.restaurant && (
                    <div className="application-details">
                      <strong>{application.restaurant.name}</strong>
                      <span>{application.restaurant.address}</span>
                      <span>
                        {application.restaurant.city}, {application.restaurant.stateProvince}
                      </span>
                    </div>
                  )}
                </div>
                <div className="application-actions">
                  <button
                    className="primary-button"
                    disabled={reviewingId === application.user.id}
                    onClick={() => reviewApplication(application.user.id, 'APPROVE')}
                  >
                    Approve
                  </button>
                  <button
                    className="secondary-button"
                    disabled={reviewingId === application.user.id}
                    onClick={() => reviewApplication(application.user.id, 'REJECT')}
                  >
                    Reject
                  </button>
                </div>
              </article>
            ))}
          </div>
        )}
        <button className="secondary-button refresh-button" onClick={loadApplications}>
          Refresh applications
        </button>
      </section>
    </main>
  );
}

function AppRoutes() {
  const { user, loading: sessionLoading } = useAuth();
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
      <Route path="/restaurants/:restaurantId" element={<RestaurantMenuPage />} />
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
