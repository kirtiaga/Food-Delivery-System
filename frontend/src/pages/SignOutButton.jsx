import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/appContexts.js';

export function SignOutButton() {
  const auth = useAuth();
  const navigate = useNavigate();
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  if (!auth?.user) return null;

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
    <>
      <button
        className="secondary-button"
        disabled={submitting}
        onClick={handleSignOut}
        type="button"
      >
        {submitting ? 'Signing out...' : 'Sign out'}
      </button>
      {error && (
        <p className="form-error header-signout-error" role="alert">
          {error}
        </p>
      )}
    </>
  );
}
