import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { BrowserRouter, Link, Navigate, Route, Routes, useNavigate } from 'react-router-dom';

import { RestaurantCatalog, RestaurantMenuPage } from './pages/RestaurantPages.jsx';

import {
  decideApplication,
  getApplications,
  getCurrentUser,
  login,
  logout,
  register,
} from './api.js';

const AuthContext = createContext(null);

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
    RESTAURANT: 'Your restaurant workspace is ready for incoming orders.',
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
        <button className="secondary-button" disabled={submitting} onClick={handleSignOut}>
          {submitting ? 'Signing out...' : 'Sign out'}
        </button>
      </header>
      {error && (
        <p className="form-error dashboard-error" role="alert">
          {error}
        </p>
      )}
      {user.role === 'CUSTOMER' ? (
        <RestaurantCatalog />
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

function AdminDashboard() {
  const { signOut } = useAuth();
  const navigate = useNavigate();
  const [applications, setApplications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reviewingId, setReviewingId] = useState(null);
  const [offset, setOffset] = useState(0);
  const [hasMore, setHasMore] = useState(false);

  const loadApplications = useCallback(async (nextOffset = 0) => {
    setLoading(true);
    try {
      const response = await getApplications({ offset: nextOffset });
      setApplications((current) =>
        nextOffset === 0 ? response.applications : [...current, ...response.applications],
      );
      setOffset(nextOffset + response.applications.length);
      setHasMore(response.hasMore);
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
          setOffset(response.applications.length);
          setHasMore(response.hasMore);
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
        {hasMore && !loading && (
          <button
            className="secondary-button refresh-button"
            onClick={() => loadApplications(offset)}
          >
            Load more applications
          </button>
        )}
        <button className="secondary-button refresh-button" onClick={() => loadApplications()}>
          Refresh applications
        </button>
      </section>
    </main>
  );
}

function AppRoutes() {
  const { user, loading } = useAuth();

  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route
        path="/restaurants/:restaurantId"
        element={<RestaurantMenuPage user={user} sessionLoading={loading} />}
      />
      <Route path="/" element={<HomePage />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </AuthProvider>
  );
}
