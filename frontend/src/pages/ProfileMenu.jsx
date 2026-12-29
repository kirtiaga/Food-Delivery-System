import { useEffect, useId, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/appContexts.js';
import './profile-menu.css';

const ROLE_LABELS = {
  CUSTOMER: 'Customer',
  RESTAURANT: 'Restaurant',
  RIDER: 'Rider',
  ADMIN: 'Administrator',
};

export function getProfileInitials(fullName) {
  const firstLetter = String(fullName || '')
    .trim()
    .charAt(0);
  return firstLetter ? firstLetter.toUpperCase() : '?';
}

export function formatProfileRole(role) {
  return ROLE_LABELS[role] || role || 'Account';
}

export function ProfileMenu() {
  const auth = useAuth();
  const user = auth?.user;
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const menuId = useId();
  const rootRef = useRef(null);
  const buttonRef = useRef(null);

  useEffect(() => {
    if (!open) {
      return undefined;
    }

    function closeOnOutsidePointer(event) {
      if (!rootRef.current?.contains(event.target)) {
        setOpen(false);
      }
    }

    function closeOnEscape(event) {
      if (event.key === 'Escape') {
        setOpen(false);
        buttonRef.current?.focus();
      }
    }

    document.addEventListener('pointerdown', closeOnOutsidePointer);
    document.addEventListener('keydown', closeOnEscape);
    return () => {
      document.removeEventListener('pointerdown', closeOnOutsidePointer);
      document.removeEventListener('keydown', closeOnEscape);
    };
  }, [open]);

  if (!user) {
    return null;
  }

  const displayName = user.fullName || 'Signed-in user';
  const initial = getProfileInitials(user.fullName);

  async function handleSignOut() {
    setError('');
    setSubmitting(true);
    try {
      await auth.signOut();
      navigate('/login', { replace: true });
    } catch (failure) {
      setError(failure.message || 'We couldn’t sign you out. Please try again.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="profile-menu" ref={rootRef}>
      <button
        aria-controls={menuId}
        aria-expanded={open}
        aria-haspopup="menu"
        aria-label={`Account menu for ${displayName}`}
        className="profile-icon-button"
        onClick={() => setOpen((current) => !current)}
        ref={buttonRef}
        title="Account"
        type="button"
      >
        <span aria-hidden="true">{initial}</span>
      </button>
      {open && (
        <div aria-label="Account menu" className="profile-menu-panel" id={menuId} role="menu">
          <p className="profile-menu-name">{displayName}</p>
          {user.email && <p className="profile-menu-email">{user.email}</p>}
          <p className="profile-menu-role">{formatProfileRole(user.role)}</p>
          <Link
            className="profile-menu-item"
            onClick={() => setOpen(false)}
            role="menuitem"
            to="/change-password"
          >
            Change password
          </Link>
          <button
            className="profile-menu-item profile-menu-signout"
            disabled={submitting}
            onClick={handleSignOut}
            role="menuitem"
            type="button"
          >
            {submitting ? 'Signing out...' : 'Sign out'}
          </button>
          {error && (
            <p className="form-error header-signout-error" role="alert">
              {error}
            </p>
          )}
        </div>
      )}
    </div>
  );
}
