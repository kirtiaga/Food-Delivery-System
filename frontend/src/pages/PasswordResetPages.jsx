import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { requestPasswordReset, resetPassword } from '../api.js';
import {
  isPasswordLengthValid,
  PASSWORD_MAX_LENGTH,
  PASSWORD_MIN_LENGTH,
  passwordLengthMessage,
} from '../password.js';
import { AuthLayout } from './SharedLayout.jsx';
import { useAuth } from '../context/appContexts.js';

export function ForgotPasswordPage() {
  const [email, setEmail] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  async function submit(event) {
    event.preventDefault();
    setSubmitting(true);
    setError('');
    try {
      const response = await requestPasswordReset(email.trim());
      setSuccess(
        response.message ||
          'If an account exists for this email, we sent instructions to reset your password.',
      );
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout
      eyebrow="Account recovery"
      title="Forgot password"
      description="Enter your account email to receive a password reset link."
    >
      {success ? (
        <p role="status">{success}</p>
      ) : (
        <form className="auth-form" onSubmit={submit}>
          <label htmlFor="forgot-email">Email address</label>
          <input
            autoComplete="email"
            id="forgot-email"
            required
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
          {error && (
            <p className="form-error" role="alert">
              {error}
            </p>
          )}
          <button className="primary-button" disabled={submitting} type="submit">
            {submitting ? 'Sending...' : 'Send reset link'}
          </button>
        </form>
      )}
      <p className="auth-switch">
        <Link to="/login">Return to sign in</Link>
      </p>
    </AuthLayout>
  );
}

export function ResetPasswordPage() {
  const { clearSession } = useAuth();
  const [token] = useState(
    () => new URLSearchParams(window.location.hash.slice(1)).get('token') || '',
  );

  useEffect(() => {
    if (window.location.hash) {
      window.history.replaceState(window.history.state, '', window.location.pathname);
    }
  }, []);
  const [password, setPassword] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setError('');
    if (!isPasswordLengthValid(password)) {
      setError(passwordLengthMessage());
      return;
    }
    if (password !== confirmation) {
      setError('Passwords do not match.');
      return;
    }
    setSubmitting(true);
    try {
      await resetPassword(token, password);
      clearSession();
      setSuccess(true);
    } catch (resetError) {
      setError(resetError.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout
      eyebrow="Account recovery"
      title="Reset password"
      description="Choose a new password for your account."
    >
      {success ? (
        <p role="status">Your password has been reset. Sign in with your new password.</p>
      ) : !token ? (
        <p className="form-error" role="alert">
          This reset link is missing or invalid.{' '}
          <Link to="/forgot-password">Request a new link</Link>
        </p>
      ) : (
        <form className="auth-form" onSubmit={submit}>
          <label htmlFor="reset-password">New password</label>
          <input
            autoComplete="new-password"
            id="reset-password"
            minLength={PASSWORD_MIN_LENGTH}
            maxLength={PASSWORD_MAX_LENGTH}
            required
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
          <label htmlFor="reset-confirmation">Confirm new password</label>
          <input
            autoComplete="new-password"
            id="reset-confirmation"
            minLength={PASSWORD_MIN_LENGTH}
            maxLength={PASSWORD_MAX_LENGTH}
            required
            type="password"
            value={confirmation}
            onChange={(event) => setConfirmation(event.target.value)}
          />
          {error && (
            <p className="form-error" role="alert">
              {error}
            </p>
          )}
          <button className="primary-button" disabled={submitting} type="submit">
            {submitting ? 'Resetting...' : 'Reset password'}
          </button>
          <p>
            <Link to="/forgot-password">Request a new link</Link>
          </p>
        </form>
      )}
      <p className="auth-switch">
        <Link to="/login">Return to sign in</Link>
      </p>
    </AuthLayout>
  );
}
