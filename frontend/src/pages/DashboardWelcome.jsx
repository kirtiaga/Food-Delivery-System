import { useAuth } from '../context/appContexts.js';

export function DashboardWelcome() {
  const { user } = useAuth();
  if (!user) {
    return null;
  }

  const displayName = user.fullName || 'Signed-in user';

  return (
    <section aria-label="Welcome" className="dashboard-welcome">
      <h1>Welcome {displayName}</h1>
    </section>
  );
}
