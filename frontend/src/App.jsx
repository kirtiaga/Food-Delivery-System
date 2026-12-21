import { createContext, useContext, useEffect, useState } from 'react';
import { BrowserRouter, Link, Navigate, Route, Routes, useNavigate } from 'react-router-dom';

import { getCurrentUser, login, logout, register } from './api.js';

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
    setUser(response.user);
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
        New to Food Delivery? <Link to="/register">Create a customer account</Link>
      </p>
    </AuthLayout>
  );
}

function RegisterPage() {
  const { user, loading, sessionError, signUp } = useAuth();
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
      await signUp({
        fullName: form.elements.namedItem('fullName').value,
        email: form.elements.namedItem('email').value,
        phone: form.elements.namedItem('phone').value || null,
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
      eyebrow="Get started"
      title="Create your account"
      description="Sign up as a customer to discover and order from local restaurants."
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
          Phone number <span>(optional)</span>
        </label>
        <input
          autoComplete="tel"
          id="register-phone"
          maxLength="20"
          name="phone"
          placeholder="+1 555 123 4567"
          type="tel"
        />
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
          {submitting ? 'Creating account...' : 'Create account'}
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
    CUSTOMER: 'Your next favorite meal is just around the corner.',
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
      <section className="welcome-panel">
        <div className="welcome-icon" aria-hidden="true">
          ✓
        </div>
        <p className="eyebrow">You are signed in</p>
        <h1>Welcome, {user.fullName}</h1>
        <p className="intro">{descriptions[user.role]}</p>
        <span className="role-badge">{user.role}</span>
        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
      </section>
    </main>
  );
}

function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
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
