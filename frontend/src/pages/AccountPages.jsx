import { useState } from 'react';
import { Link } from 'react-router-dom';
import { changePassword } from '../api.js';
import { useAuth } from '../context/appContexts.js';
import { formatProfileRole, ProfileMenu } from './ProfileMenu.jsx';
import { ThemeSelector } from './ThemeSelector.jsx';

function AccountLayout({ title, eyebrow, children }) {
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
        <p className="eyebrow">{eyebrow}</p>
        <h1>{title}</h1>
        {children}
      </section>
    </main>
  );
}

export function ProfilePage() {
  const { user } = useAuth();
  const displayName = user?.fullName || 'Signed-in user';

  return (
    <AccountLayout eyebrow="Your account" title="Profile">
      <dl className="account-details">
        <div>
          <dt>Name</dt>
          <dd>{displayName}</dd>
        </div>
        {user?.email && (
          <div>
            <dt>Email</dt>
            <dd>{user.email}</dd>
          </div>
        )}
        <div>
          <dt>Role</dt>
          <dd>{formatProfileRole(user?.role)}</dd>
        </div>
      </dl>
      <p className="account-actions">
        <Link className="secondary-button button-link" to="/change-password">
          Change password
        </Link>
        <Link className="secondary-button button-link" to="/">
          Back to home
        </Link>
      </p>
    </AccountLayout>
  );
}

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
    if (password.length < 8 || password.length > 128) {
      setError('Password must be between 8 and 128 characters.');
      return;
    }
    if (password !== confirmation) {
      setError('Passwords do not match.');
      return;
    }
    setSubmitting(true);
    try {
      const response = await changePassword(currentPassword, password);
      setCurrentPassword('');
      setPassword('');
      setConfirmation('');
      setSuccess(response.message || 'Your password has been changed.');
    } catch (changeError) {
      setError(changeError.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AccountLayout eyebrow="Your account" title="Change password">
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
            maxLength={128}
            minLength={8}
            required
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
          <label htmlFor="confirm-password">Confirm new password</label>
          <input
            autoComplete="new-password"
            id="confirm-password"
            maxLength={128}
            minLength={8}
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
        <Link className="secondary-button button-link" to="/profile">
          Back to profile
        </Link>
      </p>
    </AccountLayout>
  );
}
