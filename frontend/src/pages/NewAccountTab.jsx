import { useAuth } from '../context/appContexts.js';

export function NewAccountTab() {
  const auth = useAuth();
  if (!auth?.user) return null;

  return (
    <a
      className="secondary-button button-link new-account-tab"
      href="/login?new-session=1"
      rel="noopener noreferrer"
      target="_blank"
      title="Open a new tab to sign in with another account"
    >
      Open another account
    </a>
  );
}
