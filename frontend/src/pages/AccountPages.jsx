import { useState } from 'react';
import { Link } from 'react-router-dom';
import { changePassword } from '../api.js';
import {
  isPasswordLengthValid,
  PASSWORD_MAX_LENGTH,
  PASSWORD_MIN_LENGTH,
  passwordLengthMessage,
} from '../password.js';
import { ProfileMenu } from './ProfileMenu.jsx';
import { ThemeSelector } from './ThemeSelector.jsx';

export function ChangePasswordPage() {
  const [currentPassword, setCurrentPassword] = useState('');
  const [password, setPassword] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  async function submit(event) {
    event.preventDefault();
    setError('');
    setSuccess('');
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
      await changePassword(currentPassword, password);
      setCurrentPassword('');
      setPassword('');
      setConfirmation('');
      setSuccess('Your password has been changed.');
    } catch (changeError) {
      setError(changeError.message);
    } finally {
      setSubmitting(false);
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
        <div className="header-actions">
          <ThemeSelector />
          <ProfileMenu />
        </div>
      </header>
      <section className="checkout-panel account-panel">
        <p className="eyebrow">Your account</p>
        <h1>Change password</h1>
        {success ? (
          <p role="status">{success}</p>
        ) : (
          <form className="auth-form" onSubmit={submit}>
            <label htmlFor="current-password">Current password</label>
            <input
              autoComplete="current-password"
              id="current-password"
              required
              type="password"
              value={currentPassword}
              onChange={(event) => setCurrentPassword(event.target.value)}
            />
            <label htmlFor="new-password">New password</label>
            <input
              autoComplete="new-password"
              id="new-password"
              maxLength={PASSWORD_MAX_LENGTH}
              minLength={PASSWORD_MIN_LENGTH}
              required
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
            <label htmlFor="confirm-password">Confirm new password</label>
            <input
              autoComplete="new-password"
              id="confirm-password"
              maxLength={PASSWORD_MAX_LENGTH}
              minLength={PASSWORD_MIN_LENGTH}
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
              {submitting ? 'Saving...' : 'Change password'}
            </button>
          </form>
        )}
        <p className="account-actions">
          <Link className="secondary-button button-link" to="/">
            Back to home
          </Link>
        </p>
      </section>
    </main>
  );
}
