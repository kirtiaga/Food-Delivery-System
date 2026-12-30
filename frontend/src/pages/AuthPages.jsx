import { useState } from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/appContexts.js';
import { PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH } from '../password.js';
import { getRouteAccessMessage } from '../routeAccess.js';
import { LoadingState, AuthLayout } from './SharedLayout.jsx';

export function LoginPage() {
  const { user, loading, sessionError, signIn } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const accessMessage = getRouteAccessMessage(location.state);
  const [signedIn, setSignedIn] = useState(false);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [switchAccount, setSwitchAccount] = useState(false);

  if (loading) {
    return <LoadingState />;
  }
  if (user && accessMessage && !signedIn && !switchAccount) {
    const unknown = location.state?.routeAccessIssue === 'unknown';
    return (
      <AuthLayout
        eyebrow={unknown ? 'Page not found' : 'Access restricted'}
        title={unknown ? 'We couldn’t find this page' : 'This page is unavailable'}
        description={
          unknown
            ? 'Check the address or return to your home page. You are still signed in.'
            : 'Your account does not have permission to view this page. You are still signed in.'
        }
      >
        <Link className="primary-button button-link" to="/" replace>
          Go to your home page
        </Link>
        <p className="auth-switch">
          <button className="secondary-button" type="button" onClick={() => setSwitchAccount(true)}>
            Sign in with another account
          </button>
        </p>
      </AuthLayout>
    );
  }
  if (user && (!accessMessage || signedIn)) {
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
      setSignedIn(true);
      navigate('/', { replace: true });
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
      description="Use your account email and password to continue. Your sign-in applies only to this tab."
    >
      <form className="auth-form" onSubmit={handleSubmit}>
        {accessMessage && (
          <p className="form-error" role="alert">
            {accessMessage}
          </p>
        )}
        {sessionError && (
          <p className="form-error" role="alert">
            {sessionError}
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
      {user && accessMessage && (
        <p className="auth-switch">
          <Link to="/" replace>
            Go to your home page
          </Link>
        </p>
      )}
      <p className="auth-switch">
        <Link to="/forgot-password">Forgot your password?</Link>
      </p>
      <p className="auth-switch">
        New to Food Delivery? <Link to="/register">Create an account</Link>
      </p>
    </AuthLayout>
  );
}

export function RegisterPage() {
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
        description={
          role === 'RIDER'
            ? 'Sign in to upload your verification documents. You can start delivering after an administrator approves your application.'
            : 'An administrator will review your application. You can sign in after it is approved.'
        }
      >
        <p className="pending-notice" role="status">
          {role === 'RIDER'
            ? 'Your rider account is ready. Sign in to upload your documents.'
            : `Your ${role.toLowerCase()} application is pending approval.`}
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
            {sessionError}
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
          maxLength={PASSWORD_MAX_LENGTH}
          minLength={PASSWORD_MIN_LENGTH}
          name="password"
          placeholder={`At least ${PASSWORD_MIN_LENGTH} characters`}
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
